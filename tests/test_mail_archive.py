"""検索用メール保管庫のテスト。実データは使わない。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import logging_util, mail_archive, outlook_worker, sources  # noqa: E402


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
    def test_timeout_defers_only_the_stuck_item_then_retries_after_other_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            path = mail_archive.archive_path(config)
            mail_archive.save_cursor(path, folder_index=30, item_offset=150, total_folders=33, cycle=2)
            pos = dict(stage="archive", phase="item", folder_index=30, item_offset=152, total_folders=33, cycle=2)
            with (mock.patch.object(mail_archive, "_archive_payload", return_value={}),
                  mock.patch.object(sources, "_run_worker", side_effect=sources.SourceError(
                      "com_timeout", progress={"last": pos}))):
                mail_archive.backfill_once(config)
                self.assertEqual(mail_archive.status(config)["pending"], 0)
                mail_archive.backfill_once(config)
                self.assertEqual(mail_archive.status(config)["pending"], 1)
                self.assertEqual(self._diag(config)[-1]["pending"], 1)
            attempts = []
            def items(i):
                def item(n):
                    attempts.append((i, n))
                    return f"{i}-{n}"
                return SimpleNamespace(Count=154 if i == 30 else 1, Item=item)
            folders = [(SimpleNamespace(Items=items(i)), "other") for i in range(33)]
            with (mock.patch.object(outlook_worker, "_outlook", return_value=(None, mock.Mock())),
                  mock.patch.object(outlook_worker, "_folder_specs", return_value=folders),
                  mock.patch.object(outlook_worker, "_archive_record", side_effect=lambda val, **kw: _row(id=val))):
                payload = {"archive_db": str(path), "archive_batch_size": 2}
                self.assertFalse(outlook_worker._archive_collect(payload)["done"])
                self.assertEqual(attempts, [(30, 151), (30, 152), (30, 154), (31, 1), (32, 1)])
                self.assertEqual(mail_archive.load_cursor(path)["folder_index"], 33)
                self.assertTrue(outlook_worker._archive_collect(payload)["done"])
                self.assertEqual(attempts[-1], (30, 153))
                self.assertEqual(mail_archive.status(config)["messages"], 6)
                self.assertEqual(mail_archive.status(config)["pending"], 0)
                self.assertEqual(mail_archive.load_cursor(path)["cycle"], 3)

    def test_failed_checkpoint_and_non_item_timeouts_do_not_skip_messages(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "archive.db"
            folder = SimpleNamespace(Items=SimpleNamespace(Count=3, Item=lambda n: n))
            original = mail_archive.upsert_messages
            def store(file, rows):
                if rows[0]["id"] == "3":
                    raise OSError()
                return original(file, rows)
            with (mock.patch.object(outlook_worker, "_outlook", return_value=(None, mock.Mock())),
                  mock.patch.object(outlook_worker, "_folder_specs", return_value=[(folder, "other")]),
                  mock.patch.object(outlook_worker, "_archive_record", side_effect=lambda val, **kw: _row(id=str(val))),
                  mock.patch.object(mail_archive, "upsert_messages", side_effect=store)):
                result = outlook_worker._archive_collect({"archive_db": str(path), "archive_batch_size": 2})
                self.assertFalse(result["ok"])
            self.assertEqual(mail_archive.load_cursor(path)["item_offset"], 2)
            for phase in ("store", "folder", "done"):
                for _ in range(2):
                    mail_archive._remember_timeout(path, {"last": dict(stage="archive", phase=phase,
                        folder_index=0, item_offset=2, cycle=0, total_folders=1)})
            self.assertEqual(mail_archive.deferred_positions(path), [])

    def test_fts_deletes_only_once_for_a_batch_of_updates_and_never_for_inserts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = mail_archive.archive_path({"app": {"data_dir": tmp}})
            queries = []
            connect = mail_archive._connect

            def traced(path):
                db = connect(path)
                db.set_trace_callback(lambda sql: queries.append(sql)
                                      if sql.startswith("DELETE FROM archive_fts WHERE") else None)
                return db

            rows = [_row(id=str(i)) for i in range(20)]
            with mock.patch.object(mail_archive, "_connect", side_effect=traced):
                mail_archive.upsert_messages(path, rows)
                self.assertEqual(queries, [])
                mail_archive.upsert_messages(path, [dict(r, body="更新") for r in rows]
                                             + [_row(id="0", body="最終版")])
                self.assertEqual(len(queries), 1)
            db = connect(path)
            try:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM archive_fts").fetchone()[0], 20)
                self.assertEqual(db.execute("SELECT body FROM archive_fts WHERE id='0'").fetchone()[0],
                                 "最終版")
            finally:
                db.close()

    def test_background_archive_rests_and_backs_off_until_recovery(self):
        stop = mock.Mock()
        stop.is_set.return_value = False
        delays = []

        def wait(seconds):
            delays.append(seconds)
            if len(delays) == 7:
                stop.is_set.return_value = True
            return stop.is_set.return_value

        stop.wait.side_effect = wait
        partial = {"ok": True, "done": False}
        failed = {"ok": False}
        with mock.patch.object(mail_archive, "backfill_once",
                               side_effect=[partial, failed, failed, partial, failed, {"ok": True, "done": True}]), \
                mock.patch.object(mail_archive.time, "monotonic", side_effect=[0, 42] + [50] * 10):
            mail_archive.backfill_loop({}, stop)
        self.assertEqual(delays, [60, 84, 60, 120, 30, 60, 1800])

    def test_shutdown_during_startup_skips_backfill(self):
        stop = mock.Mock()
        stop.is_set.side_effect = [False, True]
        stop.wait.return_value = True
        with mock.patch.object(mail_archive, "backfill_once") as backfill:
            mail_archive.backfill_loop({}, stop)
        backfill.assert_not_called()

    def test_upsert_and_search_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            mail_archive.upsert_messages(
                mail_archive.archive_path(config), [_row()]
            )
            result = mail_archive.search(config, "見積")
            self.assertEqual(result["mode"], "fts5")
            self.assertEqual(result["total"], 1)
            self.assertEqual(result["hits"][0]["kind"], "mail_archive")
            self.assertEqual(result["hits"][0]["entry_id"], "entry-a")

    def test_foreground_request_yields_after_current_mail_and_resumes_at_next(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "archive.db"
            positions = []
            def read(n):
                positions.append(n)
                if n == 1:
                    sources._yield_archive()
                return n
            folder = SimpleNamespace(Items=SimpleNamespace(Count=3, Item=read))
            with (mock.patch.object(outlook_worker, "_outlook", return_value=(None, mock.Mock())),
                  mock.patch.object(outlook_worker, "_folder_specs", return_value=[(folder, "other")]),
                  mock.patch.object(outlook_worker, "_archive_record", side_effect=lambda val, **kw: _row(id=str(val)))):
                for turn in (1, 2):
                    root = Path(tmp) / str(turn)
                    root.mkdir()
                    payload = {"mode":"archive", "archive_db":str(path), "progress_path":str(root / "progress")}
                    with sources._worker_slot(payload):
                        result = outlook_worker._archive_collect(payload)
                    self.assertEqual(result["done"], turn == 2)
                    self.assertEqual(positions, [1] if turn == 1 else [1,2,3])
                    self.assertIsNone(sources._ARCHIVE_YIELD)

    def test_short_word_uses_short_fts_without_body_like_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app":{"data_dir":tmp}}
            path = mail_archive.archive_path(config)
            mail_archive.upsert_messages(path, [_row(id=str(i)) for i in range(12)])
            statements = []
            db = mail_archive._connect(path)
            db.set_trace_callback(statements.append)
            with mock.patch.object(mail_archive, "_connect", return_value=db):
                result = mail_archive.search(config, "回答", limit=3, offset=4, exclude_ids=["2"])
            self.assertEqual(result["mode"], "fts5")
            self.assertEqual(result["total"], 11)
            self.assertEqual(len(result["hits"]), 3)
            self.assertFalse(any(" LIKE " in stmt for stmt in statements))
            self.assertTrue(any(" MATCH " in stmt for stmt in statements))
            for offset, limit in ((50, 5), (0, 0)):
                result = mail_archive.search(config, "回答", limit=limit, offset=offset)
                self.assertEqual((result["hits"], result["total"]), ([], 12))

    def test_short_index_backfills_existing_archive_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app":{"data_dir":tmp}}
            path = mail_archive.archive_path(config)
            mail_archive.upsert_messages(path, [_row(id=str(i)) for i in range(12)])
            db = mail_archive._connect(path)
            try:
                db.execute("DROP TABLE archive_fts_short")
                db.execute("DELETE FROM archive_meta WHERE key IN ('short_fts', 'short_index')")
                db.commit()
            finally:
                db.close()

            statements = []
            real_connect = mail_archive._connect

            def traced(db_path):
                connection = real_connect(db_path)
                connection.set_trace_callback(statements.append)
                return connection

            with mock.patch.object(mail_archive, "_connect", side_effect=traced):
                result = mail_archive.search(config, "回答", limit=3, offset=4)
            self.assertEqual(result["mode"], "fts5")
            self.assertEqual(result["total"], 12)
            self.assertEqual(len(result["hits"]), 3)
            self.assertFalse(any(" LIKE " in stmt for stmt in statements))
            check = mail_archive._connect(path)
            try:
                self.assertEqual(mail_archive._state_get(check, "short_index"), "ready")
            finally:
                check.close()

    def test_warm_short_index_builds_pending_archive_in_background_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app":{"data_dir":tmp}}
            path = mail_archive.archive_path(config)
            mail_archive.upsert_messages(path, [_row(id=str(i)) for i in range(12)])
            db = mail_archive._connect(path)
            try:
                db.execute("DROP TABLE archive_fts_short")
                db.execute("DELETE FROM archive_meta WHERE key IN ('short_fts', 'short_index')")
                db.commit()
            finally:
                db.close()
            # ウォームアップ中は検索を待たせず、LIKE に落とす。
            with mock.patch.object(mail_archive, "_SHORT_BUILDING", True):
                during = mail_archive.search(config, "回答", limit=3)
            self.assertEqual(during["mode"], "like")
            self.assertTrue(mail_archive.warm_short_index(config))
            after = mail_archive.search(config, "回答", limit=3)
            self.assertEqual(after["mode"], "fts5")
            self.assertEqual(after["total"], 12)
            self.assertFalse(mail_archive.warm_short_index(config))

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

    def test_only_changes_to_archived_mail_invalidate_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            path = mail_archive.archive_path(config)
            self.assertFalse(path.exists())
            empty = mail_archive.revision(config)
            self.assertFalse(path.exists())
            mail_archive.upsert_messages(path, [_row()])
            first = mail_archive.revision(config)
            self.assertNotEqual(first, empty)
            with mock.patch.object(mail_archive, "_fts_insert", wraps=mail_archive._fts_insert) as insert:
                mail_archive.upsert_messages(path, [_row()])
                mail_archive.save_cursor(path, folder_index=1, cycle=2)
                self.assertEqual(mail_archive.revision(config), first)
                insert.assert_not_called()
                mail_archive.upsert_messages(path, [_row(body="更新")])
                insert.assert_called_once()
                self.assertNotEqual(mail_archive.revision(config), first)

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
                    "worker_cpu_ms": 137,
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
            self.assertEqual(event["worker_cpu_ms"], 137)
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
