"""AI の検査・調整のテスト。固定の短いプローブだけを使う。"""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import ai_fit, ai_tune  # noqa: E402
from situation_board.config import load_config  # noqa: E402

STATE = {"mode": "ok", "hide_context": False, "overflow_at": 0}


class ProbeHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        return

    def _json(self, value, status=200):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path.endswith("/api/v0/models"):
            item = {"id": "test-model"}
            if not STATE["hide_context"]:
                item.update({"loaded_context_length": 16384, "max_context_length": 32768})
            self._json({"data": [item]})
            return
        if self.path.endswith("/models"):
            item = {"id": "test-model"}
            if not STATE["hide_context"]:
                item.update({"max_model_len": 8192, "max_output_tokens": 1024})
            self._json({"data": [item]})
            return
        self._json({"error": "not_found"}, 404)

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or "0")
        request = json.loads(self.rfile.read(length) or b"{}")
        if self.path.endswith("/tokenize"):
            self._json({"count": 3, "tokens": [1, 2, 3]})
            return
        if not self.path.endswith("/chat/completions"):
            self._json({"error": "not_found"}, 404)
            return
        if STATE["overflow_at"]:
            user = str((request.get("messages") or [{}, {}])[1].get("content") or "")
            if len(user) > int(STATE["overflow_at"]):
                self._json(
                    {
                        "error": {
                            "message": "This model's maximum context length is "
                            f"{STATE['overflow_at']} tokens. However, you requested more tokens."
                        }
                    },
                    400,
                )
                return
        thinking = not (request.get("chat_template_kwargs") or {}).get("enable_thinking") is False
        if STATE["mode"] == "always":
            thinking = True
        if thinking and "response_format" not in request:
            self._json(
                {
                    "choices": [
                        {
                            "message": {"content": "", "reasoning_content": "考え中" * 20},
                            "finish_reason": "length",
                        }
                    ],
                    "usage": {"prompt_tokens": 30, "completion_tokens": 20, "total_tokens": 50},
                }
            )
            return
        self._json(
            {
                "choices": [
                    {
                        "message": {"content": '{"ok":true}', "reasoning_content": ""},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 30, "completion_tokens": 5, "total_tokens": 35},
            }
        )


class AITuneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), ProbeHandler)
        cls.httpd.daemon_threads = True
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}/v1"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        STATE.update(mode="ok", hide_context=False, overflow_at=0)
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.config["ai"].update(
            {
                "enabled": True,
                "base_url": self.base,
                "model": "test-model",
                "api_key_env": "",
                # 全テストを一度に走らせると、偽サーバの応答が5秒を超えることがある。
                "timeout_seconds": 30,
            }
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_plan_has_explained_steps(self):
        steps = ai_tune.plan_steps()
        self.assertEqual([step["id"] for step in steps][0], "config")
        self.assertEqual(steps[-1]["id"], "budget")
        self.assertTrue(all(step["why"] for step in steps))

    def test_learned_status_is_empty_before_any_classification(self):
        learned = ai_tune.learned_status(self.config)
        self.assertEqual(learned["items_ok"], 0)
        self.assertEqual(learned["in_per_item"], 0)
        self.assertIsNone(learned["updated_at"])

    def test_learned_status_reports_measured_batch(self):
        ai_fit.record_classify(
            self.config,
            "classify-v7",
            batch=6,
            applied=6,
            prompt_tokens=6000,
            completion_tokens=900,
            ok=True,
        )
        learned = ai_tune.learned_status(self.config)
        self.assertEqual(learned["items_ok"], 6)
        self.assertEqual(learned["in_per_item"], 1000)
        self.assertEqual(learned["out_per_item"], 150)
        self.assertIsNotNone(learned["updated_at"])

    def test_calibrate_finds_context_thinking_and_json(self):
        result = ai_tune.calibrate(self.config)
        self.assertEqual(result["context_window"], 16384)
        self.assertIn("LM Studio", result["context_source"])
        self.assertTrue(result["exact_tokenizer"])
        self.assertTrue(result["thinking"])
        self.assertEqual(result["thinking_control"], "chat_template_kwargs")
        self.assertTrue(result["json_mode"])
        self.assertEqual(result["suggestions"]["context_window"], 16384)
        self.assertTrue(result["suggestions"]["json_mode"])
        self.assertEqual(result["suggestions"]["chat_template_kwargs"], {"enable_thinking": False})
        self.assertTrue(result["suggestions"]["no_think"])
        self.assertIn("max_tokens_split_action", result["suggestions"])
        self.assertGreaterEqual(result["suggestions"]["classify_batch_size"], 1)
        self.assertTrue(any(change["key"] == "json_mode" for change in result["changes"]))
        self.assertEqual(ai_tune.profile_status(self.config)["status"], "ok")
        saved = ai_tune.load_profile(self.config)
        self.assertIsNotNone(saved)
        self.assertEqual(saved["model"], "test-model")

    def test_profile_is_rejected_when_model_changes(self):
        ai_tune.calibrate(self.config)
        self.assertIsNotNone(ai_tune.active_profile(self.config))
        self.config["ai"]["model"] = "other-model"
        self.assertIsNone(ai_tune.active_profile(self.config))
        self.assertEqual(ai_tune.profile_status(self.config)["status"], "model_changed")

    def test_uncontrollable_thinking_gets_larger_output_budget(self):
        STATE["mode"] = "always"
        result = ai_tune.calibrate(self.config)
        self.assertEqual(result["thinking_control"], "budget")
        self.assertTrue(result["suggestions"]["no_think"])
        self.assertGreater(result["suggestions"]["max_tokens_daily"], 1600)
        self.assertGreater(result["suggestions"]["max_tokens_split_action"], 600)
        self.assertLessEqual(result["suggestions"]["max_tokens_daily"], 4096)

    def test_context_override_is_only_a_fallback(self):
        self.config["ai"]["context_window"] = 4096
        result = ai_tune.calibrate(self.config)
        self.assertEqual(result["context_window"], 16384)
        self.assertIn("LM Studio", result["context_source"])

    def test_context_is_measured_when_server_hides_it(self):
        STATE["hide_context"] = True
        STATE["overflow_at"] = 6000
        result = ai_tune.calibrate(self.config)
        self.assertEqual(result["context_window"], 6000)
        self.assertIn("実測", result["context_source"])
        self.assertEqual(result["suggestions"]["context_window"], 6000)

    def test_context_probe_can_be_disabled(self):
        STATE["hide_context"] = True
        self.config["ai"]["context_probe"] = False
        result = ai_tune.calibrate(self.config)
        self.assertEqual(result["context_window"], 8192)
        self.assertIn("未確認", result["context_source"])

    def test_apply_writes_only_ai_and_keeps_backup(self):
        site = Path(self.tmp.name) / "site"
        site.mkdir()
        path = site / "config.json"
        path.write_text(
            json.dumps({"ai": {"enabled": True, "model": "test-model"}, "app": {"port": 8765}}),
            encoding="utf-8",
        )
        self.config["_meta"]["config_path"] = str(path)
        result = ai_tune.calibrate(self.config)
        applied = ai_tune.apply_suggestions(self.config, result["suggestions"])
        raw = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(raw["app"]["port"], 8765)
        self.assertEqual(raw["ai"]["context_window"], 16384)
        self.assertEqual(raw["ai"]["tuned_model"], "test-model")
        self.assertTrue(Path(applied["backup"]).is_file())
        self.assertEqual(self.config["ai"]["context_window"], 16384)

    def test_apply_refuses_example_config(self):
        path = Path(self.tmp.name) / "config.example.json"
        path.write_text(json.dumps({"ai": {}}), encoding="utf-8")
        self.config["_meta"]["config_path"] = str(path)
        with self.assertRaises(ValueError) as caught:
            ai_tune.apply_suggestions(self.config, {"context_window": 4096})
        self.assertEqual(str(caught.exception), "example_config")

    def test_disabled_reports_skip(self):
        self.config["ai"]["enabled"] = False
        result = ai_tune.calibrate(self.config)
        self.assertEqual(result["status"], "skip")
        self.assertEqual(result["steps"][0]["status"], "skip")
        self.assertIsNone(ai_tune.load_profile(self.config))


if __name__ == "__main__":
    unittest.main()
