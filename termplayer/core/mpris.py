"""Cliente MPRIS via `gdbus` (sem depender de binding D-Bus).

Adaptador universal: fala com qualquer player que exponha
`org.mpris.MediaPlayer2.<nome>` — Spotify, VLC, mpv+mpris, browsers etc.
Nenhum player específico é tratado de forma especial.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from typing import Callable, Optional, Sequence

from ..utils.text import sanitize_text
from .models import TrackInfo

Runner = Callable[[Sequence[str]], Optional[str]]

_BUS_NAME_RE = re.compile(r"org\.mpris\.MediaPlayer2\.([A-Za-z0-9_.-]+)")
_STRING_RE_CACHE: dict[str, re.Pattern[str]] = {}


def _default_runner(command: Sequence[str]) -> Optional[str]:
    if not shutil.which(str(command[0])):
        return None
    try:
        result = subprocess.run(
            list(command),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def _unescape(raw: str) -> str:
    """Desfaz escapes do gdbus sem corromper UTF-8 já decodificado."""
    if "\\" not in raw:
        return raw
    if raw.isascii():
        try:
            return raw.encode("utf-8").decode("unicode_escape")
        except (UnicodeDecodeError, ValueError):
            return raw
    return raw.replace("\\'", "'").replace('\\"', '"').replace("\\\\", "\\")


def _variant_string(text: str, key: str) -> str:
    # xesam:artist e assemelhados são arrays no MPRIS: <['Nome', ...]>
    array_match = re.search(
        r"'" + re.escape(key) + r"':\s*<\['((?:[^'\\]|\\.)*)'", text
    )
    if array_match:
        return sanitize_text(_unescape(array_match.group(1)), limit=500)
    pattern = _STRING_RE_CACHE.get(key)
    if pattern is None:
        pattern = re.compile(
            r"'" + re.escape(key) + r"':\s*<'((?:[^'\\]|\\.)*)'>"
        )
        _STRING_RE_CACHE[key] = pattern
    match = pattern.search(text)
    if not match:
        return ""
    return sanitize_text(_unescape(match.group(1)), limit=500)


def _variant_int(text: str, key: str) -> Optional[int]:
    match = re.search(r"'" + re.escape(key) + r"':\s*<(?:int64\s+)?(-?\d+)>", text)
    if not match:
        return None
    try:
        value = int(match.group(1))
    except ValueError:
        return None
    return value if value >= 0 else None


def parse_metadata_output(text: str) -> dict[str, Optional[object]]:
    """Extrai campos do Metadata MPRIS de uma saída do gdbus GetAll."""
    length_us = _variant_int(text, "mpris:length")
    return {
        "title": _variant_string(text, "xesam:title"),
        "artist": _variant_string(text, "xesam:artist"),
        "album": _variant_string(text, "xesam:album"),
        "art_url": _variant_string(text, "mpris:artUrl"),
        "duration": (length_us / 1_000_000.0) if length_us else None,
    }


def parse_playback_status(text: str) -> tuple[str, Optional[float]]:
    """(status, posição em segundos ou None) da saída do gdbus."""
    match = re.search(r"'PlaybackStatus':\s*<'([^']*)'>", text)
    status = (match.group(1).casefold() if match else "") or "parado"
    mapped = {"playing": "tocando", "paused": "pausado"}.get(status, "parado")
    position_us = _variant_int(text, "Position")
    position = (position_us / 1_000_000.0) if position_us is not None else None
    return mapped, position


class MprisClient:
    """Descobre e lê players MPRIS; runner injetável para testes."""

    def __init__(self, runner: Runner = _default_runner) -> None:
        self._run = runner
        self._current: Optional[str] = None  # nome do bus atual (fixo enquanto existir)

    def list_players(self) -> list[str]:
        output = self._run(
            [
                "gdbus", "call", "--session",
                "--dest", "org.freedesktop.DBus",
                "--object-path", "/org/freedesktop/DBus",
                "--method", "org.freedesktop.DBus.ListNames",
            ]
        )
        if not output:
            return []
        names = sorted(set(_BUS_NAME_RE.findall(output)))
        return [name for name in names if name]

    def _call_player(self, bus_name: str, method: str, *args: str) -> Optional[str]:
        return self._run(
            [
                "gdbus", "call", "--session",
                "--dest", f"org.mpris.MediaPlayer2.{bus_name}",
                "--object-path", "/org/mpris/MediaPlayer2",
                "--method", method, *args,
            ]
        )

    def current_track(self) -> Optional[TrackInfo]:
        """Faixa do player atual: prefere quem está tocando; fixo se já escolhido."""
        players = self.list_players()
        if not players:
            self._current = None
            return None
        ordered = list(players)
        if self._current in ordered:
            ordered.remove(self._current)
            ordered.insert(0, self._current)
        chosen: Optional[TrackInfo] = None
        for name in ordered:
            track = self._read_player(name)
            if track is None:
                continue
            if self._current == name:
                chosen = track
                break
            if chosen is None:
                chosen = track
            if track.status == "tocando":
                chosen = track
                break
        if chosen is not None:
            self._current = chosen.source_name
        return chosen

    def _read_player(self, bus_name: str) -> Optional[TrackInfo]:
        props = self._call_player(
            bus_name, "org.freedesktop.DBus.Properties.GetAll", "org.mpris.MediaPlayer2.Player"
        )
        if not props:
            return None
        fields = parse_metadata_output(props)
        status, position = parse_playback_status(props)
        meta_position = _variant_int(props, "Position")
        if position is None and meta_position is not None:
            position = meta_position / 1_000_000.0
        # Position pode não vir no GetAll; busca dedicada quando tocando.
        if position is None:
            raw = self._call_player(
                bus_name, "org.freedesktop.DBus.Properties.Get",
                "org.mpris.MediaPlayer2.Player", "Position",
            )
            if raw:
                match = re.search(r"(-?\d+)", raw)
                if match:
                    try:
                        value = int(match.group(1))
                        position = value / 1_000_000.0 if value >= 0 else None
                    except ValueError:
                        position = None
        return TrackInfo(
            title=str(fields["title"] or ""),
            artist=str(fields["artist"] or ""),
            album=str(fields["album"] or ""),
            duration=fields["duration"] if isinstance(fields["duration"], float) else None,
            position=position,
            status=status,
            source="externa",
            source_name=bus_name,
            art_url=str(fields["art_url"] or ""),
        )
