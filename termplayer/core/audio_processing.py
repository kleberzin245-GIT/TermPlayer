"""Conversão de PCM (s16le) em níveis de amplitude para a waveform."""

from __future__ import annotations

from array import array


def pcm_level(chunk: bytes, channels: int = 2) -> float:
    """Amplitude de um trecho PCM s16le: mistura pico e RMS, entre 0 e 1.

    Só biblioteca padrão: `array` + `max`/`sum` (loops em C), sem bloquear.
    """
    if not chunk:
        return 0.0
    usable = len(chunk) - (len(chunk) % 2)
    if usable <= 0:
        return 0.0
    samples = array("h")
    samples.frombytes(chunk[:usable])
    if samples.itemsize != 2:  # pragma: no cover - plataformas exóticas
        return 0.0
    # byte order: as ferramentas produzem little-endian; em big-endian troca.
    import sys

    if sys.byteorder == "big":  # pragma: no cover
        samples.byteswap()
    peak = 0
    square_sum = 0.0
    for value in samples:
        magnitude = value if value >= 0 else -value
        if magnitude > peak:
            peak = magnitude
        square_sum += float(value) * float(value)
    if not samples:
        return 0.0
    rms = (square_sum / len(samples)) ** 0.5
    level = max(peak / 32768.0, min(1.0, rms / 16384.0))
    return max(0.0, min(1.0, level))
