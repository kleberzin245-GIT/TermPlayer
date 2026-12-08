"""Ponto de entrada: `termplayer` abre a TUI; flags úteis para scripts/testes."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Optional, Sequence, TextIO

from . import __version__
from .config import AppConfig
from .constants import DEBUG_ENV
from .interface.app import PlayerController
from .interface.layout import render_frame


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="termplayer",
        description="A música do seu sistema, no seu terminal. :)",
    )
    parser.add_argument("--version", "-v", action="store_true", help="mostra a versão e sai")
    parser.add_argument(
        "--snapshot",
        action="store_true",
        help="desenha um quadro da interface em modo texto e sai (sem TUI)",
    )
    parser.add_argument("--width", type=int, default=100, help="colunas do --snapshot")
    parser.add_argument("--height", type=int, default=30, help="linhas do --snapshot")
    parser.add_argument(
        "--local",
        metavar="ARQUIVO",
        default="",
        help="já abre reproduzindo este arquivo local",
    )
    return parser


def _is_tty(stream: object) -> bool:
    try:
        return bool(stream.isatty())  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        return False


def _unicode_ok(stream: TextIO) -> bool:
    if os.environ.get("TERM", "").strip().casefold() == "dumb":
        return False
    if not _is_tty(stream):
        return False
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        "┌─│▸█❯".encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return False
    return True


def main(argv: Optional[Sequence[str]] = None, *, _stdout: Optional[TextIO] = None) -> int:
    """Devolve o código de saída; nunca mostra traceback em uso normal."""
    args = build_parser().parse_args(argv)
    out = _stdout or sys.stdout
    if args.version:
        print(f"TermPlayer {__version__}", file=out)
        return 0

    config = AppConfig.load()
    controller = PlayerController(config)
    try:
        if args.local:
            controller.play_local(Path(args.local))
        if args.snapshot or not (_is_tty(sys.stdin) and _is_tty(out) and _is_tty(sys.stderr)):
            unicode_ = _unicode_ok(out)
            lines = render_frame(
                controller.frame_state(args.width, args.height),
                args.width,
                args.height,
                unicode_=unicode_,
            )
            for line in lines:
                print(line, file=out)
            if not args.snapshot:
                print(
                    "Execute em um terminal interativo para abrir a TUI, "
                    "ou use --help. :)",
                    file=out,
                )
            return 0
        import curses

        curses.wrapper(controller.run)
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as exc:  # uso normal: mensagem amigável, sem traceback
        if DEBUG_ENV in os.environ:
            raise
        print(f"Ops, algo deu errado: {exc} :/", file=out)
        return 1
    finally:
        try:
            controller.stop_capture()
        except Exception:
            pass
        try:
            controller.backend.stop()
        except Exception:
            pass


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
