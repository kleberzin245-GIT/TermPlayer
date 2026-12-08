"""Janela de lyrics ao redor da linha atual."""

from __future__ import annotations

from typing import Optional

from ..core.lyrics import LyricsSync
from ..utils.text import truncate


def lyric_window_lines(
    sync: Optional[LyricsSync],
    position: Optional[float],
    width: int,
    max_lines: int,
    *,
    message: str = "",
) -> list[str]:
    """Linhas visíveis com a atual marcada por `▸`; sem lyrics, a mensagem dada."""
    if max_lines <= 0 or width <= 0:
        return []
    if sync is None or not sync.available:
        return [truncate(message or "lyrics não encontradas :/", width)]
    before = max_lines // 2
    window = sync.window(position, before=before, after=max_lines - before - 1)
    current = sync.current_index(position)
    lines: list[str] = []
    if sync.data is not None and not sync.data.synced:
        lines.append(
            truncate("(letra sem sincronia — pode não acompanhar a música)", width)
        )
    for index, text in window:
        marker = "▸ " if index == current and sync.synced else "  "
        lines.append(truncate(marker + text, width))
    if not lines:
        lines.append(truncate(message or "lyrics não encontradas :/", width))
    return lines[-max_lines:]
