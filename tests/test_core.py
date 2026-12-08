"""Testes do núcleo: waveform, PCM, lyrics, metadados, MPRIS, identificação."""

from __future__ import annotations

import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from termplayer.core import audio_capture
from termplayer.core.audio_capture import CommandCapture
from termplayer.core.audio_processing import pcm_level
from termplayer.core.identification import Identifier
from termplayer.core.lyrics import (
    LyricsClient,
    LyricsData,
    LyricsSync,
    find_local_lrc,
    parse_lrc,
    plain_to_lines,
)
from termplayer.core.metadata import find_sidecar_cover, parse_ffprobe, probe_file
from termplayer.core.models import TrackInfo, extrapolated_position
from termplayer.core.mpris import MprisClient, parse_metadata_output, parse_playback_status
from termplayer.core.playback import MpvBackend, MpvUnavailableError, encode_command, parse_ipc_line
from termplayer.core.waveform import WaveformBuffer
from termplayer.config import AppConfig


class HistoryStoreTests(unittest.TestCase):
    def test_add_dedupes_increments_and_ranks(self) -> None:
        from termplayer.core.history import HistoryStore

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            store = HistoryStore(path)
            store.add("Song A", "Artist X")
            store.add("Song B", "Artist Y")
            store.add("Song A", "Artist X")
            self.assertEqual(store.entries[0]["titulo"], "Song A")
            self.assertEqual(store.entries[0]["vezes"], 2)
            self.assertEqual(len(store.entries), 2)
            self.assertEqual(store.top_tracks(1)[0]["titulo"], "Song A")
            self.assertEqual(store.top_artists(1)[0], ("Artist X", 2))
            reloaded = HistoryStore(path)
            self.assertEqual(len(reloaded.entries), 2)
            self.assertEqual(reloaded.entries[0]["vezes"], 2)

    def test_limit_and_corrupt_file(self) -> None:
        from termplayer.core.history import MAX_ENTRIES, HistoryStore

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text("{nada de json", encoding="utf-8")
            store = HistoryStore(path)
            self.assertEqual(store.entries, [])
            for index in range(MAX_ENTRIES + 5):
                store.add(f"Song {index}", "Artist")
            self.assertEqual(len(store.entries), MAX_ENTRIES)
            self.assertEqual(store.entries[0]["titulo"], f"Song {MAX_ENTRIES + 4}")

    def test_sanitizes_control_chars(self) -> None:
        from termplayer.core.history import HistoryStore

        with tempfile.TemporaryDirectory() as directory:
            store = HistoryStore(Path(directory) / "history.json")
            store.add("\x1b[31mSong\x07", "Art\x00ist")
            self.assertEqual(store.entries[0]["titulo"], "Song")
            self.assertEqual(store.entries[0]["artista"], "Artist")


class ConfigVolumeTests(unittest.TestCase):
    def test_volume_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = AppConfig.load(Path(directory))
            config.volume = 55
            self.assertTrue(config.save())
            reloaded = AppConfig.load(Path(directory))
            self.assertEqual(reloaded.volume, 55)


class WaveformTests(unittest.TestCase):
    def test_peaks_aggregate_by_max(self) -> None:
        buffer = WaveformBuffer()
        buffer.push_many([0.1, 0.9, 0.2, 0.3])
        self.assertEqual(buffer.peaks(2, span=0), [0.9, 0.3])

    def test_peaks_use_recent_window(self) -> None:
        buffer = WaveformBuffer()
        buffer.push_many([0.9] * 100 + [0.1] * 4)
        # span=2 -> só os 2 picos mais recentes (4 níveis recentes) importam.
        recent = buffer.peaks(2, span=2)
        self.assertEqual(recent, [0.1, 0.1])
        self.assertEqual(buffer.peaks(2, span=0), [0.9, 0.9])

    def test_peaks_empty_is_zero_line(self) -> None:
        self.assertEqual(WaveformBuffer().peaks(3), [0.0, 0.0, 0.0])

    def test_push_clamps(self) -> None:
        buffer = WaveformBuffer()
        buffer.push(5.0)
        buffer.push(-1.0)
        self.assertEqual(buffer.levels(), [1.0, 0.0])

    def test_pcm_silence_and_loud(self) -> None:
        self.assertEqual(pcm_level(b"\x00\x00" * 100), 0.0)
        self.assertGreater(pcm_level(b"\x00\x40" * 100), 0.4)  # 16384
        self.assertEqual(pcm_level(b""), 0.0)


