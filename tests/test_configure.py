"""対話式の初期設定のテスト。入力は固定し、ネットワークへは出ない。"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("sb_configure", ROOT / "packaging" / "configure.py")
configure = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
sys.modules["sb_configure"] = configure
SPEC.loader.exec_module(configure)


class ConfigureTest(unittest.TestCase):
    def test_valid_url(self):
        self.assertTrue(configure.valid_url("http://127.0.0.1:1234/v1"))
        self.assertTrue(configure.valid_url("https://ai.internal/v1"))
        self.assertFalse(configure.valid_url("ai.internal/v1"))
        self.assertFalse(configure.valid_url("http://a b/v1"))

    def test_merge_keeps_unrelated_values(self):
        data = {"app": {"port": 8765, "theme": "dark"}, "ai": {"enabled": False, "cache_days": 30}}
        updates = {"app": {"port": 9000}, "ai": {"enabled": True, "model": "qwen"}}
        merged = configure.merge(data, updates)
        self.assertEqual(merged["app"]["port"], 9000)
        self.assertEqual(merged["app"]["theme"], "dark")
        self.assertEqual(merged["ai"]["cache_days"], 30)
        self.assertEqual(merged["ai"]["model"], "qwen")

    def test_defaults_path_for_prefers_home_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "releases" / "0.1.50" / "config").mkdir(parents=True)
            (home / "releases" / "0.1.50" / "config" / "config.example.json").write_text(
                "{}", encoding="utf-8"
            )
            (home / "current.txt").write_text("0.1.50\n", encoding="utf-8")
            (home / "config-defaults.json").write_text("{}", encoding="utf-8")
            self.assertEqual(
                configure.defaults_path_for(home),
                home / "config-defaults.json",
            )

    def test_load_config_merges_home_defaults_and_keeps_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "site").mkdir()
            (home / "config-defaults.json").write_text(
                json.dumps({"app": {"port": 8765, "bind": "127.0.0.1"}}),
                encoding="utf-8",
            )
            path = home / "site" / "config.json"
            path.write_text(
                json.dumps({"app": {"port": 9000}, "unknown": {"keep": True}}),
                encoding="utf-8",
            )
            data = configure.load_config(path, home=home)
            self.assertEqual(data["app"]["port"], 9000)
            self.assertEqual(data["app"]["bind"], "127.0.0.1")
            self.assertTrue(data["unknown"]["keep"])

    def test_configure_does_not_persist_example_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "site").mkdir()
            (home / "config-defaults.json").write_text(
                (ROOT / "config" / "config.example.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            path = home / "site" / "config.json"
            path.write_text(json.dumps({"update": {"enabled": False}}), encoding="utf-8")
            data = configure.load_config(path, home=home)
            configure.write_config(path, configure.merge(data, {}), backup=False)
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved.get("update", {}).get("manifest") or "", "")
            self.assertNotIn("fileserver.example.invalid", json.dumps(saved, ensure_ascii=False))

    def test_write_config_makes_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "site" / "config.json"
            path.parent.mkdir()
            path.write_text('{"ai": {"enabled": false}}\n', encoding="utf-8")
            backup = configure.write_config(path, {"ai": {"enabled": True}})
            self.assertTrue(backup and backup.is_file())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["ai"]["enabled"], True)

    def test_data_dir_for_relative_and_absolute(self):
        home = Path("/tmp/sb-home")
        self.assertEqual(configure.data_dir_for(home, {"app": {}}), home / "data")
        self.assertEqual(configure.data_dir_for(home, {"app": {"data_dir": "data"}}), home / "data")
        self.assertEqual(
            configure.data_dir_for(home, {"app": {"data_dir": "/tmp/sb-data"}}),
            Path("/tmp/sb-data"),
        )

    def test_reset_runtime_moves_files_without_deleting(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            for name in ("view.json", "ai-cache.json", "ai-profile.json", "ai-fit.json", "keep.txt"):
                (data_dir / name).write_text("{}", encoding="utf-8")
            target, moved = configure.reset_runtime(data_dir)
            self.assertIsNotNone(target)
            self.assertEqual(set(moved), {"view.json", "ai-cache.json", "ai-profile.json"})
            self.assertFalse((data_dir / "view.json").exists())
            self.assertTrue((data_dir / "ai-fit.json").exists())
            self.assertTrue((data_dir / "keep.txt").exists())
            self.assertTrue((target / "view.json").is_file())
            self.assertEqual(configure.reset_runtime(data_dir), (None, []))

    def test_app_release_src_uses_installed_app_layout(self):
        """配布物の app/src を指す。releases/<版>/src ではない。"""
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            src = home / "releases" / "0.1.52" / "app" / "src"
            src.mkdir(parents=True)
            (home / "current.txt").write_text("0.1.52\n", encoding="utf-8")
            self.assertEqual(configure.app_release_src(home), src)

    def test_main_adds_release_app_src_to_sys_path(self):
        """退避の前に、現行リリースの app/src を import 元へ入れる。"""
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            src = home / "releases" / "0.1.52" / "app" / "src"
            (src / "situation_board").mkdir(parents=True)
            (src / "situation_board" / "__init__.py").write_text("", encoding="utf-8")
            (home / "current.txt").write_text("0.1.52\n", encoding="utf-8")
            (home / "site").mkdir()
            (home / "site" / "config.json").write_text("{}", encoding="utf-8")
            saved = list(sys.path)
            try:
                with mock.patch.object(configure, "ask_yes", return_value=False):
                    with contextlib.redirect_stdout(io.StringIO()):
                        code = configure.main(["--home", str(home)])
                self.assertEqual(code, 0)
                self.assertIn(str(src), sys.path)
            finally:
                sys.path[:] = saved

    def test_ask_list_keeps_and_clears(self):
        with mock.patch("builtins.input", side_effect=["a@example.invalid, b@example.invalid、a@example.invalid"]):
            self.assertEqual(
                configure.ask_list("x", ["old@example.invalid"]),
                ["a@example.invalid", "b@example.invalid"],
            )
        with mock.patch("builtins.input", side_effect=[""]):
            self.assertEqual(configure.ask_list("x", ["keep@example.invalid"]), ["keep@example.invalid"])
        with mock.patch("builtins.input", side_effect=["-"]):
            self.assertEqual(configure.ask_list("x", ["old@example.invalid"]), [])

    def test_ask_addresses_parses_outlook_format_and_dedupes(self):
        pasted = '"Doe, John" <A@Example.invalid>; b@example.invalid; A@example.invalid'
        with mock.patch("builtins.input", side_effect=[pasted]):
            self.assertEqual(
                configure.ask_addresses("x", []),
                ["a@example.invalid", "b@example.invalid"],
            )
        with mock.patch("builtins.input", side_effect=['"Doe, John" <a@example.invalid>, Jane <b@example.invalid>']):
            self.assertEqual(
                configure.ask_addresses("x", []),
                ["a@example.invalid", "b@example.invalid"],
            )
        with mock.patch("builtins.input", side_effect=["名前 <mailto:c@example.invalid>"]):
            self.assertEqual(configure.ask_addresses("x", []), ["c@example.invalid"])
        with mock.patch("builtins.input", side_effect=["-"]):
            self.assertEqual(configure.ask_addresses("x", ["old@example.invalid"]), [])

    def test_ask_domains_extracts_domains_and_dedupes(self):
        pasted = "a@Corp.Example.Invalid; Partner.Example.Invalid; corp.example.invalid"
        with mock.patch("builtins.input", side_effect=[pasted]):
            self.assertEqual(
                configure.ask_domains("x", []),
                ["corp.example.invalid", "partner.example.invalid"],
            )

    def test_ask_secret_keeps_clears_and_hides_input(self):
        with mock.patch.object(configure.getpass, "getpass", return_value=""):
            self.assertEqual(configure.ask_secret("x", "old"), "old")
        with mock.patch.object(configure.getpass, "getpass", return_value="-"):
            self.assertEqual(configure.ask_secret("x", "old"), "")
        with mock.patch.object(configure.getpass, "getpass", return_value=" new "):
            self.assertEqual(configure.ask_secret("x", ""), "new")

    def test_ask_settings_without_ai(self):
        data = {"app": {"port": 8765}, "sources": {"outlook": {"enabled": True}}, "ai": {"enabled": False}}
        out = io.StringIO()
        with mock.patch("builtins.input", side_effect=[""] * 15 + ["n"]):
            with contextlib.redirect_stdout(out):
                updates = configure.ask_settings(data)
        self.assertEqual(updates["sources"]["outlook"]["mode"], "auto")
        self.assertFalse(updates["ai"]["enabled"])
        self.assertEqual(updates["app"]["port"], 8765)
        self.assertEqual(updates["identity"]["me_names"], ["自分"])
        self.assertEqual(updates["identity"]["team_emails"], [])
        text = out.getvalue()
        self.assertIn("複数の案件を持つ PM", text)
        self.assertIn("パートナー: 社外の協力会社。複数社を登録できます。", text)
        self.assertIn("あとからカードの「パートナー」でも追加できます", text)
        self.assertIn("Redmine / GitLab は、この版では API を使いません", text)

    def test_ask_settings_keeps_multiple_partners(self):
        data = {
            "app": {"port": 8765},
            "sources": {"outlook": {"enabled": True}},
            "ai": {"enabled": False},
            "identity": {
                "partner_values": ["a-partner.example", "b-partner.example"],
                "partner_names": ["A社", "B社"],
            },
        }
        with mock.patch("builtins.input", side_effect=[""] * 15 + ["n"]):
            with contextlib.redirect_stdout(io.StringIO()):
                updates = configure.ask_settings(data)
        self.assertEqual(updates["identity"]["partner_values"], ["a-partner.example", "b-partner.example"])
        self.assertEqual(updates["identity"]["partner_names"], ["A社", "B社"])

    def test_ask_settings_calendar_and_preset_effort_models(self):
        data = {"app": {"port": 8765}, "sources": {"outlook": {"enabled": True}}, "ai": {"enabled": False}}
        out = io.StringIO()
        with mock.patch("builtins.input", side_effect=[""] * 15 + ["n"]):
            with contextlib.redirect_stdout(out):
                updates = configure.ask_settings(data)
        self.assertTrue(updates["sources"]["outlook_calendar"]["enabled"])
        self.assertFalse(updates["sources"]["outlook_calendar"]["count_tentative"])
        self.assertEqual(
            [m["id"] for m in updates["workflow"]["effort_models"]],
            ["reply", "review", "consult", "admin"],
        )
        self.assertEqual(updates["workflow"]["default_effort_model"], "review")
        text = out.getvalue()
        self.assertIn("== 予定と工数 ==", text)
        self.assertIn("部下との相談や管理作業が多い人", text)

    def test_ask_settings_custom_effort_models(self):
        data = {
            "app": {"port": 8765},
            "sources": {"outlook": {"enabled": True}},
            "ai": {"enabled": False},
        }
        inputs = [""] * 12 + [
            "", "y", "n",
            "返信", "10", "確認", "20", "相談", "50", "管理", "100",
            "n",
        ]
        with mock.patch("builtins.input", side_effect=inputs):
            with contextlib.redirect_stdout(io.StringIO()):
                updates = configure.ask_settings(data)
        self.assertTrue(updates["sources"]["outlook_calendar"]["count_tentative"])
        models = updates["workflow"]["effort_models"]
        self.assertEqual([m["minutes"] for m in models], [10, 20, 50, 100])
        self.assertEqual([m["label"] for m in models], ["返信", "確認", "相談", "管理"])

    def test_summarize_shows_calendar_and_effort(self):
        data = {
            "app": {"port": 8765},
            "sources": {
                "outlook": {"enabled": True},
                "outlook_calendar": {"enabled": True, "count_tentative": False},
            },
            "workflow": {
                "effort_models": [
                    {"id": "reply", "label": "返信だけ", "minutes": 15},
                    {"id": "review", "label": "確認・判断", "minutes": 30},
                ],
                "default_effort_model": "review",
            },
            "ai": {"enabled": False},
            "identity": {},
        }
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            configure.summarize(data)
        text = out.getvalue()
        self.assertIn("予定:    予定を読む（未回答は空きに入れない）", text)
        self.assertIn("工数:    プリセット / 返信だけ 15分・確認・判断 30分", text)

    def test_ask_settings_with_ai(self):
        data = {
            "app": {"port": 8765},
            "sources": {"outlook": {"enabled": True}},
            "ai": {"enabled": False, "api_key_env": "SITUATIONBOARD_AI_API_KEY"},
        }
        inputs = [""] * 15 + ["y", "http://ai.internal:8000/v1", "qwen3-27b", "90"]
        with mock.patch("builtins.input", side_effect=inputs):
            with mock.patch.object(configure, "ask_secret", return_value="secret-key"):
                with contextlib.redirect_stdout(io.StringIO()):
                    updates = configure.ask_settings(data)
        self.assertTrue(updates["ai"]["enabled"])
        self.assertEqual(updates["ai"]["base_url"], "http://ai.internal:8000/v1")
        self.assertEqual(updates["ai"]["model"], "qwen3-27b")
        self.assertEqual(updates["ai"]["api_key"], "secret-key")
        self.assertEqual(updates["ai"]["api_key_env"], "SITUATIONBOARD_AI_API_KEY")
        self.assertEqual(updates["ai"]["timeout_seconds"], 90)

    def test_ask_settings_reports_missing_key_without_env(self):
        data = {
            "app": {"port": 8765},
            "sources": {"outlook": {"enabled": True}},
            "ai": {"enabled": False, "api_key_env": "SITUATIONBOARD_AI_API_KEY"},
        }
        inputs = [""] * 15 + ["y", "http://ai.internal:8000/v1", "qwen3-27b", "", "90"]
        out = io.StringIO()
        with mock.patch.dict(configure.os.environ, {}, clear=True):
            with mock.patch("builtins.input", side_effect=inputs):
                with mock.patch.object(configure, "ask_secret", return_value=""):
                    with contextlib.redirect_stdout(out):
                        updates = configure.ask_settings(data)
        self.assertEqual(updates["ai"]["api_key"], "")
        self.assertEqual(updates["ai"]["api_key_env"], "SITUATIONBOARD_AI_API_KEY")
        self.assertIn("APIキー: 未設定", out.getvalue())
        self.assertNotIn("APIキー: 環境変数 SITUATIONBOARD_AI_API_KEY を使います", out.getvalue())

    def test_ask_settings_uses_client_setup_llm_env(self):
        data = {
            "app": {"port": 8765},
            "sources": {"outlook": {"enabled": True}},
            "ai": {"enabled": False, "api_key_env": "SITUATIONBOARD_AI_API_KEY"},
        }
        inputs = [""] * 15 + ["y", "", "", "90"]
        env = {
            "LAN_LLM_BASE_URL": "http://llm.internal/v1",
            "LAN_LLM_MODEL": "internal-model",
            "LAN_LLM_API_KEY": "vllm_test",
        }
        with mock.patch.dict(configure.os.environ, env, clear=False):
            with mock.patch("builtins.input", side_effect=inputs):
                with mock.patch.object(configure, "ask_secret") as ask_secret:
                    with contextlib.redirect_stdout(io.StringIO()):
                        updates = configure.ask_settings(data)
        ask_secret.assert_not_called()
        self.assertEqual(updates["ai"]["base_url"], "http://llm.internal/v1")
        self.assertEqual(updates["ai"]["model"], "internal-model")
        self.assertEqual(updates["ai"]["api_key"], "")
        self.assertEqual(updates["ai"]["api_key_env"], "LAN_LLM_API_KEY")

    def test_summarize_does_not_claim_unset_env(self):
        data = {
            "app": {"port": 8765},
            "sources": {"outlook": {"enabled": True}},
            "ai": {
                "enabled": True,
                "base_url": "http://ai.internal:8000/v1",
                "model": "qwen3-27b",
                "api_key": "",
                "api_key_env": "SITUATIONBOARD_AI_API_KEY",
            },
            "identity": {},
        }
        out = io.StringIO()
        with mock.patch.dict(configure.os.environ, {}, clear=True):
            with contextlib.redirect_stdout(out):
                configure.summarize(data)
        self.assertIn("未設定（環境変数 SITUATIONBOARD_AI_API_KEY は空）", out.getvalue())

    def test_plan_user_env_only_missing(self):
        data = {
            "environment": {"edgeai_home": "/tmp/EdgeAI"},
            "ai": {
                "enabled": True,
                "base_url": "http://llm.internal/v1",
                "model": "internal-model",
                "api_key": "secret-key",
            },
        }

        def read(name):
            return "old-key" if name == "LAN_LLM_API_KEY" else None

        to_write, existing = configure.plan_user_env(data, read=read)
        self.assertEqual(
            set(to_write),
            {"EDGEAI_HOME", "LAN_LLM_BASE_URL", "LAN_LLM_MODEL"},
        )
        self.assertEqual(set(existing), {"LAN_LLM_API_KEY"})

    def test_sync_user_env_writes_only_missing_and_never_prints_secret(self):
        data = {
            "environment": {"edgeai_home": "/tmp/EdgeAI"},
            "ai": {
                "enabled": True,
                "base_url": "http://llm.internal/v1",
                "model": "internal-model",
                "api_key": "secret-key",
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            with mock.patch.object(
                configure,
                "read_user_env",
                side_effect=lambda name: "old-key" if name == "LAN_LLM_API_KEY" else None,
            ):
                with mock.patch.object(configure, "write_user_env", return_value=True) as writer:
                    with mock.patch.object(configure, "broadcast_environment_change"):
                        with contextlib.redirect_stdout(io.StringIO()):
                            result = configure.sync_client_setup_env(data, home, mode="always")
            self.assertEqual(
                result["written"],
                ["EDGEAI_HOME", "LAN_LLM_BASE_URL", "LAN_LLM_MODEL"],
            )
            self.assertEqual(result["existing"], ["LAN_LLM_API_KEY"])
            self.assertEqual(writer.call_count, 3)
            self.assertNotIn("LAN_LLM_API_KEY", [call.args[0] for call in writer.call_args_list])
            marker = (home / configure.USER_ENV_MARKER).read_text(encoding="utf-8")
            self.assertNotIn("secret-key", marker)
            self.assertNotIn("internal-model", marker)
            self.assertIn("sha256", marker)

    def test_clear_user_env_deletes_only_matching_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            old_hash = configure._sha256_text("old")
            marker = {
                "schema_version": 1,
                "vars": {
                    "LAN_LLM_API_KEY": {"sha256": old_hash},
                    "LAN_LLM_MODEL": {"sha256": old_hash},
                },
            }
            (home / configure.USER_ENV_MARKER).write_text(
                json.dumps(marker), encoding="utf-8"
            )
            values = {"LAN_LLM_API_KEY": "old", "LAN_LLM_MODEL": "new"}
            with mock.patch.object(
                configure, "read_user_env", side_effect=lambda name: values.get(name)
            ):
                with mock.patch.object(configure, "delete_user_env", return_value=True) as deleter:
                    with mock.patch.object(configure, "broadcast_environment_change"):
                        with contextlib.redirect_stdout(io.StringIO()):
                            result = configure.clear_written_user_env(home)
            self.assertEqual(result["removed"], ["LAN_LLM_API_KEY"])
            self.assertEqual(result["changed"], ["LAN_LLM_MODEL"])
            self.assertEqual(deleter.call_count, 1)
            self.assertFalse((home / configure.USER_ENV_MARKER).exists())

    def test_main_accepts_home_with_trailing_quote(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "SituationBoard"
            (home / "site").mkdir(parents=True)
            config = home / "site" / "config.json"
            config.write_text(
                json.dumps({"app": {"port": 8765}, "sources": {}, "ai": {"enabled": False}}),
                encoding="utf-8",
            )
            with mock.patch.object(configure, "ask_settings", return_value={}):
                with mock.patch("builtins.input", side_effect=["", ""]):
                    with contextlib.redirect_stdout(io.StringIO()):
                        code = configure.main(["--home", str(home) + '"', "--force"])
            self.assertEqual(code, 0)
            self.assertTrue(config.is_file())


if __name__ == "__main__":
    unittest.main()
