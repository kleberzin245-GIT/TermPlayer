"""Linhas de informação da faixa atual para o painel esquerdo."""

from __future__ import annotations

from typing import Optional

from ..core.models import TrackInfo
from ..utils.text import format_time, truncate


def progress_bar(position: Optional[float], duration: Optional[float], width: int) -> str:
    """Barra `[---->    ]`; sem duração confiável, fica vazia (sem inventar)."""
    width = max(8, width)
    inner = width - 2
    if duration is None or duration <= 0 or position is None:
        return "[" + "-" * inner + "]"
    ratio = max(0.0, min(1.0, position / duration))
    filled = int(round(ratio * inner))
    if filled >= inner:
        return "[" + "#" * inner + "]"
    if filled <= 0:
        return "[>" + "-" * (inner - 1) + "]"
    return "[" + "#" * filled + ">" + "-" * (inner - filled - 1) + "]"


def _field(value: str, fallback: str = "desconhecido") -> str:
    return value.strip() or fallback


def track_info_lines(track: TrackInfo, width: int, notes: Optional[list[str]] = None) -> list[str]:
    """Título, artista, álbum, progresso, duração, estado e fonte."""
    width = max(8, width)
    lines = [
        truncate(_field(track.title, "nada tocando…"), width),
        truncate(_field(track.artist), width),
        truncate(_field(track.album), width),
        "",
        truncate(progress_bar(track.position, track.duration, width), width),
        truncate(
            f"{format_time(track.position)} / {format_time(track.duration)}", width
        ),
        truncate(f"estado: {track.status}", width),
        truncate(f"fonte: {track.source_name or track.source}", width),
    ]
    for note in notes or []:
        lines.append(truncate(note, width))
    return lines
