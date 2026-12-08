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


@dataclass
class IdentificationReport:
    """Resultado da identificação progressiva, estágio a estágio."""

    track: TrackInfo
    stages: dict[str, str] = field(default_factory=dict)  # etapa -> "ok"/motivo
    lyrics_status: str = "não buscado"  # sincronizada | sem sincronia | não encontrada | …
