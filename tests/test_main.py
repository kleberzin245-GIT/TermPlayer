"""Testes do entry point: versão e snapshot sem terminal interativo."""

from __future__ import annotations

import unittest
from io import StringIO

from termplayer.main import main


class MainTests(unittest.TestCase):
    def test_version(self) -> None:
        out = StringIO()
        self.assertEqual(main(["--version"], _stdout=out), 0)
        self.assertIn("TermPlayer 0.1.0", out.getvalue())

    def test_snapshot_renders_frame(self) -> None:
        out = StringIO()
        code = main(["--snapshot", "--width", "60", "--height", "12"], _stdout=out)
        self.assertEqual(code, 0)
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 12)
        self.assertIn("TERMPLAYER", "\n".join(lines).upper())

    def test_snapshot_missing_local_is_friendly(self) -> None:
        out = StringIO()
        code = main(
            ["--snapshot", "--local", "/tmp/arquivo-que-nao-existe.mp3"],
            _stdout=out,
        )
        self.assertEqual(code, 0)
        self.assertIn("não encontrado", out.getvalue())
        self.assertNotIn("Traceback", out.getvalue())


if __name__ == "__main__":
    unittest.main()
