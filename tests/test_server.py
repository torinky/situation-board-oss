"""ローカルサーバの最小テスト。

127.0.0.1 の一時ポートで起動し、画面・データ・更新・環境確認の
入口だけを確かめる。外部ネットワークには出ない。
"""

from __future__ import annotations

import http.client
import json
import re
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import server  # noqa: E402
from situation_board.config import load_config  # noqa: E402
from situation_board.logging_util import close_logs, logs_dir  # noqa: E402


class CpuSampleTest(unittest.TestCase):
    def test_cpu_sample_uses_interval_deltas_and_survives_log_failure(self):
        stop, events = mock.Mock(), mock.Mock()
        stop.wait.side_effect = [False, False, True]
        events.event.side_effect = [OSError(), None]
        with mock.patch.object(time, "monotonic_ns", side_effect=[0, 60_000_000_000, 120_000_000_000]), \
                mock.patch.object(time, "process_time_ns", side_effect=[0, 6_000_000, 8_000_000]):
            server._wait_with_cpu_samples(stop, events)
        events.event.assert_called_with("cpu_sample", elapsed_ms=60000, server_cpu_ms=2)
        self.assertEqual(stop.wait.call_args_list, [mock.call(60)] * 3)


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.config["sources"]["outlook"]["mode"] = "dummy"
        # サーバのテストでは外部の AI 接続先を呼ばない。
        self.config["ai"]["enabled"] = False
        self.state = server.ViewState(self.config, force_dummy=True)
        self.heartbeat_touches: list[str] = []
        self.heartbeat_leaves: list[str] = []
        handler = type(
            "QuietHandler",
            (server.Handler,),
            {
                "state": self.state,
                "web_dir": Path(server.__file__).resolve().parent / "web",
                "auth_token": "test-token",
                "log_message": lambda *args, **kwargs: None,
                "heartbeat_touch": staticmethod(self.heartbeat_touches.append),
                "heartbeat_leave": staticmethod(self.heartbeat_leaves.append),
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
        # Windows では開いたままのログファイルを削除できない。
        close_logs()
        self.tmp.cleanup()

    def _open(self, request: urllib.request.Request):
        # Windows の一時サーバで、接続だけが切れることがある。応答を読む前だけやり直す。
        for attempt in range(3):
            try:
                return urllib.request.urlopen(request, timeout=5)
            except (ConnectionAbortedError, ConnectionResetError):
                if attempt == 2:
                    raise
                time.sleep(0.05 * (attempt + 1))
        raise RuntimeError("unreachable")

    def get(self, path: str):
        request = urllib.request.Request(
            self.base + path,
            headers={"X-SituationBoard-Token": "test-token"},
        )
        with self._open(request) as response:
            return response.status, response.read().decode("utf-8")

    def raw_get(self, path: str, headers: dict | None = None):
        """Cookie を配る前の状態を確かめるため、生の HTTP で読む。"""
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.httpd.server_address[1], timeout=5
        )
        connection.request("GET", path, headers=headers or {})
        response = connection.getresponse()
        result = {
            "status": response.status,
            "location": response.getheader("Location"),
            "set_cookie": response.getheader("Set-Cookie"),
            "headers": dict(response.getheaders()),
            "body": response.read().decode("utf-8"),
        }
        connection.close()
        return result

    def raw_post(self, path: str, headers: dict | None = None):
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.httpd.server_address[1], timeout=5
        )
        connection.request("POST", path, body=b"", headers=headers or {})
        response = connection.getresponse()
        result = {
            "status": response.status,
            "headers": dict(response.getheaders()),
            "body": response.read().decode("utf-8"),
        }
        connection.close()
        return result

    def post(self, path: str):
        return self.post_json(path, {})

    def post_json(self, path: str, body: dict):
        request = urllib.request.Request(
            self.base + path,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-SituationBoard-Token": "test-token",
            },
            method="POST",
        )
        with self._open(request) as response:
            return response.status, response.read().decode("utf-8")

    def test_healthz(self):
        status, body = self.get("/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(body, "ok")

    def test_warm_search_state_prepares_index_and_short_index(self):
        with (
            mock.patch.object(self.state.search_source, "prepare", return_value={}) as prepare,
            mock.patch.object(server.mail_archive, "warm_short_index", return_value=True) as warm,
        ):
            server.warm_search_state(self.state)
        prepare.assert_called_once_with(self.state)
        warm.assert_called_once_with(self.config)

    def test_warm_search_state_continues_after_prepare_failure(self):
        with (
            mock.patch.object(
                self.state.search_source, "prepare", side_effect=RuntimeError("boom")
            ),
            mock.patch.object(server.mail_archive, "warm_short_index", return_value=True) as warm,
        ):
            server.warm_search_state(self.state)
        warm.assert_called_once_with(self.config)

    def test_index_busts_cached_scripts_with_server_nonce(self):
        status, body = self.get("/")
        self.assertEqual(status, 200)
        match = re.search(r'<script src="/app\.js\?v=([^"]+)"></script>', body)
        self.assertIsNotNone(match)
        script_status, script_body = self.get(f"/app.js?v={match.group(1)}")
        self.assertEqual(script_status, 200)
        self.assertIn("window.SB_LOAD_SETTINGS", script_body)
        self.assertIn("window.SB_SHOW_LOGS", script_body)

    def test_board_loads_shared_motion_styles(self):
        _, html = self.get("/")
        self.assertRegex(html, r'<link rel="stylesheet" href="/motion\.css(?:\?v=[^"]+)?">')
        result = self.raw_get("/motion.css", {"X-SituationBoard-Token": "test-token"})
        self.assertEqual(result["status"], 200)
        self.assertIn("text/css", result["headers"]["Content-Type"])
        self.assertIn("--sb-drawer-enter", result["body"])
        self.assertIn("--sb-fold-time", result["body"])

    def test_favicon_is_served_without_token(self):
        with urllib.request.urlopen(self.base + "/favicon.ico", timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), "image/x-icon")
            self.assertTrue(response.read().startswith(b"\x00\x00\x01\x00"))

    def test_api_requires_token(self):
        response = self.raw_get("/api/view")
        self.assertEqual(response["status"], 401)
        self.assertEqual(json.loads(response["body"])["error"], "unauthorized")

    def test_token_sets_http_only_cookie_and_redirects(self):
        response = self.raw_get("/?token=test-token")
        self.assertEqual(response["status"], 303)
        self.assertEqual(response["location"], "/")
        cookie = response["set_cookie"] or ""
        self.assertIn("sb_token=test-token", cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)

    def test_wrong_token_is_rejected(self):
        response = self.raw_get("/?token=wrong")
        self.assertEqual(response["status"], 401)

    def test_cookie_grants_access(self):
        response = self.raw_get("/api/view", headers={"Cookie": "sb_token=test-token"})
        self.assertEqual(response["status"], 200)

    def test_host_header_must_be_loopback(self):
        response = self.raw_get("/healthz", headers={"Host": "example.invalid"})
        self.assertEqual(response["status"], 403)
        self.assertEqual(json.loads(response["body"])["error"], "host")

    def test_cross_origin_post_is_forbidden(self):
        request = urllib.request.Request(
            self.base + "/api/refresh/start",
            data=b"",
            headers={
                "Content-Type": "application/json",
                "Origin": "http://example.invalid",
                "X-SituationBoard-Token": "test-token",
            },
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 403)

    def test_same_host_other_port_origin_is_forbidden(self):
        request = urllib.request.Request(
            self.base + "/api/refresh/start",
            data=b"",
            headers={
                "Content-Type": "application/json",
                "Origin": "http://127.0.0.1:1",
                "X-SituationBoard-Token": "test-token",
            },
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 403)

    def test_shutdown_accepts_token_and_stops_server(self):
        response = self.raw_post(
            "/api/shutdown", headers={"X-SituationBoard-Token": "test-token"}
        )
        self.assertEqual(response["status"], 202)
        self.assertEqual(json.loads(response["body"]), {"ok": True})
        self.thread.join(timeout=2)
        self.assertFalse(self.thread.is_alive())

    def test_shutdown_requires_token(self):
        response = self.raw_post("/api/shutdown")
        self.assertEqual(response["status"], 401)
        self.assertEqual(json.loads(response["body"])["error"], "unauthorized")

    def test_shutdown_rejects_cross_origin(self):
        response = self.raw_post(
            "/api/shutdown",
            headers={
                "X-SituationBoard-Token": "test-token",
                "Origin": "http://example.invalid",
            },
        )
        self.assertEqual(response["status"], 403)
        self.assertEqual(json.loads(response["body"])["error"], "origin")

    def test_shutdown_unknown_path_is_404(self):
        response = self.raw_post(
            "/api/not-found", headers={"X-SituationBoard-Token": "test-token"}
        )
        self.assertEqual(response["status"], 404)

    def test_heartbeat_accepts_token_and_client_id(self):
        status, body = self.post_json("/api/heartbeat", {"id": "window-a"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"ok": True})
        self.assertEqual(self.heartbeat_touches, ["window-a"])

    def test_heartbeat_handler_binding_passes_only_client_id(self):
        # serve() と同じ組み立てで、self が余分に付かないことを確かめる。
        touches: list[str] = []
        leaves: list[str] = []
        handler = server._handler_type(
            server.Handler,
            state=None,
            web_dir=Path(server.__file__).resolve().parent / "web",
            auth_token="test-token",
            shutdown_event=threading.Event(),
            heartbeat_touch=touches.append,
            heartbeat_leave=leaves.append,
        )
        instance = handler.__new__(handler)
        instance.heartbeat_touch("window-a")
        instance.heartbeat_leave("window-a")
        self.assertEqual(touches, ["window-a"])
        self.assertEqual(leaves, ["window-a"])

    def test_heartbeat_requires_token(self):
        response = self.raw_post("/api/heartbeat")
        self.assertEqual(response["status"], 401)
        self.assertEqual(json.loads(response["body"])["error"], "unauthorized")

    def test_leave_accepts_token_and_client_id(self):
        status, body = self.post_json("/api/leave", {"id": "window-a"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"ok": True})
        self.assertEqual(self.heartbeat_leaves, ["window-a"])

    def test_shutdown_get_is_not_accepted(self):
        response = self.raw_get(
            "/api/shutdown", headers={"X-SituationBoard-Token": "test-token"}
        )
        self.assertNotEqual(response["status"], 202)

    def test_security_headers(self):
        response = self.raw_get("/healthz")
        headers = {name.lower(): value for name, value in response["headers"].items()}
        self.assertIn("default-src 'self'", headers["content-security-policy"])
        self.assertIn("frame-ancestors 'none'", headers["content-security-policy"])
        self.assertEqual(headers["referrer-policy"], "no-referrer")
        self.assertEqual(headers["x-frame-options"], "DENY")

    def test_doctor_airgap_details_keep_failed_check(self):
        result = {
            "checks": [
                {"id": "outlook", "status": "nogo", "detail": "timeout", "error_code": "outlook_timeout"},
                {"id": "admin", "status": "go", "detail": "ok"},
            ]
        }
        details = server._doctor_airgap_details(result)
        self.assertEqual(
            details["failed"],
            [{"id": "outlook", "status": "nogo", "reason": "outlook_timeout"}],
        )
        self.assertEqual(details["checks"]["permissions"], {"status": "go", "reason": None})
        self.assertNotIn("detail", json.dumps(details, ensure_ascii=False))

    def test_serve_rejects_non_loopback_bind(self):
        config = dict(self.config)
        config["app"] = dict(self.config["app"])
        config["app"]["bind"] = "0.0.0.0"
        with self.assertRaises(SystemExit) as caught:
            server.serve(config, port=0, open_browser=False)
        self.assertIn("127.0.0.1", str(caught.exception))

    def test_token_is_not_in_view_or_data_js(self):
        _, body = self.get("/data.js")
        self.assertNotIn("test-token", body)
        self.assertNotIn("test-token", json.dumps(self.state.view_for(), ensure_ascii=False))

    def test_data_js_has_schema_and_meta(self):
        status, body = self.get("/data.js")
        self.assertEqual(status, 200)
        self.assertIn("window.SB_DATA", body)
        self.assertIn('"schema_version":20', body)
        self.assertIn('"schedule"', body)
        self.assertIn("window.SB_META", body)

    def test_data_js_marks_changes_seen(self):
        self.get("/data.js")
        self.assertTrue((Path(self.tmp.name) / "changes-baseline.json").is_file())

        # この起動中は比較基準を変えない。自動整理が走ってもゲージは 0 に戻らない。
        view = self.state.refresh("manual", skip_ai=True)
        self.assertGreater(view["counts"]["new"], 0)

        # 次の起動では、今回の最後の表示を基準にするので新着は 0 になる。
        next_state = server.ViewState(self.config, force_dummy=True)
        self.assertEqual(next_state.view["counts"]["new"], 0)
        self.assertEqual(next_state.view["counts"]["updated"], 0)

    def test_airgap_view_records_mail_and_ai_without_paths(self):
        config = {"_meta": {"config_path": str(Path(self.tmp.name) / "site" / "config.json")}}
        view = {
            "meta": {
                "source": "dummy",
                "metrics": {"ai": {"enabled": True, "calls": 2, "success": 2, "failure": 0}},
            },
            "counts": {"folders": 1},
            "threads": [{"id": "a"}],
            "sources": [{"name": "mail", "status": "go", "error_code": None}],
            "as_of": "2026-12-02T00:00:00+09:00",
        }
        server._record_airgap_view(config, view)
        latest = json.loads((Path(self.tmp.name) / "logs" / "airgap-latest.json").read_text(encoding="utf-8"))
        self.assertEqual(latest["last_mail"]["result"], "ok")
        self.assertEqual(latest["last_mail"]["details"]["item_count"], 1)
        self.assertEqual(latest["last_ai"]["result"], "ok")
        self.assertTrue(latest["checks"]["mail_ok"])
        self.assertTrue(latest["checks"]["ai_ok"])
        self.assertNotIn(str(self.tmp.name), json.dumps(latest, ensure_ascii=False))

    def test_airgap_view_counts_messages_and_summarizes_audit(self):
        config = {"_meta": {"config_path": str(Path(self.tmp.name) / "site" / "config.json")}}
        raw_path = "C:\\fixture\\mail-roots\\alpha"
        folder_name = "受信箱の実名"
        view = {
            "meta": {"source": "outlook", "metrics": {"ai": {"enabled": False}}},
            "counts": {"folders": 2},
            "threads": [
                {"id": "a", "message_count": 3},
                {"id": "b", "message_count": 1},
            ],
            "sources": [
                {
                    "name": "mail",
                    "status": "go",
                    "error_code": None,
                    "audit": {
                        "window_days": 7,
                        "folders": [
                            {"role": "inbox", "name": folder_name, "path": raw_path, "kept": 5},
                            {
                                "role": "sent",
                                "name": "送信済みの実名",
                                "path": raw_path + "\\sent",
                                "kept": 2,
                            },
                        ],
                        "totals": {
                            "total": 12,
                            "restricted": 3,
                            "window_out": 4,
                            "scanned": 8,
                            "kept": 7,
                            "cap_hit": False,
                            "duplicates": 0,
                        },
                    },
                }
            ],
            "as_of": "2026-12-02T00:00:00+09:00",
        }
        server._record_airgap_view(config, view)
        logs = Path(self.tmp.name) / "logs"
        latest_text = (logs / "airgap-latest.json").read_text(encoding="utf-8")
        history_text = (logs / "airgap-history.jsonl").read_text(encoding="utf-8")
        details = json.loads(latest_text)["last_mail"]["details"]
        self.assertEqual(details["thread_count"], 2)
        self.assertEqual(details["item_count"], 4)
        self.assertEqual(details["message_count"], 4)
        self.assertEqual(details["audit"]["window_days"], 7)
        self.assertEqual(details["audit"]["folder_count"], 2)
        totals = details["audit"]["totals"]
        self.assertEqual(totals["total"], 12)
        self.assertEqual(totals["kept"], 7)
        self.assertEqual(totals["duplicates"], 0)
        self.assertNotIn("path", totals)
        latest_flat = json.dumps(json.loads(latest_text), ensure_ascii=False)
        for text in (latest_flat, history_text):
            self.assertNotIn(folder_name, text)
            self.assertNotIn("mail-roots", text)

    def test_api_settings_returns_categories_and_workday(self):
        status, body = self.get("/api/settings")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual([item["id"] for item in data["categories"]], ["act", "wait", "read", "unknown"])
        self.assertEqual(data["workday"]["start"], "09:00")
        self.assertEqual(len(data["effort_models"]), 4)

    def test_api_view(self):
        status, body = self.get("/api/view")
        self.assertEqual(status, 200)
        view = json.loads(body)
        self.assertEqual(view["counts"]["threads"], 30)
        self.assertTrue(view["weekly"]["bullets"])
        self.assertEqual(view["meta"]["display"]["days"], 7)

    def test_set_address_alias_writes_only_user_config(self):
        path = Path(self.tmp.name) / "site" / "config.json"
        self.config.setdefault("_meta", {})["user_config_path"] = str(path)
        with mock.patch.object(
            self.state, "_manual_rebuild", lambda days: self.state.view
        ):
            result = self.state.set_address_alias(
                "alias@example.invalid", "customer@example.invalid", days=30
            )
        self.assertTrue(result["ok"])
        self.assertEqual(
            self.config["identity"]["address_aliases"],
            {"alias@example.invalid": "customer@example.invalid"},
        )
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(
            saved["identity"]["address_aliases"],
            {"alias@example.invalid": "customer@example.invalid"},
        )

    def test_manual_split_merge_and_undo(self):
        threads = [
            item for item in self.state.view.get("threads") or []
            if isinstance(item, dict)
        ]
        self.assertTrue(threads)
        source = threads[0]
        source.setdefault("messages", []).append({"id": "mail:synthetic-split"})
        message_id = "mail:synthetic-split"
        with mock.patch.object(self.state, "_manual_rebuild", lambda days: None):
            status, body = self.post_json(
                "/api/thread/split",
                {"thread_id": source["id"], "message_ids": [message_id], "days": 30},
            )
            self.assertEqual(status, 200)
            split = json.loads(body)
            self.assertTrue(split["ok"])
            new_id = split["thread_id"]
            self.assertTrue(new_id.startswith("mail:thread:"))
            self.assertNotEqual(new_id, source["id"])

            self.state.view["threads"].append({
                "id": new_id,
                "subject": "分割したスレッド",
                "messages": [{"id": message_id}],
            })
            status, body = self.post_json(
                "/api/thread/merge",
                {"source_id": new_id, "target_id": source["id"], "days": 30},
            )
            self.assertEqual(status, 200)
            merged = json.loads(body)
            self.assertTrue(merged["ok"])
            self.assertTrue(merged["undo"])

            status, body = self.post_json("/api/thread/undo", {"days": 30})
            self.assertEqual(status, 200)
            undone = json.loads(body)
            self.assertTrue(undone["ok"])

    def test_api_view_filters_by_days(self):
        status, body = self.get("/api/view?days=1")
        self.assertEqual(status, 200)
        view = json.loads(body)
        self.assertEqual(view["meta"]["display"]["days"], 1)
        self.assertLessEqual(view["counts"]["threads"], 30)
        self.assertEqual(view["counts"]["threads"], len(view["threads"]))
        status, body = self.get("/api/view?days=999")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["meta"]["display"]["days"], 90)

    def test_triage_hide_and_restore(self):
        _, body = self.get("/api/view")
        view = json.loads(body)
        self.assertTrue(view["cases"])
        case_id = view["cases"][0]["id"]
        status, body = self.post_json(
            "/api/triage/case", {"case_id": case_id, "status": "done", "days": 1}
        )
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertTrue(result["ok"])
        self.assertEqual(result["view"]["meta"]["display"]["days"], 1)
        self.assertIn("threads", result["view"]["hidden"])
        _, body = self.get("/api/view")
        hidden = json.loads(body)
        self.assertGreaterEqual(hidden["hidden"]["count"], 1)
        status, body = self.post_json("/api/triage/restore", {"case_id": case_id})
        self.assertEqual(status, 200)
        _, body = self.get("/api/view")
        restored = json.loads(body)
        self.assertFalse(any(c["id"] == case_id for c in restored["hidden"]["cases"]))
        self.post_json("/api/triage/case", {"case_id": case_id, "status": "done"})
        status, body = self.post_json("/api/triage/restore-all", {})
        self.assertEqual(status, 200)
        _, body = self.get("/api/view")
        self.assertEqual(json.loads(body)["hidden"]["count"], 0)

    def test_bulk_thread_done_and_undo_persona_p1_p3(self):
        """S26 の一括完了と S27 の取り消しを、API の往復で固定する。"""
        _, body = self.get("/api/view")
        view = json.loads(body)
        ids = [t["id"] for t in view["threads"] if not t.get("hidden")][:2]
        self.assertEqual(len(ids), 2)
        status, body = self.post_json(
            "/api/triage/threads", {"thread_ids": ids, "status": "done"}
        )
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertEqual(result["applied"], 2)
        self.assertTrue(result["undo_token"])
        self.assertEqual(result["skipped"]["already_done"], 0)

        status, body = self.post_json(
            "/api/triage/threads/undo", {"token": result["undo_token"]}
        )
        self.assertEqual(status, 200)
        restored = json.loads(body)
        self.assertEqual(restored["restored"], 2)

        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post_json("/api/triage/threads/undo", {"token": result["undo_token"]})
        self.assertEqual(caught.exception.code, 400)

    def test_bulk_completed_cases_counts_only_closed_cases(self):
        _, body = self.get("/api/view")
        view = json.loads(body)
        ids = [
            t["id"] for t in view["threads"]
            if not t.get("hidden") and "name:A案件" in (t.get("case_ids") or [])
        ]
        self.assertGreater(len(ids), 2)
        _, body = self.post_json(
            "/api/triage/threads", {"thread_ids": ids, "status": "done"}
        )
        result = json.loads(body)
        self.assertEqual(result["applied"], len(ids))
        self.assertGreaterEqual(result["completed_cases"], 1)

    def test_bulk_undo_expires_and_does_not_survive_restart(self):
        _, body = self.get("/api/view")
        view = json.loads(body)
        ids = [t["id"] for t in view["threads"] if not t.get("hidden")][:2]
        _, body = self.post_json(
            "/api/triage/threads", {"thread_ids": ids, "status": "done"}
        )
        token = json.loads(body)["undo_token"]
        self.state._triage_bulk_undo["expires"] = 0
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post_json("/api/triage/threads/undo", {"token": token})
        self.assertEqual(caught.exception.code, 400)

        _, body = self.get("/api/view")
        remaining = [t["id"] for t in json.loads(body)["threads"] if not t.get("hidden")][:1]
        _, body = self.post_json(
            "/api/triage/threads", {"thread_ids": remaining, "status": "done"}
        )
        token = json.loads(body)["undo_token"]
        self.state._triage_bulk_undo = None
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post_json("/api/triage/threads/undo", {"token": token})
        self.assertEqual(caught.exception.code, 400)

    def test_bulk_thread_done_skips_already_done_and_rejects_bad_input(self):
        _, body = self.get("/api/view")
        view = json.loads(body)
        thread_id = next(t["id"] for t in view["threads"] if not t.get("hidden"))
        status, body = self.post_json(
            "/api/triage/threads", {"thread_ids": [thread_id], "status": "done"}
        )
        self.assertEqual(status, 200)
        status, body = self.post_json(
            "/api/triage/threads", {"thread_ids": [thread_id], "status": "done"}
        )
        self.assertEqual(status, 200)
        again = json.loads(body)
        self.assertEqual(again["applied"], 0)
        self.assertEqual(again["skipped"]["already_done"], 1)

        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post_json(
                "/api/triage/threads", {"thread_ids": ["x"] * 201, "status": "done"}
            )
        self.assertEqual(caught.exception.code, 400)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post_json(
                "/api/triage/threads", {"thread_ids": [thread_id], "status": "spam"}
            )
        self.assertEqual(caught.exception.code, 400)

    def test_thread_done_hides_only_one_and_restores(self):
        _, body = self.get("/api/view")
        view = json.loads(body)
        item = view["threads"][0]
        status, body = self.post_json(
            "/api/triage/thread", {"thread_id": item["id"], "status": "done", "days": 7}
        )
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertTrue(result["ok"])
        self.assertTrue(any(
            t.get("thread_id") == item["id"] for t in result["view"]["hidden"]["threads"]
        ))
        self.assertFalse(any(t.get("id") == item["id"] for t in result["view"]["threads"]))
        status, body = self.post_json(
            "/api/triage/thread", {"thread_id": item["id"], "status": "active", "days": 7}
        )
        self.assertEqual(status, 200)
        restored = json.loads(body)["view"]
        self.assertTrue(any(t.get("id") == item["id"] for t in restored["threads"]))

    def test_triage_does_not_wait_for_slow_build(self):
        started = threading.Event()
        release = threading.Event()

        def slow_build(*args, **kwargs):
            started.set()
            release.wait(3)
            return self.state.view

        thread_id = self.state.view["threads"][0]["id"]
        with mock.patch.object(server, "build_view", side_effect=slow_build):
            worker = threading.Thread(target=lambda: self.state.refresh("slow"), daemon=True)
            worker.start()
            self.assertTrue(started.wait(1))
            before = time.monotonic()
            result = self.state.set_thread_status(thread_id, "done")
            elapsed = time.monotonic() - before
            release.set()
            worker.join(timeout=3)
        self.assertLess(elapsed, 1.0)
        self.assertTrue(result["ok"])
        self.assertGreaterEqual(result["view"]["hidden"]["count"], 1)
        self.assertNotIn(thread_id, [t["id"] for t in result["view"]["threads"]])

    def test_lock_wait_is_exposed_and_logged(self):
        held = threading.Event()
        release = threading.Event()

        def wait_for_view():
            held.set()
            self.state.view_for(7)
            release.set()

        self.state.lock.acquire()
        worker = threading.Thread(target=wait_for_view, daemon=True)
        worker.start()
        self.assertTrue(held.wait(1))
        time.sleep(1.05)
        self.state.lock.release()
        self.assertTrue(release.wait(2))
        self.assertGreaterEqual(self.state.lock_stats["state_max_wait_ms"], 1000)
        status, body = self.get("/api/refresh/status")
        self.assertEqual(status, 200)
        self.assertIn("\"locks\"", body)
        events = logs_dir(self.config) / "events.jsonl"
        self.assertTrue(events.is_file())
        self.assertIn('"lock_wait"', events.read_text(encoding="utf-8"))

    def test_lock_display_is_per_run(self):
        self.state.lock_stats["state_max_wait_ms"] = 4321
        self.state.run_lock_stats["state_max_wait_ms"] = 4321
        with mock.patch.object(server, "build_view", return_value=self.state.view):
            self.state.refresh("test")
        # 累積は調査用に残し、画面向けは今回の実行ぶんに戻す。
        self.assertGreaterEqual(self.state.lock_stats["state_max_wait_ms"], 4321)
        self.assertLess(self.state.lock_status()["state_max_wait_ms"], 1000)

    def test_sender_rule_sets_partner(self):
        _, body = self.get("/api/view")
        view = json.loads(body)
        item = next(t for t in view["threads"] if t.get("sender_email"))
        status, body = self.post_json(
            "/api/sender-rule", {"thread_id": item["id"], "kind": "partner"}
        )
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["ok"])
        _, body = self.get("/api/view")
        updated = json.loads(body)
        same = next(t for t in updated["threads"] if t["id"] == item["id"])
        self.assertEqual(same["counterpart"], "partner")
        self.assertEqual(same["counterpart_rule"], "partner")
        self.post_json(
            "/api/sender-rule", {"thread_id": item["id"], "kind": "clear"}
        )

    def test_effort_override_saves_and_resets(self):
        _, body = self.get("/api/view")
        view = json.loads(body)
        item = next(t for t in view["threads"] if t.get("id"))
        before_minutes = item.get("effort_minutes")
        before_source = item.get("effort_source")
        status, body = self.post_json(
            "/api/effort",
            {"thread_id": item["id"], "model_id": "consult", "days": 7},
        )
        self.assertEqual(status, 200)
        result = json.loads(body)
        updated = next(t for t in result["view"]["threads"] if t["id"] == item["id"])
        self.assertEqual(updated["effort_minutes"], 60)
        self.assertEqual(updated["effort_model"], "consult")
        self.assertEqual(updated["effort_model_label"], "相談・調整")
        self.assertEqual(updated["effort_source"], "manual")
        self.assertEqual(result["view"]["meta"]["display"]["days"], 7)

        stored = (Path(self.tmp.name) / "triage.sqlite3")
        conn = sqlite3.connect(stored)
        try:
            count = conn.execute(
                "select count(*) from triage_effort where thread_id = ?", (item["id"],)
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(count, 1)

        status, body = self.post_json(
            "/api/effort", {"thread_id": item["id"], "reset": True}
        )
        self.assertEqual(status, 200)
        reset = next(
            t for t in json.loads(body)["view"]["threads"] if t["id"] == item["id"]
        )
        self.assertEqual(reset["effort_minutes"], before_minutes)
        self.assertEqual(reset["effort_source"], before_source)
        conn = sqlite3.connect(stored)
        try:
            count = conn.execute(
                "select count(*) from triage_effort where thread_id = ?", (item["id"],)
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(count, 0)

    def test_effort_rejects_bad_minutes(self):
        _, body = self.get("/api/view")
        thread_id = json.loads(body)["threads"][0]["id"]
        request = urllib.request.Request(
            self.base + "/api/effort",
            data=json.dumps({"thread_id": thread_id, "minutes": 4}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-SituationBoard-Token": "test-token",
            },
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 400)

    def test_sender_rule_rejects_internal_spam(self):
        _, body = self.get("/api/view")
        view = json.loads(body)
        item = next(t for t in view["threads"] if t.get("counterpart") in {"team", "internal"} and t.get("sender_email"))
        request = urllib.request.Request(
            self.base + "/api/sender-rule",
            data=json.dumps({"thread_id": item["id"], "kind": "spam"}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-SituationBoard-Token": "test-token",
            },
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 400)

    def test_client_error_is_logged(self):
        status, body = self.post_json("/api/client-error", {
            "message": "Uncaught TypeError",
            "source": "http://127.0.0.1:8765/app.js",
            "line": 12,
            "column": 3,
        })
        self.assertEqual(status, 200)
        self.assertIn('"ok": true', body)
        events = logs_dir(self.config) / "events.jsonl"
        self.assertIn('"event":"client_error"', events.read_text(encoding="utf-8"))

    def test_client_info_is_logged(self):
        status, body = self.post_json("/api/client-info", {
            "user_agent": "test-browser",
            "fetch": False,
            "promise": False,
            "url_search_params": False,
            "reduced_motion": True,
            "animations_enabled": True,
        })
        self.assertEqual(status, 200)
        self.assertIn('"ok": true', body)
        events = logs_dir(self.config) / "events.jsonl"
        text = events.read_text(encoding="utf-8")
        self.assertIn('"event":"browser"', text)
        self.assertIn('"reduced_motion":true', text)
        self.assertIn('"animations_enabled":true', text)

    def test_organize_settings_use_spacing_defaults(self):
        settings = self.state._organize_settings()
        self.assertEqual(settings["summary"], 1800)
        self.assertEqual(settings["jitter"], 60)

    def test_organizer_loop_repeats_after_timeout(self):
        calls = []

        def tick(settings, summaries, progress):
            calls.append((summaries, time.monotonic()))
            return True

        self.state.view.setdefault("meta", {})["organized"] = {"partial": False}
        settings = {"enabled": True, "days": 7, "summary": 1000, "diff": 0.05, "interval": 0.05}
        self.state.organize_stop.clear()
        with mock.patch.object(self.state, "_organize_tick", side_effect=tick), \
                mock.patch.object(self.state, "_organize_settings", return_value=settings):
            worker = threading.Thread(
                target=self.state._organizer_loop, args=(settings, None), daemon=True
            )
            worker.start()
            time.sleep(0.22)
            self.state.organize_stop.set()
            self.state.organize_wake.set()
            worker.join(timeout=2)
        self.assertGreaterEqual(len(calls), 2)
        self.assertFalse(worker.is_alive())

    def test_refresh(self):
        status, body = self.post("/api/refresh")
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertTrue(result["ok"])

    def test_refresh_progress_endpoints(self):
        status, body = self.get("/api/refresh/status")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["status"], "idle")

        status, body = self.post("/api/refresh/start")
        self.assertEqual(status, 202)
        started = json.loads(body)
        self.assertTrue(started["ok"])
        self.assertGreater(started["job_id"], 0)

        final = None
        for _ in range(80):
            _, body = self.get("/api/refresh/status")
            final = json.loads(body)
            if final["status"] != "running":
                break
            time.sleep(0.05)
        self.assertEqual(final["status"], "done")
        self.assertEqual(final["job_id"], started["job_id"])
        self.assertTrue(final["manual"])
        self.assertEqual(final["reason"], "refresh")
        self.assertTrue(final["generated_at"])
        self.assertEqual(final["display"], "compact")
        self.assertTrue(any(step["status"] == "done" for step in final["steps"]))
        self.assertTrue(any(step["status"] == "skip" for step in final["steps"]))
        events = (logs_dir(self.config) / "events.jsonl").read_text(encoding="utf-8")
        # 次の回収で、手動か自動か、どのジョブが始まり終わったかを追えるようにする。
        self.assertIn('"event":"refresh_start"', events)
        self.assertIn('"manual":true', events)
        self.assertIn('"display":"compact"', events)

    def test_logs_bundle(self):
        status, body = self.post("/api/logs/bundle")
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertTrue(result["ok"])
        self.assertTrue(Path(result["path"]).is_file())

    def test_first_run_endpoint(self):
        status, body = self.get("/api/first-run")
        self.assertEqual(status, 200)
        self.assertIsInstance(json.loads(body), dict)

    def test_ai_calibration_endpoints(self):
        status, body = self.get("/api/ai/calibration")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["status"], "idle")
        self.assertTrue(data["steps"])

        status, body = self.post("/api/ai/calibration/start")
        self.assertEqual(status, 202)
        self.assertTrue(json.loads(body)["ok"])

        final = None
        for _ in range(40):
            _, body = self.get("/api/ai/calibration")
            final = json.loads(body)
            if final["status"] != "running":
                break
            time.sleep(0.05)
        self.assertEqual(final["status"], "done")

        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post("/api/ai/calibration/apply")
        self.assertEqual(caught.exception.code, 400)
        body = caught.exception.read().decode("utf-8")
        self.assertEqual(json.loads(body)["error"], "no_suggestions")

    def test_reset_display_requires_confirmation(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post_json("/api/settings/reset-display", {})
        self.assertEqual(caught.exception.code, 400)
        body = caught.exception.read().decode("utf-8")
        self.assertEqual(json.loads(body)["error"], "confirm_required")

    def test_reset_display_moves_files_and_starts_refresh(self):
        data = Path(self.tmp.name)
        (data / "view.json").write_text("{}", encoding="utf-8")
        (data / "ai-cache.json").write_text("{}", encoding="utf-8")
        with mock.patch.object(self.state, "start_refresh", return_value=7):
            status, body = self.post_json(
                "/api/settings/reset-display", {"confirm": True}
            )
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertTrue(result["ok"])
        self.assertTrue(result["folder"].startswith("reset-"))
        self.assertEqual(sorted(result["moved"]), ["ai-cache.json", "view.json"])
        self.assertTrue(result["refresh_started"])

    def test_tracker_account_fetch_returns_login_without_logging_it(self):
        with mock.patch.object(
            server.tracker_identity, "fetch_redmine_username", return_value="my-login"
        ), mock.patch.object(self.state.events, "event") as event:
            status, body = self.post_json(
                "/api/settings/tracker-account", {"tool": "redmine"}
            )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"ok": True, "login": "my-login"})
        self.assertNotIn("my-login", repr(event.call_args))

    def test_tracker_account_fetch_rejects_unknown_tool(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post_json("/api/settings/tracker-account", {"tool": "other"})
        self.assertEqual(caught.exception.code, 400)
        body = caught.exception.read().decode("utf-8")
        self.assertEqual(json.loads(body)["error"], "unsupported_tool")

    def test_account_detection_rejects_dummy_data(self):
        with mock.patch.object(server, "is_windows", return_value=True):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                self.post("/api/settings/account")
        self.assertEqual(caught.exception.code, 400)
        body = caught.exception.read().decode("utf-8")
        self.assertEqual(json.loads(body)["error"], "dummy_data")

    def test_open_mail_is_unsupported_on_linux(self):
        if sys.platform.startswith("win"):
            self.skipTest("Windows 実機では COM の確認を行う")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post("/api/open-mail")
        self.assertEqual(caught.exception.code, 501)

    def test_script_json_escapes_closing_tag(self):
        raw = server._script_json({"x": "</script>"})
        self.assertNotIn("</script>", raw)
        self.assertIn("<\\/script>", raw)

    def test_organizer_wait_backs_off_when_nothing_progresses(self):
        settings = {"interval": 60, "diff": 300, "summary": 600}
        self.assertEqual(
            server.organizer_wait(settings, backlog=False, stagnant=0, summary_age=650.0), 30
        )
        self.assertEqual(
            server.organizer_wait(settings, backlog=True, stagnant=0, summary_age=0.0), 60
        )
        self.assertEqual(
            server.organizer_wait(settings, backlog=True, stagnant=1, summary_age=0.0), 120
        )
        self.assertEqual(
            server.organizer_wait(settings, backlog=True, stagnant=5, summary_age=0.0), 1800
        )
        self.assertEqual(
            server.organizer_wait(settings, backlog=False, stagnant=0, summary_age=100.0), 300
        )

    def test_tune_status_reports_auto_job_and_learned_values(self):
        self.state.tune.update(status="done", auto=True)
        status = self.state.tune_status()
        self.assertTrue(status["auto"])
        self.assertIn("items_ok", status["learned"])
        self.assertEqual(status["learned"]["items_ok"], 0)
        self.assertIsNone(status["learned"]["updated_at"])


if __name__ == "__main__":
    unittest.main()
