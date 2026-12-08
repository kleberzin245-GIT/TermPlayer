"""Informações da faixa atual: linhas centralizadas e barra de progresso."""

from __future__ import annotations

from typing import Optional

from ..core.models import TrackInfo
from ..utils.text import display_width, pad, truncate


def progress_bar(
    position: Optional[float], duration: Optional[float], width: int, *, unicode_: bool = True
) -> str:
    """Barra preenchida (`███───`); sem duração confiável, vazia (sem inventar)."""
    width = max(4, width)
    filled_char = "█" if unicode_ else "#"
    empty_char = "─" if unicode_ else "-"
    if duration is None or duration <= 0 or position is None:
        return empty_char * width
    ratio = max(0.0, min(1.0, position / duration))
    filled = int(round(ratio * width))
    if ratio > 0 and filled == 0:
        filled = 1
    return filled_char * filled + empty_char * (width - filled)


def centered(text: str, width: int) -> str:
    text = truncate(text, width)
    gap = max(0, (width - display_width(text)) // 2)
    return pad(" " * gap + text, width)


def now_playing_lines(track: TrackInfo, width: int, *, unicode_: bool = True) -> list[str]:
    """Título, artista e álbum centralizados; desconhecido é dito, não inventado."""
    return [
        centered(track.title.strip() or "nada tocando…", width),
        centered(track.artist.strip() or "desconhecido", width),
        centered(track.album.strip() or "desconhecido", width),
    ]
