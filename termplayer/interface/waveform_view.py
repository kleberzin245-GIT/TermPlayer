"""Desenho da waveform: barras verticais de amplitude (branco no terminal)."""

from __future__ import annotations


def render_waveform(peaks: list[float], width: int, height: int) -> list[str]:
    """Colunas com altura proporcional ao pico; base na última linha."""
    if width <= 0 or height <= 0:
        return []
    columns = list(peaks[:width])
    if len(columns) < width:
        columns = columns + [0.0] * (width - len(columns))
    lines: list[str] = []
    for row in range(height):
        threshold = height - row  # linha do topo exige pico alto
        chars: list[str] = []
        for peak in columns:
            filled = int(round(max(0.0, min(1.0, peak)) * height))
            chars.append("█" if filled >= threshold and filled > 0 else " ")
        lines.append("".join(chars).rstrip())
    return lines
