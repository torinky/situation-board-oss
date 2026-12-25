"""段階6。匿名のメール、模擬した COM とワーカー以外には接続しない。"""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from situation_board import flag_sync, mail_cache, outlook_worker as worker, sources, work
from situation_board.models import MailMessage, Thread

NONE = {"flag": "none", "due": None}
FLAG = {"flag": "flagged", "due": None}
DATE = {"flag": "flagged", "due": "2026-12-25"}
OTHER = {"flag": "flagged", "due": "2026-12-24"}


class FakeMail:
    def __init__(self, key="raw-entry"):
        self.EntryID = key
        self.Parent = SimpleNamespace(StoreID="raw-store")
        self.Class = 43
        self.MessageClass = "IPM.Note"
        self.ReminderSet = False
        self.IsMarkedAsTask = True
        self.TaskDueDate = None
        self.TaskCompletedDate = None
        self.saves = 0
        self.lost = False

    def ClearTaskFlag(self):
        self.IsMarkedAsTask = False
        self.TaskDueDate = None

    def MarkAsTask(self, mode):
        if mode != 4:
            raise AssertionError()
        self.IsMarkedAsTask = True
        self.TaskDueDate = None

    def Save(self):
        self.saves += 1
        if self.lost:
            raise TimeoutError()


class WorkerTest(unittest.TestCase):
    def setUp(self):
        self.mail = FakeMail()
        self.calls = []
        self.namespace = SimpleNamespace(GetItemFromID=self.find)
        self.app = SimpleNamespace(GetNamespace=lambda _: self.namespace)
        self.com = SimpleNamespace(CoUninitialize=lambda: None)
        self.start = patch.object(worker, "_outlook", return_value=(self.com, self.app)).start()
        self.addCleanup(patch.stopall)

    def find(self, entry, store):
        self.calls.append((entry, store))
        return self.mail

    def run_flag(self, old=FLAG, new=DATE, **options):
        return worker._task_flag_command({"entry_id": "raw-entry", "store_id": "raw-store",
                                          "mode": "set_task_flag", "expected": old, "desired": new, **options})

    def test_batch_uses_one_session_and_reads_each_target(self):
        other = FakeMail("second")
        self.namespace.GetItemFromID = lambda entry, store: self.mail if entry == self.mail.EntryID else other
        items = [{"mode": "set_task_flag", "expected": FLAG, "desired": NONE, "entry_id": m.EntryID,
                  "store_id": "raw-store"} for m in [self.mail, other]]
        other.TaskDueDate = datetime(2026, 12, 25)
        result = worker._complete_flags({"items": items})
        self.assertEqual([r["status"] for r in result["results"]], ["ok", "conflict"])
        self.start.assert_called_once()
        self.assertEqual((self.mail.saves, other.saves), (1, 0))

    def test_write_readback_idempotence_clear_and_restore(self):
        self.assertEqual(self.run_flag()["actual"], DATE)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.run_flag()["status"], "ok")
        self.assertEqual(self.mail.saves, 1)
        self.assertEqual(self.run_flag(DATE, NONE)["actual"], NONE)
        self.assertEqual(self.run_flag(NONE, FLAG)["actual"], FLAG)
        self.assertEqual(self.mail.saves, 3)
        self.assertEqual(set(self.calls), {("raw-entry", "raw-store")})

    def test_naive_local_due_date_does_not_shift_when_pywin32_sends_utc(self):
        class OutlookTimeZoneMail(FakeMail):
            def __init__(self):
                self._due = None
                super().__init__()

            @property
            def TaskDueDate(self):
                if self._due is None:
                    return None
                return self._due.replace(tzinfo=timezone.utc)

            @TaskDueDate.setter
            def TaskDueDate(self, value):
                if value is None:
                    self._due = None
                elif getattr(value, "tzinfo", None) is None:
                    # JST の naive 値を pywin32 が UTC に直し、Outlook が壁時計として保存する。
                    self._due = value - timedelta(hours=9)
                else:
                    self._due = value.astimezone(timezone.utc).replace(tzinfo=None)

        self.mail = OutlookTimeZoneMail()
        result = self.run_flag(FLAG, DATE)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["actual"], DATE)

    def test_conflict_missing_moved_wrong_store_and_forbidden(self):
        self.assertEqual(self.run_flag(NONE)["status"], "conflict")
        self.assertEqual(self.run_flag(store_id="other")["reason"], "item_not_found")
        self.assertEqual(self.run_flag(entry_id="other")["reason"], "item_not_found")
        self.assertEqual(self.run_flag(store_id="")["reason"], "item_not_found")
        self.mail.ReminderSet = True
        self.assertEqual(self.run_flag()["reason"], "reminder")
        self.namespace.GetItemFromID = lambda *_: (_ for _ in ()).throw(LookupError())
        self.assertEqual(self.run_flag()["reason"], "item_not_found")
        self.start.side_effect = PermissionError("access denied")
        self.assertEqual(self.run_flag()["reason"], "access_denied")
        self.start.side_effect = RuntimeError("outlook_not_running")
        self.assertEqual(self.run_flag()["reason"], "outlook_not_running")
        self.assertEqual(self.mail.saves, 0)

    def test_read_only_and_uncertain_save(self):
        self.assertEqual(self.run_flag(mode="read_task_flag")["actual"], FLAG)
        self.assertEqual(self.mail.saves, 0)
        self.mail.lost = True
        self.assertEqual(self.run_flag()["status"], "unknown")
        self.assertEqual(self.run_flag(mode="read_task_flag")["actual"], DATE)
        self.assertEqual(self.mail.saves, 1)



