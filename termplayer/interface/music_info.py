"""Linhas de informação da faixa atual para o painel esquerdo."""

from __future__ import annotations

from typing import Optional

from ..core.models import TrackInfo
from ..utils.text import display_width, format_time, pad, truncate


def progress_bar(
    position: Optional[float], duration: Optional[float], width: int, *, unicode_: bool = True
) -> str:
    """Barra sem colchetes (`███───`); sem duração confiável, vazia (sem inventar)."""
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


def _centered(text: str, width: int) -> str:
    text = truncate(text, width)
    gap = max(0, (width - display_width(text)) // 2)
    return pad(" " * gap + text, width)


def _controls(track: TrackInfo, unicode_: bool) -> str:
    if unicode_:
        center = {"tocando": "❚❚", "pausado": "▶"}.get(track.status, "■")
        return f"◀◀   {center}   ▶▶"
    center_ascii = {"tocando": "||", "pausado": ">"}.get(track.status, "[]")
    return f"<<   {center_ascii}   >>"


def track_info_lines(
    track: TrackInfo,
    width: int,
    notes: Optional[list[str]] = None,
    *,
    unicode_: bool = True,
) -> list[str]:
    """Título/artista/álbum centrados, progresso com tempos e controles."""
    width = max(8, width)
    pos = format_time(track.position)
    dur = format_time(track.duration)
    bar_w = max(4, width - display_width(pos) - display_width(dur) - 2)
    bar = progress_bar(track.position, track.duration, bar_w, unicode_=unicode_)
    separator = ("─" if unicode_ else "-") * width
    lines = [
        _centered(track.title.strip() or "nada tocando…", width),
        _centered(track.artist.strip() or "desconhecido", width),
        _centered(track.album.strip() or "desconhecido", width),
        separator,
        truncate(f"{pos} {bar} {dur}", width),
        _centered(_controls(track, unicode_), width),
    ]
    for note in notes or []:
        lines.append(truncate(note, width))
    return lines
