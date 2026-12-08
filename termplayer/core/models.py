"""Modelos de domínio: a faixa atual e seu estado de reprodução."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TrackInfo:
    """O que se sabe (sem inventar) sobre a faixa atual."""

    title: str = ""
    artist: str = ""
    album: str = ""
    duration: Optional[float] = None  # segundos; None = desconhecido
    position: Optional[float] = None  # segundos; None = sem posição confiável
    status: str = "parado"  # tocando | pausado | parado
    source: str = "nenhuma"  # local | externa | nenhuma
    source_name: str = ""  # ex.: nome do player MPRIS ou "arquivo local"
    file_path: str = ""
    art_url: str = ""
    cover_path: str = ""

    @property
    def identity_key(self) -> str:
        """Chave estável para detectar troca de faixa (evita rebuscas)."""
        if self.file_path:
            return f"file:{self.file_path}"
        return f"{self.title.strip().casefold()}|{self.artist.strip().casefold()}"

    @property
    def has_identity(self) -> bool:
        return bool(self.title.strip() or self.file_path)

    def with_position(self, position: Optional[float], status: Optional[str] = None) -> "TrackInfo":
        import copy

        updated = copy.copy(self)
        updated.position = position
        if status:
            updated.status = status
        return updated


def extrapolated_position(
    position: Optional[float],
    received_at: float,
    now: float,
    status: str,
    duration: Optional[float],
) -> Optional[float]:
    """Posição estimada entre sondagens, só quando tocando com relógio confiável.

    Base para lyrics suaves: a fonte externa é sondada a cada 0,5s (local a
    cada 0,25s); entre uma e outra, projeta a partir da última leitura real.
    Sem posição real ou fora de "tocando", devolve a posição como está.
    """
    if position is None:
        return None
    if status != "tocando" or received_at <= 0:
        return position
    value = position + max(0.0, now - received_at)
    if duration is not None and duration > 0:
        value = min(value, duration)
    return value


@dataclass
class IdentificationReport:
    """Resultado da identificação progressiva, estágio a estágio."""

    track: TrackInfo
    stages: dict[str, str] = field(default_factory=dict)  # etapa -> "ok"/motivo
    lyrics_status: str = "não buscado"  # sincronizada | sem sincronia | não encontrada | …
