"""メールキャッシュの併合と保持期間のテスト。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import mail_cache  # noqa: E402
from situation_board.config import load_config  # noqa: E402
from situation_board.models import MailMessage  # noqa: E402


def message(message_id: str, when: str) -> MailMessage:
    return MailMessage(
        id=message_id,
        subject=f"件名 {message_id}",
        sender_name="顧客A",
        sender_email="customer@example.invalid",
        received_at=when,
        body="本文",
    )


class MailCacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_update_merges_by_id_and_prunes_old(self):
        as_of = "2026-11-14T09:00:00+09:00"
        first = [
            message("old", "2026-10-20T09:00:00+09:00"),
            message("same", "2026-11-10T09:00:00+09:00"),
        ]
        merged = mail_cache.update(self.config, first, as_of=as_of, days=30)
        self.assertEqual([m.id for m in merged], ["old", "same"])

        second = [
            message("same", "2026-11-13T09:00:00+09:00"),
            message("new", "2026-11-14T08:00:00+09:00"),
        ]
        merged = mail_cache.update(self.config, second, as_of=as_of, days=7)
        self.assertEqual([m.id for m in merged], ["same", "new"])
        self.assertEqual(merged[0].received_at, "2026-11-13T09:00:00+09:00")

        merged = mail_cache.update(self.config, [], as_of=as_of, days=7)
        self.assertEqual([m.id for m in merged], ["same", "new"])
        self.assertEqual(mail_cache.cache_saved_at(self.config), as_of)

    def test_selected_folder_paths_filter_cache(self):
        as_of = "2026-11-14T09:00:00+09:00"
        selected = message("selected", "2026-11-13T09:00:00+09:00")
        selected.folder_path = "Inbox/CustomerA"
        other = message("other", "2026-11-13T10:00:00+09:00")
        other.folder_path = "Inbox/Other"
        self.config["sources"]["outlook"]["folder_paths"] = ["Inbox/CustomerA"]
        merged = mail_cache.update(
            self.config, [selected, other], as_of=as_of, days=7
        )
        self.assertEqual([item.id for item in merged], ["selected"])
        self.assertEqual(
            [item.id for item in mail_cache.load_messages(
                self.config, as_of=as_of, days=7
            )],
            ["selected"],
        )

    def test_load_ignores_corrupt_cache(self):
        mail_cache.cache_path(self.config).parent.mkdir(parents=True, exist_ok=True)
        mail_cache.cache_path(self.config).write_text("{", encoding="utf-8")
        self.assertEqual(mail_cache.load_messages(self.config, as_of="2026-11-14T09:00:00+09:00", days=30), [])

    def test_body_is_capped(self):
        as_of = "2026-11-14T09:00:00+09:00"
        item = message("body", "2026-11-14T08:00:00+09:00")
        item.body = "あ" * (mail_cache.MAX_BODY_CHARS + 100)
        mail_cache.update(self.config, [item], as_of=as_of, days=30)
        loaded = mail_cache.load_messages(self.config, as_of=as_of, days=30)
        self.assertEqual(len(loaded[0].body), mail_cache.MAX_BODY_CHARS)

    def test_internet_id_replaces_legacy_entry_id(self):
        as_of = "2026-11-14T09:00:00+09:00"
        old = message("legacy", "2026-11-10T09:00:00+09:00")
        old.subject = "同じ件名"
        old.store_id = "store"
        old.entry_id = "entry-1"
        new = message("stable", "2026-11-10T09:00:00+09:00")
        new.subject = "同じ件名"
        new.store_id = "store"
        new.entry_id = "entry-2"
        new.internet_message_id_hash = "abc123"
        merged = mail_cache.update(self.config, [old], as_of=as_of, days=30)
        self.assertEqual([m.id for m in merged], ["legacy"])
        merged = mail_cache.update(self.config, [new], as_of=as_of, days=30)
        self.assertEqual([m.id for m in merged], ["stable"])

    def test_same_entry_id_with_new_id_is_replaced(self):
        as_of = "2026-11-14T09:00:00+09:00"
        old = message("legacy", "2026-11-10T09:00:00+09:00")
        old.store_id = "store"
        old.entry_id = "entry-1"
        new = message("stable", "2026-11-10T09:00:00+09:00")
        new.store_id = "store"
        new.entry_id = "entry-1"
        new.internet_message_id_hash = "abc123"
        mail_cache.update(self.config, [old], as_of=as_of, days=30)
        merged = mail_cache.update(self.config, [new], as_of=as_of, days=30)
        self.assertEqual([m.id for m in merged], ["stable"])

    def test_merge_forgets_old_keys_and_keeps_distinct_internet_ids(self):
        when = "2026-11-14T09:00:00+09:00"

        def make(mid, entry, internet):
            item = message(mid, when)
            item.subject = "同一"
            item.store_id = "store"
            item.entry_id = entry
            item.internet_message_id_hash = internet
            return item

        merged = {"a": make("a", "old", "first")}
        mail_cache._merge(merged, [
            make("a", "moved", "second"),
            make("b", "old", "first"),
            make("c", "other", None),
        ])
        self.assertEqual(list(merged), ["a", "b", "c"])
        # 1通が保存済みの複数のキーに一致する場合も、該当分をすべて置き換える。
        mail_cache._merge(merged, [make("d", "moved", "first")])
        self.assertEqual(list(merged), ["d"])

    def test_last_modified_is_cached(self):
        as_of = "2026-11-14T09:00:00+09:00"
        item = message("modified", "2026-11-10T09:00:00+09:00")
        item.last_modified_at = "2026-11-14T08:00:00+09:00"
        mail_cache.update(self.config, [item], as_of=as_of, days=30)
        loaded = mail_cache.load_messages(self.config, as_of=as_of, days=30)
        self.assertEqual(loaded[0].last_modified_at, "2026-11-14T08:00:00+09:00")

    def test_thread_headers_are_cached(self):
        as_of = "2026-11-14T09:00:00+09:00"
        item = message("thread", "2026-11-10T09:00:00+09:00")
        item.in_reply_to_hash = "parent123"
        item.references_hashes = ["newer123", "older456"]
        item.conversation_index_hash = "index789"
        item.list_id_hash = "list456"
        item.auto_submitted = True
        item.precedence_bulk = True
        item.forwarded = True
        item.notice_source = "redmine"
        item.notice_role = "other"
        item.notice_reason = "watched"
        mail_cache.update(self.config, [item], as_of=as_of, days=30)

        loaded = mail_cache.load_messages(self.config, as_of=as_of, days=30)

        self.assertEqual(loaded[0].in_reply_to_hash, "parent123")
        self.assertEqual(loaded[0].references_hashes, ["newer123", "older456"])
        self.assertEqual(loaded[0].conversation_index_hash, "index789")
        self.assertEqual(loaded[0].list_id_hash, "list456")
        self.assertTrue(loaded[0].auto_submitted)
        self.assertTrue(loaded[0].precedence_bulk)
        self.assertTrue(loaded[0].forwarded)
        self.assertEqual(loaded[0].notice_source, "redmine")
        self.assertEqual(loaded[0].notice_role, "other")
        self.assertEqual(loaded[0].notice_reason, "watched")

    def test_old_cache_without_thread_headers_still_loads(self):
        as_of = "2026-11-14T09:00:00+09:00"
        path = mail_cache.cache_path(self.config)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "saved_at": as_of,
                    "messages": {
                        "mail:old": {
                            "id": "mail:old",
                            "subject": "件名",
                            "sender_name": "顧客A",
                            "received_at": "2026-11-10T09:00:00+09:00",
                        }
                    },
                }
            ),
            encoding="utf-8",
        )

        loaded = mail_cache.load_messages(self.config, as_of=as_of, days=30)

        self.assertEqual(len(loaded), 1)
        self.assertIsNone(loaded[0].in_reply_to_hash)
        self.assertEqual(loaded[0].references_hashes, [])
        self.assertIsNone(loaded[0].conversation_index_hash)
        self.assertIsNone(loaded[0].list_id_hash)
        self.assertFalse(loaded[0].auto_submitted)
        self.assertFalse(loaded[0].precedence_bulk)
        self.assertFalse(loaded[0].forwarded)
        self.assertIsNone(loaded[0].notice_source)
        self.assertIsNone(loaded[0].notice_role)
        self.assertIsNone(loaded[0].notice_reason)

    def test_cache_version_is_written(self):
        as_of = "2026-11-14T09:00:00+09:00"
        mail_cache.update(
            self.config,
            [message("version", "2026-11-10T09:00:00+09:00")],
            as_of=as_of,
            days=30,
        )

        stored = json.loads(mail_cache.cache_path(self.config).read_text(encoding="utf-8"))

        self.assertEqual(stored["version"], 2)

    def test_future_cache_is_not_read_or_overwritten(self):
        as_of = "2026-11-14T09:00:00+09:00"
        path = mail_cache.cache_path(self.config)
        path.parent.mkdir(parents=True, exist_ok=True)
        original = {
            "version": 99,
            "saved_at": as_of,
            "messages": {
                "mail:future": {
                    "id": "mail:future",
                    "subject": "未来の件名",
                    "received_at": "2026-11-10T09:00:00+09:00",
                }
            },
        }
        path.write_text(json.dumps(original), encoding="utf-8")

        self.assertEqual(
            mail_cache.load_messages(self.config, as_of=as_of, days=30), []
        )
        self.assertIsNone(mail_cache.cache_saved_at(self.config))

        updated = mail_cache.update(
            self.config,
            [message("current", "2026-11-14T08:00:00+09:00")],
            as_of=as_of,
            days=30,
        )

        self.assertEqual([item.id for item in updated], ["current"])
        self.assertEqual(
            json.loads(path.read_text(encoding="utf-8"))["version"], 99
        )

    def test_span_uses_oldest_and_as_of(self):
        items = [
            message("a", "2026-11-01T09:00:00+09:00"),
            message("b", "2026-11-10T09:00:00+09:00"),
        ]
        self.assertEqual(
            mail_cache.span(items, "2026-11-14T09:00:00+09:00"),
            ("2026-11-01T09:00:00+09:00", "2026-11-14T09:00:00+09:00"),
        )


if __name__ == "__main__":
    unittest.main()
