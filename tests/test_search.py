"""FTS5 の検索索引と検索 API のテスト。

匿名の fixture だけを使い、実データ、実パス、実アドレスは使わない。
FTS5 の trigram が使えない環境では LIKE 経路でも同じ結果になることを確かめる。
"""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import mail_archive  # noqa: E402
from situation_board import search as search_module  # noqa: E402
from situation_board import server as server_module  # noqa: E402
from situation_board.config import load_config  # noqa: E402


def fts_trigram_supported() -> bool:
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE fts_probe USING fts5(x, tokenize='trigram')"
        )
        return True
    except sqlite3.Error:
        return False
    finally:
        conn.close()


FTS_TRIGRAM = fts_trigram_supported()


def make_thread(
    thread_id: str,
    subject: str,
    excerpt: str,
    *,
    sender_email: str = "customer-a@example.invalid",
    category: str = "act",
    folder_path: str = "\\受信トレイ",
    due: str = "2026-11-13",
    last_from: str = "顧客A",
    unread: bool = True,
    message_count: int = 2,
    hidden: bool = False,
    ticket_refs: list[str] | None = None,
    last_at: str = "",
) -> dict:
    return {
        "id": thread_id,
        "subject": subject,
        "excerpt": excerpt,
        "sender_email": sender_email,
        "category": category,
        "folder_path": folder_path,
        "due": due,
        "last_from": last_from,
        "unread": unread,
        "message_count": message_count,
        "hidden": hidden,
        "ticket_refs": list(ticket_refs or []),
        "last_at": last_at,
    }


def make_view(
    *threads: dict,
    brief: dict | None = None,
    weekly: dict | None = None,
    splits: list[dict] | None = None,
    schedule: dict | None = None,
    hidden_threads: list[dict] | None = None,
) -> dict:
    view = {
        "schema_version": 20,
        "threads": list(threads),
        "hidden": {
            "count": len(hidden_threads or []),
            "cases": [],
            "threads": list(hidden_threads or []),
            "updated_at": None,
        },
    }
    if brief is not None:
        view["brief"] = brief
    if weekly is not None:
        view["weekly"] = weekly
    if splits is not None:
        view["splits"] = splits
    if schedule is not None:
        view["schedule"] = schedule
    return view


def make_full_view() -> dict:
    return make_view(
        make_thread(
            "mail:thread:001",
            "A案件 検収日程の確認",
            "試験項目を2件追加したく、今週金曜までに可否をご回答ください。",
            ticket_refs=["REDMINE-12345"],
        ),
        make_thread(
            "mail:thread:002",
            "B案件 見積の依頼",
            "見積書の提出をお願いします。",
            sender_email="sales-b@example.invalid",
            folder_path="\\受信トレイ\\営業",
            category="wait",
            due="2026-11-20",
            ticket_refs=["GITLAB-45"],
        ),
        make_thread(
            "mail:thread:003",
            "C案件 完了した検収の連絡",
            "検収が終わったので共有します。",
            hidden=True,
        ),
        brief={
            "bullets": [
                {"kind": "change", "text": "検収の返信を待っている。"},
            ]
        },
        weekly={
            "bullets": [
                {"kind": "done", "text": "見積の提出を終えた。"},
            ]
        },
        splits=[
            {
                "thread_id": "mail:thread:001",
                "topics": [
                    {
                        "title": "検収の範囲",
                        "excerpt": "範囲を確認する。",
                        "kind": "task",
                        "sender": "顧客A",
                        "ticket_candidates": ["REDMINE-12345"],
                        "due_hint": "2026-11-25",
                    }
                ],
            }
        ],
        schedule={
            "enabled": True,
            "status": "ok",
            "today": {
                "date": "2026-12-06",
                "events": [
                    {
                        "id": "event-001",
                        "subject": "検収の打合せ",
                        "location": "会議室A",
                        "start_at": "2026-12-06T10:00:00+09:00",
                        "ticket_refs": ["REDMINE-12345"],
                    }
                ],
            },
            "week": [
                {
                    "date": "2026-12-07",
                    "events": [
                        {
                            "subject": "見積の説明",
                            "location": "会議室B",
                            "start_at": "2026-12-07T13:00:00+09:00",
                            "ticket_refs": [],
                        }
                    ],
                }
            ],
        },
    )


class SearchIndexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.view = make_full_view()

    def tearDown(self):
        self.tmp.cleanup()

    def path(self) -> Path:
        return search_module.search_db_path(self.config)

    def keys(self, result: dict) -> list[str]:
        return [item["key"] for item in result["results"]]

    def test_path_is_under_app_data_dir(self):
        self.assertEqual(self.path(), Path(self.tmp.name) / "search.sqlite3")

    def test_visible_page_uses_ordered_keys_without_repeating_the_search(self):
        search_module.sync_index(self.config, self.view)
        for query in ("検収", "検収日程"):
            statements = []
            db = search_module._connect(self.path())
            db.set_trace_callback(statements.append)
            with mock.patch.object(search_module, "_connect", return_value=db):
                result = search_module.search(self.config, query, limit=2)
            self.assertGreater(result["total"], 0)
            self.assertEqual(self.keys(result), result["keys"][:2])
            matched_sql = [
                sql
                for sql in statements
                if "JOIN search_document" in sql
                and (" LIKE " in sql or " MATCH " in sql)
            ]
            self.assertEqual(len(matched_sql), 1)

    def test_sync_index_and_fts_or_like_search(self):
        synced = search_module.sync_index(self.config, self.view)
        self.assertEqual(synced["state"], "ready")
        self.assertEqual(synced["indexed"], 8)
        self.assertEqual(synced["updated"], 8)
        self.assertTrue(self.path().is_file())

        result = search_module.search(self.config, "検収日程")
        self.assertEqual(result["state"], "ready")
        self.assertEqual(result["schema_version"], 4)
        self.assertGreaterEqual(result["count"], 1)
        first = result["results"][0]
        self.assertEqual(first["key"], "mail:mail:thread:001")
        self.assertEqual(first["kind"], "mail")
        self.assertFalse(first["hidden"])
        self.assertIn("subject", first["matched"])
        if FTS_TRIGRAM:
            self.assertEqual(result["mode"], "fts5")
        else:
            self.assertEqual(result["mode"], "like")

    def test_all_five_panels_are_indexed(self):
        search_module.sync_index(self.config, self.view)
        cases = [
            ("検収日程", "mail", "mail:mail:thread:001"),
            ("完了した検収", "mail", "mail:mail:thread:003"),
            ("返信を待っている", "brief", "brief:0"),
            ("見積の提出", "weekly", "weekly:0"),
            ("検収の範囲", "split", "split:mail:thread:001:0"),
            ("検収の打合せ", "schedule", "schedule:event-001"),
            (
                "見積の説明",
                "schedule",
                "schedule:2026-12-07T13:00:00+09:00|見積の説明",
            ),
        ]
        for query, kind, key in cases:
            with self.subTest(query=query, kind=kind):
                result = search_module.search(self.config, query)
                self.assertEqual(result["state"], "ready")
                self.assertIn(key, self.keys(result))
                found = [item for item in result["results"] if item["key"] == key][0]
                self.assertEqual(found["kind"], kind)
                self.assertTrue(found["matched"])

    def test_hidden_mail_is_searchable_and_flagged(self):
        search_module.sync_index(self.config, self.view)
        result = search_module.search(self.config, "完了した検収")
        found = [item for item in result["results"] if item["key"] == "mail:mail:thread:003"][0]
        self.assertTrue(found["hidden"])
        visible = search_module.search(self.config, "検収日程")["results"][0]
        self.assertFalse(visible["hidden"])
        default_result = search_module.search(self.config, "検収")
        self.assertIn("mail:mail:thread:003", self.keys(default_result))

    def test_hidden_summary_only_thread_is_indexed(self):
        view = make_view(
            hidden_threads=[
                {
                    "id": "mail:thread:009",
                    "thread_id": "mail:thread:009",
                    "title": "D案件 非表示の確認",
                    "reason": "完了にした",
                    "status": "done",
                }
            ]
        )
        search_module.sync_index(self.config, view)
        result = search_module.search(self.config, "非表示の確認")
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["results"][0]["key"], "mail:mail:thread:009")
        self.assertTrue(result["results"][0]["hidden"])

    def test_scopes_limit_kinds_and_hidden(self):
        search_module.sync_index(self.config, self.view)
        brief_only = search_module.search(self.config, "検収", scopes=["brief"])
        self.assertEqual(self.keys(brief_only), ["brief:0"])
        self.assertEqual(brief_only["scopes"], ["brief"])
        self.assertFalse(brief_only["include_hidden"])

        mail_only = search_module.search(self.config, "検収", scopes=["mail"])
        self.assertTrue(all(item["kind"] == "mail" for item in mail_only["results"]))
        self.assertNotIn("mail:mail:thread:003", self.keys(mail_only))

        with_hidden = search_module.search(self.config, "検収", scopes=["mail", "hidden"])
        self.assertIn("mail:mail:thread:003", self.keys(with_hidden))
        self.assertTrue(with_hidden["include_hidden"])

        split_and_schedule = search_module.search(
            self.config, "検収", scopes=["split", "schedule"]
        )
        self.assertEqual(
            {item["kind"] for item in split_and_schedule["results"]},
            {"split", "schedule"},
        )

    def test_fields_limit_matching(self):
        search_module.sync_index(self.config, self.view)
        by_ticket = search_module.search(
            self.config, "REDMINE-12345", fields=["ticket"]
        )
        self.assertEqual(
            {item["kind"] for item in by_ticket["results"]},
            {"mail", "split", "schedule"},
        )
        for item in by_ticket["results"]:
            self.assertEqual(item["matched"], ["ticket"])
        by_subject = search_module.search(
            self.config, "REDMINE-12345", fields=["subject"]
        )
        self.assertEqual(by_subject["count"], 0)
        self.assertEqual(by_subject["fields"], ["subject"])

    def test_representative_panel_field_combinations(self):
        search_module.sync_index(self.config, self.view)
        cases = [
            ("mail", "subject", "検収日程", "mail:mail:thread:001"),
            ("mail", "excerpt", "試験項目", "mail:mail:thread:001"),
            ("mail", "sender", "sales-b@example.invalid", "mail:mail:thread:002"),
            ("mail", "folder", "営業", "mail:mail:thread:002"),
            ("mail", "category", "wait", "mail:mail:thread:002"),
            ("mail", "ticket", "GITLAB-45", "mail:mail:thread:002"),
            ("mail", "due", "2026-11-20", "mail:mail:thread:002"),
            ("brief", "subject", "返信を待っている", "brief:0"),
            ("weekly", "subject", "見積の提出", "weekly:0"),
            ("split", "subject", "検収の範囲", "split:mail:thread:001:0"),
            ("split", "excerpt", "範囲を確認する", "split:mail:thread:001:0"),
            ("split", "sender", "顧客A", "split:mail:thread:001:0"),
            ("split", "category", "task", "split:mail:thread:001:0"),
            ("split", "ticket", "REDMINE-12345", "split:mail:thread:001:0"),
            ("split", "due", "2026-11-25", "split:mail:thread:001:0"),
            ("schedule", "subject", "打合せ", "schedule:event-001"),
            ("schedule", "excerpt", "会議室A", "schedule:event-001"),
            ("schedule", "ticket", "REDMINE-12345", "schedule:event-001"),
            ("schedule", "due", "2026-12-06T10:00", "schedule:event-001"),
        ]
        for panel, field, query, key in cases:
            with self.subTest(panel=panel, field=field, query=query):
                result = search_module.search(
                    self.config, query, fields=[field]
                )
                found = [item for item in result["results"] if item["key"] == key]
                self.assertTrue(found, f"{key} が見つからない: {self.keys(result)}")
                self.assertEqual(found[0]["kind"], panel)
                self.assertEqual(found[0]["matched"], [field])

    @unittest.skipUnless(FTS_TRIGRAM, "FTS5 trigram がない環境では LIKE で確認する")
    def test_trigram_is_used_for_three_or_more_characters(self):
        search_module.sync_index(self.config, self.view)
        result = search_module.search(self.config, "見積書")
        self.assertEqual(result["mode"], "fts5")
        self.assertEqual(result["results"][0]["key"], "mail:mail:thread:002")

    def test_two_character_query_uses_short_fts(self):
        search_module.sync_index(self.config, self.view)
        result = search_module.search(self.config, "検収")
        self.assertEqual(result["mode"], "fts5")
        self.assertGreaterEqual(result["count"], 1)
        self.assertIn("mail:mail:thread:001", self.keys(result))

    def test_short_term_with_long_term_uses_short_fts(self):
        search_module.sync_index(self.config, self.view)
        result = search_module.search(self.config, "A 検収日程")
        self.assertEqual(result["mode"], "fts5")
        self.assertEqual(self.keys(result), ["mail:mail:thread:001"])

    def test_short_query_never_scans_all_columns_with_like(self):
        search_module.sync_index(self.config, self.view)
        statements: list[str] = []
        real_connect = search_module._connect

        def traced(path):
            connection = real_connect(path)
            connection.set_trace_callback(statements.append)
            return connection

        queries = [
            ("検収", {}),
            ("検収", {"fields": ["subject"]}),
            ("A 検収日程", {}),
            ("検収 OR 完了 -下書き", {}),
            ("-検収", {}),
        ]
        with mock.patch.object(search_module, "_connect", side_effect=traced):
            for query, options in queries:
                with self.subTest(query=query, options=options):
                    result = search_module.search(self.config, query, **options)
                    self.assertEqual(result["state"], "ready")
                    if result["count"]:
                        self.assertEqual(result["mode"], "fts5")
        self.assertFalse(
            any(" LIKE " in sql for sql in statements),
            [sql for sql in statements if " LIKE " in sql],
        )

    def test_query_parser_handles_spaces_quotes_or_and_exclusion(self):
        parsed = search_module.parse_query('見積　検収 OR "完了" -下書き')
        self.assertEqual(
            [(term.text, term.phrase) for term in parsed.groups[0]],
            [("見積", False), ("検収", False)],
        )
        self.assertEqual(
            [(term.text, term.phrase) for term in parsed.groups[1]],
            [("完了", True)],
        )
        self.assertEqual([term.text for term in parsed.excluded], ["下書き"])

        phrases = search_module.parse_query('-"見積 書" "B案件 見積"')
        self.assertEqual([term.text for term in phrases.excluded], ["見積 書"])
        self.assertEqual([term.text for term in phrases.groups[0]], ["B案件 見積"])

    def test_multiple_terms_are_and_across_fields_and_spaces(self):
        search_module.sync_index(self.config, self.view)
        for query in ("A案件 試験項目", "A案件　試験項目"):
            with self.subTest(query=query):
                result = search_module.search(self.config, query)
                self.assertEqual(self.keys(result), ["mail:mail:thread:001"])

    def test_or_and_exclusion_query(self):
        search_module.sync_index(self.config, self.view)
        either = search_module.search(
            self.config, "見積 OR 完了", scopes=["mail", "hidden"]
        )
        self.assertEqual(
            set(self.keys(either)),
            {"mail:mail:thread:002", "mail:mail:thread:003"},
        )

        without_done = search_module.search(
            self.config, "見積 OR 完了 -検収", scopes=["mail", "hidden"]
        )
        self.assertEqual(self.keys(without_done), ["mail:mail:thread:002"])

    def test_lowercase_or_and_quoted_phrase(self):
        search_module.sync_index(self.config, self.view)
        result = search_module.search(
            self.config, "見積 or 完了", scopes=["mail", "hidden"]
        )
        self.assertEqual(
            set(self.keys(result)),
            {"mail:mail:thread:002", "mail:mail:thread:003"},
        )
        phrase = search_module.search(self.config, '"B案件 見積"')
        self.assertEqual(self.keys(phrase), ["mail:mail:thread:002"])

    def test_exclusion_only_query_returns_all_but_excluded(self):
        search_module.sync_index(self.config, self.view)
        result = search_module.search(self.config, "-見積", scopes=["mail"])
        self.assertEqual(result["state"], "ready")
        self.assertEqual(self.keys(result), ["mail:mail:thread:001"])
        self.assertEqual(result["results"][0]["matched"], [])

    @unittest.skipUnless(FTS_TRIGRAM, "FTS5 trigram がない環境では LIKE で確認する")
    def test_or_query_uses_fts_when_all_terms_are_long_enough(self):
        search_module.sync_index(self.config, self.view)
        result = search_module.search(self.config, "見積書 OR 検収日程")
        self.assertEqual(result["mode"], "fts5")
        self.assertEqual(
            set(self.keys(result)),
            {"mail:mail:thread:001", "mail:mail:thread:002"},
        )

    @unittest.skipUnless(FTS_TRIGRAM, "FTS5 trigram がない環境では LIKE で確認する")
    def test_fts_query_applies_exclusion_after_or(self):
        search_module.sync_index(self.config, self.view)
        result = search_module.search(self.config, "見積書 OR 検収日程 -完了")
        self.assertEqual(result["mode"], "fts5")
        self.assertEqual(
            set(self.keys(result)),
            {"mail:mail:thread:001", "mail:mail:thread:002"},
        )

    def test_like_when_fts_is_unavailable(self):
        with mock.patch.object(search_module, "_create_fts", return_value=None):
            synced = search_module.sync_index(self.config, self.view)
            self.assertEqual(synced["mode"], "like")
            result = search_module.search(self.config, "見積書")
        self.assertEqual(result["mode"], "like")
        self.assertEqual(result["state"], "ready")
        self.assertEqual(self.keys(result), ["mail:mail:thread:002"])

    def test_incompatible_existing_fts_is_recreated(self):
        conn = sqlite3.connect(str(self.path()))
        try:
            conn.execute(
                "CREATE TABLE search_fts ("
                "id TEXT, note TEXT DEFAULT 'tokenize=trigram'"
                ")"
            )
            conn.commit()
        finally:
            conn.close()

        synced = search_module.sync_index(self.config, self.view)
        self.assertEqual(synced["state"], "ready")
        self.assertIn(synced["mode"], ("fts5", "like"))
        result = search_module.search(self.config, "検収日程")
        self.assertEqual(result["state"], "ready")
        self.assertEqual(self.keys(result), ["mail:mail:thread:001"])

    def test_old_schema_is_rebuilt(self):
        conn = sqlite3.connect(str(self.path()))
        try:
            conn.execute(
                "CREATE TABLE search_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            conn.execute(
                "INSERT INTO search_meta (key, value) VALUES ('schema_version', '1')"
            )
            conn.execute(
                "CREATE TABLE search_document (id TEXT PRIMARY KEY, subject TEXT NOT NULL DEFAULT '')"
            )
            conn.commit()
        finally:
            conn.close()

        synced = search_module.sync_index(self.config, self.view)
        self.assertEqual(synced["state"], "ready")
        self.assertEqual(synced["indexed"], 8)
        result = search_module.search(self.config, "検収日程")
        self.assertEqual(self.keys(result), ["mail:mail:thread:001"])

    @unittest.skipUnless(FTS_TRIGRAM, "FTS5 trigram がない環境では確認しない")
    def test_fts_is_backfilled_when_enabled_later(self):
        with mock.patch.object(search_module, "_create_fts", return_value=None):
            first = search_module.sync_index(self.config, self.view)
        self.assertEqual(first["mode"], "like")
        second = search_module.sync_index(self.config, self.view)
        self.assertEqual(second["mode"], "fts5")
        self.assertEqual(second["unchanged"], 8)
        result = search_module.search(self.config, "検収日程")
        self.assertEqual(result["mode"], "fts5")
        self.assertEqual(self.keys(result), ["mail:mail:thread:001"])
        short = search_module.search(self.config, "検収")
        self.assertEqual(short["mode"], "fts5")
        self.assertIn("mail:mail:thread:001", self.keys(short))

    def test_like_searches_sender_and_folder(self):
        search_module.sync_index(self.config, self.view)
        by_sender = search_module.search(self.config, "sales-b@example.invalid")
        self.assertEqual(by_sender["count"], 1)
        self.assertEqual(by_sender["results"][0]["matched"], ["sender"])
        by_folder = search_module.search(self.config, "営業")
        self.assertEqual(by_folder["count"], 1)
        self.assertEqual(by_folder["results"][0]["matched"], ["folder"])

    def test_incremental_update_keeps_unchanged_rows(self):
        search_module.sync_index(self.config, self.view)
        conn = sqlite3.connect(str(self.path()))
        try:
            before = dict(
                conn.execute("SELECT id, updated_at FROM search_document").fetchall()
            )
        finally:
            conn.close()

        changed = make_thread(
            "mail:thread:002",
            "B案件 見積の依頼",
            "見積書を更新しました。再提出をお願いします。",
            sender_email="sales-b@example.invalid",
            category="wait",
        )
        added = make_thread(
            "mail:thread:004",
            "E案件 打合せの日程",
            "来週の打合せ候補を送ります。",
        )
        synced = search_module.sync_index(
            self.config,
            make_view(
                self.view["threads"][0],
                changed,
                self.view["threads"][2],
                added,
                brief=self.view["brief"],
                weekly=self.view["weekly"],
                splits=self.view["splits"],
                schedule=self.view["schedule"],
            ),
        )
        self.assertEqual(synced["updated"], 2)
        self.assertEqual(synced["unchanged"], 7)
        self.assertEqual(synced["deleted"], 0)
        self.assertEqual(synced["indexed"], 9)

        conn = sqlite3.connect(str(self.path()))
        try:
            after = dict(
                conn.execute("SELECT id, updated_at FROM search_document").fetchall()
            )
        finally:
            conn.close()
        self.assertEqual(
            before["mail:mail:thread:001"], after["mail:mail:thread:001"]
        )
        self.assertIn("mail:mail:thread:004", after)
        result = search_module.search(self.config, "再提出")
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["results"][0]["key"], "mail:mail:thread:002")

    def test_deleted_documents_are_removed(self):
        search_module.sync_index(self.config, self.view)
        synced = search_module.sync_index(
            self.config, make_view(self.view["threads"][0])
        )
        self.assertEqual(synced["deleted"], 7)
        self.assertEqual(synced["indexed"], 1)
        result = search_module.search(self.config, "見積書")
        self.assertEqual(result["state"], "ready")
        self.assertEqual(result["count"], 0)

    def test_body_is_not_stored(self):
        secret = "社外秘の本文は索引に残さない"
        thread = make_thread(
            "mail:thread:001",
            "A案件 検収日程の確認",
            "抜粋だけを保存する。",
        )
        thread["body"] = secret
        thread["messages"] = [{"id": "mail:message:001", "body": secret}]
        search_module.sync_index(self.config, make_view(thread))

        conn = sqlite3.connect(str(self.path()))
        try:
            columns = [
                row[1]
                for row in conn.execute("PRAGMA table_info(search_document)")
            ]
            self.assertEqual(
                columns,
                [
                    "id",
                    "search_key",
                    "kind",
                    "subject",
                    "excerpt",
                    "sender",
                    "folder",
                    "category",
                    "ticket",
                    "due",
                    "at",
                    "hidden",
                    "unread",
                    "message_count",
                    "content_hash",
                    "updated_at",
                ],
            )
            stored = repr(
                conn.execute("SELECT * FROM search_document").fetchall()
            )
        finally:
            conn.close()
        self.assertNotIn(secret, stored)
        self.assertIn("抜粋だけを保存する。", stored)

    def test_empty_index_is_empty_not_error(self):
        synced = search_module.sync_index(self.config, make_view())
        self.assertEqual(synced["state"], "empty")
        result = search_module.search(self.config, "検収")
        self.assertEqual(result["state"], "empty")
        self.assertEqual(result["count"], 0)
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["offset"], 0)
        self.assertEqual(result["keys"], [])
        self.assertEqual(result["results"], [])

    def test_no_match_is_ready_not_error(self):
        search_module.sync_index(self.config, self.view)
        result = search_module.search(self.config, "存在しない語句")
        self.assertEqual(result["state"], "ready")
        self.assertEqual(result["count"], 0)

    def test_broken_db_is_error_not_empty(self):
        self.path().mkdir(parents=True)
        result = search_module.search(self.config, "検収")
        self.assertEqual(result["state"], "error")
        self.assertEqual(result["count"], 0)
        synced = search_module.sync_index(self.config, self.view)
        self.assertEqual(synced["state"], "error")

    def test_fts_query_is_quoted_and_escaped(self):
        self.assertEqual(search_module._fts_quote('a"b'), '"a""b"')
        parsed = search_module.parse_query("見積 OR 検収")
        self.assertEqual(
            search_module.fts_match_query(parsed),
            '("見積") OR ("検収")',
        )
        search_module.sync_index(self.config, self.view)
        result = search_module.search(self.config, '"検収日程"')
        self.assertEqual(result["state"], "ready")

    def test_limit_is_capped(self):
        search_module.sync_index(self.config, self.view)
        result = search_module.search(self.config, "検収", limit=999)
        self.assertEqual(result["limit"], 50)
        self.assertLessEqual(len(result["results"]), 50)
        self.assertEqual(result["count"], result["total"])

    def test_offset_and_total_page_through_all_matches(self):
        threads = [
            make_thread(
                f"mail:thread:{index:03d}",
                f"検収ページ {index:03d}",
                "匿名の本文。",
            )
            for index in range(60)
        ]
        search_module.sync_index(self.config, make_view(*threads))

        first = search_module.search(self.config, "検収ページ", limit=10)
        self.assertEqual(first["state"], "ready")
        self.assertEqual(first["total"], 60)
        self.assertEqual(first["count"], 60)
        self.assertEqual(first["offset"], 0)
        self.assertEqual(len(first["results"]), 10)
        self.assertEqual(len(first["keys"]), 60)
        self.assertFalse(first["keys_truncated"])

        second = search_module.search(
            self.config, "検収ページ", limit=10, offset=10
        )
        self.assertEqual(second["total"], 60)
        self.assertEqual(second["offset"], 10)
        self.assertEqual(len(second["results"]), 10)
        self.assertEqual(set(first["keys"]), set(second["keys"]))
        self.assertNotEqual(
            {item["key"] for item in first["results"]},
            {item["key"] for item in second["results"]},
        )

        beyond = search_module.search(
            self.config, "検収ページ", limit=10, offset=60
        )
        self.assertEqual(beyond["total"], 60)
        self.assertEqual(beyond["results"], [])

    def test_sort_newest_uses_last_at(self):
        search_module.sync_index(
            self.config,
            make_view(
                make_thread(
                    "mail:thread:101",
                    "並び順 古い",
                    "匿名の本文。",
                    last_at="2026-11-10T09:00:00+09:00",
                ),
                make_thread(
                    "mail:thread:102",
                    "並び順 新しい",
                    "匿名の本文。",
                    last_at="2026-11-12T09:00:00+09:00",
                ),
                make_thread("mail:thread:103", "並び順 日付なし", "匿名の本文。"),
            ),
        )
        result = search_module.search(self.config, "並び順", sort="newest")
        self.assertEqual(result["sort"], "newest")
        self.assertEqual(
            [item["subject"] for item in result["results"]],
            ["並び順 新しい", "並び順 古い", "並び順 日付なし"],
        )
        self.assertEqual(result["results"][0]["at"], "2026-11-12T09:00:00+09:00")

    def test_sort_due_uses_due_and_falls_back_to_relevance(self):
        search_module.sync_index(
            self.config,
            make_view(
                make_thread(
                    "mail:thread:111",
                    "並び 期限が後",
                    "匿名の本文。",
                    due="2026-11-20",
                ),
                make_thread(
                    "mail:thread:112",
                    "並び 期限が先",
                    "匿名の本文。",
                    due="2026-11-18",
                ),
                make_thread("mail:thread:113", "並び 期限なし", "匿名の本文。", due=""),
            ),
        )
        result = search_module.search(self.config, "並び", sort="due")
        self.assertEqual(result["sort"], "due")
        self.assertEqual(
            [item["subject"] for item in result["results"]],
            ["並び 期限が先", "並び 期限が後", "並び 期限なし"],
        )
        fallback = search_module.search(self.config, "並び", sort="unknown")
        self.assertEqual(fallback["sort"], "relevance")
        self.assertEqual(fallback["state"], "ready")


class SearchApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.view = make_full_view()

        class FakeEvents:
            def __init__(self):
                self.records = []

            def event(self, name, **fields):
                self.records.append((name, fields))

        class FakeState:
            config = self.config
            view = self.view
            events = FakeEvents()

            def view_for(self, days=None):
                return self.view

        self.state = FakeState()
        self.state.search_source = server_module._SearchSource()
        handler = type(
            "SearchHandler",
            (server_module.Handler,),
            {
                "state": self.state,
                "web_dir": Path(server_module.__file__).resolve().parent / "web",
                "auth_token": "test-token",
                "log_message": lambda *args, **kwargs: None,
            },
        )
        self.httpd = server_module.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def get(self, path: str) -> tuple[int, str, str]:
        request = urllib.request.Request(
            self.base + path,
            headers={"X-SituationBoard-Token": "test-token"},
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return (
                    response.status,
                    response.headers.get("Content-Type", ""),
                    response.read().decode("utf-8"),
                )
        except urllib.error.HTTPError as exc:
            with exc:
                return (
                    exc.code,
                    exc.headers.get("Content-Type", ""),
                    exc.read().decode("utf-8"),
                )

    def post(self, path: str, payload: dict) -> tuple[int, str]:
        request = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "X-SituationBoard-Token": "test-token",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            with exc:
                return exc.code, exc.read().decode("utf-8")

    def test_client_event_accepts_counts_without_query_text(self):
        status, _ = self.post(
            "/api/client-event",
            {
                "event": "search_filter",
                "panels": {"action": 1, "read": 0, "unknown": 9},
                "total": 1,
                "query": "秘密の検索語",
            },
        )
        self.assertEqual(status, 200)
        name, fields = self.state.events.records[-1]
        self.assertEqual(name, "search_filter")
        self.assertEqual(fields["panels"], {"action": 1, "read": 0})
        self.assertEqual(fields["zero_panels"], 1)
        self.assertEqual(fields["total"], 1)
        self.assertNotIn("query", fields)
        self.assertNotIn("秘密の検索語", json.dumps(fields, ensure_ascii=False))

    def test_client_event_rejects_unknown_event(self):
        status, _ = self.post("/api/client-event", {"event": "settings"})
        self.assertEqual(status, 400)

    def test_client_event_update_notice_keeps_only_enums(self):
        status, _ = self.post(
            "/api/client-event",
            {
                "event": "update_notice",
                "action": "snoozed",
                "version": "0.1.78",
                "critical": True,
                "source": "settings",
                "url": "https://example.invalid/secret",
            },
        )
        self.assertEqual(status, 200)
        name, fields = self.state.events.records[-1]
        self.assertEqual(name, "update_notice")
        self.assertEqual(fields["action"], "snoozed")
        self.assertEqual(fields["version"], "0.1.78")
        self.assertTrue(fields["critical"])
        self.assertEqual(fields["source"], "settings")
        text = json.dumps(fields, ensure_ascii=False)
        self.assertNotIn("http", text)
        self.assertNotIn("secret", text)

    def test_client_event_update_notice_sanitizes_version(self):
        status, _ = self.post(
            "/api/client-event",
            {"event": "update_notice", "action": "prompted", "version": "<script>"},
        )
        self.assertEqual(status, 200)
        _name, fields = self.state.events.records[-1]
        self.assertIsNone(fields["version"])

    def test_client_event_rejects_unknown_update_action(self):
        status, _ = self.post(
            "/api/client-event", {"event": "update_notice", "action": "posted"}
        )
        self.assertEqual(status, 400)

    def test_client_event_settings_open_and_about_link(self):
        status, _ = self.post(
            "/api/client-event",
            {
                "event": "settings_open",
                "source": "first_run",
                "tab": "connection",
                "update_available": False,
            },
        )
        self.assertEqual(status, 200)
        _name, fields = self.state.events.records[-1]
        self.assertEqual(fields["source"], "first_run")
        self.assertEqual(fields["tab"], "connection")
        self.assertFalse(fields["update_available"])
        status, _ = self.post(
            "/api/client-event", {"event": "about", "action": "link", "link": "issues"}
        )
        self.assertEqual(status, 200)
        _name, fields = self.state.events.records[-1]
        self.assertEqual(fields["link"], "issues")

    def test_client_event_rejects_unknown_settings_and_about_values(self):
        status, _ = self.post(
            "/api/client-event",
            {"event": "settings_open", "source": "first_run", "tab": "secret"},
        )
        self.assertEqual(status, 400)
        status, _ = self.post(
            "/api/client-event", {"event": "about", "action": "link", "link": "/issues"}
        )
        self.assertEqual(status, 400)

    def test_search_index_is_reused_until_documents_change_or_database_disappears(self):
        server_module.write_view(self.config, self.view)
        with mock.patch.object(search_module, "sync_index", wraps=search_module.sync_index) as sync:
            for query in ("alpha", "beta", "beta&offset=1"):
                self.assertEqual(self.get("/api/search?q=" + query)[0], 200)
            self.assertEqual(sync.call_count, 1)
            self.view["generated_at"] = "2026-11-21T09:30:00+09:00"
            server_module.write_view(self.config, self.view)
            self.get("/api/search?q=alpha")
            self.assertEqual(sync.call_count, 1)
            self.view["threads"][0]["subject"] = "delta"
            server_module.write_view(self.config, self.view)
            result = json.loads(self.get("/api/search?q=delta")[2])
            self.assertEqual(result["total"], 1)
            self.assertEqual(sync.call_count, 2)
            search_module.search_db_path(self.config).unlink()
            self.assertEqual(json.loads(self.get("/api/search?q=delta")[2])["total"], 1)
            self.assertEqual(sync.call_count, 3)

    def test_search_empty_selection_never_expands_to_all(self):
        for kind in ("fields", "scopes"):
            status, _, _ = self.get("/api/search?q=abc&" + kind + "=")
            self.assertEqual(status, 400)

    def test_archive_honors_fields_or_exclusion_and_pagination(self):
        mail_archive.upsert_messages(mail_archive.archive_path(self.config), [
            dict(self._archive_row(1), subject="orbit", body="extra"),
            dict(self._archive_row(2), subject="north", body="orbit"),
            dict(self._archive_row(3), subject="orbit block", body="extra"),
        ])
        for query, field, expected in (("orbit", "subject", 2), ("orbit", "excerpt", 1),
                                        ("orbit OR north -block", "subject", 2), ("orbit", "due", 0)):
            status, _, body = self.get("/api/search?q=" + quote(query) + "&scopes=mail&fields=" + field)
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body)["total"], expected)

    def test_api_search_returns_json(self):
        status, content_type, body = self.get(
            "/api/search?q=" + quote("検収日程") + "&limit=5"
        )
        self.assertEqual(status, 200)
        self.assertIn("application/json", content_type)
        data = json.loads(body)
        self.assertEqual(data["query"], "検収日程")
        self.assertEqual(data["schema_version"], 4)
        self.assertEqual(data["state"], "ready")
        self.assertEqual(data["sort"], "relevance")
        self.assertGreaterEqual(data["count"], 1)
        first = data["results"][0]
        self.assertEqual(first["key"], "mail:mail:thread:001")
        self.assertEqual(first["kind"], "mail")
        self.assertFalse(first["hidden"])
        self.assertIn("subject", first["matched"])

    def test_api_search_accepts_sort(self):
        status, _, body = self.get(
            "/api/search?q=" + quote("検収") + "&sort=newest"
        )
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["sort"], "newest")

        status, _, body = self.get(
            "/api/search?q=" + quote("検収") + "&sort=unknown"
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["sort"], "relevance")

    def test_api_search_logs_lengths_but_not_query_text(self):
        status, _, _ = self.get("/api/search?q=" + quote("検収日程") + "&limit=5")
        self.assertEqual(status, 200)
        events = [
            fields
            for name, fields in self.httpd.RequestHandlerClass.state.events.records
            if name == "search"
        ]
        self.assertTrue(events)
        event = events[-1]
        self.assertEqual(event["query_length"], 4)
        self.assertEqual(event["limit"], 5)
        self.assertEqual(event["offset"], 0)
        self.assertGreaterEqual(event["hits"], 1)
        self.assertEqual(event["sort"], "relevance")
        self.assertIn("duration_ms", event)
        for field in (
            "lock_wait_ms",
            "prepare_ms",
            "index_sync_ms",
            "index_search_ms",
            "archive_search_ms",
        ):
            self.assertIn(field, event)
            self.assertIsInstance(event[field], int)
            self.assertGreaterEqual(event[field], 0)
        self.assertIn(event["archive_mode"], ("none", "fts5", "like", "skipped"))
        self.assertNotIn("query", event)
        self.assertNotIn("検収日程", str(event))

    def test_api_search_accepts_offset_and_returns_total(self):
        status, _, body = self.get(
            "/api/search?q=" + quote("検収") + "&limit=1&offset=1"
        )
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["offset"], 1)
        self.assertEqual(data["limit"], 1)
        self.assertEqual(data["total"], data["count"])
        self.assertGreaterEqual(data["total"], 2)
        self.assertEqual(len(data["results"]), 1)
        self.assertIn("keys", data)

    def test_api_search_short_query_uses_short_fts(self):
        status, _, body = self.get("/api/search?q=" + quote("検収"))
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["mode"], "fts5")
        self.assertGreaterEqual(data["count"], 1)

    def test_api_search_accepts_or_and_exclusion(self):
        status, _, body = self.get(
            "/api/search?q=" + quote("見積 OR 完了 -検収") + "&scopes=mail,hidden"
        )
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["state"], "ready")
        self.assertEqual(
            [item["key"] for item in data["results"]],
            ["mail:mail:thread:002"],
        )

    def test_api_search_accepts_scopes_and_fields(self):
        status, _, body = self.get(
            "/api/search?q="
            + quote("検収")
            + "&scopes=brief&fields=subject"
        )
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["scopes"], ["brief"])
        self.assertEqual(data["fields"], ["subject"])
        self.assertEqual(
            [item["key"] for item in data["results"]], ["brief:0"]
        )

    def test_api_search_includes_hidden_when_requested(self):
        status, _, body = self.get(
            "/api/search?q=" + quote("完了した検収") + "&scopes=mail,hidden"
        )
        self.assertEqual(status, 200)
        data = json.loads(body)
        hidden = [
            item for item in data["results"]
            if item["key"] == "mail:mail:thread:003"
        ]
        self.assertEqual(len(hidden), 1)
        self.assertTrue(hidden[0]["hidden"])

    def test_api_search_excludes_hidden_by_default_scope(self):
        status, _, body = self.get("/api/search?q=" + quote("検収") + "&scopes=mail")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertNotIn(
            "mail:mail:thread:003",
            [item["key"] for item in data["results"]],
        )

    def test_api_search_ignores_unknown_scopes_and_fields(self):
        status, _, body = self.get(
            "/api/search?q="
            + quote("検収")
            + "&scopes=unknown,brief&fields=unknown,subject"
        )
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["scopes"], ["brief"])
        self.assertEqual(data["fields"], ["subject"])

    def _archive_row(self, index: int, subject: str = "保管検索") -> dict:
        return {
            "id": f"archive-{index}",
            "thread_id": f"archive-thread-{index}",
            "subject": f"{subject} {index:02d}",
            "sender_name": "保管先",
            "sender_email": "archive@example.invalid",
            "to_text": "me@example.invalid",
            "cc_text": "",
            "received_at": f"2026-12-{index + 1:02d}T09:00:00+09:00",
            "sent_at": None,
            "folder": "other",
            "folder_path": "受信トレイ/保管",
            "body": "匿名の本文。",
            "entry_id": f"entry-{index}",
            "store_id": "store-a",
            "internet_message_id_hash": f"mid-{index}",
            "in_reply_to_hash": None,
            "is_from_me": False,
            "unread": False,
            "importance": 1,
        }

    def test_api_search_pages_archive_results(self):
        self.state.view = make_view()
        mail_archive.upsert_messages(
            mail_archive.archive_path(self.config),
            [self._archive_row(index) for index in range(12)],
        )

        pages = []
        for offset in (0, 5, 10):
            status, _, body = self.get(
                "/api/search?q="
                + quote("保管検索")
                + "&limit=5&offset="
                + str(offset)
            )
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["state"], "ready")
            self.assertEqual(data["total"], 12)
            self.assertEqual(data["count"], 12)
            self.assertTrue(data["results"])
            pages.append([item["key"] for item in data["results"]])

        keys = [key for page in pages for key in page]
        self.assertEqual(len(keys), 12)
        self.assertEqual(len(set(keys)), 12)

    def test_api_search_merges_index_and_archive_pages(self):
        self.state.view = make_view(
            make_thread("mail:thread:101", "検収 索引A", "索引の本文。"),
            make_thread("mail:thread:102", "検収 索引B", "索引の本文。"),
        )
        mail_archive.upsert_messages(
            mail_archive.archive_path(self.config),
            [self._archive_row(index, "検収 保管") for index in range(12)],
        )

        pages = []
        for offset in (0, 5, 10):
            status, _, body = self.get(
                "/api/search?q="
                + quote("検収")
                + "&limit=5&offset="
                + str(offset)
            )
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["total"], 14)
            self.assertEqual(data["count"], 14)
            pages.append([item["key"] for item in data["results"]])

        self.assertEqual([len(page) for page in pages], [5, 5, 4])
        keys = [key for page in pages for key in page]
        self.assertEqual(len(set(keys)), 14)

    def test_hidden_is_a_separate_choice_including_when_combined_with_other_kinds(self):
        self.state.view = make_view(
            make_thread("t1", "orbit", ""),
            make_thread("t2", "orbit", "", hidden=True),
        )
        for q in ("orbi", "bi"):
            for scopes in ("hidden", "hidden,brief"):
                with self.subTest(query=q, scopes=scopes):
                    result = json.loads(self.get(f"/api/search?q={q}&scopes={scopes}")[2])
                    self.assertEqual(result["keys"], ["mail:t2"])

    def test_archive_respects_hidden_and_excludes_duplicates_beyond_returned_keys(self):
        threads = [make_thread(f"t{i}", "orbit", "", hidden=i == 2) for i in range(3)]
        for i, thread in enumerate(threads):
            thread["messages"] = [{"id": f"archive-{i}"}]
        self.state.view = make_view(*threads)
        mail_archive.upsert_messages(mail_archive.archive_path(self.config),
                                     [self._archive_row(i, "orbit") for i in range(4)])
        with mock.patch.object(search_module, "MAX_KEYS", 1):
            for offset in range(3):
                result = json.loads(self.get(f"/api/search?q=orbit&scopes=mail&limit=1&offset={offset}")[2])
                self.assertEqual(result["archive_total"], 1)
                self.assertEqual(result["total"], 3)
                self.assertTrue(result["keys_truncated"])
                self.assertEqual(len(result["keys"]), 1)
                self.assertEqual(len(result["results"]), 1)
            self.assertEqual(result["results"][0]["key"], "archive:archive-3")

    def test_api_search_does_not_repeat_matching_index_threads_from_archive(self):
        thread = make_thread("mail:thread:103", "検収 重複", "索引の本文。")
        thread["messages"] = [{"id": "dup-1"}, {"id": "dup-2"}]
        self.state.view = make_view(thread)
        mail_archive.upsert_messages(
            mail_archive.archive_path(self.config),
            [
                dict(self._archive_row(0, "検収 重複"), id="dup-1"),
                dict(self._archive_row(1, "検収 別件"), id="dup-2"),
                self._archive_row(2, "検収 外部"),
            ],
        )

        status, _, body = self.get(
            "/api/search?q=" + quote("検収") + "&limit=10"
        )
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["count"], 2)
        self.assertEqual(len(data["results"]), 2)
        self.assertNotIn(
            "archive:dup-1", [item["key"] for item in data["results"]]
        )
        self.assertNotIn(
            "archive:dup-2", [item["key"] for item in data["results"]]
        )
        self.assertIn(
            "archive:archive-2", [item["key"] for item in data["results"]]
        )

    def test_api_search_failure_returns_json_500(self):
        with mock.patch.object(
            server_module.search_store,
            "search",
            return_value={"state": "error", "count": 0, "results": []},
        ):
            status, content_type, body = self.get("/api/search?q=" + quote("検収"))
        self.assertEqual(status, 500)
        self.assertIn("application/json", content_type)
        self.assertEqual(json.loads(body), {"error": "search_failed"})

    def test_api_search_failure_logs_phase_timings_without_query_text(self):
        with mock.patch.object(
            server_module.search_store, "search", side_effect=RuntimeError("boom")
        ):
            status, _, body = self.get("/api/search?q=" + quote("検収"))
        self.assertEqual(status, 500)
        self.assertEqual(json.loads(body), {"error": "search_failed"})
        events = [
            fields
            for name, fields in self.httpd.RequestHandlerClass.state.events.records
            if name == "search"
        ]
        self.assertTrue(events)
        event = events[-1]
        self.assertEqual(event["index_state"], "error")
        self.assertEqual(event["index_mode"], "error")
        self.assertEqual(event["error"], "RuntimeError")
        for field in (
            "lock_wait_ms",
            "prepare_ms",
            "index_sync_ms",
            "index_search_ms",
            "archive_search_ms",
        ):
            self.assertIn(field, event)
            self.assertIsInstance(event[field], int)
            self.assertGreaterEqual(event[field], 0)
        self.assertIn("archive_mode", event)
        self.assertNotIn("検収", str(event))

    def test_api_search_logs_archive_mode_when_archive_search_fails(self):
        with mock.patch.object(
            server_module.mail_archive, "search", side_effect=RuntimeError("archive")
        ):
            status, _, body = self.get("/api/search?q=" + quote("検収"))
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertTrue(data["partial"])
        events = [
            fields
            for name, fields in self.httpd.RequestHandlerClass.state.events.records
            if name == "search"
        ]
        event = events[-1]
        self.assertEqual(event["archive_mode"], "error")
        self.assertIsInstance(event["archive_search_ms"], int)
        self.assertNotIn("検収", str(event))


if __name__ == "__main__":
    unittest.main()
