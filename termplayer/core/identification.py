"""Identificação progressiva: capa → música → nome → autor → minutagem → lyrics.

Cada etapa roda em ordem, usa só o que já tem e registra o resultado — ou a
limitação — sem inventar informação nem repetir buscas desnecessárias.
"""

from __future__ import annotations

import urllib.request
from pathlib import Path
from typing import Callable, Optional

from ..constants import MAX_COVER_BYTES, USER_AGENT
from ..utils.text import sanitize_text
from . import metadata as metadata_mod
from .lyrics import LyricsClient, LyricsData, find_local_lrc
from .models import IdentificationReport, TrackInfo


def _download_art(url: str, cache_dir: Path, opener: Callable[..., object]) -> Optional[Path]:
    """Baixa a capa indicada pelo player (somente http/https, com limite)."""
    if not (url.startswith("https://") or url.startswith("http://")):
        return None
    if "@" in url.split("://", 1)[1].split("/", 1)[0]:
        return None
    suffix = Path(url.split("?", 1)[0]).suffix.casefold()
    if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
        suffix = ".jpg"
    cache_dir.mkdir(parents=True, exist_ok=True)
    target: Optional[Path] = None
    try:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with opener(request, timeout=8) as response:
            body = response.read(MAX_COVER_BYTES + 1)
    except Exception:
        return None
    if not body or len(body) > MAX_COVER_BYTES:
        return None
    import hashlib

    digest = hashlib.sha1(url.encode("utf-8", "replace")).hexdigest()[:16]
    target = cache_dir / f"art-{digest}{suffix}"
    try:
        target.write_bytes(body)
    except OSError:
        return None
    return target


class CoverResolver:
    """Etapa 1: capa embutida → artUrl do player → arquivo ao lado."""

    def __init__(self, cache_dir: Path, opener: Optional[Callable[..., object]] = None) -> None:
        self.cache_dir = cache_dir
        self._opener = opener or urllib.request.urlopen

    def resolve(self, track: TrackInfo) -> Optional[Path]:
        if track.cover_path and Path(track.cover_path).is_file():
            return Path(track.cover_path)
        if track.file_path:
            audio = Path(track.file_path)
            embedded = metadata_mod.extract_embedded_cover(audio, self.cache_dir / "covers")
            if embedded is not None:
                return embedded
        if track.art_url.startswith("file://"):
            candidate = Path(track.art_url[len("file://"):]).expanduser()
            if candidate.is_file():
                return candidate
        elif track.art_url:
            downloaded = _download_art(track.art_url, self.cache_dir / "covers", self._opener)
            if downloaded is not None:
                return downloaded
        if track.file_path:
            sidecar = metadata_mod.find_sidecar_cover(Path(track.file_path))
            if sidecar is not None:
                return sidecar
        return None


class Identifier:
    """Aplica as seis etapas em ordem sobre a faixa bruta da fonte."""

    def __init__(self, cover_resolver: CoverResolver, lyrics_client: LyricsClient) -> None:
        self.cover = cover_resolver
        self.lyrics = lyrics_client

    def identify(self, track: TrackInfo) -> tuple[IdentificationReport, Optional[LyricsData]]:
        report = IdentificationReport(track=track)
        stages = report.stages

        # 1 — CAPA
        cover = self.cover.resolve(track)
        if cover is not None:
            track.cover_path = str(cover)
            stages["capa"] = "ok"
        else:
            stages["capa"] = "não encontrada"

        # 2/3/4 — música, nome, autor (só o que a fonte declarou)
        track.title = sanitize_text(track.title, limit=500)
        track.artist = sanitize_text(track.artist, limit=500)
        track.album = sanitize_text(track.album, limit=500)
        if not track.title and track.file_path:
            # Nome do arquivo é informação real da fonte local, não invenção.
            track.title = Path(track.file_path).stem
            stages["nome"] = "do nome do arquivo"
        elif track.title:
            stages["nome"] = "ok"
        else:
            stages["nome"] = "desconhecido"
        stages["música"] = "ok" if track.title else "identidade parcial"
        stages["autor"] = "ok" if track.artist else "desconhecido"

        # 5 — MINUTAGEM (só valores reais da fonte)
        if track.duration is not None and track.duration > 0:
            stages["minutagem"] = "ok"
        elif track.position is not None:
            stages["minutagem"] = "sem duração total"
        else:
            stages["minutagem"] = "indisponível"

        # 6 — LYRICS (por último; local antes de rede, cache incluso no cliente)
        lyrics: Optional[LyricsData] = None
        if track.file_path:
            lyrics = find_local_lrc(Path(track.file_path))
            if lyrics is not None:
                stages["lyrics"] = f"encontrada ({lyrics.source})"
        if lyrics is None and track.title:
            lyrics = self.lyrics.find(track.title, track.artist, track.duration)
            if lyrics is not None:
                if lyrics.synced:
                    stages["lyrics"] = f"sincronizada ({lyrics.source})"
                else:
                    stages["lyrics"] = f"sem sincronia ({lyrics.source})"
        if lyrics is None:
            stages["lyrics"] = "não encontrada"
            report.lyrics_status = "não encontrada"
        else:
            report.lyrics_status = "sincronizada" if lyrics.synced else "sem sincronia"
        return report, lyrics
