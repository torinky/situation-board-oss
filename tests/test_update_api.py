"""更新の状態 API と実行 API のテスト。

127.0.0.1 の一時ポートで動かす。外部ネットワークには出ない。
"""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import server, update_check  # noqa: E402
from situation_board.config import load_config  # noqa: E402
from situation_board.logging_util import close_logs, logs_dir  # noqa: E402


def latest(version="0.1.78", **overrides):
    data = {
        "package": "situation-board",
        "version": version,
        "schema_version": 4,
        "profiles": {
            "client-setup": {
                "archive": "situation-board-0.1.78-client-setup.zip",
                "sha256": "a" * 64,
                "size": 1024,
                "manifest_sha256": "b" * 64,
            }
        },
    }
    data.update(overrides)
    return data


class UpdateApiTest(unittest.TestCase):
    def setUp(self):
        update_check.clear_cache()
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        (self.home / "site").mkdir()
        (self.home / "current.txt").write_text("0.1.77\n", encoding="utf-8")
        (self.home / "runtime.json").write_text(
            json.dumps({"profile": "client-setup"}), encoding="utf-8"
        )
        self.share = self.home / "fileserver-token"
        self.share.mkdir()
        self.manifest = self.share / "latest.json"
        self.manifest.write_text(json.dumps(latest()), encoding="utf-8")
        (self.home / "update.cmd").write_text("@echo off\n", encoding="utf-8")

        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = str(self.home / "data")
        self.config["sources"]["outlook"]["mode"] = "dummy"
        # 更新 API のテストでは外部の AI 接続先を呼ばない。
        self.config["ai"]["enabled"] = False
        self.config["update"] = {
            "enabled": True,
            "manifest": str(self.manifest),
            "check_interval_hours": 24,
        }
        self.config["_meta"]["user_config_path"] = str(self.home / "site" / "config.json")
        self.state = server.ViewState(self.config, force_dummy=True)
        handler = type(
            "QuietHandler",
            (server.Handler,),
            {
                "state": self.state,
                "web_dir": Path(server.__file__).resolve().parent / "web",
                "auth_token": "test-token",
                "log_message": lambda *args, **kwargs: None,
                "heartbeat_touch": staticmethod(lambda *args: None),
                "heartbeat_leave": staticmethod(lambda *args: None),
            },
        )
        self.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        update_check.clear_cache()
        close_logs()
        self.tmp.cleanup()

    def request(self, path, *, method="GET", body=None, token="test-token"):
        data = None
        headers = {"Accept": "application/json"}
        if token:
            headers["X-SituationBoard-Token"] = token
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
            headers["Origin"] = self.base
        request = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_status_reports_new_version(self):
        status_code, body = self.request("/api/update/status?force=1")
        self.assertEqual(status_code, 200)
        self.assertTrue(body["available"])
        self.assertEqual(body["latest"], "0.1.78")
        self.assertEqual(body["sha256"], "a" * 12)
        self.assertEqual(body["profile"], "client-setup")

    def test_status_does_not_leak_share_path(self):
        status_code, body = self.request("/api/update/status?force=1")
        self.assertEqual(status_code, 200)
        text = json.dumps(body, ensure_ascii=False)
        self.assertNotIn("fileserver-token", text)
        self.assertNotIn(str(self.home), text)

    def test_status_requires_token(self):
        status_code, _body = self.request("/api/update/status", token=None)
        self.assertEqual(status_code, 401)

    def events(self, name):
        path = logs_dir(self.config) / "events.jsonl"
        return [
            item
            for item in (
                json.loads(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
            if item.get("event") == name
        ]

    def test_status_logs_check_result_without_path(self):
        self.request("/api/update/status?force=1")
        events = self.events("update_check")
        self.assertTrue(events)
        fields = events[-1]
        self.assertTrue(fields["force"])
        self.assertTrue(fields["ok"])
        self.assertTrue(fields["available"])
        self.assertTrue(fields["configured"])
        self.assertEqual(fields["current"], "0.1.77")
        self.assertEqual(fields["latest"], "0.1.78")
        self.assertIsInstance(fields["duration_ms"], int)
        text = json.dumps(fields, ensure_ascii=False)
        self.assertNotIn("fileserver-token", text)
        self.assertNotIn(str(self.home), text)

    def test_apply_logs_rejection_and_start(self):
        with mock.patch.object(server, "_can_apply_update", return_value=False):
            status_code, _body = self.request(
                "/api/update/apply", method="POST", body={"confirm": True}
            )
        self.assertEqual(status_code, 409)
        fields = self.events("update_apply")[-1]
        self.assertFalse(fields["ok"])
        self.assertEqual(fields["error"], "unsupported_platform")
        self.assertEqual(fields["trigger"], "ui")
        with mock.patch.object(server, "_can_apply_update", return_value=True), mock.patch.object(
            server.subprocess, "Popen"
        ):
            self.request("/api/update/apply", method="POST", body={"confirm": True})
        fields = self.events("update_apply")[-1]
        self.assertTrue(fields["ok"])
        self.assertIsNone(fields["error"])
        self.assertEqual(fields["version"], "0.1.78")
        self.assertEqual(fields["trigger"], "ui")
        self.state.update_apply_started_at = None

    def test_apply_requires_confirm(self):
        status_code, body = self.request("/api/update/apply", method="POST", body={})
        self.assertEqual(status_code, 400)
        self.assertEqual(body["error"], "confirm_required")
        self.state.update_apply_started_at = None

    def test_apply_starts_once(self):
        with mock.patch.object(server, "_can_apply_update", return_value=True), mock.patch.object(
            server.subprocess, "Popen"
        ) as popen:
            status_code, body = self.request(
                "/api/update/apply", method="POST", body={"confirm": True}
            )
            self.assertEqual(status_code, 200, body)
            self.assertTrue(body["started"])
            self.assertEqual(popen.call_count, 1)
            second_code, second = self.request(
                "/api/update/apply", method="POST", body={"confirm": True}
            )
            self.assertEqual(second_code, 409)
            self.assertEqual(second["error"], "already_started")
            self.assertEqual(popen.call_count, 1)
            command = popen.call_args.args[0]
            self.assertIsInstance(command, str)
            self.assertTrue(command.startswith('cmd /c ""'))
            self.assertTrue(command.endswith('update.cmd" --yes"'))
            flags = popen.call_args.kwargs["creationflags"]
            self.assertTrue(flags & server.CREATE_BREAKAWAY_FROM_JOB)

    def test_apply_rejects_when_no_new_version(self):
        self.manifest.write_text(json.dumps(latest(version="0.1.77")), encoding="utf-8")
        update_check.clear_cache()
        with mock.patch.object(server, "_can_apply_update", return_value=True):
            status_code, body = self.request(
                "/api/update/apply", method="POST", body={"confirm": True}
            )
        self.assertEqual(status_code, 409)
        self.assertEqual(body["error"], "not_available")

    def test_settings_view_has_configured_without_path(self):
        status_code, body = self.request("/api/settings")
        self.assertEqual(status_code, 200)
        update = body["update"]
        self.assertTrue(update["configured"])
        self.assertTrue(update["enabled"])
        self.assertEqual(update["interval_hours"], 24)
        self.assertNotIn("fileserver-token", json.dumps(body, ensure_ascii=False))

    def test_data_js_exposes_update_meta_not_path(self):
        request = urllib.request.Request(
            self.base + "/data.js", headers={"X-SituationBoard-Token": "test-token"}
        )
        with urllib.request.urlopen(request, timeout=8) as response:
            text = response.read().decode("utf-8")
        self.assertIn("update_enabled", text)
        self.assertIn("update_interval_hours", text)
        self.assertNotIn("fileserver-token", text)

    def test_versionz_is_readable_without_token(self):
        request = urllib.request.Request(self.base + "/versionz")
        with urllib.request.urlopen(request, timeout=8) as response:
            body = json.loads(response.read().decode("utf-8"))
        self.assertTrue(body.get("version"))


if __name__ == "__main__":
    unittest.main()
