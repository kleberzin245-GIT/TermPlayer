"""Capa do álbum como arte de terminal (Pillow opcional, tons de cinza)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

_RAMP = " .:-=+*#%@"


def render_cover_lines(path: Optional[Path], width: int, height: int) -> list[str]:
    """Desenha a capa em blocos de luminosidade; sem Pillow/imagem, moldura vazia."""
    width = max(8, width)
    height = max(3, height)
    if path is None or not path.is_file():
        return _placeholder(width, height, "sem capa :/")
    try:
        from PIL import Image
    except ImportError:
        return _placeholder(width, height, "sem capa :/")
    try:
        with Image.open(path) as image:
            gray = image.convert("L")
            side = min(gray.width, gray.height)
            left = (gray.width - side) // 2
            top = (gray.height - side) // 2
            gray = gray.crop((left, top, left + side, top + side))
            resized = gray.resize((width, height * 2))
            pixels = resized.load()
    except Exception:
        return _placeholder(width, height, "capa ilegível :/")
    lines: list[str] = []
    for row in range(height):
        chars: list[str] = []
        for column in range(width):
            top_value = pixels[column, row * 2] if row * 2 < resized.height else 0
            bottom_value = (
                pixels[column, row * 2 + 1] if row * 2 + 1 < resized.height else top_value
            )
            value = (int(top_value) + int(bottom_value)) // 2
            index = round(value / 255 * (len(_RAMP) - 1))
            chars.append(_RAMP[max(0, min(len(_RAMP) - 1, index))])
        lines.append("".join(chars))
    return lines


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