class ExtrapolationTests(unittest.TestCase):
    def test_playing_advances_and_caps_at_duration(self) -> None:
        self.assertEqual(extrapolated_position(100.0, 1000.0, 1002.5, "tocando", 120.0), 102.5)
        self.assertEqual(extrapolated_position(119.0, 1000.0, 1010.0, "tocando", 120.0), 120.0)

    def test_paused_or_unknown_stays(self) -> None:
        self.assertEqual(extrapolated_position(100.0, 1000.0, 1010.0, "pausado", 120.0), 100.0)
        self.assertIsNone(extrapolated_position(None, 1000.0, 1010.0, "tocando", 120.0))


class LyricsTests(unittest.TestCase):
    def test_parse_lrc_timestamps_and_offset(self) -> None:
        text = "[offset:-500]\n[00:10.00]primeira\n[00:20.50]segunda\n[ti:título]"
        lines = parse_lrc(text)
        self.assertEqual([line.text for line in lines], ["primeira", "segunda"])
        self.assertAlmostEqual(lines[0].start, 9.5)
        self.assertAlmostEqual(lines[1].start, 20.0)

    def test_sync_window_and_current(self) -> None:
        data = LyricsData(
            lines=parse_lrc("[00:00.00]a\n[00:10.00]b\n[00:20.00]c\n[00:30.00]d"),
            synced=True,
        )
        sync = LyricsSync(data)
        self.assertEqual(sync.current_index(25.0), 2)
        self.assertEqual(sync.current_index(None), -1)
        texts = [text for _, text in sync.window(25.0, before=1, after=1)]
        self.assertEqual(texts, ["b", "c", "d"])

    def test_offset_shifts_current_line(self) -> None:
        data = LyricsData(
            lines=parse_lrc("[00:00.00]a\n[00:10.00]b\n[00:20.00]c"), synced=True
        )
        sync = LyricsSync(data)
        sync.offset = 5.0
        self.assertEqual(sync.current_index(6.0), 1)  # 6 + 5 = 11 -> linha b

    def test_plain_is_not_synced(self) -> None:
        data = LyricsData(lines=plain_to_lines("linha um\nlinha dois"), synced=False)
        sync = LyricsSync(data)
        self.assertFalse(sync.synced)
        self.assertEqual(sync.current_index(1.0), -1)

    def test_local_lrc_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            audio = Path(directory) / "musica.mp3"
            audio.write_bytes(b"fake")
            (Path(directory) / "musica.lrc").write_text("[00:01.00]oi :)", encoding="utf-8")
            found = find_local_lrc(audio)
            self.assertIsNotNone(found)
            assert found is not None
            self.assertTrue(found.synced)
            self.assertEqual(found.lines[0].text, "oi :)")


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = BytesIO(body)

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        return self._body.read(size)


