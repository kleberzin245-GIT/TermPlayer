"""Captura do áudio do sistema (monitor) para alimentar a waveform.

Funciona independente de metadados: mesmo sem player identificado, a onda
continua. Ordem de tentativa: monitor do sink padrão via ffmpeg (Pulse/PipeWire)
ou parec; se nada estiver disponível, a captura informa a limitação — nunca
finge sinal onde não há.
"""

from __future__ import annotations

import shutil
import subprocess
import threading
from typing import Callable, Optional, Sequence

from .audio_processing import pcm_level

_LEVEL_CALLBACK = Callable[[float], None]


def _run_text(command: Sequence[str], timeout: float = 5.0) -> Optional[str]:
    try:
        result = subprocess.run(
            list(command),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def default_monitor_source(runner: Callable[[Sequence[str]], Optional[str]] = _run_text) -> Optional[str]:
    """Nome da fonte monitor do sink padrão (`<sink>.monitor`), se houver."""
    if not shutil.which("pactl"):
        return None
    sink = runner(["pactl", "get-default-sink"])
    if sink and sink.strip():
        return f"{sink.strip()}.monitor"
    output = runner(["pactl", "list", "sources", "short"])
    if output:
        for line in output.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1].endswith(".monitor"):
                return parts[1]
    return None


def build_capture_command(
    runner: Callable[[Sequence[str]], Optional[str]] = _run_text,
) -> Optional[tuple[list[str], str]]:
    """Escolhe o comando de captura; devolve (comando, rótulo) ou None."""
    monitor = default_monitor_source(runner)
    if monitor and shutil.which("ffmpeg"):
        return (
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error",
                "-f", "pulse", "-i", monitor,
                "-f", "s16le", "-ac", "2", "-ar", "44100", "-",
            ],
            f"monitor {monitor} via ffmpeg",
        )
    if shutil.which("parec"):
        device = monitor or "@DEFAULT_MONITOR@"
        return (
            ["parec", f"--device={device}", "--format=s16le", "--rate=44100", "--channels=2"],
            f"monitor {device} via parec",
        )
    if shutil.which("pw-cat"):
        return (
            ["pw-cat", "--record", "--format=s16le", "--rate=44100", "--channels=2", "-"],
            "pw-cat (fonte padrão)",
        )
    return None


class CommandCapture:
    """Lê PCM de um subprocesso em thread e entrega níveis ao callback."""

    def __init__(self, command: Sequence[str], label: str, on_level: _LEVEL_CALLBACK) -> None:
        self.command = list(command)
        self.label = label
        self.on_level = on_level
        self.error: Optional[str] = None
        self._process: Optional[subprocess.Popen] = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

    @property
    def running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def start(self) -> bool:
        if self.running:
            return True
        try:
            self._process = subprocess.Popen(
                self.command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            self.error = f"não consegui iniciar a captura: {exc}"
            return False
        self._stop.clear()
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()
        return True

    def _read_loop(self) -> None:
        assert self._process is not None and self._process.stdout is not None
        try:
            while not self._stop.is_set():
                chunk = self._process.stdout.read(8192)
                if not chunk:
                    break
                self.on_level(pcm_level(chunk, channels=2))
        except (OSError, ValueError):
            pass
        finally:
            if not self._stop.is_set():
                self.error = "a captura terminou inesperadamente"

    def stop(self) -> None:
        self._stop.set()
        process = self._process
        if process is not None:
            try:
                process.terminate()
                process.wait(timeout=2)
            except (OSError, subprocess.SubprocessError):
                try:
                    process.kill()
                except OSError:
                    pass
        if self._thread is not None:
            self._thread.join(timeout=2)
        if process is not None and process.stdout is not None:
            try:
                process.stdout.close()
            except OSError:
                pass
        self._process = None
        self._thread = None


class NullCapture:
    """Captura indisponível: existe para a UI continuar sem onda, avisando."""

    label = "captura indisponível"
    error = "nenhum comando de captura (ffmpeg/parec/pw-cat) disponível"

    @property
    def running(self) -> bool:
        return False

    def start(self) -> bool:
        return False

    def stop(self) -> None:
        pass
