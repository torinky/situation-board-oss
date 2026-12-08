"""公開同期のバージョンタグ検査のテスト。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.check_release_tag import check_tag, expected_tag, read_version


class ReleaseTagTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.init = self.root / "src" / "situation_board" / "__init__.py"
        self.init.parent.mkdir(parents=True)
        self.init.write_text('__version__ = "0.1.50"\n', encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_version(self):
        self.assertEqual(read_version(self.root), "0.1.50")

    def test_expected_tag(self):
        self.assertEqual(expected_tag("0.1.50"), "v0.1.50")

    def test_accepts_matching_tag(self):
        self.assertEqual(check_tag(self.root, "v0.1.50"), "0.1.50")

    def test_rejects_other_tag(self):
        with self.assertRaises(ValueError):
            check_tag(self.root, "v0.1.49")

    def test_rejects_tag_without_v(self):
        with self.assertRaises(ValueError):
            check_tag(self.root, "0.1.50")

    def test_rejects_missing_version(self):
        self.init.write_text("VERSION = '0.1.50'\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            read_version(self.root)

    def test_rejects_missing_file(self):
        self.init.unlink()
        with self.assertRaises(ValueError):
            read_version(self.root)


if __name__ == "__main__":
    unittest.main()