class OutlookTaskViewTest(unittest.TestCase):
    def test_view_filter_and_ids_and_private_rows(self):
        raw = [{"Subject": "公開項目", "Sensitivity": 0, "MessageClass": "IPM.Note", "EntryID": "first"},
               {"Subject": "漏らさない", "Sensitivity": 2, "MessageClass": "IPM.Task", "EntryID": "second"},
               {"Subject": "漏らさない", "Sensitivity": None, "MessageClass": "IPM.Task", "EntryID": "third"}]

        class Table:
            Columns = SimpleNamespace(RemoveAll=lambda: None, Add=lambda col: None)
            GetRowCount = lambda self: 3
            EndOfTable = property(lambda self: not raw)
            GetNextRow = lambda self: SimpleNamespace(Item=raw.pop(0).__getitem__)

        calls = []
        folder = SimpleNamespace(CurrentView=SimpleNamespace(Filter="view-condition"), StoreID="raw-store",
                                GetTable=lambda arg: calls.append(arg) or Table())
        ns = SimpleNamespace(GetDefaultFolder=lambda i: calls.append(i) or folder)
        data = worker._todo_rows(ns)
        self.assertEqual(calls, [28, "@SQL=view-condition"])
        self.assertEqual(data["count"], 3)
        self.assertEqual([row["title"] for row in data["items"]], ["公開項目", None, None])
        self.assertEqual(data["items"][0]["key"], work.digest("outlook", "raw-store", "first"))
        for text in ("raw-store", "first", "second", "third", "漏らさない", "view-condition"):
            self.assertNotIn(text, json.dumps(data, ensure_ascii=False))
        folder.CurrentView.Filter = None
        with self.assertRaises(ValueError):
            worker._todo_rows(ns)
        self.assertEqual(calls, [28, "@SQL=view-condition", 28])
        for condition in ("@SQL=view-condition", ""):
            folder.CurrentView.Filter = condition
            raw.extend([{"EntryID": str(i), "MessageClass": "IPM.Task"} for i in range(3)])
            self.assertEqual(worker._todo_rows(ns)["count"], 3)
            self.assertEqual(calls[-1], condition)
        with patch.object(sources, "_run_worker", return_value=(0, json.dumps(data), "")):
            self.assertEqual(flag_sync.todo_view(), data)
        data["items"][1] = data["items"][0]
        with patch.object(sources, "_run_worker", return_value=(0, json.dumps(data), "")):
            self.assertEqual(flag_sync.todo_view()["status"], "failed")


