"""Outlook ワーカーの受け渡しテスト。

Windows のパイプ欠落を避けるため、stdout はファイルへ落とす。
実機 COM は使わない。
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import sources  # noqa: E402
from situation_board.models import MailLoadResult  # noqa: E402


class WorkerTransportTest(unittest.TestCase):
    def test_archive_yields_without_starting_worker_during_display_read(self):
        import threading
        lock = threading.Lock()
        with lock, mock.patch.object(sources, "_WORKER_LOCK", lock), \
                mock.patch.object(sources.subprocess, "run") as run:
            with self.assertRaises(sources.SourceError) as error:
                sources._run_worker({"mode": "archive"}, command=["unused"])
            self.assertEqual(error.exception.code, "busy")
            run.assert_not_called()
            self.assertTrue(lock.locked())

    def test_worker_cpu_is_an_optional_nonnegative_counter(self):
        for value in [None, -1, True, "private"]:
            self.assertEqual(sources.worker_cpu_fields({"worker_cpu_ms": value}), {})
        self.assertEqual(sources.worker_cpu_fields({"worker_cpu_ms": 0}), {"worker_cpu_ms": 0})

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

    def test_sent_window_uses_cache_and_longest_period(self):
        config = {
            "app": {"display_days": 14},
            "ai": {"organize_days": 7},
            "sources": {
                "outlook": {
                    "overlap_days": 7,
                    "sent_overlap_days": 0,
                    "cache_days": 30,
                }
            },
        }
        payload = sources._worker_payload(config)
        self.assertEqual(payload["overlap_days"], 7)
        self.assertEqual(payload["inbox_overlap_days"], 7)
        self.assertEqual(payload["sent_overlap_days"], 14)

        explicit = {
            "app": {"display_days": 7},
            "ai": {"organize_days": 7},
            "sources": {
                "outlook": {
                    "overlap_days": 7,
                    "sent_overlap_days": 21,
                    "cache_days": 30,
                }
            },
        }
        self.assertEqual(sources._worker_payload(explicit)["sent_overlap_days"], 21)

        capped = {
            "app": {"display_days": 30},
            "ai": {"organize_days": 7},
            "sources": {
                "outlook": {
                    "overlap_days": 7,
                    "sent_overlap_days": 21,
                    "cache_days": 10,
                }
            },
        }
        self.assertEqual(sources._worker_payload(capped)["sent_overlap_days"], 10)

    def test_caps_and_folder_roles_are_passed(self):
        payload = sources._worker_payload(
            {
                "sources": {
                    "outlook": {
                        "folders": ["inbox", "archive"],
                        "max_items_per_folder": 300,
                        "inbox_max_items": 20,
                        "sent_max_items": 40,
                        "max_scanned_per_folder": 100,
                    }
                }
            }
        )
        self.assertEqual(payload["folders"], ["inbox", "archive"])
        self.assertEqual(payload["max_items_per_folder"], 300)
        self.assertEqual(payload["inbox_max_items"], 20)
        self.assertEqual(payload["sent_max_items"], 40)
        self.assertEqual(payload["max_scanned_per_folder"], 100)

    def test_folder_roles_default_to_both(self):
        payload = sources._worker_payload({"sources": {"outlook": {}}})
        self.assertEqual(payload["folders"], ["inbox", "sent"])

    def test_incremental_collect_settings_are_passed(self):
        payload = sources._worker_payload(
            {
                "sources": {
                    "outlook": {
                        "other_max_items": 120,
                        "folder_time_budget_seconds": 15,
                        "collect_budget_seconds": 60,
                        "skip_system_folders": False,
                    }
                }
            }
        )
        self.assertEqual(payload["other_max_items"], 120)
        self.assertEqual(payload["folder_time_budget_seconds"], 15)
        self.assertEqual(payload["collect_budget_seconds"], 60)
        self.assertFalse(payload["skip_system_folders"])

    def test_incremental_collect_settings_have_safe_defaults(self):
        payload = sources._worker_payload({"sources": {"outlook": {"folders": ["all"]}}})
        self.assertEqual(payload["other_max_items"], 200)
        self.assertEqual(payload["folder_time_budget_seconds"], 20)
        self.assertEqual(payload["collect_budget_seconds"], 80)
        self.assertTrue(payload["skip_system_folders"])

    def test_selected_folder_paths_are_passed_to_worker(self):
        payload = sources._worker_payload(
            {
                "sources": {
                    "outlook": {
                        "folders": ["all"],
                        "folder_paths": ["受信トレイ/顧客A", "送信済み"],
                    }
                }
            }
        )
        self.assertEqual(
            payload["folder_paths"], ["受信トレイ/顧客A", "送信済み"]
        )

    def test_all_folders_and_identity_are_passed_to_worker(self):
        payload = sources._worker_payload(
            {
                "identity": {
                    "me_emails": ["Me@Example.Invalid"],
                    "me_names": ["自分"],
                    "tracker_accounts": {
                        "redmine": [" Me-Login ", ""],
                        "gitlab": [],
                        "github": ["octocat"],
                    },
                },
                "sources": {"outlook": {"folders": ["all"]}},
            }
        )
        self.assertEqual(payload["folders"], ["all"])
        self.assertEqual(payload["me_emails"], ["me@example.invalid"])
        self.assertEqual(payload["me_names"], ["自分"])
        self.assertEqual(
            payload["tracker_accounts"],
            {"redmine": ["Me-Login"], "github": ["octocat"]},
        )


class FolderListTest(unittest.TestCase):
    def test_folder_list_parses_names_and_paths(self):
        response = json.dumps(
            {
                "ok": True,
                "folders": [
                    {"path": "Inbox/CustomerA", "name": "CustomerA", "role": "other"},
                    {"path": "Inbox", "name": "Inbox", "role": "inbox"},
                ],
            }
        )
        with mock.patch.object(sources, "is_windows", return_value=True), mock.patch.object(
            sources, "_run_worker", return_value=(0, response, "")
        ):
            folders = sources.list_folders({"sources": {"outlook": {}}})
        self.assertEqual(
            folders,
            [
                {"path": "Inbox/CustomerA", "name": "CustomerA", "role": "other"},
                {"path": "Inbox", "name": "Inbox", "role": "inbox"},
            ],
        )


class CollectCursorTest(unittest.TestCase):
    def test_cursor_round_trip_stores_only_position(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            sources._save_collect_cursor(config, offset=7, total=20, partial=True)
            self.assertEqual(
                sources._load_collect_cursor(config),
                {"offset": 7, "total": 20},
            )
            text = sources._collect_cursor_path(config).read_text(encoding="utf-8")
            self.assertNotIn("subject", text)
            self.assertNotIn("body", text)

    def test_broken_cursor_starts_from_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            path = sources._collect_cursor_path(config)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("not json", encoding="utf-8")
            self.assertEqual(
                sources._load_collect_cursor(config),
                {"offset": 0, "total": 0},
            )


class DummyMessageFixtureTest(unittest.TestCase):
    def test_messages_keep_reply_headers_and_direction(self):
        data = {
            "as_of": "2026-12-09T12:00:00+09:00",
            "messages": [
                {
                    "id": "m1",
                    "subject": "匿名の依頼 10001",
                    "sender_name": "自分",
                    "sender_email": "me@example.invalid",
                    "to": ["顧客A <customer@example.invalid>"],
                    "sent_at": "2026-12-09T09:00:00+09:00",
                    "folder": "sent",
                    "is_from_me": True,
                    "conversation_id": "conv-1",
                    "internet_message_id_hash": "hash-1",
                    "body": "ご対応をお願いします。",
                },
                {
                    "id": "m2",
                    "subject": "Re: 匿名の依頼 10001",
                    "sender_name": "顧客A",
                    "sender_email": "customer@example.invalid",
                    "to": ["me@example.invalid"],
                    "received_at": "2026-12-09T10:00:00+09:00",
                    "folder": "inbox",
                    "is_from_me": False,
                    "conversation_id": "conv-1",
                    "in_reply_to_hash": "hash-1",
                    "references_hashes": ["hash-1"],
                    "body": "対応しました。",
                },
            ],
        }
        messages = sources._dummy_messages(data)
        self.assertEqual(len(messages), 2)
        self.assertTrue(messages[0].is_from_me)
        self.assertEqual(messages[0].sent_at, "2026-12-09T09:00:00+09:00")
        self.assertEqual(messages[1].in_reply_to_hash, "hash-1")
        self.assertEqual(messages[1].references_hashes, ["hash-1"])
        self.assertEqual(messages[1].received_at, "2026-12-09T10:00:00+09:00")

    def test_threads_fixture_still_works(self):
        data = {
            "as_of": "2026-12-09T12:00:00+09:00",
            "threads": [
                {
                    "id": "mail:thread:001",
                    "category": "act",
                    "counterpart": "customer",
                    "addressed": "to",
                    "last_from": "顧客A",
                    "subject": "匿名の依頼 10001",
                    "excerpt": "ご対応をお願いします。",
                    "elapsed_days": 0,
                }
            ],
        }
        messages = sources._dummy_messages(data)
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].id, "mail:thread:001:last")
        self.assertFalse(messages[0].is_from_me)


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

    def test_live_parses_folder_fields_and_audit(self):
        audit = {
            "window_days": 7,
            "max_items_per_folder": 500,
            "scope": {
                "declared": ["inbox", "sent", "archive"],
                "read": ["inbox", "sent"],
                "unsupported": ["archive"],
            },
            "window_days_by_role": {"inbox": 7, "sent": 21},
            "folders": [
                {
                    "role": "inbox",
                    "name": "例の受信トレイ",
                    "path": "\\例\\受信",
                    "path_hash": "hash-inbox",
                    "window_days": 7,
                    "max_items": 500,
                    "max_scanned": 1000,
                    "total": 12,
                    "restricted": 10,
                    "window_out": 2,
                    "scanned": 10,
                    "kept": 6,
                    "cap_hit": False,
                    "cap_reason": "none",
                    "non_mail": 1,
                    "sensitivity": 1,
                    "item_error": 0,
                    "missing_entry_id": 1,
                    "missing_conversation_id": 1,
                    "missing_body": 1,
                    "duplicates": 1,
                    "sort_skipped": False,
                }
            ],
            "totals": {
                "total": 12,
                "restricted": 10,
                "window_out": 2,
                "scanned": 10,
                "kept": 6,
                "cap_hit": False,
                "non_mail": 1,
                "sensitivity": 1,
                "item_error": 0,
                "missing_entry_id": 1,
                "missing_conversation_id": 1,
                "missing_body": 1,
                "duplicates": 1,
            },
        }
        payload = {
            "ok": True,
            "as_of": "2026-11-12T00:00:00+09:00",
            "messages": [
                {
                    "id": "m1",
                    "subject": "test",
                    "sender_name": "sender",
                    "sender_email": "sender@example.invalid",
                    "to": ["me@example.invalid"],
                    "body": "body",
                    "folder": "inbox",
                    "folder_name": "例の受信トレイ",
                    "folder_path": "\\例\\受信",
                }
            ],
            "audit": audit,
        }
        appended: dict[str, object] = {}

        def fake_append(_config, event, value):
            appended["event"] = event
            appended["value"] = value
            return None

        with mock.patch.object(sources, "is_windows", return_value=True), mock.patch.object(
            sources, "_run_worker", return_value=(0, json.dumps(payload), "")
        ), mock.patch.object(sources.outlook_diag, "append", side_effect=fake_append):
            result = sources.load_live({})
        self.assertEqual(result.audit, audit)
        message = result.messages[0]
        self.assertEqual(message.folder_name, "例の受信トレイ")
        self.assertEqual(message.folder_path, "\\例\\受信")
        self.assertEqual(appended["event"], "collect")
        logged = appended["value"]
        self.assertIsInstance(logged, dict)
        folder = logged["audit"]["folders"][0]
        self.assertEqual(folder["role"], "inbox")
        self.assertEqual(folder["path_hash"], "hash-inbox")
        self.assertEqual(folder["kept"], 6)
        self.assertEqual(folder["window_days"], 7)
        self.assertEqual(folder["max_items"], 500)
        self.assertEqual(folder["max_scanned"], 1000)
        self.assertEqual(folder["cap_reason"], "none")
        self.assertEqual(logged["audit"]["scope"]["unsupported"], ["archive"])
        self.assertEqual(logged["audit"]["window_days_by_role"]["sent"], 21)
        text = json.dumps(logged, ensure_ascii=False)
        self.assertNotIn("\\例", text)
        self.assertNotIn("例の受信トレイ", text)

    def test_live_without_audit_keeps_audit_none(self):
        payload = {"ok": True, "as_of": "2026-11-12T00:00:00+09:00", "messages": []}
        with mock.patch.object(sources, "is_windows", return_value=True), mock.patch.object(
            sources, "_run_worker", return_value=(0, json.dumps(payload), "")
        ), mock.patch.object(sources.outlook_diag, "append"):
            result = sources.load_live({})
        self.assertIsNone(result.audit)


if __name__ == "__main__":
    unittest.main()
