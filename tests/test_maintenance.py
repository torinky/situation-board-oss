from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from situation_board import maintenance


class ResetDisplayDataTest(unittest.TestCase):
    def test_moves_only_display_files_and_keeps_originals(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            for name in ("view.json", "ai-cache.json", "ai-profile.json", "mail-cache.json"):
                (data / name).write_text(name, encoding="utf-8")
            target, moved = maintenance.reset_display_data(
                data, now=datetime(2026, 12, 2, 12, 0, 0)
            )
            self.assertIsNotNone(target)
            self.assertEqual(target.name, "reset-2026-12-02-120000")
            self.assertEqual(
                sorted(moved), ["ai-cache.json", "ai-profile.json", "view.json"]
            )
            self.assertFalse((data / "view.json").exists())
            self.assertTrue((data / "mail-cache.json").is_file())
            self.assertEqual(
                (target / "view.json").read_text(encoding="utf-8"), "view.json"
            )

    def test_returns_empty_when_there_is_nothing_to_move(self):
        with tempfile.TemporaryDirectory() as tmp:
            target, moved = maintenance.reset_display_data(Path(tmp))
            self.assertIsNone(target)
            self.assertEqual(moved, [])

    def test_does_not_overwrite_an_existing_reset_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            (data / "view.json").write_text("new", encoding="utf-8")
            first, _ = maintenance.reset_display_data(
                data, now=datetime(2026, 12, 2, 12, 0, 0)
            )
            self.assertIsNotNone(first)
            (data / "view.json").write_text("newer", encoding="utf-8")
            second, _ = maintenance.reset_display_data(
                data, now=datetime(2026, 12, 2, 12, 0, 0)
            )
            self.assertIsNotNone(second)
            self.assertNotEqual(first, second)
            self.assertEqual((first / "view.json").read_text(encoding="utf-8"), "new")
            self.assertEqual((second / "view.json").read_text(encoding="utf-8"), "newer")


if __name__ == "__main__":
    unittest.main()