class FlagFlowTest(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.opts = {"enabled": True, "mode": "auto", "flag_sync": "explicit"}
        self.cfg = {"app": {"data_dir": root.name}, "sources": {"outlook": self.opts}}
        self.messages = [MailMessage(id=str(i), store_id="raw-store", entry_id="raw-entry"+str(i),
                                     sender_name="", subject="匿名", task_flag="flagged",
                                     received_at="2026-12-19T00:00:00+09:00") for i in range(2)]
        self.threads = [{"id": m.id, "subject": "匿名", "category": "act",
                         "task_flags": work.describe(Thread(id=m.id, subject=m.subject, messages=[m]))}
                        for m in self.messages]
        self.full = {"threads": self.threads}
        self.board = work.WorkBoard()
        self.calls = []
        self.reply = None
        cache_time = "2026-12-20T00:00:00+09:00"
        mail_cache.update(self.cfg, self.messages, as_of=cache_time, days=10)
        self.saved = mail_cache.cache_saved_at(self.cfg)

    def show(self):
        self.board.present(self.cfg, {}, self.full, self.full)
        return self.full["work"]

    def item(self, index):
        return next(j for j in self.show()["items"] if str(index) in j["threads"])

    def fake(self, payload):
        self.calls.append(payload)
        return self.reply or {"status": "ok", "actual": payload["desired"]}

    def act(self, action, index=0, view=None, **extra):
        job = view or self.item(index)
        payload = {"action": action, "key": job["key"], "version": job["flag_sync"]["version"], **extra}
        return flag_sync.apply(self.board, self.cfg, {}, self.full, self.messages, payload, self.fake)

    def test_completion_during_classification_updates_same_message_in_new_snapshot_only(self):
        from copy import deepcopy
        fresh, mail = deepcopy(self.full), deepcopy(self.messages)
        job, confirmed = self.item(0), {}
        payload = {"action":"complete", "key":job["key"], "version":job["flag_sync"]["version"]}
        flag_sync.apply(self.board, self.cfg, {}, self.full, self.messages, payload, self.fake, observed=confirmed)
        self.assertEqual(len(confirmed), 1)
        self.assertEqual(mail[0].task_flag, "flagged")
        flag_sync.reconcile_observed(fresh, mail, confirmed)
        self.assertEqual([m.task_flag for m in mail], ["none", "flagged"])
        self.assertEqual([t["task_flags"][0]["flag"] for t in fresh["threads"]], ["none", "flagged"])

    def test_batch_isolated_confirmations_and_unknown_outcome(self):
        jobs = [self.item(i) for i in range(2)]
        inputs = [{"key": j["key"], "version": j["flag_sync"]["version"]} for j in jobs]

        def worker(payload, timeout):
            self.assertEqual(payload["mode"], "complete_flags")
            rows = payload["items"]
            self.assertEqual([r["desired"] for r in rows], [flag_sync.NONE] * 2)
            return 0, json.dumps({"results": [{"status": "ok", "actual": flag_sync.NONE},
                                             {"status": "conflict", "actual": DATE}]}), ""

        with patch.object(sources, "_run_worker", side_effect=worker) as invoke:
            result = flag_sync.complete_many(self.board, self.cfg, {}, self.full, self.messages, inputs)
            self.assertEqual([r["status"] for r in result], ["ok", "conflict"])
            self.assertEqual(self.item(1)["flag_sync"]["confirmed"], DATE)
            self.assertTrue(self.item(0)["flag_sync"]["done"])
            self.assertEqual(invoke.call_count, 1)
            again = flag_sync.complete_many(self.board, self.cfg, {}, self.full, self.messages, inputs)
            self.assertEqual([r["status"] for r in again], ["rejected", "rejected"])
            self.assertEqual(invoke.call_count, 1)
            for bad in ([], [inputs[0]] * 2, inputs * 11, [{**inputs[0], "action": "undo"}]):
                with self.assertRaises(ValueError):
                    flag_sync.complete_many(self.board, self.cfg, {}, self.full, self.messages, bad)
        self.act("undo")
        self.act("discard", 1)
        inputs = [{"key": j["key"], "version": j["flag_sync"]["version"]} for j in (self.item(0), self.item(1))]
        with patch.object(sources, "_run_worker", side_effect=sources.SourceError("com_timeout")) as invoke:
            lost = flag_sync.complete_many(self.board, self.cfg, {}, self.full, self.messages, inputs)
            self.assertEqual([r["status"] for r in lost], ["unknown", "unknown"])
            self.assertEqual(invoke.call_count, 1)
            self.assertTrue(all(self.item(i)["flag_sync"]["status"] == "unknown" for i in range(2)))

    def test_flag_delta_is_small_reused_and_expires_at_next_snapshot(self):
        path = mail_cache.cache_path(self.cfg)
        before = path.read_bytes()
        self.show()
        with patch.object(self.board, "reconcile", wraps=self.board.reconcile) as reconcile:
            self.act("complete")
            self.assertEqual(self.item(0)["role"], "done")
            self.assertEqual(self.item(1)["role"], "mine")
            reconcile.assert_not_called()
        self.assertEqual(path.read_bytes(), before)
        delta = path.with_name("mail-flag-cache.json")
        saved_delta = delta.read_bytes()
        for secret in ("raw-store", "raw-entry", "匿名"):
            self.assertNotIn(secret, saved_delta.decode())
        def flags():
            return {m.id: m.task_flag for m in mail_cache.load_snapshot(self.cfg, days=10)[1]}
        self.assertEqual(flags(), {"0": "none", "1": "flagged"})
        mail_cache.update(self.cfg, [], as_of=self.saved, days=10)
        self.assertEqual(flags()["0"], "none")
        # 取得時刻が同じでも別世代の差分を復活させない。
        msg = self.messages[0]
        mail_cache.update(self.cfg, [], as_of=self.saved, days=10, flag_changes=[
            {"entry_id": msg.entry_id, "store_id": msg.store_id, "task_flag": "flagged"}])
        delta.write_bytes(saved_delta)
        self.assertEqual(flags()["0"], "flagged")

    def test_set_complete_restart_undo_and_cache(self):
        first = self.item(0)
        self.act("set_due", due=DATE["due"])
        self.assertEqual(self.item(0)["due"], DATE["due"])
        with self.assertRaises(ValueError):
            self.act("set_due", view=first, due=OTHER["due"])
        self.act("complete")
        self.board = work.WorkBoard()
        self.assertEqual(self.item(0)["role"], "done")
        self.assertNotIn(first["key"], self.show()["today"])
        self.assertEqual(self.calls[-1]["desired"], NONE)
        self.act("undo")
        self.assertEqual(self.item(0)["role"], "mine")
        self.assertEqual(self.calls[-1]["desired"], DATE)
        self.assertEqual(self.item(0)["due"], DATE["due"])
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(mail_cache.cache_saved_at(self.cfg), self.saved)
        restored = mail_cache.load_snapshot(self.cfg, days=10)[1]
        self.assertEqual(next(m for m in restored if m.id == "0").due_hint, DATE["due"])
        self.assertNotIn(b"raw-entry", (self.root/"work.sqlite3").read_bytes())
        self.assertNotIn("raw-store", json.dumps(self.show()))

    def test_two_failures_timeout_requires_readback_no_repeat(self):
        self.reply = {"status":"unknown", "reason":"com_timeout"}
        self.act("complete")
        self.reply = {"status":"failed", "reason":"outlook_not_running"}
        self.act("set_due", 1, due=DATE["due"])
        self.board = work.WorkBoard()
        self.assertEqual(self.show()["pending_flags"], 2)
        self.assertEqual(self.item(0)["role"], "done")
        with self.assertRaises(ValueError):
            self.act("retry")
        self.reply = {"status":"ok", "actual":NONE}
        self.act("check")
        self.assertEqual(self.calls[-1]["mode"], "read_task_flag")
        self.assertEqual(self.show()["pending_flags"], 1)
        self.assertEqual(self.item(0)["role"], "done")
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(self.item(1)["flag_sync"]["reason"], "outlook_not_running")

    def test_conflict_retry_checks_current_and_undo_restores_no_date(self):
        self.reply = {"status":"conflict", "actual": OTHER}
        observed = self.act("set_due", due=DATE["due"])
        self.assertEqual(observed["status"], "conflict")
        self.assertFalse(observed["matches_wanted"])
        self.assertNotIn(OTHER["due"], json.dumps(observed))
        state = self.item(0)["flag_sync"]
        self.assertEqual((state["confirmed"], state["desired"]), (OTHER, DATE))
        self.reply = None
        retried = self.act("retry")
        self.assertTrue(retried["matches_wanted"])
        self.assertTrue(retried["due_changed"])
        self.assertEqual(self.calls[-1]["expected"], OTHER)
        self.act("complete", 1)
        self.act("undo", 1)
        self.assertEqual(self.calls[-1]["desired"], FLAG)

    def test_external_change_and_removal_and_completed(self):
        src = self.threads[0]["task_flags"][0]
        src.update(DATE)
        self.assertEqual(self.item(0)["due"], DATE["due"])
        src.update(NONE)
        self.assertFalse(any("0" in j["threads"] for j in self.show()["items"]))
        src.update(flag="completed")
        self.assertEqual(self.item(0)["role"], "done")
        self.assertFalse(self.calls)

    def test_reject_read_only_bad_target_and_changed_latest(self):
        first = self.item(0)
        with patch.dict(self.opts, flag_sync="read"), self.assertRaises(ValueError):
            self.act("complete")
        with patch.object(self.messages[0], "store_id", "unrelated"), self.assertRaises(ValueError):
            self.act("complete")
        with self.assertRaises(ValueError):
            self.act("set_due", due="2026-02-30")
        self.threads[0]["task_flags"][0]["latest"] = False
        self.threads[0]["task_flags"].append(dict(self.threads[0]["task_flags"][0], latest=True, key="new"))
        with self.assertRaises(ValueError):
            self.act("complete", view=first)
        self.assertFalse(self.calls)

    def test_pending_conflict_discard_is_local_only(self):
        self.reply = {"status":"conflict", "actual": OTHER}
        self.act("complete")
        discarded = self.act("discard")
        self.assertEqual(discarded["status"], "ok")
        self.assertFalse(discarded["matches_wanted"])
        self.assertFalse(discarded["done"])
        self.assertEqual(self.item(0)["role"], "mine")
        self.assertEqual(self.item(0)["due"], OTHER["due"])
        self.assertEqual(len(self.calls), 1)

    def test_undo_missing_mark_does_not_create_one(self):
        self.threads[0]["task_flags"][0].update(NONE)
        self.messages[0].task_flag = "none"
        self.board.change(self.cfg, {}, self.threads, {"action":"personal", "thread_id":"0"})
        self.act("complete")
        self.act("undo")
        self.assertEqual(self.calls[-1]["desired"], NONE)
        self.assertEqual(self.item(0)["role"], "mine")

    def test_delta_reads_only_flags_on_older_messages_and_matches_store(self):
        from situation_board import build
        mail = SimpleNamespace(Class=43, EntryID="raw-entry0", StoreID="raw-store", IsMarkedAsTask=True,
                               TaskDueDate=datetime(2026, 12, 25), LastModificationTime=datetime(2026, 12, 20))
        calls = []
        items = SimpleNamespace(Sort=lambda *args: None, GetFirst=lambda: mail, GetNext=lambda: None)
        folder = SimpleNamespace(Items=SimpleNamespace(Restrict=lambda expr: calls.append(expr) or items))
        changes = worker._changed_flags(folder, "ReceivedTime", "2026-12-20 00:00", 5, float("inf"))
        self.assertIn("[LastModificationTime]", calls[0])
        self.assertNotIn(" OR ", calls[0])
        self.assertEqual(changes[0]["due_hint"], DATE["due"])
        changes.append(dict(changes[0], store_id="wrong", entry_id="raw-entry1"))
        data = json.dumps({"ok": True, "as_of": self.saved, "messages": [], "flag_changes": changes})
        with patch.object(sources, "is_windows", return_value=True), patch.object(
                sources, "_run_worker", return_value=(0, data, "")) as call:
            result = sources.load_live(self.cfg, overlap_days=1)
            self.assertTrue(call.call_args.args[0]["flag_delta"])
        build._merge_mail_cache(self.cfg, result, 10)
        restored = mail_cache.load_messages(self.cfg, as_of=self.saved, days=10)
        self.assertEqual({m.id: m.due_hint for m in restored}, {"0": DATE["due"], "1": None})

    def test_display_range_does_not_drop_flags_but_retention_precedes_work(self):
        # 同じ会話でも1通ごとに計上する。古い分は仕事を作る前の保持期間で落ちる。
        mails = [MailMessage(id=str(i), store_id="store", entry_id=str(i), sender_name="",
                             subject="匿名", task_flag="flagged", received_at=(
                                 "2026-12-17" if i < 8 else "2026-09-10") + "T00:00:00+09:00",
                             due_hint="2026-12-21" if i % 2 else None) for i in range(57)]
        for messages, expected in ((mails, 57), (mails[:8], 8)):
            row = {"id": "x", "subject": "匿名", "category": "wait",
                   "task_flags": work.describe(Thread(id="x", subject="匿名", messages=messages))}
            for visible in ([], [dict(row)]):
                view = {"threads": visible}
                self.board.present(self.cfg, {}, {"threads": [row]}, view)
                self.assertEqual(len(view["work"]["items"]), expected)
                self.assertEqual(len(view["work"]["today"]), expected // 2)
        # 初回の取得とは別に、既定の保持期間を通した後の結果を確認する。
        with tempfile.TemporaryDirectory() as folder:
            cfg = {"app": {"data_dir": folder}}
            kept = mail_cache.update(cfg, mails, as_of=self.saved, days=30)
            self.assertEqual({m.id for m in kept}, {str(i) for i in range(8)})

    def test_probe_and_write_distinguish_timeout_from_access_failure(self):
        for code in ("outlook_not_running", "com_timeout", "access_denied"):
            with patch.object(sources, "_run_worker", side_effect=sources.SourceError(code)):
                self.assertEqual(flag_sync.run({"mode": "probe"}), {"status": "failed", "reason": code})
                self.assertEqual(flag_sync.run({"mode": "set_task_flag"})["status"], "unknown")
        with patch.object(sources, "_run_worker", return_value=(0, '{"ok":true}', "")) as call:
            self.assertEqual(flag_sync.run({"mode": "probe"}), {"status": "ok"})
            call.assert_called_once_with({"mode": "probe"}, timeout=15)

    def test_isolated_python_finds_this_release_without_environment_paths(self):
        import subprocess
        import sys
        from situation_board.config import outlook_worker_command

        root = Path(__file__).resolve().parents[1]
        app = subprocess.run([sys.executable, "-I", "-X", "utf8", str(root / "run.py"), "--version"],
                             cwd=self.root, capture_output=True, check=True, timeout=20)
        self.assertTrue(app.stdout.strip())
        command = outlook_worker_command()
        command.insert(1, "-I")
        # 不正な設定要求は COM に触る前に入口で拒否する。
        isolated = subprocess.run(command, cwd=self.root, input=b'{"mode":"set_task_flag"}',
                                  capture_output=True, check=True, timeout=20)
        self.assertEqual(json.loads(isolated.stdout), {"status": "failed", "reason": "invalid"})
