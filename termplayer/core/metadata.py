"""Metadados de arquivos locais via ffprobe (JSON) e capas incorporadas."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Mapping, Optional

from ..utils.text import sanitize_text
from .models import TrackInfo

_IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif")


def _tag(tags: Mapping[str, Any], *names: str) -> str:
    lowered = {str(key).casefold(): value for key, value in tags.items()}
    for name in names:
        value = lowered.get(name.casefold())
        if value is not None and str(value).strip():
            return sanitize_text(value, limit=500)
    return ""


def parse_ffprobe(payload: Any) -> dict[str, Any]:
    """Extrai título/artista/álbum/duração de um JSON do ffprobe.

    Função pura (testável sem arquivo): campo ausente fica vazio/None —
    nada é inventado.
    """
    result: dict[str, Any] = {"title": "", "artist": "", "album": "", "duration": None}
    if not isinstance(payload, Mapping):
        return result
    fmt = payload.get("format") if isinstance(payload.get("format"), Mapping) else {}
    tags = fmt.get("tags") if isinstance(fmt.get("tags"), Mapping) else {}
    # streams podem trazer tags melhores (ex.: attached_pic) — usa como reforço
    streams = payload.get("streams")
    stream_tags: dict[str, Any] = {}
    if isinstance(streams, list):
        for stream in streams:
            if isinstance(stream, Mapping) and isinstance(stream.get("tags"), Mapping):
                for key, value in stream["tags"].items():
                    stream_tags.setdefault(key, value)
    merged: dict[str, Any] = dict(stream_tags)
    merged.update(tags)
    result["title"] = _tag(merged, "title")
    result["artist"] = _tag(merged, "artist", "album_artist", "performer")
    result["album"] = _tag(merged, "album")
    raw_duration = fmt.get("duration")
    if raw_duration is None and isinstance(streams, list):
        for stream in streams:
            if isinstance(stream, Mapping) and stream.get("duration") is not None:
                raw_duration = stream["duration"]
                break
    try:
        duration = float(raw_duration) if raw_duration is not None else None
    except (TypeError, ValueError):
        duration = None
    if duration is not None and duration > 0:
        result["duration"] = duration
    return result


def probe_file(path: Path) -> TrackInfo:
    """Lê os metadados de um arquivo com ffprobe; falhas viram aviso, não exceção."""
    track = TrackInfo(
        source="local",
        source_name="arquivo local",
        file_path=str(path),
        title=path.stem,
        status="parado",
    )
    if not shutil.which("ffprobe"):
        return track
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "quiet", "-print_format", "json",
                "-show_format", "-show_streams", str(path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return track
    if result.returncode != 0 or not result.stdout.strip():
        return track
    try:
        payload = json.loads(result.stdout)
    except ValueError:
        return track
    parsed = parse_ffprobe(payload)
    if parsed["title"]:
        track.title = parsed["title"]
    track.artist = parsed["artist"]
    track.album = parsed["album"]
    track.duration = parsed["duration"]
    return track


def find_sidecar_cover(audio_path: Path) -> Optional[Path]:
    """Procura cover.jpg/folder.png e afins ao lado do arquivo."""
    parent = audio_path.parent
    preferred = ("cover", "folder", "album", "front")
    try:
        entries = sorted(parent.iterdir())
    except OSError:
        return None
    by_stem: dict[str, Path] = {}
    for entry in entries:
        if entry.is_file() and entry.suffix.casefold() in _IMAGE_EXTENSIONS:
            by_stem.setdefault(entry.stem.casefold(), entry)
    for wanted in preferred:
        if wanted in by_stem:
            return by_stem[wanted]
    same_stem = by_stem.get(audio_path.stem.casefold())
    return same_stem


def extract_embedded_cover(audio_path: Path, cache_dir: Path) -> Optional[Path]:
    """Extrai a capa incorporada com ffmpeg; destino com nome por hash."""
    if not shutil.which("ffmpeg"):
        return None
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(f"{audio_path}|{audio_path.stat().st_mtime if audio_path.exists() else 0}".encode("utf-8", "replace")).hexdigest()[:16]
    target = cache_dir / f"cover-{digest}.png"
    if target.exists() and target.stat().st_size > 0:
        return target
    try:
        result = subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(audio_path), "-an", "-map", "0:v:0?",
                "-frames:v", "1", str(target),
            ],
            capture_output=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode == 0 and target.exists() and target.stat().st_size > 0:
        return target
    try:
        target.unlink()
    except OSError:
        pass
    return None
