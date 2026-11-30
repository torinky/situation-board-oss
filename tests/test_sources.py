"""Outlook ワーカーの受け渡しテスト。

Windows のパイプ欠落を避けるため、stdout はファイルへ落とす。
実機 COM は使わない。
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import sources  # noqa: E402
from situation_board.models import MailLoadResult  # noqa: E402


class WorkerTransportTest(unittest.TestCase):
    def test_worker_stdout_is_read_from_file(self):
        code = (
            "import json,sys; "
            "print(json.dumps({'ok': True, 'messages': [], 'as_of': '2026-11-12T00:00:00+09:00'}))"
        )
        rc, stdout, stderr = sources._run_worker(
            {"mode": "collect"},
            timeout=10,
            command=[sys.executable, "-c", code],
        )
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(stdout)["ok"], True)
        self.assertEqual(stderr, "")

    def test_worker_error_is_kept_as_detail(self):
        code = "import sys; sys.stderr.write('outlook not running'); raise SystemExit(2)"
        rc, stdout, stderr = sources._run_worker(
            {"mode": "collect"},
            timeout=10,
            command=[sys.executable, "-c", code],
        )
        self.assertEqual(rc, 2)
        self.assertEqual(stdout, "")
        self.assertIn("outlook not running", stderr)


class WorkerPayloadTest(unittest.TestCase):
    def test_sensitivity_exclusions_are_passed_to_worker(self):
        payload = sources._worker_payload(
            {
                "sources": {
                    "outlook": {
                        "exclude_sensitivity": [2, 3],
                        "overlap_days": 7,
                    }
                }
            }
        )
        self.assertEqual(payload["exclude_sensitivity"], [2, 3])


class WorkerTimeoutTest(unittest.TestCase):
    def test_timeout_keeps_last_progress(self):
        code = (
            "import json,sys,time;"
            "p=json.loads(sys.stdin.read());"
            "open(p['progress_path'],'a',encoding='utf-8').write("
            "json.dumps({'stage':'folder','folder':'inbox','phase':'scan','scanned':25})+'\\n');"
            "time.sleep(5)"
        )
        with self.assertRaises(sources.SourceError) as ctx:
            sources._run_worker(
                {"mode": "collect"},
                timeout=1,
                command=[sys.executable, "-c", code],
            )
        self.assertEqual(ctx.exception.code, "com_timeout")
        progress = ctx.exception.progress or {}
        self.assertEqual(progress.get("last", {}).get("scanned"), 25)

    def test_configured_timeout_is_used(self):
        response = json.dumps(
            {
                "ok": True,
                "messages": [],
                "as_of": "2026-11-20T12:00:00+09:00",
            }
        )
        config = {"sources": {"outlook": {"mode": "live", "timeout_seconds": 120}}}
        with mock.patch.object(sources, "is_windows", return_value=True), mock.patch.object(
            sources, "_run_worker", return_value=(0, response, "")
        ) as run_worker:
            sources.load_mail(config)
        self.assertEqual(run_worker.call_args.kwargs.get("timeout"), 120)

    def test_timeout_is_clamped(self):
        self.assertEqual(sources._worker_timeout({"sources": {"outlook": {"timeout_seconds": 5}}}), 15)
        self.assertEqual(sources._worker_timeout({"sources": {"outlook": {"timeout_seconds": 9999}}}), 600)
        self.assertEqual(sources._worker_timeout({"sources": {"outlook": {}}}), 120)


class LiveFailureTest(unittest.TestCase):
    def test_failure_returns_empty_mail_not_fixture(self):
        config = {"sources": {"outlook": {"mode": "live"}}}
        error = sources.SourceError(
            "com_timeout",
            "Outlook の取得が60秒を超えた",
            progress={"events": 1, "last": {"stage": "folder", "phase": "scan", "scanned": 25}},
        )
        with mock.patch.object(sources, "is_windows", return_value=True), mock.patch.object(
            sources, "_run_worker", side_effect=error
        ), mock.patch.object(sources.outlook_diag, "append"):
            result = sources.load_mail(config)
        self.assertEqual(result.source_status, "nogo")
        self.assertEqual(result.error_code, "com_timeout")
        self.assertFalse(result.is_dummy)
        self.assertEqual(result.messages, [])



class LiveParseTest(unittest.TestCase):
    def test_live_parses_messages(self):
        payload = {
            "ok": True,
            "as_of": "2026-11-12T00:00:00+09:00",
            "period_start": "2026-11-10T00:00:00+09:00",
            "period_end": "2026-11-12T00:00:00+09:00",
            "messages": [
                {
                    "id": "m1",
                    "subject": "test",
                    "sender_name": "sender",
                    "sender_email": "sender@example.invalid",
                    "to": ["me@example.invalid"],
                    "received_at": "2026-11-11T09:00:00+09:00",
                    "body": "body",
                    "folder": "inbox",
                    "due_hint": "2026-11-20",
                    "internet_message_id_hash": "abc123",
                    "last_modified_at": "2026-11-12T08:00:00+09:00",
                }
            ],
        }
        with mock.patch.object(sources, "is_windows", return_value=True), mock.patch.object(
            sources, "_run_worker", return_value=(0, json.dumps(payload), "")
        ):
            result = sources.load_live({})
        self.assertIsInstance(result, MailLoadResult)
        self.assertEqual(result.source_status, "go")
        self.assertEqual(len(result.messages), 1)
        self.assertEqual(result.messages[0].subject, "test")
        self.assertEqual(result.messages[0].due_hint, "2026-11-20")
        self.assertEqual(result.messages[0].internet_message_id_hash, "abc123")
        self.assertEqual(result.messages[0].last_modified_at, "2026-11-12T08:00:00+09:00")

    def test_empty_stdout_reports_stderr_detail(self):
        with mock.patch.object(sources, "is_windows", return_value=True), mock.patch.object(
            sources, "_run_worker", return_value=(0, "", "pipe empty")
        ):
            with self.assertRaises(sources.SourceError) as ctx:
                sources.load_live({})
        self.assertEqual(ctx.exception.code, "bad_response")
        self.assertIn("pipe empty", ctx.exception.detail or "")


if __name__ == "__main__":
    unittest.main()
