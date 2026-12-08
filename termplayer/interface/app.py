"""Loop curses e orquestração (mpv local, MPRIS externo, captura, lyrics)."""

from __future__ import annotations

import copy
import os
import sys
import threading
import time
from pathlib import Path
from typing import Optional

from ..config import AppConfig
from ..constants import AUDIO_EXTENSIONS, LOCAL_POLL_SECONDS, MPRIS_POLL_SECONDS
from ..core.audio_capture import CommandCapture, NullCapture, build_capture_command
from ..core.history import HistoryStore
from ..core.identification import CoverResolver, Identifier
from ..core.lyrics import LyricsClient, LyricsSync
from ..core.metadata import probe_file
from ..core.models import TrackInfo, extrapolated_position
from ..core.mpris import MprisClient
from ..core.playback import MpvBackend, MpvUnavailableError
from ..core.waveform import WaveformBuffer
from ..utils.text import display_width, truncate
from .browser import FileBrowser
from .commands import dispatch, help_lines, parse_command
from .cover_view import render_cover_lines
from .waveform_view import adaptive_scale
from .layout import FrameState, geometry, render_frame
from .lyrics_view import lyric_window_lines

_POLL_EPS = 0.001


def _unicode_supported(stream: object = None) -> bool:
    """Meio-bloco e caixas só quando o terminal/encoding aceitam."""
    if os.environ.get("TERM", "").strip().casefold() == "dumb":
        return False
    target = stream if stream is not None else sys.stdout
    encoding = getattr(target, "encoding", None) or "utf-8"
    try:
        "▀▄█┌─│▸❯".encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return False
    return True


