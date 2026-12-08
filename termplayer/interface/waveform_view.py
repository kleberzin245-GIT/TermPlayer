"""Desenho da waveform: barras verticais espelhadas em torno do centro."""

from __future__ import annotations

from typing import Optional


def adaptive_scale(peaks: list[float], previous: float = 0.0, *, decay: float = 0.95, floor: float = 0.05) -> float:
    """Escala que acompanha o volume atual sem ficar oscilando a cada quadro."""
    current = max(peaks) if peaks else 0.0
    return max(current, previous * decay, floor)


def render_waveform(
    peaks: list[float],
    width: int,
    height: int,
    *,
    unicode_: bool = True,
    scale: float = 1.0,
    gamma: float = 0.75,
) -> list[str]:
    """Colunas simétricas em torno da linha central, como em editores de áudio.

    Usa meio-bloco (`▀`/`▄`/`█`) para resolução vertical dobrada; `scale`
    normaliza os picos (1.0 = amplitude bruta) e `gamma` realça os sons baixos.
    """
    if width <= 0 or height <= 0:
        return []
    columns = list(peaks[:width])
    if len(columns) < width:
        columns = columns + [0.0] * (width - len(columns))
    half_units = height * 2
    center = half_units / 2.0
    safe_scale = scale if scale > 0 else 1.0
    lines: list[str] = []
    for row in range(height):
        top = row * 2
        bottom = top + 1
        chars: list[str] = []
        for peak in columns:
            level = max(0.0, min(1.0, peak / safe_scale)) ** gamma
            amplitude = level * center
            fill_top = abs(top + 0.5 - center) <= amplitude
            fill_bottom = abs(bottom + 0.5 - center) <= amplitude
            if unicode_:
                if fill_top and fill_bottom:
                    chars.append("█")
                elif fill_top:
                    chars.append("▀")
                elif fill_bottom:
                    chars.append("▄")
                else:
                    chars.append(" ")
            else:
                chars.append("#" if fill_top or fill_bottom else " ")
        lines.append("".join(chars).rstrip())
    return lines


def render_area_waveform(
    peaks: list[float],
    width: int,
    height: int,
    *,
    unicode_: bool = True,
    scale: float = 1.0,
    gamma: float = 0.75,
) -> list[str]:
    """Área preenchida a partir da base (estilo editor de áudio da referência)."""
    if width <= 0 or height <= 0:
        return []
    columns = list(peaks[:width])
    if len(columns) < width:
        columns = columns + [0.0] * (width - len(columns))
    safe_scale = scale if scale > 0 else 1.0
    lines: list[str] = []
    for row in range(height):
        distance = height - 1 - row  # 0 = linha de base (embaixo)
        chars: list[str] = []
        for peak in columns:
            level = max(0.0, min(1.0, peak / safe_scale)) ** gamma
            half_cells = int(round(level * height * 2))
            lower = half_cells >= 2 * distance + 1
            upper = half_cells >= 2 * distance + 2
            if unicode_:
                if lower and upper:
                    chars.append("█")
                elif lower:
                    chars.append("▄")
                elif upper:
                    chars.append("▀")
                else:
                    chars.append(" ")
            else:
                chars.append("#" if lower or upper else " ")
        lines.append("".join(chars).rstrip())
    return lines


def source_caption(label: str, sample_rate: str = "") -> tuple[str, str]:
    """Rodapé do painel: texto à esquerda e amostragem à direita."""
    left = f"SOURCE: {label}" if not label.upper().startswith("SOURCE") else label
    return left, sample_rate
