"""Buffer circular de picos para a waveform de amplitude."""

from __future__ import annotations

from collections import deque
from typing import Iterable


class WaveformBuffer:
    """Guarda níveis recentes (0.0–1.0) e agrega em `width` colunas.

    Cada `push` é a amplitude de um trecho curto de áudio. A agregação usa o
    máximo do trecho por coluna — é assim que visualizadores profissionais
    transformam milhares de amostras em poucas dezenas de barras.
    """

    def __init__(self, capacity: int = 4096) -> None:
        self._levels: deque[float] = deque(maxlen=max(64, capacity))

    def push(self, level: float) -> None:
        value = max(0.0, min(1.0, float(level)))
        self._levels.append(value)

    def push_many(self, levels: Iterable[float]) -> None:
        for level in levels:
            self.push(level)

    def clear(self) -> None:
        self._levels.clear()

    def __len__(self) -> int:
        return len(self._levels)

    def levels(self) -> list[float]:
        return list(self._levels)

    def peaks(self, width: int, span: int = 4) -> list[float]:
        """`width` picos entre 0 e 1; sem áudio, tudo zero (linha reta).

        Usa só os níveis mais recentes (`width * span`) para manter a dinâmica:
        agregar o histórico inteiro achataria a onda.
        """
        if width <= 0:
            return []
        data = list(self._levels)
        if span > 0 and len(data) > width * span:
            data = data[-width * span :]
        if not data:
            return [0.0] * width
        if len(data) <= width:
            return data + [0.0] * (width - len(data))
        peaks: list[float] = []
        total = len(data)
        for column in range(width):
            start = column * total // width
            end = max(start + 1, (column + 1) * total // width)
            peaks.append(max(data[start:end]))
        return peaks
