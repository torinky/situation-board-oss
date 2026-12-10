"""セットアップが Outlook の取得対象を全フォルダにそろえることのテスト。"""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "sb_install_site_config", ROOT / "packaging" / "install.py"
)
assert SPEC and SPEC.loader
install = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(install)


class EnsureRuntimeAllFoldersTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.app = self.home / "app"
        (self.app / "config").mkdir(parents=True)
        (self.app / "config" / "site.example.json").write_text(
            json.dumps(
                {
                    "app": {"data_dir": "old"},
                    "sources": {"outlook": {"enabled": True, "mode": "auto"}},
                }
            ),
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def _site(self) -> Path:
        return self.home / "site" / "config.json"

    def test_new_site_enables_all_folders(self):
        created = install.ensure_runtime(self.home, self.app)

        self.assertTrue(created)
        data = json.loads(self._site().read_text(encoding="utf-8"))
        self.assertEqual(data["sources"]["outlook"]["folders"], ["all"])
        self.assertEqual(data["app"]["data_dir"], str(self.home / "data"))
        self.assertEqual(data["logging"]["dir"], str(self.home / "logs"))
        self.assertEqual(list((self.home / "site").glob("config.json.bak-*")), [])

    def test_existing_site_updates_folders_and_keeps_other_values(self):
        site = self._site()
        site.parent.mkdir(parents=True)
        site.write_text(
            json.dumps(
                {
                    "marker": "keep",
                    "sources": {
                        "outlook": {
                            "enabled": True,
                            "folders": ["inbox"],
                            "mode": "auto",
                        }
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        created = install.ensure_runtime(self.home, self.app)

        self.assertFalse(created)
        data = json.loads(site.read_text(encoding="utf-8"))
        self.assertEqual(data["marker"], "keep")
        self.assertEqual(data["sources"]["outlook"]["enabled"], True)
        self.assertEqual(data["sources"]["outlook"]["mode"], "auto")
        self.assertEqual(data["sources"]["outlook"]["folders"], ["all"])
        backups = list((self.home / "site").glob("config.json.bak-*"))
        self.assertEqual(len(backups), 1)
        backed_up = json.loads(backups[0].read_text(encoding="utf-8"))
        self.assertEqual(backed_up["sources"]["outlook"]["folders"], ["inbox"])

    def test_existing_all_folders_is_not_rewritten(self):
        site = self._site()
        site.parent.mkdir(parents=True)
        original = json.dumps(
            {"sources": {"outlook": {"folders": ["all"]}}}, ensure_ascii=False
        )
        site.write_text(original, encoding="utf-8")

        created = install.ensure_runtime(self.home, self.app)

        self.assertFalse(created)
        self.assertEqual(site.read_text(encoding="utf-8"), original)
        self.assertEqual(list((self.home / "site").glob("config.json.bak-*")), [])

    def test_missing_sources_is_created(self):
        site = self._site()
        site.parent.mkdir(parents=True)
        site.write_text(json.dumps({"marker": "keep"}), encoding="utf-8")

        install.ensure_runtime(self.home, self.app)

        data = json.loads(site.read_text(encoding="utf-8"))
        self.assertEqual(data["marker"], "keep")
        self.assertEqual(data["sources"]["outlook"]["folders"], ["all"])


if __name__ == "__main__":
    unittest.main()
