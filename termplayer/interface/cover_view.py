"""Capa do álbum como arte de terminal em tons de cinza.

Pillow é opcional; quando não está instalado (ex.: ambiente pipx mínimo),
a redução é feita com `ffmpeg` em escala de cinza crua.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Optional

_RAMP = " .:-=+*#%@"


def _grid_pillow(path: Path, width: int, height: int) -> Optional[list[bytes]]:
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(path) as image:
            gray = image.convert("L")
            side = min(gray.width, gray.height)
            left = (gray.width - side) // 2
            top = (gray.height - side) // 2
            gray = gray.crop((left, top, left + side, top + side))
            resized = gray.resize((width, height))
            raw = resized.tobytes()
    except Exception:
        return None
    return [raw[row * width : (row + 1) * width] for row in range(height)]


def _grid_ffmpeg(path: Path, width: int, height: int) -> Optional[list[bytes]]:
    if not shutil.which("ffmpeg"):
        return None
    command = [
        "ffmpeg", "-v", "error", "-i", str(path),
        "-vf",
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height}",
        "-pix_fmt", "gray", "-f", "rawvideo", "-",
    ]
    try:
        result = subprocess.run(command, capture_output=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0 or len(result.stdout) < width * height:
        return None
    raw = result.stdout[: width * height]
    return [raw[row * width : (row + 1) * width] for row in range(height)]


def render_cover_lines(path: Optional[Path], width: int, height: int) -> list[str]:
    """Desenha a capa em rampa de luminosidade; sem imagem, moldura com aviso."""
    width = max(8, width)
    height = max(3, height)
    if path is None or not path.is_file():
        return _placeholder(width, height, "sem capa :/")
    grid = _grid_pillow(path, width, height) or _grid_ffmpeg(path, width, height)
    if grid is None:
        return _placeholder(width, height, "capa ilegível :/")
    last = len(_RAMP) - 1
    return [
        "".join(_RAMP[max(0, min(last, value * last // 255))] for value in row)
        for row in grid
    ]


def _placeholder(width: int, height: int, label: str) -> list[str]:
    lines: list[str] = []
    for row in range(height):
        if row == height // 2:
            text = label[:width]
            pad_left = max(0, (width - len(text)) // 2)
            lines.append((" " * pad_left + text).ljust(width)[:width])
        else:
            lines.append(" " * width)
    return lines
