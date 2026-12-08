"""Desenho da waveform: barras verticais de amplitude ao redor do centro."""

from __future__ import annotations


def render_waveform(
    peaks: list[float], width: int, height: int, *, unicode_: bool = True
) -> list[str]:
    """Colunas simétricas em torno da linha central, como em DAWs profissionais."""
    if width <= 0 or height <= 0:
        return []
    char = "█" if unicode_ else "#"
    columns = list(peaks[:width])
    if len(columns) < width:
        columns = columns + [0.0] * (width - len(columns))
    middle = (height - 1) / 2.0
    lines: list[str] = []
    for row in range(height):
        distance = abs(row - middle) * 2 + 1  # 1 no centro, cresce para as bordas
        chars: list[str] = []
        for peak in columns:
            filled = int(round(max(0.0, min(1.0, peak)) * height))
            chars.append(char if filled >= distance and filled > 0 else " ")
        lines.append("".join(chars).rstrip())
    return lines
