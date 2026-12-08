"""Testes da interface: layout, browser de arquivos e comandos."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from termplayer.core.lyrics import LyricsData, LyricsSync, parse_lrc
from termplayer.core.models import TrackInfo
from termplayer.interface.browser import FileBrowser
from termplayer.interface.commands import ParsedCommand, dispatch, parse_command
from termplayer.interface.layout import FrameState, render_frame
from termplayer.interface.music_info import progress_bar
from termplayer.utils.text import display_width


def _state() -> FrameState:
    sync = LyricsSync(
        LyricsData(
            lines=parse_lrc("[00:00.00]linha um\n[00:10.00]linha dois\n[00:20.00]linha três\n[00:30.00]linha quatro"),
            synced=True,
        )
    )
    from termplayer.interface.lyrics_view import lyric_window_lines

    return FrameState(
        track=TrackInfo(
            title="Blue Suede Shoes",
            artist="Elvis Presley",
            album="Elvis Presley",
            duration=120.0,
            position=25.0,
            status="tocando",
            source="externa",
            source_name="spotify",
        ),
        cover_lines=["  ####  ", "  #  #  ", "  ####  "],
        lyrics_lines=lyric_window_lines(sync, 25.0, 40, 6),
        waveform_peaks=[0.1, 0.9, 0.4, 0.7] * 10,
        status="tocando :)",
        command="/local",
    )


class LayoutTests(unittest.TestCase):
    def test_wide_frame_dimensions_and_content(self) -> None:
        lines = render_frame(_state(), 100, 24)
        self.assertEqual(len(lines), 24)
        self.assertTrue(all(display_width(line) <= 100 for line in lines))
        joined = "\n".join(lines)
        self.assertIn("TERMPLAYER", joined.upper())
        self.assertIn("Blue Suede Shoes", joined)
        self.assertIn("Elvis Presley", joined)
        self.assertIn("▸", joined)
        self.assertIn("linha três", joined)
        self.assertIn("█", joined)
        self.assertIn("/local", joined)

    def test_narrow_frame_never_overflows(self) -> None:
        lines = render_frame(_state(), 40, 16)
        self.assertEqual(len(lines), 16)
        self.assertTrue(all(display_width(line) <= 40 for line in lines))

    def test_header_badge_and_bottom_hints(self) -> None:
        lines = render_frame(_state(), 100, 24)
        joined = "\n".join(lines)
        self.assertIn("PLAYING", joined)
        self.assertIn("❚❚", joined)
        self.assertIn("/quit", joined)
        self.assertIn("VOL", joined)

    def test_ascii_mode(self) -> None:
        lines = render_frame(_state(), 80, 20, unicode_=False)
        joined = "\n".join(lines)
        self.assertIn("+", joined)
        self.assertTrue(all(display_width(line) <= 80 for line in lines))

    def test_overlay_stays_inside(self) -> None:
        state = _state()
        state.overlay_lines = ["escolha um arquivo :)", "musica.mp3"]
        lines = render_frame(state, 80, 20)
        self.assertTrue(any("escolha um arquivo" in line for line in lines))
        self.assertTrue(all(display_width(line) <= 80 for line in lines))


class ProgressTests(unittest.TestCase):
    def test_unknown_duration_is_empty_bar(self) -> None:
        self.assertEqual(progress_bar(None, None, 10), "─" * 10)

    def test_halfway(self) -> None:
        bar = progress_bar(50.0, 100.0, 12)
        self.assertTrue(bar.startswith("██████"))


class BrowserTests(unittest.TestCase):
    def test_lists_only_dirs_and_audio(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "sub").mkdir()
            (root / "a.mp3").write_bytes(b"x")
            (root / "b.txt").write_text("x", encoding="utf-8")
            browser = FileBrowser(root)
            names = [entry.name for entry in browser.entries]
            self.assertIn("a.mp3", names)
            self.assertIn("sub/", names)
            self.assertNotIn("b.txt", names)

    def test_activate_dir_then_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sub = root / "discos"
            sub.mkdir()
            song = sub / "faixa.flac"
            song.write_bytes(b"x")
            browser = FileBrowser(root)
            browser.index = [e.name for e in browser.entries].index("discos/")
            self.assertIsNone(browser.activate())
            self.assertEqual(browser.current, sub)
            browser.index = [e.name for e in browser.entries].index("faixa.flac")
            self.assertEqual(browser.activate(), song)


class FakeActions:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def open_browser(self) -> None: self.calls.append(("browser",))
    def play_local(self, path: Path) -> None: self.calls.append(("play", path))
    def pause(self) -> None: self.calls.append(("pause",))
    def resume(self) -> None: self.calls.append(("resume",))
    def stop(self) -> None: self.calls.append(("stop",))
    def seek(self, seconds: float) -> None: self.calls.append(("seek", seconds))
    def set_volume(self, percent: int) -> None: self.calls.append(("volume", percent))
    def toggle_lyrics(self) -> None: self.calls.append(("lyrics",))
    def toggle_waveform(self) -> None: self.calls.append(("waveform",))
    def show_source(self) -> None: self.calls.append(("source",))
    def refresh(self) -> None: self.calls.append(("refresh",))
    def show_config(self) -> None: self.calls.append(("config",))
    def show_help(self) -> None: self.calls.append(("help",))
    def quit(self) -> None: self.calls.append(("quit",))
    def message(self, text: str) -> None: self.calls.append(("message", text))


class CommandsTests(unittest.TestCase):
    def test_parse(self) -> None:
        parsed = parse_command("/local /tmp/a b.mp3")
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.name, "local")
        self.assertEqual(parsed.args, ["/tmp/a", "b.mp3"])
        self.assertIsNone(parse_command("sem barra"))

    def test_dispatch_local_with_path(self) -> None:
        actions = FakeActions()
        self.assertFalse(dispatch(ParsedCommand("local", ["/tmp/a.mp3"]), actions))
        self.assertEqual(actions.calls, [("play", Path("/tmp/a.mp3"))])

    def test_dispatch_local_without_path_opens_browser(self) -> None:
        actions = FakeActions()
        dispatch(ParsedCommand("local", []), actions)
        self.assertEqual(actions.calls, [("browser",)])

    def test_dispatch_quit_returns_true(self) -> None:
        actions = FakeActions()
        self.assertTrue(dispatch(ParsedCommand("quit", []), actions))
        self.assertEqual(actions.calls, [("quit",)])

    def test_dispatch_seek_and_volume(self) -> None:
        actions = FakeActions()
        dispatch(ParsedCommand("seek", ["-10"]), actions)
        dispatch(ParsedCommand("seek", ["1:30"]), actions)
        dispatch(ParsedCommand("volume", ["80"]), actions)
        dispatch(ParsedCommand("volume", ["999"]), actions)
        self.assertEqual(actions.calls[0], ("seek", -10.0))
        self.assertEqual(actions.calls[1], ("seek", 90.0))
        self.assertEqual(actions.calls[2], ("volume", 80))
        self.assertEqual(actions.calls[3][0], "message")

    def test_unknown_command_message(self) -> None:
        actions = FakeActions()
        dispatch(ParsedCommand("dancinha", []), actions)
        self.assertEqual(actions.calls[0][0], "message")
        self.assertIn("/help", actions.calls[0][1])


class ControllerSeekVolumeTests(unittest.TestCase):
    def test_seek_and_volume_reach_backend(self) -> None:
        from termplayer.config import AppConfig
        from termplayer.interface.app import PlayerController

        class FakeBackend:
            running = True

            def __init__(self) -> None:
                self.calls: list[tuple] = []

            def seek(self, seconds: float) -> None:
                self.calls.append(("seek", seconds))

            def set_volume(self, percent: int) -> None:
                self.calls.append(("volume", percent))

        with tempfile.TemporaryDirectory() as directory:
            controller = PlayerController(AppConfig.load(Path(directory)))
            fake = FakeBackend()
            controller.backend = fake  # type: ignore[assignment]
            controller.track = TrackInfo(
                title="x", source="local", status="tocando", position=20.0, duration=100.0
            )
            controller.seek(15)
            controller.set_volume(250)
            self.assertEqual(fake.calls, [("seek", 15), ("volume", 200)])
            self.assertEqual(controller.track.position, 35.0)
            self.assertEqual(controller.volume, 200)


if __name__ == "__main__":
    unittest.main()
