"""Letras sincronizadas: parser LRC, arquivo local e LRCLIB (com cache)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from ..constants import MAX_LYRICS_BYTES, OFFLINE_ENV, USER_AGENT
from ..utils.text import sanitize_text

_TIMESTAMP_RE = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")
_METADATA_RE = re.compile(r"^\[[A-Za-z#][^:\]]*:")


@dataclass(frozen=True)
class LyricLine:
    start: float  # segundos
    text: str


@dataclass
class LyricsData:
    lines: list[LyricLine]
    synced: bool  # True só quando há timestamps reais
    source: str = ""  # "arquivo .lrc" | "embutida" | "LRCLIB" | ""


def parse_lrc(text: str) -> list[LyricLine]:
    """Lê timestamps `[mm:ss.xx]`; linhas sem tempo são ignoradas."""
    lines: list[LyricLine] = []
    # offset global do LRC, se vier, é aplicado ao final
    offset = 0.0
    raw_entries: list[tuple[float, str]] = []
    for raw in sanitize_text(text, single_line=False).splitlines():
        line = raw.strip()
        if not line:
            continue
        stamps = list(_TIMESTAMP_RE.finditer(line))
        if not stamps:
            if line.casefold().startswith("[offset:"):
                try:
                    offset = float(line.split(":", 1)[1].rstrip("]")) / 1000.0
                except (ValueError, IndexError):
                    pass
            continue
        content = _TIMESTAMP_RE.sub("", line).strip()
        for match in stamps:
            minutes = int(match.group(1))
            seconds = int(match.group(2))
            fraction = match.group(3) or "0"
            millis = int((fraction + "000")[:3])
            start = minutes * 60 + seconds + millis / 1000.0
            raw_entries.append((start, content))
    for start, content in raw_entries:
        lines.append(LyricLine(start=max(0.0, start + offset), text=content))
    lines.sort(key=lambda item: item.start)
    return lines


def plain_to_lines(text: str) -> list[LyricLine]:
    """Letra comum SEM sincronia: cada linha com start=None via synced=False.

    Representamos com start crescente fictício apenas para exibição; quem
    usa deve respeitar `synced=False` e nunca fingir sincronia.
    """
    plain = sanitize_text(text, single_line=False)
    return [
        LyricLine(start=float(index), text=line)
        for index, line in enumerate(plain.splitlines())
        if line.strip()
    ]


class LyricsSync:
    """Janela rolante em torno da posição atual."""

    def __init__(self, data: Optional[LyricsData]) -> None:
        self.data = data
        self.offset: float = 0.0  # ajuste manual fino, em segundos (/offset)

    @property
    def available(self) -> bool:
        return self.data is not None and bool(self.data.lines)

    @property
    def synced(self) -> bool:
        return self.available and bool(self.data and self.data.synced)

    def current_index(self, position: Optional[float]) -> int:
        """Índice da linha atual; -1 antes da primeira / sem posição confiável."""
        if not self.synced or position is None or self.data is None:
            return -1
        effective = position + self.offset
        index = -1
        for position_index, line in enumerate(self.data.lines):
            if line.start <= effective:
                index = position_index
            else:
                break
        return index

    def window(self, position: Optional[float], before: int = 2, after: int = 3) -> list[tuple[int, str]]:
        """(índice, texto) ao redor da linha atual; sem posição, começa do topo."""
        if not self.available or self.data is None:
            return []
        current = self.current_index(position)
        if current < 0:
            start = 0
        else:
            start = max(0, current - before)
        end = min(len(self.data.lines), (current if current >= 0 else -1) + after + 1)
        if current < 0:
            end = min(len(self.data.lines), after + 1)
        return [(i, self.data.lines[i].text) for i in range(start, end)]


def find_local_lrc(audio_path: Path) -> Optional[LyricsData]:
    """Arquivo .lrc ao lado do áudio com o mesmo nome base."""
    candidate = audio_path.with_suffix(".lrc")
    if not candidate.is_file():
        return None
    try:
        text = candidate.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    lines = parse_lrc(text)
    if lines:
        return LyricsData(lines=lines, synced=True, source="arquivo .lrc")
    return None


class LyricsClient:
    """Busca sincronizada no LRCLIB, com cache local e modo offline."""

    def __init__(
        self,
        cache_dir: Path,
        opener: Optional[Callable[..., Any]] = None,
        *,
        environ: Optional[dict] = None,
    ) -> None:
        self.cache_dir = cache_dir
        self._opener = opener or urllib.request.urlopen
        env = os.environ if environ is None else environ
        self.offline = OFFLINE_ENV in env

    def _cache_path(self, title: str, artist: str, duration: Optional[float]) -> Path:
        key = f"{artist.casefold()}|{title.casefold()}|{round(duration) if duration else 0}"
        digest = hashlib.sha1(key.encode("utf-8", "replace")).hexdigest()
        return self.cache_dir / "lyrics" / f"{digest}.lrc"

    def find(
        self, title: str, artist: str, duration: Optional[float] = None
    ) -> Optional[LyricsData]:
        if not title.strip():
            return None
        cache_path = self._cache_path(title, artist, duration)
        try:
            cached = cache_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            cached = ""
        if cached:
            lines = parse_lrc(cached)
            if lines:
                return LyricsData(lines=lines, synced=True, source="cache LRCLIB")
            # marcador de "sem letra" gravado como arquivo vazio não existe;
            # cache só guarda conteúdo real.
        if self.offline:
            return None
        params = {"track_name": title, "artist_name": artist}
        if duration:
            params["duration"] = str(int(round(duration)))
        url = "https://lrclib.net/api/get?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )
        try:
            with self._opener(request, timeout=8) as response:
                body = response.read(MAX_LYRICS_BYTES + 1)
        except Exception:
            return None
        if len(body) > MAX_LYRICS_BYTES:
            return None
        try:
            payload = json.loads(body.decode("utf-8", "replace"))
        except ValueError:
            return None
        if not isinstance(payload, dict):
            return None
        synced_text = payload.get("syncedLyrics") or ""
        lines = parse_lrc(str(synced_text)) if synced_text else []
        if lines:
            try:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_text(str(synced_text), encoding="utf-8")
            except OSError:
                pass
            return LyricsData(lines=lines, synced=True, source="LRCLIB")
        plain = payload.get("plainLyrics") or ""
        if plain:
            return LyricsData(
                lines=plain_to_lines(str(plain)), synced=False, source="LRCLIB (sem sincronia)"
            )
        return None
