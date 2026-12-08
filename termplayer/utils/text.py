"""Sanitização, largura visível e formatação de tempo (estilo família Term)."""

from __future__ import annotations

import re
import unicodedata
from typing import Optional

_ANSI_RE = re.compile(
    r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|\x1b\\)|\x1b[@-_]"
)


def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


def sanitize_text(value: object, *, single_line: bool = True, limit: Optional[int] = None) -> str:
    """Remove ANSI/controles de texto vindo de players, arquivos ou rede."""
    if value is None:
        return ""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    text = strip_ansi(text)
    cleaned: list[str] = []
    for char in text:
        category = unicodedata.category(char)
        if char == "\n":
            cleaned.append(" " if single_line else "\n")
        elif char == "\t":
            cleaned.append(" ")
        elif category in {"Cc", "Cf", "Cs", "Co", "Cn"}:
            continue
        else:
            cleaned.append(char)
    text = "".join(cleaned)
    if single_line:
        text = " ".join(text.split())
    else:
        text = "\n".join(line.rstrip() for line in text.split("\n")).strip()
    if limit is not None and limit >= 0:
        text = text[:limit]
    return text


def fold(text: str) -> str:
    """Minúsculas sem acentos, para comparações."""
    decomposed = unicodedata.normalize("NFKD", sanitize_text(text))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def _char_width(char: str) -> int:
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("F", "W") else 1


def display_width(text: str) -> int:
    return sum(_char_width(ch) for ch in strip_ansi(text))


def truncate(text: str, limit: int, suffix: str = "…") -> str:
    plain = strip_ansi(text)
    if limit <= 0:
        return ""
    if display_width(plain) <= limit:
        return plain
    if display_width(suffix) > limit:
        suffix = ""
    target = limit - display_width(suffix)
    result: list[str] = []
    used = 0
    for char in plain:
        width = _char_width(char)
        if used + width > target:
            break
        result.append(char)
        used += width
    return "".join(result).rstrip() + suffix


def pad(text: str, width: int) -> str:
    return text + " " * max(0, width - display_width(text))


def wrap_text(text: str, width: int) -> list[str]:
    """Quebra por palavras respeitando parágrafos; largura sempre respeitada."""
    if width <= 0:
        return []
    lines: list[str] = []
    for paragraph in sanitize_text(text, single_line=False).split("\n"):
        if not paragraph.strip():
            if lines and lines[-1] != "":
                lines.append("")
            continue
        current = ""
        for word in paragraph.split():
            if display_width(word) > width:
                if current:
                    lines.append(current)
                    current = ""
                lines.append(truncate(word, width, suffix=""))
                continue
            candidate = word if not current else f"{current} {word}"
            if display_width(candidate) <= width:
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    while lines and lines[0] == "":
        lines.pop(0)
    while lines and lines[-1] == "":
        lines.pop()
    return lines


def format_time(seconds: Optional[float]) -> str:
    """`None` (desconhecido) vira `--:--`; nunca inventa duração."""
    if seconds is None:
        return "--:--"
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"
