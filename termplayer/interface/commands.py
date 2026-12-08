"""Comandos da barra inferior (`/local`, `/pause`, …) e seu despacho."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Protocol


@dataclass
class ParsedCommand:
    name: str = ""
    args: list[str] = field(default_factory=list)


COMMAND_HELP: list[tuple[str, str]] = [
    ("/local [arquivo]", "reproduz um arquivo local (sem caminho abre o seletor)"),
    ("/pause", "pausa a reprodução local"),
    ("/resume", "continua a reprodução local"),
    ("/stop", "para a reprodução local"),
    ("/seek <±segundos>", "salta ±10s (ou 1:30) na reprodução local"),
    ("/volume <0-200>", "define o volume da reprodução local"),
    ("/next · /prev", "próxima/anterior da fila local"),
    ("/queue", "mostra a fila de reprodução local"),
    ("/offset <±segundos>", "ajusta fino a sincronia das lyrics"),
    ("/lyrics", "mostra ou esconde o painel de letras"),
    ("/waveform", "mostra ou esconde a waveform"),
    ("/source", "mostra a fonte atual e o estado da identificação"),
    ("/refresh", "reidentifica a faixa atual (capa, nome, lyrics…)"),
    ("/config", "mostra a configuração atual"),
    ("/help", "esta ajuda"),
    ("/quit", "sai do TermPlayer"),
]


class CommandActions(Protocol):
    """O que os comandos podem pedir ao aplicativo (fácil de fingir em teste)."""

    def open_browser(self) -> None: ...
    def play_local(self, path: Path) -> None: ...
    def pause(self) -> None: ...
    def resume(self) -> None: ...
    def stop(self) -> None: ...
    def seek(self, seconds: float) -> None: ...
    def set_volume(self, percent: int) -> None: ...
    def next_track(self) -> None: ...
    def prev_track(self) -> None: ...
    def show_queue(self) -> None: ...
    def set_offset(self, seconds: float) -> None: ...
    def toggle_lyrics(self) -> None: ...
    def toggle_waveform(self) -> None: ...
    def show_source(self) -> None: ...
    def refresh(self) -> None: ...
    def show_config(self) -> None: ...
    def show_help(self) -> None: ...
    def quit(self) -> None: ...
    def message(self, text: str) -> None: ...


def parse_seek_arg(text: str) -> Optional[float]:
    """Aceita `10`, `-10`, `+10`, `1:30` e `1:02:03`; None se inválido."""
    stripped = text.strip()
    if not stripped:
        return None
    sign = 1.0
    if stripped[0] in "+-":
        sign = -1.0 if stripped[0] == "-" else 1.0
        stripped = stripped[1:]
    if not stripped:
        return None
    try:
        if ":" in stripped:
            parts = stripped.split(":")
            if len(parts) not in (2, 3):
                return None
            values = [int(part) for part in parts]
            if any(value < 0 for value in values):
                return None
            if len(values) == 2:
                total = values[0] * 60 + values[1]
            else:
                total = values[0] * 3600 + values[1] * 60 + values[2]
            return sign * float(total)
        return sign * float(stripped)
    except ValueError:
        return None


def parse_command(text: str) -> Optional[ParsedCommand]:
    """`"/local /tmp/a.mp3"` -> ParsedCommand("local", ["/tmp/a.mp3"])."""
    stripped = text.strip()
    if not stripped.startswith("/"):
        return None
    parts = stripped[1:].split()
    if not parts:
        return ParsedCommand(name="")
    return ParsedCommand(name=parts[0].casefold(), args=parts[1:])


def dispatch(parsed: ParsedCommand, actions: CommandActions) -> bool:
    """Executa o comando. Devolve True quando deve sair do programa."""
    name = parsed.name
    if name in {"quit", "sair", "q", "exit"}:
        actions.quit()
        return True
    if name in {"help", "ajuda", "?"}:
        actions.show_help()
    elif name == "local":
        if parsed.args:
            actions.play_local(Path(" ".join(parsed.args)).expanduser())
        else:
            actions.open_browser()
    elif name == "pause":
        actions.pause()
    elif name in {"resume", "play", "continuar"}:
        actions.resume()
    elif name == "stop":
        actions.stop()
    elif name == "seek":
        seconds = parse_seek_arg(" ".join(parsed.args))
        if seconds is None:
            actions.message("uso: /seek +10 | /seek -30 | /seek 1:30 :/")
        else:
            actions.seek(seconds)
    elif name == "volume":
        raw = parsed.args[0] if parsed.args else ""
        try:
            percent = int(raw)
        except ValueError:
            actions.message("uso: /volume 0-200 :/")
        else:
            if 0 <= percent <= 200:
                actions.set_volume(percent)
            else:
                actions.message("volume entre 0 e 200 :/")
    elif name in {"next", "proxima", "próxima"}:
        actions.next_track()
    elif name in {"prev", "previous", "anterior"}:
        actions.prev_track()
    elif name == "queue":
        actions.show_queue()
    elif name == "offset":
        seconds = parse_seek_arg(" ".join(parsed.args))
        if seconds is None:
            actions.message("uso: /offset +0.5 | /offset -1 | /offset 0 :/")
        else:
            actions.set_offset(seconds)
    elif name == "lyrics":
        actions.toggle_lyrics()
    elif name == "waveform":
        actions.toggle_waveform()
    elif name == "source":
        actions.show_source()
    elif name == "refresh":
        actions.refresh()
    elif name == "config":
        actions.show_config()
    else:
        actions.message(f"comando desconhecido: /{name} — digite /help :/")
    return False


def help_lines(width: int = 70) -> list[str]:
    lines = ["Comandos do TermPlayer", ""]
    for command, description in COMMAND_HELP:
        lines.append(f"  {command:<22} {description}"[:width])
    lines.append("")
    lines.append("Os comandos de reprodução controlam só arquivos locais;")
    lines.append("players externos são acompanhados, não controlados. :)")
    lines.append("Espaço pausa/continua · ←/→ saltam 10s (comando vazio) :3")
    return lines
