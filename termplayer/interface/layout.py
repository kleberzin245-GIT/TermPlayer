"""Renderização pura da tela em linhas de texto (testável sem terminal).

Padrão visual da referência: fundo preto implícito, bordas finas, header com
badge de status, capa emoldurada à esquerda, lyrics centradas no alto à
direita, waveform simétrica embaixo e barra inferior de comandos/volume.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..constants import APP_NAME, FRAME_MAX_WIDTH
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
    volume: int = 100
    source_label: str = ""
    sample_rate: str = ""
    waveform_scale: float = 1.0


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
    footer: str = "",
    footer_right: str = "",
) -> list[str]:
    """Caixa com título na borda (e rodapé opcional); sempre exatamente w x h."""
    tl, tr, bl, br, hz, vt = _chars(unicode_)
    width = max(8, width)
    height = max(3, height)
    inner_w = width - 4
    inner_h = height - 2 - (1 if footer else 0)
    if title:
        label = f" {truncate(title.upper(), max(1, width - 6), suffix='')} "
        top_fill = hz * max(0, width - 2 - display_width(label))
        top = f"{tl}{hz}{label}{top_fill}{tr}"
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
        fill = hz * max(0, width - display_width(left) - display_width(right))
        lines.append(left + fill + right)
    else:
        lines.append(f"{bl}{hz * (width - 2)}{br}")
    return lines


def _fit(lines: list[str], width: int) -> list[str]:
    return [pad(truncate(line, width), width) for line in lines]


def _header(state: FrameState, width: int, unicode_: bool) -> str:
    tl, tr, bl, br, hz, vt = _chars(unicode_)
    left = f"♪ {APP_NAME}" if unicode_ else APP_NAME
    if state.track.status == "tocando":
        badge = "[ PLAYING ▶ ]" if unicode_ else "[PLAYING >]"
    elif state.track.status == "pausado":
        badge = "[ PAUSED ❚❚ ]" if unicode_ else "[PAUSED ||]"
    else:
        badge = "[ STOPPED ■ ]" if unicode_ else "[STOPPED []]"
    fill = hz * max(0, width - display_width(left) - display_width(badge) - 2)
    return truncate(f"{left} {fill} {badge}", width)


def _cover_box(lines: list[str], inner_w: int, box_h: int, unicode_: bool) -> list[str]:
    """Moldura fina ao redor da capa, como na referência visual."""
    tl, tr, bl, br, hz, vt = _chars(unicode_)
    art_w = max(4, inner_w - 2)
    art_h = max(1, box_h - 2)
    body = [truncate(line, art_w) for line in lines[:art_h]]
    while len(body) < art_h:
        body.append("")
    box = [f"{tl}{hz * (art_w + 2)}{tr}"]
    box.extend(f"{vt} {pad(line, art_w)} {vt}" for line in body)
    box.append(f"{bl}{hz * (art_w + 2)}{br}")
    return box[:box_h]


def _left_content(state: FrameState, inner_w: int, inner_h: int, unicode_: bool) -> list[str]:
    info = track_info_lines(state.track, inner_w, state.notes, unicode_=unicode_)
    box_h = max(5, inner_h - len(info) - 1)
    framed = _cover_box(state.cover_lines, inner_w, box_h, unicode_)
    content = [*framed, "", *info]
    return content[:inner_h]


def _right_panels(state: FrameState, width: int, height: int, unicode_: bool) -> list[str]:
    inner_w = width - 4
    if state.show_lyrics and state.show_waveform:
        lyrics_h = max(4, height // 2)
        wave_h = height - lyrics_h
    elif state.show_lyrics:
        lyrics_h, wave_h = height, 0
    elif state.show_waveform:
        lyrics_h, wave_h = 0, height
    else:
        lyrics_h = wave_h = 0
    lines: list[str] = []
    if lyrics_h:
        title = "▤ Lyrics" if unicode_ else "Lyrics"
        inner_h = lyrics_h - 2
        top = max(0, (inner_h - len(state.lyrics_lines)) // 2)
        centered = [""] * top + state.lyrics_lines
        lines.extend(_panel(title, centered, width, lyrics_h, unicode_))
    if wave_h:
        wave_lines = render_waveform(
            state.waveform_peaks,
            inner_w,
            max(1, wave_h - 3),
            unicode_=unicode_,
            scale=state.waveform_scale,
        )
        title = "▂▄▆ Audio Waveform" if unicode_ else "Audio Waveform"
        lines.extend(
            _panel(
                title,
                wave_lines,
                width,
                wave_h,
                unicode_,
                footer=state.source_label or "SOURCE: —",
                footer_right=state.sample_rate,
            )
        )
    if not lines:
        lines = _panel("—", ["painéis desativados (/lyrics /waveform)"], width, height, unicode_)
    return lines[:height]


def _bottom_bar(state: FrameState, width: int, unicode_: bool) -> list[str]:
    inner_w = width - 4
    filled_char = "█" if unicode_ else "#"
    empty_char = "─" if unicode_ else "-"
    ratio = max(0, min(200, state.volume)) / 200.0
    filled = int(round(ratio * 12))
    volume_text = f"VOL {filled_char * filled}{empty_char * (12 - filled)}"
    hints = "/local | /help | /lyrics | /waveform | /source | /config | /quit"
    hints_avail = max(4, inner_w - display_width(volume_text) - 1)
    hints_row = pad(truncate(hints, hints_avail), hints_avail) + " " + volume_text
    prompt = "❯ " if unicode_ else "> "
    cursor = "▌" if unicode_ else "|"
    status = state.status
    command_avail = max(4, inner_w - display_width(status) - 1) if status else inner_w
    command_text = truncate(prompt + state.command + cursor, command_avail)
    command_row = pad(command_text, command_avail) + (" " + truncate(status, max(0, inner_w - command_avail - 1)) if status else "")
    return _panel("", [hints_row, command_row], width, 4, unicode_)


def render_frame(state: FrameState, width: int, height: int, *, unicode_: bool = True) -> list[str]:
    """Monta a tela completa; sempre `height` linhas com largura <= width.

    Em terminais largos o conteúdo para de esticar: fica com no máximo
    `FRAME_MAX_WIDTH` colunas, centralizado no meio da tela.
    """
    width = max(20, width)
    height = max(8, height)
    content_w = min(width, FRAME_MAX_WIDTH)
    margin = (width - content_w) // 2
    right_margin = width - content_w - margin
    main_h = max(4, height - 5)
    wide = content_w >= 64
    if wide:
        left_w = min(38, max(26, content_w // 3))
        right_w = content_w - left_w - 1
        left = _panel(
            "Tocando agora",
            _left_content(state, left_w - 4, main_h - 2, unicode_),
            left_w,
            main_h,
            unicode_,
        )
        right = _right_panels(state, right_w, main_h, unicode_)
        main_lines = [f"{l_line} {r_line}" for l_line, r_line in zip(left, right)]
    else:
        left_h = max(4, main_h // 2)
        right_h = main_h - left_h
        if right_h < 4:
            right_h = 4
            left_h = max(3, main_h - right_h)
        main_lines = _panel(
            "Tocando agora",
            _left_content(state, content_w - 4, left_h - 2, unicode_),
            content_w,
            left_h,
            unicode_,
        ) + _right_panels(state, content_w, right_h, unicode_)
    main_lines = main_lines[:main_h]
    while len(main_lines) < main_h:
        main_lines.append("")

    if state.overlay_lines:
        main_lines = _overlay(main_lines, state.overlay_lines, content_w, main_h, unicode_)

    lines = [
        _header(state, content_w, unicode_),
        *main_lines,
        *_bottom_bar(state, content_w, unicode_),
    ]
    fitted = _fit(lines[:height], content_w)
    left_margin = " " * margin
    right_pad = " " * right_margin
    return [left_margin + line + right_pad for line in fitted]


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
