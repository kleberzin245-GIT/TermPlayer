"""Renderização pura da tela em linhas de texto (testável sem terminal).

Formato da referência: header enxuto, sidebar com listas, capa e informações
centralizadas, waveform como área preenchida e barra inferior com progresso,
dicas de teclas e linha de comandos. Fundo preto, traços finos, sem poluição.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..constants import APP_NAME, FRAME_MAX_WIDTH
from ..core.models import TrackInfo
from ..utils.text import display_width, format_time, pad, truncate
from .music_info import now_playing_lines
from .waveform_view import render_area_waveform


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
    volume: int = 100
    source_label: str = ""
    sample_rate: str = ""
    waveform_scale: float = 1.0
    sidebar_lines: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Geometry:
    width: int
    height: int
    content_w: int
    margin: int
    main_h: int
    sidebar_w: int
    center_w: int
    art_w: int
    art_h: int


def geometry(width: int, height: int) -> Geometry:
    """Medidas da tela: conteúdo limitado a FRAME_MAX_WIDTH e centralizado."""
    width = max(20, width)
    height = max(8, height)
    content_w = min(width, FRAME_MAX_WIDTH)
    margin = (width - content_w) // 2
    main_h = max(3, height - 4)  # header (1) + barra inferior (3)
    if content_w >= 64:
        sidebar_w = min(40, max(26, content_w // 4))
        center_w = content_w - sidebar_w - 1
    else:
        sidebar_w = 0
        center_w = content_w
    art_h = max(3, min(10, main_h // 3))
    art_w = max(8, min(center_w - 4, art_h * 2))
    return Geometry(
        width=width,
        height=height,
        content_w=content_w,
        margin=margin,
        main_h=main_h,
        sidebar_w=sidebar_w,
        center_w=center_w,
        art_w=art_w,
        art_h=art_h,
    )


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
    *,
    rounded: bool = False,
    footer: str = "",
    footer_right: str = "",
) -> list[str]:
    """Caixa fina com título na borda; sempre exatamente width x height."""
    tl, tr, bl, br, hz, vt = _chars(unicode_)
    if rounded and unicode_:
        tl, tr, bl, br = "╭", "╮", "╰", "╯"
    width = max(8, width)
    height = max(3, height)
    inner_w = width - 4
    inner_h = height - 2 - (1 if footer else 0)
    if title:
        label = f" {truncate(title.upper(), max(1, width - 6), suffix='')} "
        top = f"{tl}{hz}{label}{hz * max(0, width - 2 - display_width(label))}{tr}"
    else:
        top = f"{tl}{hz * (width - 2)}{tr}"
    lines = [top]
    body = [truncate(line, inner_w) for line in content[:inner_h]]
    while len(body) < inner_h:
        body.append("")
    lines.extend(f"{vt} {pad(line, inner_w)} {vt}" for line in body)
    if footer:
        right = f"{footer_right} {hz}{br}" if footer_right else f"{hz}{br}"
        left = f"{bl}{hz} {truncate(footer, max(1, width - display_width(right) - 4), suffix='')} "
        lines.append(
            left + hz * max(0, width - display_width(left) - display_width(right)) + right
        )
    else:
        lines.append(f"{bl}{hz * (width - 2)}{br}")
    return lines


def _fit(lines: list[str], width: int) -> list[str]:
    return [pad(truncate(line, width), width) for line in lines]


def _center(text: str, width: int) -> str:
    text = truncate(text, width)
    gap = max(0, (width - display_width(text)) // 2)
    return pad(" " * gap + text, width)


def _right(text: str, width: int) -> str:
    text = truncate(text, width)
    return " " * max(0, width - display_width(text)) + text


def _header(state: FrameState, width: int, unicode_: bool) -> str:
    left = f"♪ {APP_NAME}" if unicode_ else APP_NAME
    icon = {"tocando": "▶", "pausado": "❚❚"}.get(state.track.status, "■")
    if not unicode_:
        icon = {"tocando": ">", "pausado": "||"}.get(state.track.status, "[]")
    tabs = f"{icon} Now Playing"
    if state.show_lyrics:
        tabs += " · Lyrics"
    tabs += " · Queue"
    return truncate(left + " " * max(1, width - display_width(left) - display_width(tabs)) + tabs, width)


def _sidebar(state: FrameState, width: int, height: int, unicode_: bool) -> list[str]:
    content = state.sidebar_lines or ["‹ Home ›", "", " nada ainda :) toque algo!"]
    return _panel("", content, width, height, unicode_, rounded=True)


def _center_column(state: FrameState, width: int, height: int, unicode_: bool) -> list[str]:
    """Capa, informações, faixa de lyrics e waveform (área preenchida)."""
    info = now_playing_lines(state.track, width, unicode_=unicode_)
    art = list(state.cover_lines)
    lyrics = (
        [line for line in state.lyrics_lines if line.strip()][:3]
        if state.show_lyrics
        else []
    )

    def wave_space(art_h: int, lyric_count: int) -> int:
        used = art_h + 1 + len(info) + (1 + lyric_count if lyric_count else 0) + 1
        return height - used

    art_h = min(len(art), max(3, height - 1 - len(info) - 1 - 3))
    while lyrics and wave_space(art_h, len(lyrics)) < 3 and len(lyrics) > 1:
        lyrics = lyrics[:-1]
    if lyrics and wave_space(art_h, len(lyrics)) < 3:
        lyrics = []
    while art_h > 3 and wave_space(art_h, len(lyrics)) < 3:
        art_h -= 1
    wave_h = max(0, wave_space(art_h, len(lyrics))) if state.show_waveform else 0

    lines: list[str] = [_center(line, width) for line in art[:art_h]]
    lines.append("")
    lines.extend(info)
    if lyrics:
        lines.append("")
        lines.extend(_center(line, width) for line in lyrics)
    if wave_h:
        lines.append("")
        lines.extend(
            render_area_waveform(
                state.waveform_peaks,
                width,
                wave_h,
                unicode_=unicode_,
                scale=state.waveform_scale,
            )
        )
    while len(lines) < height:
        lines.append("")
    return lines[:height]


def _volume_bar(volume: int, cells: int, unicode_: bool) -> str:
    cells = max(4, cells)
    filled = int(round(max(0, min(200, volume)) / 200 * cells))
    return ("█" if unicode_ else "#") * filled + ("─" if unicode_ else "-") * (cells - filled)


def _bottom(state: FrameState, width: int, unicode_: bool) -> list[str]:
    track = state.track
    pos = format_time(track.position)
    dur = format_time(track.duration)
    volume_text = f"VOL {_volume_bar(state.volume, 12, unicode_)}"
    bar_w = max(6, width - display_width(pos) - display_width(dur) - display_width(volume_text) - 6)
    char_filled = "█" if unicode_ else "#"
    char_empty = "─" if unicode_ else "-"
    if track.duration and track.position is not None and track.duration > 0:
        ratio = max(0.0, min(1.0, track.position / track.duration))
        filled = int(round(ratio * bar_w))
        bar = char_filled * filled + char_empty * (bar_w - filled)
    else:
        bar = char_empty * bar_w
    progress = f"{pos} {bar} {dur}"
    row1 = progress + " " * max(1, width - display_width(progress) - display_width(volume_text)) + volume_text
    hints = (
        "espaço pausa · ←/→ seek · l lyrics · u fila · /local · /help · /quit"
    )
    row2 = hints
    prompt = "❯ " if unicode_ else "> "
    status = truncate(state.status, max(0, width - display_width(prompt + state.command) - 2))
    command_text = prompt + truncate(state.command, max(1, width - display_width(prompt) - display_width(status) - 2))
    row3 = command_text + " " * max(1, width - display_width(command_text) - display_width(status)) + status
    return [row1, row2, row3]


def render_frame(state: FrameState, width: int, height: int, *, unicode_: bool = True) -> list[str]:
    """Monta a tela completa; sempre `height` linhas com largura <= width."""
    geo = geometry(width, height)
    content_w = geo.content_w
    main_h = geo.main_h
    if geo.sidebar_w:
        sidebar = _sidebar(state, geo.sidebar_w, main_h, unicode_)
        center = _center_column(state, geo.center_w, main_h, unicode_)
        main_lines = [left + " " + right for left, right in zip(sidebar, center)]
    else:
        main_lines = _center_column(state, content_w, main_h, unicode_)
    main_lines = main_lines[:main_h]
    while len(main_lines) < main_h:
        main_lines.append("")

    if state.overlay_lines:
        main_lines = _overlay(main_lines, state.overlay_lines, content_w, main_h, unicode_)

    lines = [
        _header(state, content_w, unicode_),
        *main_lines,
        *_bottom(state, content_w, unicode_),
    ]
    fitted = _fit(lines[:height], content_w)
    left_margin = " " * geo.margin
    right_margin = " " * (width - content_w - geo.margin)
    return [left_margin + line + right_margin for line in fitted]


def _overlay(
    main_lines: list[str], overlay: list[str], width: int, main_h: int, unicode_: bool
) -> list[str]:
    box_w = max(24, min(width - 4, max((display_width(l) for l in overlay), default=24) + 4))
    box_h = max(4, min(main_h - 2, len(overlay) + 2))
    box = _panel("TermPlayer", overlay, box_w, box_h, unicode_, rounded=True)
    start_x = max(0, (width - box_w) // 2)
    start_y = max(0, (main_h - box_h) // 2)
    result = [pad(line, width) for line in main_lines]
    for offset, box_line in enumerate(box):
        row = start_y + offset
        if 0 <= row < len(result):
            current = result[row]
            result[row] = pad(current[:start_x] + box_line + current[start_x + box_w :], width)
    return result