class PlayerController:
    """Estado e ações do TermPlayer; o desenho fica em `layout.py`."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.backend = MpvBackend()
        self.mpris = MprisClient()
        self.identifier = Identifier(
            CoverResolver(config.cache_dir),
            LyricsClient(config.cache_dir),
        )
        self.waveform = WaveformBuffer()
        self.history = HistoryStore(config.data_dir / "history.json")
        self._recorded_key = ""
        self.capture = None  # CommandCapture | NullCapture | None
        self.track = TrackInfo()
        self.lyrics_sync = LyricsSync(None)
        self.report = None
        self.status = "pronto :)  (digite /help)"
        self.command = ""
        self.browser: Optional[FileBrowser] = None
        self.overlay: Optional[list[str]] = None
        self.show_lyrics = config.show_lyrics
        self.show_waveform = config.show_waveform
        self.should_quit = False
        self.local_paused = False
        self._last_mpris_poll = 0.0
        self._last_local_poll = 0.0
        self._position_at = 0.0
        self._last_capture_retry = 0.0
        self.volume = config.volume
        self.queue: list[Path] = []
        self.queue_index = -1
        self._wave_scale = 0.0
        self.unicode = _unicode_supported()
        self._saw_position = False
        self._eof_polls = 0
        self._identified_key = ""
        self._id_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._cover_cache: tuple[object, ...] = ()
        self._cover_lines: list[str] = []

    # -- estado para desenho -------------------------------------------------

    def frame_state(self, width: int, height: int) -> FrameState:
        track = self.track
        display_track = copy.copy(track)
        display_track.position = extrapolated_position(
            track.position,
            self._position_at,
            time.monotonic(),
            track.status,
            track.duration,
        )
        geo = geometry(width, height)
        cover_lines = self._cover_lines_cached(geo.art_w, geo.art_h)
        lyrics_max = max(3, min(5, geo.main_h // 6))
        lyrics_lines = lyric_window_lines(
            self.lyrics_sync,
            display_track.position,
            max(8, geo.center_w - 2),
            lyrics_max,
            message=self._lyrics_message(),
        )
        overlay = None
        if self.browser is not None:
            overlay = self.browser.lines(geo.content_w - 4, max(6, geo.main_h - 4))
        elif self.overlay is not None:
            overlay = self.overlay
        raw_peaks = self.waveform.peaks(max(1, geo.center_w))
        self._wave_scale = adaptive_scale(raw_peaks, self._wave_scale)
        return FrameState(
            track=display_track,
            cover_lines=cover_lines,
            lyrics_lines=lyrics_lines,
            waveform_peaks=raw_peaks,
            waveform_scale=self._wave_scale,
            status=self.status,
            command=self.command,
            show_lyrics=self.show_lyrics,
            show_waveform=self.show_waveform,
            overlay_lines=overlay,
            notes=self._notes(),
            volume=self.volume,
            source_label=self._source_label(),
            sample_rate=self._sample_rate(),
            sidebar_lines=self._sidebar_lines(max(8, geo.sidebar_w - 4)) if geo.sidebar_w else [],
        )

    def _record_history(self) -> None:
        """Registra a faixa no histórico local uma única vez por identidade."""
        track = self.track
        if not track.has_identity or track.identity_key == self._recorded_key:
            return
        self._recorded_key = track.identity_key
        self.history.add(track.title, track.artist, track.album)

    def _sidebar_lines(self, width: int) -> list[str]:
        """‹ Home ›, recentes, mais tocadas e artistas do histórico local."""
        history = self.history
        total = len(history.entries)
        lines = [f"‹ Home ›  {total} itens", ""]
        if total == 0:
            lines.append("nada ainda :)")
            lines.append("toque algo com /local")
            lines.append("ou abra um player externo")
        else:
            lines.append("Recentemente tocadas")
            for entry in history.recent(6):
                label = entry["titulo"] or entry["artista"]
                if entry["artista"] and entry["titulo"]:
                    label += f" · {entry['artista']}"
                lines.append(f" ▸ {truncate(label, max(4, width - 3))}")
            top = history.top_tracks(5)
            if top:
                lines.append("Mais tocadas")
                for entry in top:
                    label = entry["titulo"] or entry["artista"]
                    lines.append(f" {truncate(label, max(4, width - 6))} ({entry['vezes']})")
            artists = history.top_artists(4)
            if artists:
                lines.append("Artistas favoritos")
                for name, count in artists:
                    lines.append(f" {truncate(name, max(4, width - 6))} ({count})")
        lines.append("")
        lines.append(truncate(f"fonte: {self._source_label().removeprefix('SOURCE: ')}", width))
        if self._sample_rate():
            lines.append(truncate(f"áudio: {self._sample_rate()}", width))
        for note in self._notes():
            lines.append(truncate(note, width))
        return lines

    def _lyrics_message(self) -> str:
        if self.report is None:
            return "nenhuma faixa identificada ainda :/"
        status = self.report.lyrics_status
        if status == "sincronizada":
            return "sincronizando… :)"
        if status == "sem sincronia":
            return "letra sem sincronia :/"
        return "lyrics não encontradas :/"

    def _source_label(self) -> str:
        if self.capture is None:
            return "SOURCE: não iniciada"
        label = getattr(self.capture, "label", "") or ""
        if "pw-cat" in label:
            short = "PipeWire"
        elif "parec" in label:
            short = "PulseAudio"
        elif "ffmpeg" in label:
            short = "PipeWire/PulseAudio"
        else:
            short = label
        return f"SOURCE: {short}"

    def _sample_rate(self) -> str:
        if isinstance(self.capture, CommandCapture) and self.capture.running:
            return "44.1 kHz"
        return ""

    def _notes(self) -> list[str]:
        """Limitações da identificação atual, sem inventar nada."""
        if self.report is None:
            return []
        notes = []
        for stage, value in self.report.stages.items():
            if stage in {"capa", "autor", "minutagem", "lyrics"} and value not in {
                "ok",
                "sincronizada",
            } and not value.startswith("encontrada") and not value.startswith("sincronizada"):
                notes.append(f"{stage}: {value}")
        return notes[:3]

    def _cover_lines_cached(self, width: int, height: int) -> list[str]:
        cover = self.track.cover_path
        key = (cover, width, height)
        if key == self._cover_cache:
            return self._cover_lines
        path = Path(cover) if cover else None
        self._cover_lines = render_cover_lines(
            path, width, height, unicode_=self.unicode
        )
        self._cover_cache = key
        return self._cover_lines

    def set_status(self, text: str) -> None:
        self.status = text

    # -- captura --------------------------------------------------------------

    def ensure_capture(self) -> None:
        if self.capture is not None and getattr(self.capture, "running", False):
            return
        built = build_capture_command()
        if built is None:
            self.capture = NullCapture()
            self.set_status("captura indisponível: instale ffmpeg/parec :/")
            return
        command, label = built
        capture = CommandCapture(command, label, self.waveform.push)
        self.capture = capture
        if not capture.start():
            self.set_status(f"captura indisponível: {capture.error or label} :/")

    def stop_capture(self) -> None:
        if self.capture is not None:
            self.capture.stop()
            self.capture = None

    # -- identificação ----------------------------------------------------------

    def identify_async(self, track: TrackInfo, *, force: bool = False) -> None:
        key = track.identity_key
        if not force and key == self._identified_key:
            return
        if self._id_thread is not None and self._id_thread.is_alive():
            return
        self._identified_key = key
        snapshot = copy.copy(track)

        def worker() -> None:
            report, lyrics = self.identifier.identify(snapshot)
            with self._lock:
                self.report = report
                self.lyrics_sync = LyricsSync(lyrics)
                self._cover_cache = ()
                current = self.track
                if current.identity_key == report.track.identity_key:
                    for field_name in ("title", "artist", "album", "cover_path", "art_url"):
                        value = getattr(report.track, field_name)
                        if value:
                            setattr(current, field_name, value)
                    if current.duration is None:
                        current.duration = report.track.duration
                if lyrics is not None:
                    self.set_status(
                        "lyrics sincronizadas :)"
                        if lyrics.synced
                        else "letra sem sincronia :/"
                    )
                elif report.stages.get("lyrics") == "não encontrada":
                    self.set_status("letra não encontrada :/")

        self._id_thread = threading.Thread(target=worker, daemon=True)
        self._id_thread.start()

    # -- ações dos comandos -----------------------------------------------------

    def open_browser(self) -> None:
        start = Path.home()
        for candidate in self.config.music_dirs:
            path = Path(candidate).expanduser()
            if path.is_dir():
                start = path
                break
        self.browser = FileBrowser(start)
        self.set_status("selecione um arquivo de áudio :)")

    @staticmethod
    def _audio_files(directory: Path) -> list[Path]:
        try:
            entries = sorted(directory.iterdir(), key=lambda p: p.name.casefold())
        except OSError:
            return []
        return [
            entry
            for entry in entries
            if entry.is_file() and entry.suffix.casefold() in AUDIO_EXTENSIONS
        ]

    def play_local(self, path: Path) -> None:
        path = path.expanduser()
        if path.is_dir():
            files = self._audio_files(path)
            if not files:
                self.set_status(f"nenhum áudio em {path} :/")
                return
            self.queue = files
            self._start_queue_file(0)
            return
        if not path.is_file():
            self.set_status(f"arquivo não encontrado: {path} :/")
            return
        if path.suffix.casefold() not in AUDIO_EXTENSIONS:
            self.set_status("esse arquivo não parece áudio :/")
            return
        self.queue = self._audio_files(path.parent) or [path]
        try:
            self.queue_index = self.queue.index(path)
        except ValueError:
            self.queue_index = -1
        self._start_queue_file(self.queue_index if self.queue_index >= 0 else 0)

    def _start_queue_file(self, index: int) -> None:
        if not self.queue or not 0 <= index < len(self.queue):
            self.set_status("fila vazia :/")
            return
        path = self.queue[index]
        self.queue_index = index
        try:
            self.backend.load(str(path))
        except MpvUnavailableError as exc:
            self.set_status(str(exc))
            return
        except Exception as exc:  # mpv quebrou no meio: avisa sem traceback
            self.set_status(f"não consegui reproduzir: {exc} :/")
            return
        try:
            self.backend.set_volume(self.volume)
        except Exception:
            pass
        self.local_paused = False
        self._saw_position = False
        self._eof_polls = 0
        self._position_at = 0.0
        self.track = probe_file(path)
        self.track.status = "tocando"
        self._record_history()
        self._identified_key = ""
        self._cover_cache = ()
        self.ensure_capture()
        self.identify_async(self.track)
        self.set_status(f"tocando {path.name} :)")

    def next_track(self) -> None:
        if not self.queue:
            self.set_status("fila vazia — use /local :/")
        elif self.queue_index + 1 >= len(self.queue):
            self.set_status("fim da fila :/")
        else:
            self._start_queue_file(self.queue_index + 1)

    def prev_track(self) -> None:
        if not self.queue:
            self.set_status("fila vazia — use /local :/")
        elif self.queue_index <= 0:
            self.set_status("início da fila :/")
        else:
            self._start_queue_file(self.queue_index - 1)

    def show_queue(self) -> None:
        if not self.queue:
            self.set_status("fila vazia — use /local :/")
            return
        lines = [f"Fila local ({len(self.queue)} faixa(s))", ""]
        for position, item in enumerate(self.queue):
            marker = "▸" if position == self.queue_index else " "
            lines.append(f"{marker} {item.name}")
        lines.extend(["", "(Enter ou Esc fecha) :)"])
        self.overlay = lines

    def set_offset(self, seconds: float) -> None:
        if self.lyrics_sync.data is None:
            self.set_status("letra ainda não carregada :/")
            return
        self.lyrics_sync.offset = float(seconds)
        self.set_status(f"offset das letras: {seconds:+.1f}s :)")

    def pause(self) -> None:
        if self.track.source == "local" and self.backend.running:
            self.backend.pause()
            self.local_paused = True
            self.track.status = "pausado"
            self.set_status("pausado :/")
        else:
            self.set_status("só arquivos locais podem ser pausados daqui :/")

    def resume(self) -> None:
        if self.track.source == "local" and self.backend.running:
            self.backend.resume()
            self.local_paused = False
            self.track.status = "tocando"
            self.set_status("tocando :)")
        else:
            self.set_status("nada local para continuar :/")

    def stop(self) -> None:
        if self.track.source == "local" and self.backend.running:
            self.backend.stop()
            self.local_paused = False
            self.track.status = "parado"
            self.set_status("reprodução local parada :/")
        else:
            self.set_status("nada local para parar :/")

    def seek(self, seconds: float) -> None:
        if self.track.source == "local" and self.backend.running:
            self.backend.seek(seconds)
            if self.track.position is not None:
                updated = self.track.position + seconds
                if self.track.duration is not None:
                    updated = max(0.0, min(updated, self.track.duration))
                self.track.position = max(0.0, updated)
            self._position_at = time.monotonic()
            self.set_status(f"salto de {seconds:+.0f}s :)")
        else:
            self.set_status("seek só funciona em arquivos locais :/")

    def set_volume(self, percent: int) -> None:
        self.volume = max(0, min(200, int(percent)))
        self.config.volume = self.volume
        self.config.save()
        if self.track.source == "local" and self.backend.running:
            self.backend.set_volume(self.volume)
        self.set_status(f"volume {self.volume} :)")

    def toggle_lyrics(self) -> None:
        self.show_lyrics = not self.show_lyrics
        self.config.show_lyrics = self.show_lyrics
        self.config.save()
        self.set_status("lyrics " + ("visíveis :)" if self.show_lyrics else "escondidas :/"))

    def toggle_waveform(self) -> None:
        self.show_waveform = not self.show_waveform
        self.config.show_waveform = self.show_waveform
        self.config.save()
        self.set_status("waveform " + ("visível :)" if self.show_waveform else "escondida :/"))

    def show_source(self) -> None:
        track = self.track
        stages = ""
        if self.report is not None:
            stages = " · ".join(f"{k}: {v}" for k, v in self.report.stages.items())
        capture_label = getattr(self.capture, "label", "não iniciada")
        self.set_status(
            f"fonte: {track.source_name or track.source} · captura: {capture_label} · {stages}"
        )

    def refresh(self) -> None:
        if self.track.has_identity:
            self._identified_key = ""
            self.identify_async(self.track, force=True)
            self.set_status("reidentificando… :3")
        else:
            self.set_status("nada para reidentificar ainda :/")

    def show_config(self) -> None:
        capture_label = getattr(self.capture, "label", "não iniciada") if self.capture else "não iniciada"
        self.overlay = [
            f"dados: {self.config.data_dir}",
            f"config: {self.config.config_path}",
            "pastas de música:",
            *[f"  {item}" for item in self.config.music_dirs],
            f"lyrics: {'on' if self.show_lyrics else 'off'}",
            f"waveform: {'on' if self.show_waveform else 'off'}",
            f"captura: {capture_label}",
            "",
            "(Enter ou Esc fecha) :)",
        ]

    def show_help(self) -> None:
        self.overlay = help_lines(72)

    def quit(self) -> None:
        self.should_quit = True

    def message(self, text: str) -> None:
        self.set_status(text)

    # -- sondagens ---------------------------------------------------------------

    def poll(self) -> None:
        now = time.monotonic()
        if (
            isinstance(self.capture, CommandCapture)
            and not self.capture.running
            and self.capture.error
            and self.track.status == "tocando"
            and now - self._last_capture_retry > 10
        ):
            self._last_capture_retry = now
            self.capture = None
            self.ensure_capture()
        if self.track.source == "local" and self.backend.running:
            if now - self._last_local_poll >= LOCAL_POLL_SECONDS - _POLL_EPS:
                self._last_local_poll = now
                position, duration = self.backend.position()
                if position is not None:
                    self.track.position = position
                    self._position_at = now
                    self._saw_position = True
                    self._eof_polls = 0
                if duration is not None:
                    self.track.duration = duration
                self.track.status = "pausado" if self.local_paused else "tocando"
                if position is None and self._saw_position and not self.local_paused:
                    # mpv ficou idle após o fim da faixa: avança a fila.
                    self._eof_polls += 1
                    if self._eof_polls >= 2 and self.queue_index + 1 < len(self.queue):
                        self._start_queue_file(self.queue_index + 1)
            return
        if now - self._last_mpris_poll < MPRIS_POLL_SECONDS - _POLL_EPS:
            return
        self._last_mpris_poll = now
        try:
            external = self.mpris.current_track()
        except Exception:
            external = None
        if external is None:
            if self.track.source == "externa":
                self.track.status = "parado"
            return
        same = external.identity_key == self.track.identity_key and external.source_name == self.track.source_name
        if not same:
            cover_path = external.cover_path
            self.track = external
            self._position_at = now
            self._record_history()
            if cover_path:
                self.track.cover_path = cover_path
            if self.track.has_identity:
                self.identify_async(self.track)
            else:
                self.set_status("faixa sem identificação na fonte :/")
        else:
            self.track.position = external.position
            if external.position is not None:
                self._position_at = now
            self.track.status = external.status
            if external.duration is not None:
                self.track.duration = external.duration
            if not self.track.art_url:
                self.track.art_url = external.art_url

    # -- entrada -------------------------------------------------------------------

    def handle_command_line(self) -> None:
        text = self.command
        self.command = ""
        parsed = parse_command(text)
        if parsed is None:
            if text.strip():
                self.set_status("use /help para ver os comandos :/")
            return
        dispatch(parsed, self)

    def handle_key(self, key: object) -> None:
        """Tecla do curses: overlay/browser têm prioridade sobre a linha de comando."""
        if self.browser is not None:
            self._handle_browser_key(key)
            return
        if self.overlay is not None:
            if key in (27, 10, 13, 32, 113, "q", " "):
                self.overlay = None
            return
        if not self.command:
            if key in (108, "l"):
                self.toggle_lyrics()
                return
            if key in (117, "u"):
                self.show_queue()
                return
            if key in (32, " "):
                if self.local_paused:
                    self.resume()
                else:
                    self.pause()
                return
            if key == 260:  # KEY_LEFT
                self.seek(-10)
                return
            if key == 261:  # KEY_RIGHT
                self.seek(10)
                return
        if isinstance(key, int):
            if key in (10, 13):
                self.handle_command_line()
            elif key in (127, 263, 8):
                self.command = self.command[:-1]
            elif key == 27:
                self.command = ""
            elif 32 <= key < 127:
                self.command += chr(key)
            return
        if isinstance(key, str) and key:
            self.command += key

    def _handle_browser_key(self, key: object) -> None:
        assert self.browser is not None
        if key == 259:  # curses.KEY_UP (sem importar curses aqui)
            self.browser.move(-1)
        elif key == 258:  # curses.KEY_DOWN
            self.browser.move(1)
        elif key in (10, 13, 343):  # Enter / KEY_ENTER
            chosen = self.browser.activate()
            if chosen is not None:
                self.browser = None
                self.play_local(chosen)
        elif key == 27:
            self.browser = None
            self.set_status("seletor fechado :/")

    # -- laço principal --------------------------------------------------------------

    def run(self, stdscr) -> None:
        import curses

        curses.noecho()
        curses.cbreak()
        stdscr.keypad(True)
        stdscr.timeout(100)
        curses.start_color()
        try:
            curses.use_default_colors()
        except curses.error:
            pass
        curses.init_pair(1, curses.COLOR_WHITE, -1)
        curses.init_pair(2, curses.COLOR_CYAN, -1)
        self.ensure_capture()
        pending = b""
        try:
            while not self.should_quit:
                height, width = stdscr.getmaxyx()
                self.poll()
                lines = render_frame(
                    self.frame_state(max(20, width), max(6, height)), width, height
                )
                stdscr.erase()
                for row, line in enumerate(lines):
                    if row >= height:
                        break
                    attr = curses.color_pair(1)
                    if "▸" in line:
                        attr |= curses.A_BOLD
                    try:
                        stdscr.addstr(row, 0, line[:width], attr)
                    except curses.error:
                        pass
                stdscr.refresh()
                key = stdscr.getch()
                if key == -1:
                    continue
                if key > 255:  # tecla especial do curses (setas, PgUp…)
                    pending = b""
                    self.handle_key(key)
                    continue
                if key >= 128:  # byte UTF-8: junta até formar o caractere
                    pending += bytes([key])
                    try:
                        decoded = pending.decode("utf-8")
                    except UnicodeDecodeError:
                        if len(pending) > 4:
                            pending = b""
                        continue
                    pending = b""
                    self.handle_key(decoded)
                    continue
                if pending:
                    pending = b""
                self.handle_key(key)
        finally:
            self.stop_capture()
            try:
                self.backend.stop()
            except Exception:
                pass
