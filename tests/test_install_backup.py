"""設定の退避に失敗したとき、更新を止めることのテスト。"""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "sb_install_backup", ROOT / "packaging" / "install.py"
)
assert SPEC and SPEC.loader
install = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(install)


class BackupSiteConfigTest(unittest.TestCase):
    def test_copy_failure_raises_and_keeps_current_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            site = home / "site"
            site.mkdir()
            config = site / "config.json"
            original = '{"identity": {"me": []}}\n'
            config.write_text(original, encoding="utf-8")

            with mock.patch.object(
                install.shutil, "copy2", side_effect=OSError("denied")
            ):
                with self.assertRaises(install.InstallError) as caught:
                    install.backup_site_config(home)

            self.assertIn("設定の退避に失敗しました", str(caught.exception))
            self.assertIn("config.json.bak-", str(caught.exception))
            self.assertEqual(config.read_text(encoding="utf-8"), original)
            self.assertEqual(list(site.glob("config.json.bak-*")), [])


if __name__ == "__main__":
    unittest.main()
