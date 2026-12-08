"""Seletor de arquivos de música dentro do terminal (modelo puro)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..constants import AUDIO_EXTENSIONS
from ..utils.text import truncate


@dataclass(frozen=True)
class BrowserEntry:
    name: str
    path: Path
    is_dir: bool


class FileBrowser:
    """Lista diretórios e arquivos de áudio; navegação por índice."""

    def __init__(self, start: Path) -> None:
        self.current = start.expanduser()
        if not self.current.is_dir():
            self.current = Path.home()
        self.entries: list[BrowserEntry] = []
        self.index = 0
        self.refresh()

    def refresh(self) -> None:
        entries: list[BrowserEntry] = []
        parent = self.current.parent
        if parent != self.current:
            entries.append(BrowserEntry("..", parent, True))
        try:
            children = sorted(
                self.current.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.casefold()),
            )
        except OSError:
            children = []
        for child in children:
            if child.is_dir():
                entries.append(BrowserEntry(child.name + "/", child, True))
            elif child.suffix.casefold() in AUDIO_EXTENSIONS:
                entries.append(BrowserEntry(child.name, child, False))
        self.entries = entries
        self.index = max(0, min(self.index, len(entries) - 1)) if entries else 0

    def move(self, delta: int) -> None:
        if self.entries:
            self.index = max(0, min(len(self.entries) - 1, self.index + delta))

    def selected(self) -> Optional[BrowserEntry]:
        if not self.entries:
            return None
        return self.entries[self.index]

    def activate(self) -> Optional[Path]:
        """Diretório: entra nele e devolve None. Arquivo: devolve o caminho."""
        entry = self.selected()
        if entry is None:
            return None
        if entry.is_dir:
            self.current = entry.path
            self.index = 0
            self.refresh()
            return None
        return entry.path

    def lines(self, width: int, height: int) -> list[str]:
        """Conteúdo do overlay do seletor, já cabendo em width x height."""
        width = max(20, width)
        height = max(4, height)
        out = [truncate(f" {self.current}", width)]
        usable = max(1, height - 3)  # título + rodapé + margem
        start = 0
        if self.index >= usable:
            start = self.index - usable + 1
        visible = self.entries[start : start + usable]
        if not visible:
            out.append("  (nenhum áudio aqui :/)")
        for offset, entry in enumerate(visible):
            marker = "▸" if start + offset == self.index else " "
            out.append(truncate(f"{marker} {entry.name}", width))
        while len(out) < height - 1:
            out.append("")
        out.append(truncate("↑↓ navega · Enter abre · Esc volta", width))
        return out[:height]