class LyricsClientTests(unittest.TestCase):
    def test_synced_from_network_and_cache(self) -> None:
        calls = {"count": 0}

        def opener(request, timeout=None):  # noqa: ANN001 - fake de teste
            calls["count"] += 1
            payload = {"syncedLyrics": "[00:01.00]hello :)", "plainLyrics": "hello"}
            return FakeResponse(json.dumps(payload).encode("utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            client = LyricsClient(Path(directory), opener=opener, environ={})
            first = client.find("Hello", "Artist", 100)
            second = client.find("Hello", "Artist", 100)
            self.assertIsNotNone(first)
            assert first is not None and second is not None
            self.assertTrue(first.synced)
            self.assertEqual(calls["count"], 1)

    def test_plain_only_is_flagged_not_synced(self) -> None:
        def opener(request, timeout=None):  # noqa: ANN001
            return FakeResponse(json.dumps({"plainLyrics": "só texto"}).encode("utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            client = LyricsClient(Path(directory), opener=opener, environ={})
            found = client.find("X", "Y", 10)
            self.assertIsNotNone(found)
            assert found is not None
            self.assertFalse(found.synced)

    def test_offline_never_opens(self) -> None:
        def opener(request, timeout=None):  # noqa: ANN001
            raise AssertionError("não deveria abrir rede offline")

        with tempfile.TemporaryDirectory() as directory:
            client = LyricsClient(
                Path(directory), opener=opener, environ={"TERMPLAYER_OFFLINE": "1"}
            )
            self.assertIsNone(client.find("X", "Y", 10))


class MetadataTests(unittest.TestCase):
    def test_parse_ffprobe(self) -> None:
        payload = {
            "format": {
                "duration": "123.5",
                "tags": {"title": " Blue Suede Shoes ", "ARTIST": "Elvis Presley"},
            },
            "streams": [],
        }
        parsed = parse_ffprobe(payload)
        self.assertEqual(parsed["title"], "Blue Suede Shoes")
        self.assertEqual(parsed["artist"], "Elvis Presley")
        self.assertAlmostEqual(parsed["duration"], 123.5)

    def test_parse_ffprobe_missing_is_empty_not_invented(self) -> None:
        parsed = parse_ffprobe({"format": {}, "streams": []})
        self.assertEqual(parsed["title"], "")
        self.assertIsNone(parsed["duration"])

    def test_probe_missing_file_keeps_stem_title(self) -> None:
        track = probe_file(Path("/tmp/nao-existe-musica.mp3"))
        self.assertEqual(track.title, "nao-existe-musica")
        self.assertEqual(track.artist, "")

    def test_sidecar_cover(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            audio = Path(directory) / "musica.flac"
            cover = Path(directory) / "cover.jpg"
            cover.write_bytes(b"x")
            audio.write_bytes(b"x")
            self.assertEqual(find_sidecar_cover(audio), cover)


def _fake_mpris_runner(command):
    joined = " ".join(command)
    if "ListNames" in joined:
        return "(['org.freedesktop.DBus', 'org.mpris.MediaPlayer2.vlc', 'org.mpris.MediaPlayer2.spotify'],)"
    if "org.mpris.MediaPlayer2.spotify" in joined:
        return (
            "({ 'mpris:length': <int64 200000000>, 'xesam:title': <'Song Two'>, "
            "'xesam:artist': <['The Artist']>, 'xesam:album': <'Album'>, "
            "'mpris:artUrl': <'https://example.com/a.jpg'>, "
            "'PlaybackStatus': <'Playing'>, 'Position': <int64 42000000> },)"
        )
    if "org.mpris.MediaPlayer2.vlc" in joined:
        return (
            "({ 'mpris:length': <int64 100000000>, 'xesam:title': <'VLCSong'>, "
            "'PlaybackStatus': <'Paused'>, 'Position': <int64 1000000> },)"
        )
    if "Properties.Get" in joined:
        return "(int64 42000000,)"
    return None


class MprisTests(unittest.TestCase):
    def test_parse_metadata(self) -> None:
        fields = parse_metadata_output(_fake_mpris_runner(["x", "org.mpris.MediaPlayer2.spotify"]))
        self.assertEqual(fields["title"], "Song Two")
        self.assertEqual(fields["artist"], "The Artist")
        self.assertAlmostEqual(fields["duration"], 200.0)  # type: ignore[arg-type]

    def test_parse_status(self) -> None:
        status, position = parse_playback_status("'PlaybackStatus': <'Paused'>, 'Position': <int64 1500000>")
        self.assertEqual(status, "pausado")
        self.assertAlmostEqual(position, 1.5)  # type: ignore[arg-type]

    def test_client_prefers_playing_player(self) -> None:
        client = MprisClient(runner=_fake_mpris_runner)
        track = client.current_track()
        self.assertIsNotNone(track)
        assert track is not None
        self.assertEqual(track.title, "Song Two")
        self.assertEqual(track.source_name, "spotify")
        self.assertEqual(track.status, "tocando")


class IdentificationTests(unittest.TestCase):
    def test_order_cover_before_lyrics_and_no_invented_artist(self) -> None:
        order: list[str] = []

        class FakeCover:
            def resolve(self, track):  # noqa: ANN001,ANN202
                order.append("cover")
                return None

        class FakeLyrics:
            def find(self, title, artist, duration=None):  # noqa: ANN001,ANN202
                order.append("lyrics")
                return LyricsData(lines=parse_lrc("[00:01.00]oi"), synced=True)

        identifier = Identifier(FakeCover(), FakeLyrics())  # type: ignore[arg-type]
        track = TrackInfo(title="Song", artist="", duration=100.0)
        report, lyrics = identifier.identify(track)
        self.assertEqual(order, ["cover", "lyrics"])
        self.assertEqual(report.stages["capa"], "não encontrada")
        self.assertEqual(report.stages["autor"], "desconhecido")
        self.assertEqual(track.artist, "")
        self.assertIsNotNone(lyrics)

    def test_filename_fallback_title(self) -> None:
        class FakeCover:
            def resolve(self, track):  # noqa: ANN001,ANN202
                return None

        class FakeLyrics:
            def find(self, title, artist, duration=None):  # noqa: ANN001,ANN202
                return None

        identifier = Identifier(FakeCover(), FakeLyrics())  # type: ignore[arg-type]
        track = TrackInfo(file_path="/music/minha-musica.mp3")
        report, _ = identifier.identify(track)
        self.assertEqual(track.title, "minha-musica")
        self.assertEqual(report.lyrics_status, "não encontrada")


class CaptureTests(unittest.TestCase):
    def test_build_command_with_monitor(self) -> None:
        def runner(command):  # noqa: ANN001,ANN202
            if "get-default-sink" in command:
                return "alsa_output.test\n"
            return ""

        with patch.object(audio_capture.shutil, "which", return_value="/usr/bin/ffmpeg"):
            built = audio_capture.build_capture_command(runner=runner)
        self.assertIsNotNone(built)
        assert built is not None
        command, label = built
        self.assertIn("alsa_output.test.monitor", command)
        self.assertIn("ffmpeg", label)

    def test_build_command_none_without_tools(self) -> None:
        with patch.object(audio_capture.shutil, "which", return_value=None):
            self.assertIsNone(audio_capture.build_capture_command(runner=lambda c: None))

    def test_command_capture_delivers_levels(self) -> None:
        import sys
        import time

        levels: list[float] = []
        producer = CommandCapture(
            [sys.executable, "-c", "import sys; sys.stdout.buffer.write(bytes([0,64])*8192)"],
            "teste",
            levels.append,
        )
        self.assertTrue(producer.start())
        deadline = time.time() + 5
        while time.time() < deadline and not levels:
            time.sleep(0.05)
        producer.stop()
        self.assertTrue(levels)
        self.assertGreater(levels[0], 0.3)


class PlaybackTests(unittest.TestCase):
    def test_ipc_encoding_and_parsing(self) -> None:
        encoded = encode_command(7, ["get_property", "time-pos"])
        self.assertIn('"request_id": 7', encoded)
        self.assertEqual(parse_ipc_line('{"request_id": 7, "data": 1.5}')["data"], 1.5)
        self.assertIsNone(parse_ipc_line("isso não é json"))

    def test_unavailable_without_binary(self) -> None:
        backend = MpvBackend(binary="mpv-que-nao-existe-termplayer-teste")
        self.assertFalse(backend.available)
        with self.assertRaises(MpvUnavailableError):
            backend.start()


if __name__ == "__main__":
    unittest.main()
