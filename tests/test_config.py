"""設定の読み込みと環境変数展開のテスト。"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board.config import app_data_dir, deep_merge, expand, load_config  # noqa: E402


class ExpandTest(unittest.TestCase):
    def test_env_forms(self):
        os.environ["SB_TEST_VALUE"] = "hello"
        expanded = expand({"a": "${env:SB_TEST_VALUE}", "b": "%SB_TEST_VALUE%", "c": ["x"]})
        self.assertEqual(expanded["a"], "hello")
        self.assertEqual(expanded["b"], "hello")
        self.assertEqual(expanded["c"], ["x"])


class MergeTest(unittest.TestCase):
    def test_nested_merge(self):
        base = {"a": {"b": 1, "c": 2}, "d": 3}
        extra = {"a": {"c": 4}, "e": 5}
        merged = deep_merge(base, extra)
        self.assertEqual(merged, {"a": {"b": 1, "c": 4}, "d": 3, "e": 5})
        self.assertEqual(base["a"]["c"], 2)


class LoadConfigTest(unittest.TestCase):
    def test_default_site_overlay_and_explicit_overlay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "site").mkdir()
            (root / "config" / "config.example.json").write_text(
                json.dumps({"app": {"port": 1, "bind": "127.0.0.1"}, "sources": {"outlook": {"mode": "auto"}}}),
                encoding="utf-8",
            )
            (root / "site" / "config.json").write_text(
                json.dumps({"app": {"port": 2}}),
                encoding="utf-8",
            )
            config = load_config(root=root)
            self.assertEqual(config["app"]["port"], 2)
            self.assertEqual(config["app"]["bind"], "127.0.0.1")
            self.assertEqual(config["sources"]["outlook"]["mode"], "auto")

            explicit = root / "explicit.json"
            explicit.write_text(json.dumps({"app": {"port": 3}}), encoding="utf-8")
            config = load_config(explicit, root=root)
            self.assertEqual(config["app"]["port"], 3)
            self.assertEqual(config["app"]["bind"], "127.0.0.1")

    def test_installed_layout_site_is_parent_of_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            app = base / "app"
            (app / "config").mkdir(parents=True)
            (base / "site").mkdir()
            (app / "config" / "config.example.json").write_text(
                json.dumps({"app": {"port": 1, "bind": "127.0.0.1"}}),
                encoding="utf-8",
            )
            (base / "site" / "config.json").write_text(
                json.dumps({"app": {"port": 9}}),
                encoding="utf-8",
            )
            config = load_config(root=app)
            self.assertEqual(config["app"]["port"], 9)
            self.assertEqual(config["app"]["bind"], "127.0.0.1")

    def test_client_setup_env_fills_empty_connections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "config" / "config.example.json").write_text(
                json.dumps(
                    {
                        "ai": {
                            "base_url": "https://llm.example.invalid/v1",
                            "model": "your-model-name",
                            "api_key": "",
                            "api_key_env": "SITUATIONBOARD_AI_API_KEY",
                        },
                        "sources": {
                            "redmine": {"base_url": "https://redmine.example.invalid"},
                            "gitlab": {"base_url": "https://gitlab.example.invalid"},
                        },
                    }
                ),
                encoding="utf-8",
            )
            env = {
                "LAN_LLM_BASE_URL": "http://llm.internal/v1",
                "LAN_LLM_MODEL": "internal-model",
                "LAN_LLM_API_KEY": "vllm_test",
                "REDMINE_URL": "http://redmine.internal",
                "GITLAB_API_URL": "http://gitlab.internal/api/v4",
            }
            with mock.patch.dict(os.environ, env, clear=False):
                config = load_config(root=root)
            self.assertEqual(config["ai"]["base_url"], "http://llm.internal/v1")
            self.assertEqual(config["ai"]["model"], "internal-model")
            self.assertEqual(config["ai"]["api_key_env"], "LAN_LLM_API_KEY")
            self.assertEqual(config["sources"]["redmine"]["base_url"], "http://redmine.internal")
            self.assertEqual(config["sources"]["redmine"]["api_key_env"], "REDMINE_API_KEY")
            self.assertEqual(config["sources"]["gitlab"]["base_url"], "http://gitlab.internal/api/v4")
            self.assertEqual(config["sources"]["gitlab"]["api_key_env"], "GITLAB_TOKEN")

    def test_app_data_dir_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            self.assertEqual(app_data_dir(config), Path(tmp))


if __name__ == "__main__":
    unittest.main()
