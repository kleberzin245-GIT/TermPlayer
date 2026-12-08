"""Capa do álbum como pixel art de terminal (meio-bloco + dithering).

Cada célula representa 2 pixels verticais: `▀` (só o de cima), `▄` (só o de
baixo), `█` (os dois) ou espaço. Os tons intermediários usam dithering
ordenado (Bayer 4×4), o mesmo truque da pixel art do TermPedia, adaptado
para a paleta branca e cinza do TermPlayer.

Pillow é opcional; quando não está instalado (ex.: ambiente pipx mínimo),
a redução em tons de cinza é feita pelo `ffmpeg`.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional

_BAYER4 = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)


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


def _gray_grid(path: Path, width: int, height: int) -> Optional[list[bytes]]:
    return _grid_pillow(path, width, height) or _grid_ffmpeg(path, width, height)


def render_cover_lines(
    path: Optional[Path], width: int, height: int, *, unicode_: bool = True
) -> list[str]:
    """Pixel art 2× vertical da capa; sem imagem, moldura com aviso."""
    width = max(8, width)
    height = max(3, height)
    if path is None or not path.is_file():
        return _placeholder(width, height, "sem capa :/", unicode_)
    grid = _gray_grid(path, width, height * 2)
    if grid is None:
        return _placeholder(width, height, "capa ilegível :/", unicode_)
    lines: list[str] = []
    for row in range(height):
        top_row = grid[row * 2]
        bottom_row = grid[row * 2 + 1] if row * 2 + 1 < len(grid) else top_row
        chars: list[str] = []
        for column in range(width):
            top_on = _dithered(top_row[column], row * 2, column)
            bottom_on = _dithered(bottom_row[column], row * 2 + 1, column)
            if unicode_:
                if top_on and bottom_on:
                    chars.append("█")
                elif top_on:
                    chars.append("▀")
                elif bottom_on:
                    chars.append("▄")
                else:
                    chars.append(" ")
            else:
                chars.append("#" if top_on or bottom_on else " ")
        lines.append("".join(chars))
    return lines


def _dithered(value: int, y: int, x: int) -> bool:
    threshold = (_BAYER4[y % 4][x % 4] + 0.5) * 255.0 / 16.0
    return value > threshold


def _placeholder(width: int, height: int, label: str, unicode_: bool = True) -> list[str]:
    lines: list[str] = []
    for row in range(height):
        if row == height // 2:
            text = label[:width]
            pad_left = max(0, (width - len(text)) // 2)
            lines.append((" " * pad_left + text).ljust(width)[:width])
        else:
            lines.append(" " * width)
    return lines
