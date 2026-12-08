"""Reprodução local via mpv (subprocesso + IPC JSON por socket Unix)."""

from __future__ import annotations

import json
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Callable, Optional


def encode_command(command_id: int, args: list) -> str:
    return json.dumps({"command": args, "request_id": command_id}) + "\n"


def parse_ipc_line(line: str) -> Optional[dict]:
    try:
        payload = json.loads(line)
    except (ValueError, TypeError):
        return None
    return payload if isinstance(payload, dict) else None


class MpvUnavailableError(RuntimeError):
    pass


class MpvBackend:
    """Controla um mpv em modo idle via --input-ipc-server.

    Posição/duração vêm de `get_property` síncrono (com request_id); eventos
    assíncronos são ignorados aqui porque o polling de `time-pos` é suficiente
    para progresso e sincronia de lyrics neste tamanho de projeto.
    """

    def __init__(self, binary: Optional[str] = None) -> None:
        self.binary = binary or shutil.which("mpv") or ""
        self._process: Optional[subprocess.Popen] = None
        self._socket: Optional[socket.socket] = None
        self._reader: Optional[threading.Thread] = None
        self._file = None
        self._lock = threading.Lock()
        self._next_id = 1
        self._responses: dict[int, dict] = {}
        self._events: dict[str, object] = {}
        self._stop = threading.Event()
        self._socket_path = ""

    @property
    def available(self) -> bool:
        return bool(self.binary) and shutil.which(self.binary) is not None

    @property
    def running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def start(self) -> None:
        if self.running:
            return
        if not self.available:
            raise MpvUnavailableError(
                "mpv não encontrado. Instale com: sudo pacman -S mpv (Arch) "
                "ou apt install mpv (Debian/Ubuntu)."
            )
        tmp = tempfile.mkdtemp(prefix="termplayer-mpv-")
        self._socket_path = str(Path(tmp) / "ipc.sock")
        self._process = subprocess.Popen(
            [
                self.binary, "--no-video", "--idle=yes",
                "--ao=pulse,alsa", "--really-quiet",
                f"--input-ipc-server={self._socket_path}",
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + 5.0
        last_error: Optional[OSError] = None
        while time.monotonic() < deadline:
            try:
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.settimeout(2.0)
                sock.connect(self._socket_path)
                self._socket = sock
                break
            except OSError as exc:
                last_error = exc
                time.sleep(0.05)
        if self._socket is None:
            self.stop()
            raise MpvUnavailableError(f"mpv não respondeu no IPC: {last_error}")
        self._file = self._socket.makefile("r", encoding="utf-8", errors="replace")
        self._stop.clear()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    def _read_loop(self) -> None:
        assert self._file is not None
        try:
            for line in self._file:
                if self._stop.is_set():
                    break
                payload = parse_ipc_line(line)
                if payload is None:
                    continue
                request_id = payload.get("request_id")
                if isinstance(request_id, int):
                    self._responses[request_id] = payload
                elif isinstance(payload.get("name"), str):
                    self._events[payload["name"]] = payload.get("data")
        except (OSError, ValueError):
            pass

    def _send(self, args: list, *, wait: bool = True, timeout: float = 2.0) -> Optional[dict]:
        if not self.running or self._socket is None:
            return None
        with self._lock:
            request_id = self._next_id
            self._next_id += 1
            try:
                self._socket.sendall(encode_command(request_id, args).encode("utf-8"))
            except OSError:
                return None
            if not wait:
                return None
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                payload = self._responses.pop(request_id, None)
                if payload is not None:
                    return payload
                time.sleep(0.01)
            return None

    def load(self, path: str) -> None:
        self.start()
        self._send(["loadfile", path], wait=False)

    def pause(self) -> None:
        self._send(["set_property", "pause", True], wait=False)

    def resume(self) -> None:
        self._send(["set_property", "pause", False], wait=False)

    def toggle_pause(self) -> Optional[bool]:
        payload = self._send(["get_property", "pause"])
        if payload is None:
            return None
        current = bool(payload.get("data"))
        self._send(["set_property", "pause", not current], wait=False)
        return not current

    def seek(self, seconds: float) -> None:
        """Salto relativo (negativo volta, positivo avança)."""
        self._send(["seek", float(seconds), "relative"], wait=False)

    def set_volume(self, percent: int) -> None:
        self._send(["set_property", "volume", float(percent)], wait=False)

    def stop(self) -> None:
        if self.running:
            self._send(["stop"], wait=False)
        self._close()

    def position(self) -> tuple[Optional[float], Optional[float]]:
        """(posição, duração) em segundos; None quando o mpv não informa."""
        pos_payload = self._send(["get_property", "time-pos"])
        dur_payload = self._send(["get_property", "duration"])
        def _num(payload: Optional[dict]) -> Optional[float]:
            if payload is None:
                return None
            value = payload.get("data")
            return float(value) if isinstance(value, (int, float)) else None
        return _num(pos_payload), _num(dur_payload)

    def _close(self) -> None:
        self._stop.set()
        process = self._process
        if self._socket is not None:
            try:
                self._socket.close()
            except OSError:
                pass
        self._socket = None
        self._file = None
        if process is not None and process.poll() is None:
            try:
                process.terminate()
                process.wait(timeout=2)
            except (OSError, subprocess.SubprocessError):
                try:
                    process.kill()
                except OSError:
                    pass
        self._process = None
        if self._reader is not None:
            self._reader.join(timeout=1)
            self._reader = None
