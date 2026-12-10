"""検索用メール保管庫のテスト。実データは使わない。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import mail_archive  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
