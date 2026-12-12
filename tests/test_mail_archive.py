"""検索用メール保管庫のテスト。実データは使わない。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import logging_util, mail_archive  # noqa: E402


def _row(**overrides):
    base = {
        "id": "a1",
        "thread_id": "thread-a",
        "subject": "見積の確認",
        "sender_name": "顧客A",
        "sender_email": "customer@example.invalid",
        "to_text": "me@example.invalid",
        "cc_text": "",
        "received_at": "2026-12-01T09:00:00+09:00",
        "sent_at": None,
        "folder": "other",
        "folder_path": "受信トレイ/顧客A",
        "body": "見積の回答を送ります。",
        "entry_id": "entry-a",
        "store_id": "store-a",
        "internet_message_id_hash": "mid-a",
        "in_reply_to_hash": None,
        "is_from_me": False,
        "unread": False,
        "importance": 1,
    }
    base.update(overrides)
    return base


class MailArchiveTest(unittest.TestCase):
    def test_upsert_and_search_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            mail_archive.upsert_messages(
                mail_archive.archive_path(config), [_row()]
            )
            result = mail_archive.search(config, "見積")
            self.assertEqual(result["mode"], "like")
            self.assertEqual(result["total"], 1)
            self.assertEqual(result["hits"][0]["kind"], "mail_archive")
            self.assertEqual(result["hits"][0]["entry_id"], "entry-a")

    def test_search_uses_fts_for_three_or_more_characters(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            mail_archive.upsert_messages(
                mail_archive.archive_path(config),
                [_row(body="customer の問い合わせ本文")],
            )
            result = mail_archive.search(config, "customer")
            self.assertEqual(result["mode"], "fts5")
            self.assertEqual(result["total"], 1)

    def test_search_excludes_ids_from_hits_and_total(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            mail_archive.upsert_messages(
                mail_archive.archive_path(config),
                [
                    _row(id="a1", body="見積 customer の本文。"),
                    _row(id="a2", body="見積 customer の本文。"),
                ],
            )
            for query in ("見積", "customer"):
                with self.subTest(query=query):
                    result = mail_archive.search(
                        config, query, exclude_ids=["a1"]
                    )
                    self.assertEqual(result["total"], 1)
                    self.assertEqual(
                        [hit["key"] for hit in result["hits"]], ["archive:a2"]
                    )

    def test_upsert_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            path = mail_archive.archive_path(config)
            mail_archive.upsert_messages(path, [_row()])
            mail_archive.upsert_messages(path, [_row(body="更新した本文")])
            status = mail_archive.status(config)
            self.assertEqual(status["messages"], 1)
            result = mail_archive.search(config, "更新した")
            self.assertEqual(result["total"], 1)

    def test_cursor_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mail-archive.sqlite3"
            mail_archive.save_cursor(
                path, folder_index=3, item_offset=9, total_folders=10, cycle=2
            )
            self.assertEqual(
                mail_archive.load_cursor(path),
                {
                    "folder_index": 3,
                    "item_offset": 9,
                    "total_folders": 10,
                    "cycle": 2,
                },
            )

    def test_status_is_empty_before_backfill(self):
        with tempfile.TemporaryDirectory() as tmp:
            status = mail_archive.status({"app": {"data_dir": tmp}})
            self.assertEqual(status["state"], "empty")

    def _diag(self, config):
        path = logging_util.logs_dir(config) / "outlook-diagnostics.jsonl"
        return [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def test_backfill_once_logs_progress_and_cursor(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            worker = json.dumps(
                {
                    "ok": True,
                    "done": False,
                    "stored": 2,
                    "scanned": 3,
                    "folders": 5,
                    "partial": True,
                }
            )
            with (
                mock.patch.object(mail_archive, "_archive_payload", return_value={}),
                mock.patch(
                    "situation_board.sources._run_worker",
                    return_value=(0, worker, ""),
                ),
                mock.patch.object(
                    mail_archive,
                    "load_cursor",
                    return_value={
                        "folder_index": 2,
                        "item_offset": 10,
                        "total_folders": 5,
                        "cycle": 3,
                    },
                ),
            ):
                result = mail_archive.backfill_once(config)
            self.assertFalse(result["done"])
            event = self._diag(config)[-1]
            self.assertEqual(event["event"], "archive_collect")
            self.assertIs(event["done"], False)
            self.assertEqual(event["folder_index"], 2)
            self.assertEqual(event["item_offset"], 10)
            self.assertEqual(event["total_folders"], 5)
            self.assertEqual(event["cycle"], 3)
            self.assertIsInstance(event["duration_ms"], int)
            self.assertNotIn(tmp, json.dumps(event, ensure_ascii=False))

    def test_folder_setup_wait_is_logged_once_per_wait(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            mail_archive._note_folder_setup_wait(config)
            event = self._diag(config)[-1]
            self.assertEqual(event["event"], "archive_collect")
            self.assertIs(event["waiting"], True)
            self.assertEqual(event["reason"], "folder_setup_pending")
            self.assertNotIn(tmp, json.dumps(event, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
