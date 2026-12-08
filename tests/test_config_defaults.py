"""設定の既定値と、足りないキーの検出のテスト。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import config_defaults  # noqa: E402


class MissingKeysTest(unittest.TestCase):
    def test_whole_section_and_nested_keys(self):
        defaults = {
            "app": {"port": 8765, "bind": "127.0.0.1"},
            "ai": {"timeout_seconds": 60, "model": ""},
            "logging": {"retention_days": 30},
            "new_section": {"enabled": True},
        }
        user = {
            "app": {"port": 9000},
            "ai": {"timeout_seconds": 60, "model": "dummy"},
            "logging": {"retention_days": 30},
        }
        self.assertEqual(
            config_defaults.missing_keys(defaults, user),
            ["app.bind", "new_section"],
        )

    def test_unknown_user_keys_are_not_reported(self):
        defaults = {"app": {"port": 8765}}
        user = {"app": {"port": 9000, "company_specific": "kept"}}
        self.assertEqual(config_defaults.missing_keys(defaults, user), [])

    def test_returns_key_names_only(self):
        defaults = {"ai": {"api_key": "secret-value"}}
        self.assertEqual(config_defaults.missing_keys(defaults, {}), ["ai"])

    def test_missing_keys_for_config_reads_saved_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "site").mkdir()
            (root / "config" / "config.example.json").write_text(
                json.dumps(
                    {
                        "app": {"port": 8765, "bind": "127.0.0.1"},
                        "ai": {"timeout_seconds": 60},
                    }
                ),
                encoding="utf-8",
            )
            user_path = root / "site" / "config.json"
            user_path.write_text(
                json.dumps({"app": {"port": 9000}, "unknown": {"keep": True}}),
                encoding="utf-8",
            )
            config = {
                "_meta": {
                    "root": str(root),
                    "user_config_path": str(user_path),
                }
            }
            self.assertEqual(
                config_defaults.missing_keys_for_config(config),
                ["ai", "app.bind"],
            )

    def test_missing_config_returns_empty(self):
        self.assertEqual(config_defaults.missing_keys_for_config({}), [])


class DefaultsPathTest(unittest.TestCase):
    def test_running_release_example_wins_for_the_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            release = home / "releases" / "0.1.50"
            (release / "config").mkdir(parents=True)
            example = release / "config" / "config.example.json"
            example.write_text("{}", encoding="utf-8")
            (home / "config-defaults.json").write_text("{}", encoding="utf-8")
            self.assertEqual(config_defaults.defaults_path(release), example)

    def test_release_example_is_used_without_home_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            release = Path(tmp) / "releases" / "0.1.50"
            (release / "config").mkdir(parents=True)
            example = release / "config" / "config.example.json"
            example.write_text("{}", encoding="utf-8")
            self.assertEqual(config_defaults.defaults_path(release), example)


if __name__ == "__main__":
    unittest.main()
