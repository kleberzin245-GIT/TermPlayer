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
    def toggle_lyrics(self) -> None: ...
    def toggle_waveform(self) -> None: ...
    def show_source(self) -> None: ...
    def refresh(self) -> None: ...
    def show_config(self) -> None: ...
    def show_help(self) -> None: ...
    def quit(self) -> None: ...
    def message(self, text: str) -> None: ...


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
    return lines
