"""「Outlook で開く」の失敗分類と、ログのプライバシーを確かめる。

Windows の COM は使わない。偽のワーカーと偽の COM で決定的に回す。
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import outlook_worker, server  # noqa: E402
from situation_board.logging_util import close_logs, logs_dir, usage  # noqa: E402

APP = ROOT / "src" / "situation_board" / "web" / "app.js"


class FakeComError(Exception):
    def __init__(self, hresult, text="com failure"):
        super().__init__(text)
        self.hresult = hresult


class FakeCom:
    def CoUninitialize(self):
        return None


class FakeFolder:
    def __init__(self, entry_id):
        self.EntryID = entry_id


class FakeParent:
    def __init__(self, entry_id="folder-inbox"):
        self.EntryID = entry_id
        self.StoreID = "STORE-SECRET"


class FakeItem:
    MessageClass = "IPM.Note"

    def __init__(self, display_error=None, message_class="IPM.Note", parent_entry="folder-inbox"):
        self.display_error = display_error
        self.displayed = False
        self.MessageClass = message_class
        self.Parent = FakeParent(parent_entry)

    def Display(self):
        if self.display_error is not None:
            raise self.display_error
        self.displayed = True


class FakeNamespace:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def GetItemFromID(self, entry_id, store_id=None):
        self.calls.append((entry_id, store_id))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def GetDefaultFolder(self, folder_id):
        return FakeFolder("folder-inbox" if folder_id == 6 else "folder-other")


class FakeApp:
    def __init__(self, namespace):
        self.namespace = namespace

    def GetNamespace(self, _name):
        return self.namespace


class OpenMailWorkerTest(unittest.TestCase):
    def run_worker(self, namespace, *, outlook_error=None):
        with mock.patch.object(
            outlook_worker, "_outlook", return_value=(FakeCom(), FakeApp(namespace))
        ) if outlook_error is None else mock.patch.object(
            outlook_worker, "_outlook", side_effect=outlook_error
        ):
            return outlook_worker._open_mail(
                {"entry_id": "ENTRY-SECRET", "store_id": "STORE-SECRET"}
            )

    def test_success_does_not_return_raw_ids(self):
        item = FakeItem()
        namespace = FakeNamespace([item])
        result = self.run_worker(namespace)
        self.assertTrue(result["ok"])
        self.assertEqual(namespace.calls, [("ENTRY-SECRET", "STORE-SECRET")])
        self.assertTrue(item.displayed)
        self.assertEqual(result["message_class"], "note")
        self.assertEqual(result["folder"], "inbox")
        self.assertEqual(len(result["attempts"]), 2)
        self.assertTrue(result["attempts"][0]["has_store_id"])
        self.assertEqual(result["attempts"][1]["stage"], "display")
        text = json.dumps(result, ensure_ascii=False)
        self.assertNotIn("ENTRY-SECRET", text)
        self.assertNotIn("STORE-SECRET", text)

    def test_store_id_retry_succeeds_and_marks_store_mismatch(self):
        item = FakeItem()
        namespace = FakeNamespace([FakeComError(0x80070057), item])
        result = self.run_worker(namespace)
        self.assertTrue(result["ok"])
        self.assertTrue(result["recovered"])
        self.assertEqual(
            namespace.calls,
            [("ENTRY-SECRET", "STORE-SECRET"), ("ENTRY-SECRET", None)],
        )
        attempts = result["attempts"]
        self.assertEqual(len(attempts), 3)
        self.assertEqual(attempts[0]["error"], "store_mismatch")
        self.assertTrue(attempts[0]["recovered"])
        self.assertFalse(attempts[1]["recovered"])
        self.assertEqual(attempts[-1]["stage"], "display")

    def test_both_attempts_fail_as_item_not_found(self):
        namespace = FakeNamespace(
            [FakeComError(0x8004010F), FakeComError(0x8004010F)]
        )
        result = self.run_worker(namespace)
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "item_not_found")
        self.assertEqual(result["subreason"], "deleted_or_moved")
        self.assertEqual(len(result["attempts"]), 2)
        self.assertEqual(result["attempts"][0]["error"], "item_not_found")
        self.assertEqual(result["attempts"][1]["error"], "item_not_found")

    def test_outlook_not_running(self):
        namespace = FakeNamespace([])
        result = self.run_worker(namespace, outlook_error=RuntimeError("outlook_not_running"))
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "outlook_not_running")
        self.assertEqual(result["attempts"][0]["stage"], "outlook")

    def test_display_denied(self):
        item = FakeItem(display_error=FakeComError(0x80070005))
        result = self.run_worker(FakeNamespace([item]))
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "display_denied")
        self.assertEqual(result["attempts"][-1]["stage"], "display")
        self.assertEqual(result["attempts"][-1]["com_hresult"], "0x80070005")

    def test_com_denied_during_resolve_is_com_error(self):
        namespace = FakeNamespace([FakeComError(0x80070005), FakeComError(0x80070005)])
        result = self.run_worker(namespace)
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "com_error")

    def test_generic_com_failure_is_com_error(self):
        namespace = FakeNamespace([FakeComError(0x80004005), FakeComError(0x80004005)])
        result = self.run_worker(namespace)
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "com_error")
        self.assertNotIn("subreason", result)

    def test_custom_message_class_is_normalized(self):
        item = FakeItem(message_class="IPM.CustomForm.CompanySecret")
        result = self.run_worker(FakeNamespace([item]))
        self.assertTrue(result["ok"])
        self.assertEqual(result["message_class"], "other")
        self.assertNotIn("CompanySecret", json.dumps(result, ensure_ascii=False))


class OpenMailServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = {
            "app": {"data_dir": self.tmp.name},
            "logging": {"dir": str(Path(self.tmp.name) / "logs")},
        }
        self.state = SimpleNamespace(force_dummy=False, config=self.config)
        handler = type(
            "QuietHandler",
            (server.Handler,),
            {
                "state": self.state,
                "web_dir": Path(server.__file__).resolve().parent / "web",
                "auth_token": "test-token",
                "log_message": lambda *args, **kwargs: None,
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
        close_logs()
        self.tmp.cleanup()

    def post(self, body, path="/api/open-mail"):
        request = urllib.request.Request(
            self.base + path,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-SituationBoard-Token": "test-token",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode("utf-8"))
            finally:
                exc.close()

    def completed(self, payload):
        return subprocess.CompletedProcess(
            args=[], returncode=0, stdout=json.dumps(payload), stderr=""
        )

    def test_success_keeps_ok_contract(self):
        with mock.patch.object(server, "is_windows", return_value=True), mock.patch.object(
            server.subprocess, "run", return_value=self.completed({"ok": True})
        ):
            status, body = self.post({"entry_id": "ENTRY-SECRET", "store_id": "STORE-SECRET"})
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertNotIn("ENTRY-SECRET", json.dumps(body))

    def test_worker_timeout(self):
        with mock.patch.object(server, "is_windows", return_value=True), mock.patch.object(
            server.subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(cmd="worker", timeout=20),
        ):
            status, body = self.post({"entry_id": "ENTRY-SECRET"})
        self.assertEqual(status, 502)
        self.assertEqual(body["error"], "worker_timeout")
        self.assertIn("Outlook", body["message"])
        event = self.last_event()
        self.assertEqual(event["reason"], "worker_timeout")
        self.assertEqual(event["timeout_seconds"], server.OPEN_MAIL_TIMEOUT_SECONDS)

    def test_worker_output_is_invalid_json(self):
        with mock.patch.object(server, "is_windows", return_value=True), mock.patch.object(
            server.subprocess,
            "run",
            return_value=subprocess.CompletedProcess(
                args=[], returncode=0, stdout="not json", stderr=""
            ),
        ):
            status, body = self.post({"entry_id": "ENTRY-SECRET"})
        self.assertEqual(status, 502)
        self.assertEqual(body["error"], "worker_output")

    def test_worker_start_failure(self):
        with mock.patch.object(server, "is_windows", return_value=True), mock.patch.object(
            server.subprocess, "run", side_effect=OSError("SECRET-PATH")
        ):
            status, body = self.post({"entry_id": "ENTRY-SECRET"})
        self.assertEqual(status, 502)
        self.assertEqual(body["error"], "worker_start")
        self.assertNotIn("SECRET-PATH", json.dumps(body))
        self.assertNotIn("SECRET-PATH", self.events_text())
        self.assertEqual(self.last_event()["exception"], "OSError")

    def test_worker_reason_codes_are_passed_through(self):
        for code in (
            "outlook_not_running",
            "item_not_found",
            "display_denied",
            "com_error",
        ):
            with self.subTest(code=code):
                with mock.patch.object(server, "is_windows", return_value=True), mock.patch.object(
                    server.subprocess,
                    "run",
                    return_value=self.completed({"ok": False, "error": code}),
                ):
                    status, body = self.post({"entry_id": "ENTRY-SECRET"})
                self.assertEqual(status, 502)
                self.assertEqual(body["error"], code)
                self.assertTrue(body["message"])

    def test_unknown_worker_reason_becomes_unknown(self):
        with mock.patch.object(server, "is_windows", return_value=True), mock.patch.object(
            server.subprocess,
            "run",
            return_value=self.completed({"ok": False, "error": "some_new_code"}),
        ):
            status, body = self.post({"entry_id": "ENTRY-SECRET"})
        self.assertEqual(status, 502)
        self.assertEqual(body["error"], "unknown")

    def test_display_failure_keeps_safe_metadata_in_log(self):
        display_failure = {
            "ok": False,
            "error": "display_denied",
            "attempts": [
                {
                    "stage": "item_resolve",
                    "has_store_id": True,
                    "ok": True,
                    "recovered": False,
                    "elapsed_ms": 4,
                },
                {
                    "stage": "display",
                    "has_store_id": False,
                    "ok": False,
                    "error": "display_denied",
                    "recovered": False,
                    "elapsed_ms": 7,
                    "com_hresult": "0x80070005",
                },
            ],
            "message_class": "note",
            "folder": "inbox",
        }
        with mock.patch.object(server, "is_windows", return_value=True), mock.patch.object(
            server.subprocess, "run", return_value=self.completed(display_failure)
        ):
            status, body = self.post({"entry_id": "ENTRY-SECRET"})
        self.assertEqual(status, 502)
        self.assertEqual(body["error"], "display_denied")
        event = self.last_event()
        self.assertEqual(event["reason"], "display_denied")
        self.assertEqual(event["message_class"], "note")
        self.assertEqual(event["folder"], "inbox")

    def test_dummy_data_and_bad_request(self):
        self.state.force_dummy = True
        with mock.patch.object(server, "is_windows", return_value=True):
            status, body = self.post({"entry_id": "ENTRY-SECRET"})
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "dummy_data")
        self.assertTrue(body["message"])

        self.state.force_dummy = False
        with mock.patch.object(server, "is_windows", return_value=True):
            status, body = self.post({})
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "bad_request")

    def test_log_has_hashes_and_no_raw_ids_or_detail(self):
        recovered = {
            "ok": True,
            "recovered": True,
            "attempts": [
                {
                    "stage": "item_resolve",
                    "has_store_id": True,
                    "ok": False,
                    "error": "store_mismatch",
                    "recovered": True,
                    "elapsed_ms": 3,
                    "com_hresult": "0x80070057",
                    "detail": "SECRET-DETAIL",
                },
                {
                    "stage": "item_resolve",
                    "has_store_id": False,
                    "ok": True,
                    "recovered": True,
                    "elapsed_ms": 1,
                },
            ],
            "message_class": "note",
            "folder": "inbox",
        }
        with mock.patch.object(server, "is_windows", return_value=True), mock.patch.object(
            server.subprocess, "run", return_value=self.completed(recovered)
        ):
            status, body = self.post(
                {
                    "entry_id": "ENTRY-SECRET",
                    "store_id": "STORE-SECRET",
                    "subject": "SECRET-SUBJECT",
                    "body": "SECRET-BODY",
                }
            )
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertNotIn("SECRET-SUBJECT", json.dumps(body))
        event = self.last_event()
        self.assertEqual(event["event"], "open_mail")
        self.assertTrue(event["ok"])
        self.assertTrue(event["recovered"])
        self.assertEqual(event["attempt_count"], 2)
        self.assertEqual(event["attempts"][0]["error"], "store_mismatch")
        self.assertEqual(event["attempts"][0]["com_hresult"], "0x80070057")
        self.assertTrue(event["has_entry_id"])
        self.assertTrue(event["has_store_id"])
        self.assertEqual(len(event["entry_hash"]), 12)
        self.assertEqual(len(event["store_hash"]), 12)
        self.assertIsNotNone(event["worker_elapsed_ms"])
        self.assertEqual(event["message_class"], "note")
        self.assertEqual(event["folder"], "inbox")
        text = self.events_text()
        self.assertNotIn("ENTRY-SECRET", text)
        self.assertNotIn("STORE-SECRET", text)
        self.assertNotIn("SECRET-SUBJECT", text)
        self.assertNotIn("SECRET-BODY", text)
        self.assertNotIn("SECRET-DETAIL", text)
        self.assertNotIn("detail", text)

    def last_event(self):
        lines = [line for line in self.events_text().splitlines() if line.strip()]
        return json.loads(lines[-1])

    def event_names(self):
        return [
            json.loads(line)["event"]
            for line in self.events_text().splitlines()
            if line.strip()
        ]

    def events_text(self):
        path = logs_dir(self.config) / "events.jsonl"
        return path.read_text(encoding="utf-8")

    def test_open_event_success_uses_open_mail_worker_and_logs_open_event(self):
        captured = {}

        def run_worker(args, **kwargs):
            captured["payload"] = json.loads(kwargs["input"])
            return self.completed({"ok": True})

        with mock.patch.object(server, "is_windows", return_value=True), mock.patch.object(
            server.subprocess, "run", side_effect=run_worker
        ):
            status, body = self.post(
                {"entry_id": "ENTRY-SECRET", "store_id": "STORE-SECRET"},
                "/api/open-event",
            )
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})
        self.assertEqual(captured["payload"]["mode"], "open_mail")
        self.assertEqual(captured["payload"]["entry_id"], "ENTRY-SECRET")
        event = self.last_event()
        self.assertEqual(event["event"], "open_event")
        self.assertTrue(event["ok"])
        self.assertNotIn("ENTRY-SECRET", self.events_text())
        self.assertNotIn("STORE-SECRET", self.events_text())
        self.assertEqual(usage(self.config)["open_event"], 1)
        self.assertNotIn("open_mail", usage(self.config))

    def test_open_event_dummy_non_windows_and_missing_entry_id(self):
        with mock.patch.object(server, "is_windows", return_value=False):
            status, body = self.post({"entry_id": "ENTRY-SECRET"}, "/api/open-event")
        self.assertEqual(status, 501)
        self.assertEqual(body["error"], "unsupported_platform")
        self.assertTrue(body["message"])

        self.state.force_dummy = True
        with mock.patch.object(server, "is_windows", return_value=True):
            status, body = self.post({"entry_id": "ENTRY-SECRET"}, "/api/open-event")
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "dummy_data")
        self.assertIn("予定", body["message"])

        self.state.force_dummy = False
        with mock.patch.object(server, "is_windows", return_value=True):
            status, body = self.post({}, "/api/open-event")
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "bad_request")

    def test_open_event_timeout_and_reason_mapping(self):
        with mock.patch.object(server, "is_windows", return_value=True), mock.patch.object(
            server.subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(cmd="worker", timeout=20),
        ):
            status, body = self.post({"entry_id": "ENTRY-SECRET"}, "/api/open-event")
        self.assertEqual(status, 502)
        self.assertEqual(body["error"], "worker_timeout")
        event = self.last_event()
        self.assertEqual(event["event"], "open_event")
        self.assertEqual(event["reason"], "worker_timeout")

        for code in (
            "outlook_not_running",
            "item_not_found",
            "display_denied",
            "com_error",
        ):
            with self.subTest(code=code):
                with mock.patch.object(
                    server, "is_windows", return_value=True
                ), mock.patch.object(
                    server.subprocess,
                    "run",
                    return_value=self.completed({"ok": False, "error": code}),
                ):
                    status, body = self.post(
                        {"entry_id": "ENTRY-SECRET"}, "/api/open-event"
                    )
                self.assertEqual(status, 502)
                self.assertEqual(body["error"], code)
                self.assertIn("予定", body["message"])
                self.assertEqual(self.last_event()["event"], "open_event")

    def test_open_event_log_has_no_raw_ids_or_content(self):
        with mock.patch.object(server, "is_windows", return_value=True), mock.patch.object(
            server.subprocess,
            "run",
            return_value=self.completed({"ok": True}),
        ):
            status, body = self.post(
                {
                    "entry_id": "ENTRY-SECRET",
                    "store_id": "STORE-SECRET",
                    "subject": "SECRET-SUBJECT",
                    "body": "SECRET-BODY",
                },
                "/api/open-event",
            )
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        event = self.last_event()
        self.assertEqual(event["event"], "open_event")
        self.assertEqual(len(event["entry_hash"]), 12)
        self.assertEqual(len(event["store_hash"]), 12)
        text = self.events_text()
        for secret in ("ENTRY-SECRET", "STORE-SECRET", "SECRET-SUBJECT", "SECRET-BODY"):
            self.assertNotIn(secret, text)
            self.assertNotIn(secret, json.dumps(body))


class OpenMailTextTest(unittest.TestCase):
    def test_every_reason_code_has_a_japanese_message(self):
        for code in server.OPEN_MAIL_REASONS:
            self.assertIn(code, server.OPEN_MAIL_MESSAGES)
            self.assertTrue(server.OPEN_MAIL_MESSAGES[code])

    def test_ui_mapping_covers_every_reason_code(self):
        text = APP.read_text(encoding="utf-8")
        match = re.search(r"var OPEN_MAIL_MESSAGES = \{(.*?)\n  \};", text, re.S)
        self.assertIsNotNone(match, "OPEN_MAIL_MESSAGES が見つからない")
        block = match.group(1)
        for code in server.OPEN_MAIL_REASONS:
            self.assertRegex(block, r"\b" + re.escape(code) + r"\s*:")
        self.assertIn("openMailMessage", text)
        self.assertEqual(text.count("window.SB_OPEN_MAIL ="), 1)
        self.assertIn("function openMailMessage(code, serverMessage)", text)
        self.assertIn("typeof serverMessage === 'string'", text)
        self.assertIn("typeof value.message === 'string'", text)
        self.assertIn("error.serverMessage = value.message", text)
        self.assertIn(
            "notice(openMailMessage(e && e.message, e && e.serverMessage))", text
        )
        self.assertIn(
            "return OPEN_MAIL_MESSAGES[code] || OPEN_MAIL_MESSAGES.unknown;", text
        )
        for raw in ("entry_id", "store_id", "EntryID", "StoreID"):
            self.assertNotIn(raw, block)

    def test_open_event_ui_mapping_and_bridge(self):
        for code in server.OPEN_EVENT_REASONS:
            self.assertIn(code, server.OPEN_EVENT_MESSAGES)
            self.assertTrue(server.OPEN_EVENT_MESSAGES[code])
        text = APP.read_text(encoding="utf-8")
        match = re.search(r"var OPEN_EVENT_MESSAGES = \{(.*?)\n  \};", text, re.S)
        self.assertIsNotNone(match, "OPEN_EVENT_MESSAGES が見つからない")
        block = match.group(1)
        for code in server.OPEN_EVENT_REASONS:
            self.assertRegex(block, r"\b" + re.escape(code) + r"\s*:")
        self.assertEqual(text.count("window.SB_OPEN_EVENT ="), 1)
        self.assertIn("post('/api/open-event', action)", text)
        self.assertIn("function openEventMessage(code, serverMessage)", text)
        self.assertIn(
            "notice(openEventMessage(e && e.message, e && e.serverMessage))", text
        )
        for raw in ("entry_id", "store_id", "EntryID", "StoreID"):
            self.assertNotIn(raw, block)


if __name__ == "__main__":
    unittest.main()
