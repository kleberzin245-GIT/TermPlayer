"""Configuração local em ~/.termplayer/config.json (gravação atômica)."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Optional

from .constants import CACHE_DIR_NAME, CONFIG_FILE_NAME, DATA_DIR_ENV, DATA_DIR_NAME


def default_data_dir(environ: Optional[Mapping[str, str]] = None) -> Path:
    env = os.environ if environ is None else environ
    override = (env.get(DATA_DIR_ENV) or "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / DATA_DIR_NAME


@dataclass
class AppConfig:
    data_dir: Path
    music_dirs: list[str] = field(default_factory=lambda: [str(Path.home() / "Music")])
    cache_dir: Path = field(default_factory=lambda: default_data_dir() / CACHE_DIR_NAME)
    show_lyrics: bool = True
    show_waveform: bool = True
    volume: int = 100

    @classmethod
    def load(cls, data_dir: Optional[Path] = None) -> "AppConfig":
        base = data_dir or default_data_dir()
        config = cls(data_dir=base, cache_dir=base / CACHE_DIR_NAME)
        path = base / CONFIG_FILE_NAME
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return config
        if not isinstance(raw, Mapping):
            return config
        dirs = raw.get("music_dirs")
        if isinstance(dirs, list):
            cleaned = [str(item).strip() for item in dirs if str(item).strip()]
            if cleaned:
                config.music_dirs = cleaned
        config.show_lyrics = _as_bool(raw.get("show_lyrics"), True)
        config.show_waveform = _as_bool(raw.get("show_waveform"), True)
        try:
            config.volume = max(0, min(200, int(raw.get("volume", 100))))  # type: ignore[arg-type]
        except (TypeError, ValueError, OverflowError):
            config.volume = 100
        return config

    @property
    def config_path(self) -> Path:
        return self.data_dir / CONFIG_FILE_NAME

    def save(self) -> bool:
        """Grava atômico com 0600 em POSIX; False se não conseguir."""
        payload: dict[str, Any] = {
            "music_dirs": self.music_dirs,
            "show_lyrics": self.show_lyrics,
            "show_waveform": self.show_waveform,
            "volume": self.volume,
        }
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
            fd, tmp_name = tempfile.mkstemp(dir=str(self.data_dir), suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(text)
                    handle.write("\n")
                if os.name == "posix":
                    os.chmod(tmp_name, 0o600)
                os.replace(tmp_name, self.config_path)
            except BaseException:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise
            return True
        except OSError:
            return False


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"on", "sim", "true", "1"}:
            return True
        if normalized in {"off", "nao", "não", "false", "0"}:
            return False
    return default
