"""Histórico local de faixas tocadas (recentes, mais tocadas, artistas)."""

from __future__ import annotations

import json
import os
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Optional

from ..utils.text import fold, sanitize_text

MAX_ENTRIES = 50


def _entry(raw: Any) -> Optional[dict[str, Any]]:
    if not isinstance(raw, Mapping):
        return None
    title = sanitize_text(raw.get("titulo"), limit=300)
    artist = sanitize_text(raw.get("artista"), limit=300)
    if not title and not artist:
        return None
    try:
        count = max(1, int(raw.get("vezes", 1) or 1))
    except (TypeError, ValueError, OverflowError):
        count = 1
    return {
        "titulo": title,
        "artista": artist,
        "album": sanitize_text(raw.get("album"), limit=300),
        "quando": sanitize_text(raw.get("quando"), single_line=True, limit=40),
        "vezes": count,
    }


class HistoryStore:
    """Lista pequena em `history.json`, gravação atômica e sem exceções fatais."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.entries: list[dict[str, Any]] = self.load()

    def load(self) -> list[dict[str, Any]]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        items = raw.get("entradas") if isinstance(raw, Mapping) else None
        if not isinstance(items, list):
            return []
        entries = [entry for entry in (_entry(item) for item in items) if entry]
        return entries[:MAX_ENTRIES]

    def save(self) -> bool:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = json.dumps({"entradas": self.entries}, ensure_ascii=False, indent=2)
            fd, tmp_name = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(payload + "\n")
                if os.name == "posix":
                    os.chmod(tmp_name, 0o600)
                os.replace(tmp_name, self.path)
            except BaseException:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise
            return True
        except OSError:
            return False

    def add(self, title: str, artist: str = "", album: str = "") -> None:
        """Registra a faixa no topo (deduplicada), somando `vezes`."""
        clean_title = sanitize_text(title, limit=300)
        clean_artist = sanitize_text(artist, limit=300)
        if not clean_title and not clean_artist:
            return
        key = (fold(clean_title), fold(clean_artist))
        previous = 0
        remaining: list[dict[str, Any]] = []
        for entry in self.entries:
            if (fold(entry["titulo"]), fold(entry["artista"])) == key:
                previous = max(previous, int(entry.get("vezes", 1)))
                continue
            remaining.append(entry)
        self.entries = [
            {
                "titulo": clean_title,
                "artista": clean_artist,
                "album": sanitize_text(album, limit=300),
                "quando": datetime.now().isoformat(timespec="seconds"),
                "vezes": previous + 1,
            },
            *remaining,
        ][:MAX_ENTRIES]
        self.save()

    def recent(self, limit: int = 6) -> list[dict[str, Any]]:
        return self.entries[:limit]

    def top_tracks(self, limit: int = 5) -> list[dict[str, Any]]:
        ranked = sorted(
            self.entries,
            key=lambda item: (-int(item.get("vezes", 1)), fold(item.get("titulo", ""))),
        )
        return ranked[:limit]

    def top_artists(self, limit: int = 4) -> list[tuple[str, int]]:
        counter: Counter[str] = Counter()
        display: dict[str, str] = {}
        for entry in self.entries:
            artist = str(entry.get("artista", "")).strip()
            if not artist:
                continue
            key = fold(artist)
            display.setdefault(key, artist)
            counter[key] += int(entry.get("vezes", 1))
        return [(display[key], count) for key, count in counter.most_common(limit)]
