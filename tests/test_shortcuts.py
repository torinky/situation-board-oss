"""ショートカット作成のテスト。Windows だけで実行する。"""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packaging"))

_spec = importlib.util.spec_from_file_location("sb_install_shortcuts", ROOT / "packaging" / "install.py")
install = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(install)


@unittest.skipUnless(os.name == "nt", "Windows のショートカットだけを試す")
class ShortcutTest(unittest.TestCase):
    def test_creates_shortcut_in_target_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            (home / "tools").mkdir(parents=True)
            (home / "tools" / "launcher.py").write_text("# test\n", encoding="utf-8")
            target = Path(tmp) / "desktop"
            target.mkdir()
            result = install.create_shortcuts(
                home,
                Path(sys.executable),
                target_dirs=[target],
            )
            self.assertTrue(result["ok"], result)
            self.assertEqual(result["created"], 1)
            self.assertTrue((target / "SituationBoard.lnk").is_file())

    def test_app_icon_is_preferred(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            icon = home / "icon.ico"
            icon.write_bytes(b"icon")
            self.assertEqual(install.shortcut_icon(home, Path(sys.executable)), icon)

    def test_launcher_missing_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            result = install.create_shortcuts(home, Path(sys.executable), target_dirs=[])
            self.assertFalse(result["ok"])
            self.assertEqual(result["reason"], "launcher_missing")


if __name__ == "__main__":
    unittest.main()
