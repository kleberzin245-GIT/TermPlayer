"""Renderização pura da tela em linhas de texto (testável sem terminal).

Três regiões: painel esquerdo (capa + informações), lyrics no alto à direita
e waveform embaixo; barra inferior com status e linha de comandos.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..constants import APP_NAME
from ..core.models import TrackInfo
from ..utils.text import display_width, pad, truncate
from .music_info import track_info_lines
from .waveform_view import render_waveform


@dataclass
class FrameState:
    track: TrackInfo = field(default_factory=TrackInfo)
    cover_lines: list[str] = field(default_factory=list)
    lyrics_lines: list[str] = field(default_factory=list)
    waveform_peaks: list[float] = field(default_factory=list)
    status: str = "pronto :)"
    command: str = ""
    show_lyrics: bool = True
    show_waveform: bool = True
    overlay_lines: Optional[list[str]] = None
    notes: list[str] = field(default_factory=list)


def _chars(unicode_: bool) -> tuple[str, str, str, str, str, str]:
    if unicode_:
        return ("┌", "┐", "└", "┘", "─", "│")
    return ("+", "+", "+", "+", "-", "|")


def _panel(
    title: str,
    content: list[str],
    width: int,
    height: int,
    unicode_: bool,
) -> list[str]:
    """Caixa com título na borda; sempre exatamente width x height."""
    tl, tr, bl, br, hz, vt = _chars(unicode_)
    width = max(8, width)
    height = max(3, height)
    inner_w = width - 4
    inner_h = height - 2
    label = f" {truncate(title.upper(), max(1, width - 6), suffix='')} "
    top_fill = hz * max(0, width - 2 - display_width(label))
    lines = [f"{tl}{hz}{label}{top_fill}{tr}"]
    body = [truncate(line, inner_w) for line in content[:inner_h]]
    while len(body) < inner_h:
        body.append("")
    lines.extend(f"{vt} {pad(line, inner_w)} {vt}" for line in body)
    lines.append(f"{bl}{hz * (width - 2)}{br}")
    return lines


def _fit(lines: list[str], width: int) -> list[str]:
    return [pad(truncate(line, width), width) for line in lines]


def _left_content(state: FrameState, inner_w: int, inner_h: int) -> list[str]:
    info = track_info_lines(state.track, inner_w, state.notes)
    header = truncate(f"{APP_NAME} :3", inner_w)
    cover_h = max(3, inner_h - 1 - len(info) - 1)
    cover = [truncate(line, inner_w) for line in state.cover_lines[:cover_h]]
    while len(cover) < cover_h:
        cover.append("")
    content = [header, *cover, "", *info]
    return content[:inner_h]


def _right_panels(state: FrameState, width: int, height: int, unicode_: bool) -> list[str]:
    inner_w = width - 4
    if state.show_lyrics and state.show_waveform:
        lyrics_h = max(4, height * 55 // 100)
        wave_h = height - lyrics_h
    elif state.show_lyrics:
        lyrics_h, wave_h = height, 0
    elif state.show_waveform:
        lyrics_h, wave_h = 0, height
    else:
        lyrics_h = wave_h = 0
    lines: list[str] = []
    if lyrics_h:
        lines.extend(
            _panel("Lyrics", state.lyrics_lines, width, lyrics_h, unicode_)
        )
    if wave_h:
        wave_lines = render_waveform(state.waveform_peaks, inner_w, wave_h - 2)
        lines.extend(_panel("Waveform", wave_lines, width, wave_h, unicode_))
    if not lines:
        lines = _panel("—", ["painéis desativados (/lyrics /waveform)"], width, height, unicode_)
    return lines[:height]


def render_frame(state: FrameState, width: int, height: int, *, unicode_: bool = True) -> list[str]:
    """Monta a tela completa; sempre `height` linhas com largura <= width."""
    width = max(20, width)
    height = max(6, height)
    main_h = height - 2
    wide = width >= 64
    if wide:
        left_w = min(38, max(26, width // 3))
        right_w = width - left_w - 1
        left = _panel(
            "Tocando agora",
            _left_content(state, left_w - 4, main_h - 2),
            left_w,
            main_h,
            unicode_,
        )
        right = _right_panels(state, right_w, main_h, unicode_)
        main_lines = [_join(l_line, r_line) for l_line, r_line in zip(left, right)]
    else:
        left_h = max(4, main_h // 2)
        right_h = main_h - left_h
        if right_h < 4:
            right_h = 4
            left_h = main_h - right_h
        main_lines = _panel(
            "Tocando agora",
            _left_content(state, width - 4, left_h - 2),
            width,
            left_h,
            unicode_,
        ) + _right_panels(state, width, right_h, unicode_)
    main_lines = main_lines[:main_h]
    while len(main_lines) < main_h:
        main_lines.append("")

    if state.overlay_lines:
        main_lines = _overlay(main_lines, state.overlay_lines, width, main_h, unicode_)

    prompt = "❯ " if unicode_ else "> "
    cursor = "▌" if unicode_ else "|"
    status_line = truncate(state.status, width)
    command_line = truncate(prompt + state.command + cursor, width)
    return _fit([*main_lines, status_line, command_line], width)


def _join(left: str, right: str) -> str:
    return left + " " + right


def _overlay(
    main_lines: list[str], overlay: list[str], width: int, main_h: int, unicode_: bool
) -> list[str]:
    box_w = max(24, min(width - 4, max((display_width(l) for l in overlay), default=24) + 4))
    box_h = max(4, min(main_h - 2, len(overlay) + 2))
    box = _panel("TermPlayer", overlay, box_w, box_h, unicode_)
    start_x = max(0, (width - box_w) // 2)
    start_y = max(0, (main_h - box_h) // 2)
    result = [pad(line, width) for line in main_lines]
    for offset, box_line in enumerate(box):
        row = start_y + offset
        if 0 <= row < len(result):
            current = result[row]
            result[row] = pad(current[:start_x] + box_line + current[start_x + box_w :], width)
    return result
