"""更新状態の読み取りのテスト。

共有フォルダに見立てた一時フォルダだけを使う。外部ネットワークには出ない。
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import update_check  # noqa: E402


def latest(**overrides):
    data = {
        "package": "situation-board",
        "version": "0.1.78",
        "schema_version": 4,
        "profiles": {
            "client-setup": {
                "archive": "situation-board-0.1.78-client-setup.zip",
                "sha256": "a" * 64,
                "size": 1024,
                "manifest_sha256": "b" * 64,
            },
            "standalone": {
                "archive": "situation-board-0.1.78-standalone.zip",
                "sha256": "c" * 64,
                "size": 2048,
                "manifest_sha256": "d" * 64,
            },
        },
    }
    data.update(overrides)
    return data


class UpdateTextTest(unittest.TestCase):
    """画面に出す更新の文言は「バージョン」にそろえる。"""

    def test_reason_text_uses_version_word(self):
        for reason, text in update_check.REASON_TEXT.items():
            with self.subTest(reason=reason):
                self.assertNotIn("版", text)

    def test_reason_text_is_complete(self):
        expected = {
            "manifest_missing",
            "manifest_unreachable",
            "manifest_invalid",
            "profile_missing",
            "same_version",
            "version_older",
            "version_invalid",
            "busy",
        }
        self.assertEqual(set(update_check.REASON_TEXT), expected)
        for reason in expected:
            self.assertTrue(update_check.reason_text(reason))


class UpdateCheckTest(unittest.TestCase):
    def setUp(self):
        update_check.clear_cache()
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        (self.home / "site").mkdir()
        (self.home / "current.txt").write_text("0.1.77\n", encoding="utf-8")
        (self.home / "runtime.json").write_text(
            json.dumps({"profile": "client-setup"}), encoding="utf-8"
        )
        self.manifest = self.home / "share" / "latest.json"
        self.manifest.parent.mkdir()
        self.config = {
            "_meta": {"user_config_path": str(self.home / "site" / "config.json")},
            "update": {"enabled": True, "manifest": str(self.manifest)},
        }

    def tearDown(self):
        update_check.clear_cache()
        self.tmp.cleanup()

    def write(self, data, path=None):
        target = Path(path or self.manifest)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            data if isinstance(data, str) else json.dumps(data, ensure_ascii=False),
            encoding="utf-8",
        )

    def test_new_version_is_available(self):
        self.write(latest(notes=["更新の確認を画面から行えます。", "失敗時は前の版に戻します。"], critical=True))
        result = update_check.status(self.config, force=True)
        self.assertTrue(result["available"])
        self.assertEqual(result["current"], "0.1.77")
        self.assertEqual(result["latest"], "0.1.78")
        self.assertEqual(result["profile"], "client-setup")
        self.assertEqual(result["sha256"], "a" * 12)
        self.assertTrue(result["critical"])
        self.assertEqual(len(result["notes"]), 2)
        self.assertIsNone(result["reason"])
        self.assertEqual(result["signature"], "unsigned")

    def test_same_version_is_not_available(self):
        self.write(latest(version="0.1.77"))
        result = update_check.status(self.config, force=True)
        self.assertFalse(result["available"])
        self.assertEqual(result["reason"], "same_version")

    def test_older_version_is_not_available(self):
        self.write(latest(version="0.1.70"))
        result = update_check.status(self.config, force=True)
        self.assertFalse(result["available"])
        self.assertEqual(result["reason"], "version_older")

    def test_missing_setting(self):
        config = {"_meta": self.config["_meta"], "update": {"enabled": True, "manifest": ""}}
        result = update_check.status(config, force=True)
        self.assertFalse(result["configured"])
        self.assertEqual(result["reason"], "manifest_missing")

    def test_missing_file(self):
        self.manifest.unlink(missing_ok=True)
        result = update_check.status(self.config, force=True)
        self.assertTrue(result["configured"])
        self.assertEqual(result["reason"], "manifest_missing")

    def test_broken_json(self):
        self.write("{ not json")
        result = update_check.status(self.config, force=True)
        self.assertEqual(result["reason"], "manifest_invalid")

    def test_unknown_schema(self):
        self.write(latest(schema_version=3))
        result = update_check.status(self.config, force=True)
        self.assertEqual(result["reason"], "manifest_invalid")

    def test_profile_missing(self):
        data = latest()
        data["profiles"].pop("client-setup")
        self.write(data)
        result = update_check.status(self.config, force=True)
        self.assertFalse(result["available"])
        self.assertEqual(result["reason"], "profile_missing")

    def test_standalone_profile_uses_its_sha(self):
        (self.home / "runtime.json").write_text(
            json.dumps({"profile": "standalone"}), encoding="utf-8"
        )
        self.write(latest())
        result = update_check.status(self.config, force=True)
        self.assertEqual(result["sha256"], "c" * 12)

    def test_notes_are_limited_and_cleaned(self):
        notes = [f"変更 {index}\x07" for index in range(10)]
        self.write(latest(notes=notes + ["文字列でない", 42]))  # type: ignore[list-item]
        result = update_check.status(self.config, force=True)
        self.assertEqual(len(result["notes"]), 5)
        self.assertEqual(result["notes"][0], "変更 0")
        self.assertNotIn("\x07", result["notes"][0])

    def test_no_notes_key_gives_empty_list(self):
        self.write(latest())
        result = update_check.status(self.config, force=True)
        self.assertEqual(result["notes"], [])

    def test_directory_manifest_uses_latest_json(self):
        self.config["update"]["manifest"] = str(self.manifest.parent)
        self.write(latest())
        result = update_check.status(self.config, force=True)
        self.assertTrue(result["available"])

    def test_response_has_no_shared_path_or_host(self):
        share = self.home / "fileserver-token" / "share-token"
        self.config["update"]["manifest"] = str(share)
        self.write(latest(), path=share / "latest.json")
        result = update_check.status(self.config, force=True)
        text = json.dumps(result, ensure_ascii=False)
        self.assertNotIn("fileserver-token", text)
        self.assertNotIn("share-token", text)
        self.assertNotIn(str(self.home), text)

    def test_timeout_returns_unreachable(self):
        self.write(latest())

        def slow(self, *args, **kwargs):  # noqa: ANN001
            time.sleep(1.0)
            return b"{}"

        with mock.patch.object(Path, "read_bytes", slow):
            started = time.monotonic()
            result = update_check.status(self.config, force=True, timeout=0.1)
            elapsed = time.monotonic() - started
        self.assertEqual(result["reason"], "manifest_unreachable")
        self.assertLess(elapsed, 0.9)

    def test_cache_is_used_unless_forced(self):
        self.write(latest())
        first = update_check.status(self.config, force=True)
        second = update_check.status(self.config)
        self.assertEqual(first["checked_at"], second["checked_at"])
        third = update_check.status(self.config, force=True)
        self.assertIsNotNone(third["checked_at"])

    def test_home_dir_from_site_config(self):
        self.assertEqual(update_check.home_dir(self.config), self.home)

    def test_reason_text_is_japanese(self):
        self.assertIn("配布担当", update_check.reason_text("manifest_missing"))
        self.assertEqual(update_check.reason_text("unknown"), "")


if __name__ == "__main__":
    unittest.main()
