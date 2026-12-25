"""匿名の API 応答から仕事の表示までを検証する。"""
import io
import json
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
from contextlib import closing

from situation_board import build, config, mail_cache, outlook_worker, settings, sources, ticket_feed, ticket_source, work
from situation_board.classify import build_threads
from situation_board.view_range import filter_view
from situation_board.models import MailMessage, Thread


class TicketTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "user.json"
        self.path.write_text('{"other":42,"sources":{"gitlab":{"extra":1}}}')
        self.config = config.load_config(Path(__file__).resolve().parents[1] / "config/config.example.json")
        self.config["app"]["data_dir"] = str(self.root)
        self.config["_meta"]["user_config_path"] = str(self.path)
        for name in ("gitlab", "redmine"):
            self.config["sources"][name] = {"enabled": name == "gitlab", "base_url": "https://tickets.test",
                                            "api_key_env": "MOCK_TICKET_KEY", "project_ids": [101, 202]}
        env = patch.dict(os.environ, MOCK_TICKET_KEY="anonymous")
        env.start()
        self.addCleanup(env.stop)
        self.view = ticket_source.settings_view(self.config)
        self.source = ticket_source.TicketSource(self.config, "gitlab", self.view["gitlab"])
        self.now = datetime(2026, 11, 11, 9, tzinfo=timezone.utc)
        self.feed = {"service": "gitlab", "base_url": self.source.base, "projects": [], "revision": 0}
        self.snapshots = {}
        self.api = patch.object(self.source, "get", side_effect=self.gitlab).start()
        self.addCleanup(patch.stopall)
        self.calls = []
        self.failure = None

    def test_settings_safe_pair_backup_and_disable(self):
        draft = settings.settings_view(self.config)
        self.assertNotIn("anonymous", json.dumps(draft))
        draft["integrations"]["gitlab"]["project_ids"] = [202, 101, 202]
        saved = settings.save_settings(self.config, draft)
        actual = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(actual["other"], 42)
        self.assertEqual(actual["sources"]["gitlab"]["extra"], 1)
        self.assertEqual(saved["integrations"]["gitlab"]["project_ids"], [101, 202])
        self.assertNotIn("anonymous", json.dumps(actual))
        self.assertTrue(list(self.root.glob("*.bak")))
        for key, value in [("base_url", "https://other.test"), ("api_key_env", "OTHER"),
                           ("project_ids", []), ("project_ids", [-1]), ("interval_minutes", 0)]:
            with self.subTest(field=key), self.assertRaises(ValueError):
                ticket_source.updates(self.config, {**self.view, "gitlab": {**self.view["gitlab"], key: value}})
        self.assertFalse(ticket_source.updates(self.config, {"service": "off"})["gitlab"]["enabled"])

    def test_comment_scope_and_settings_loss_prevention(self):
        original = self.path.read_bytes()
        with patch("shutil.copy2", side_effect=OSError("unavailable")), self.assertRaises(OSError):
            settings.write_user_config(self.path, {"sources": {"outlook": {"flag_sync": "explicit"}}})
        self.assertEqual(original, self.path.read_bytes())
        self.path.write_text("{")
        with self.assertRaises(ValueError):
            settings.write_user_config(self.path, {})
        self.assertEqual(self.path.read_text(), "{")
        options = self.view["gitlab"]
        options["comment_project_ids"] = [303]
        with self.assertRaisesRegex(ValueError, "ticket_comment_scope"):
            ticket_source.updates(self.config, self.view)
        options["comment_project_ids"] = [101]
        with patch.object(ticket_source.TicketSource, "get", side_effect=ticket_source.TicketError("forbidden")), \
                self.assertRaisesRegex(ValueError, "ticket_comment_scope"):
            ticket_source.updates(self.config, self.view)
        permit = {**{k: options[k] for k in ("base_url", "api_key_env")}, "user_id": 9, "project_ids": [101]}
        self.config["sources"]["gitlab"]["comment_target"] = permit
        with patch.object(ticket_source.TicketSource, "get", side_effect=AssertionError("network")):
            self.assertEqual(ticket_source.updates(self.config, self.view)["gitlab"]["comment_target"], permit)
            options.update(project_ids=[202], comment_project_ids=[])
            self.assertIsNone(ticket_source.updates(self.config, self.view)["gitlab"]["comment_target"])

    def test_separate_browser_base_is_not_an_api_destination(self):
        opts = self.view["gitlab"]
        opts["web_url"] = "https://web.test/ui/"
        change = ticket_source.updates(self.config, self.view)["gitlab"]
        self.assertEqual(change["web_url"], "https://web.test/ui")
        self.assertEqual(ticket_source.TicketSource(self.config, "gitlab", change).api, "https://tickets.test/api/v4")
        self.assertEqual(work.issue_url({**self.feed, **change}, {"number": 45, "path": "team/p"}),
                         "https://web.test/ui/team/p/-/issues/45")
        for bad in ("file:///local", "https://u:p@web.test", "https://web.test/?k=v", "https://web.test/#value",
                    "https://web.test/a/../b", "https://web.test/%2f", "https://web.test:0"):
            opts["web_url"] = bad
            with self.assertRaisesRegex(ValueError, "ticket_web_url"):
                ticket_source.updates(self.config, self.view)

    def test_network_contract(self):
        source = ticket_source.TicketSource(self.config, "gitlab", self.view["gitlab"])
        response = io.BytesIO(b'{"id":5}')
        response.headers = {}
        def failure(code):
            return HTTPError("", code, "", {"Retry-After": "0"}, None)
        with patch.object(source.opener, "open", side_effect=[failure(429), response]) as send:
            source.identify()
            self.assertEqual(send.call_count, 2)
            req = send.call_args.args[0]
            self.assertEqual(req.get_method(), "GET")
            self.assertNotIn("anonymous", req.full_url)
            self.assertEqual(req.get_header("Private-token"), "anonymous")
        for code, reason in [(301, "redirect"), (401, "auth"), (403, "forbidden"), (404, "missing"), (500, "http")]:
            with patch.object(source.opener, "open", side_effect=failure(code)) as send:
                with self.assertRaisesRegex(ticket_source.TicketError, reason):
                    source.identify()
                self.assertEqual(send.call_count, 2 if code == 500 else 1)
        bad = io.BytesIO(b'{')
        bad.headers = {}
        with patch.object(source.opener, "open", return_value=bad):
            with self.assertRaisesRegex(ticket_source.TicketError, "response"):
                source.identify()
        with patch.object(source.opener, "open", side_effect=TimeoutError()):
            with self.assertRaisesRegex(ticket_source.TicketError, "timeout"):
                source.identify()

    def test_probe_is_read_only_and_reports_zero_and_denied(self):
        def get(path, **kwargs):
            if path == "/user":
                return {"id": 5}
            if path == "/projects/202":
                raise ticket_source.TicketError("forbidden")
            if path.endswith("issues"):
                self.assertEqual(kwargs["per_page"], 1)
                return []
            return {"name": "A", "id": 101}
        before = set(self.root.iterdir())
        with patch.object(ticket_source.TicketSource, "get", side_effect=get):
            result = ticket_source.inspect_connection(self.config, {"service": "gitlab", "options": self.view["gitlab"]})
        self.assertEqual([r["status"] for r in result["projects"]], ["empty", "forbidden"])
        self.assertEqual(set(self.root.iterdir()), before)

    def test_redmine_pages_boundaries_and_status_id(self):
        src = ticket_source.TicketSource(self.config, "redmine", self.view["redmine"])
        def redmine(path, **query):
            if path == "/users/current.json":
                return {"user": {"id": 5}}
            if path == "/issue_statuses.json":
                return {"issue_statuses": [{"id": 7, "is_closed": True}]}
            if path == "/projects/101.json":
                return {"project": {"name": "A", "id": 101}}
            self.assertEqual(query["project_id"], 101)
            self.assertEqual(query["subproject_id"], "!*")
            start = query["offset"]
            return {"total_count": 201, "issues": [
                {"id": k, "project": {"id": 303 if k == 2 else 101}, "assigned_to": {"id": 5},
                 "subject": "A", "journals": [], "updated_on": self.now.isoformat(),
                 "status": {"id": 7, "name": "A"}} for k in range(start+1, min(202, start+101))]}
        with patch.object(src, "get", side_effect=redmine):
            src.identify()
            src.statuses()
            _, items = src.fetch(101, {}, "")
        self.assertEqual(len(items), 200)
        self.assertEqual(items[-1]["number"], 201)
        self.assertEqual(items[-1]["role"], "done")
        with patch.object(src, "get", return_value={"total_count": 2, "issues": [{"id": 1}]}):
            with self.assertRaisesRegex(ticket_source.TicketError, "pagination"):
                list(src.pages("/issues.json", "issues"))

    def test_catalog_reads_other_assignees_and_closed_issues_without_individual_requests(self):
        for service in ("gitlab", "redmine"):
            source = ticket_source.TicketSource(self.config, service, self.view[service])
            source.connection = "unit-" + service
            source.user_id = 5
            source.closed = {3:True}
            project = {"name":"Demo", "id":101, "path":"team/demo"}
            stamp = "2026-11-11T00:00:00Z"
            item = {"id":9001, "iid":17, "project_id":101, "project":{"id":101},
                    "status":{"id":3, "name":"完了"}, "state":"closed", "title":"other", "subject":"other",
                    "updated_at":stamp, "updated_on":stamp, "assigned_to":{"id":7,"name":"Other"},
                    "assignees":[{"id":7,"name":"Other"}]}
            response = [item] if source.gitlab else {"issues":[item], "total_count":1}
            with patch.object(source, "get", return_value=response) as get:
                catalog = source.catalog(project, lambda:None)
                self.assertEqual(get.call_count, 1)
                query = get.call_args.kwargs
                if source.gitlab:
                    self.assertEqual((query["state"], query["scope"]), ("all", "all"))
                else:
                    self.assertEqual((query["status_id"], query["subproject_id"]), ("*", "!*"))
                    self.assertNotIn("assigned_to_id", query)
                row, = catalog.values()
                self.assertEqual(row["owner"], "Other")
                self.assertTrue(row["closed"])
                self.assertEqual(row["ref"], "GITLAB-17" if source.gitlab else "REDMINE-9001")
                with self.assertRaisesRegex(ticket_source.TicketError, "project"):
                    source.catalog(dict(project, id=202), lambda:None)

    def gitlab(self, path, **query):
        self.calls.append((path, query))
        if path == "/user":
            return {"id": 5}
        if path == "/todos":
            return [] if query["project_id"] == 101 else [
                {"id": 100, "target_type": "Issue", "project": {"id": 202}, "action": "mentioned",
                 "target": {"iid": 45}}]
        pid = int(path.split("/")[2])
        if pid == 202 and self.failure:
            raise ticket_source.TicketError(self.failure)
        if path.endswith("/notes"):
            return [{"body": "A"}]
        if path.endswith("/issues"):
            if pid == 202 and "iids[]" not in query:
                return []
            return [{"id": 9001 if pid == 101 else 9002, "iid": 45, "project_id": pid, "state": "opened",
                     "assignees": [{"id": 5 if pid == 101 else 6}], "title": "A",
                     "due_date": "2026-11-11" if pid == 101 else "2026-11-10",
                     "updated_at": "2026-11-10T09:00:00Z"}]
        return {"id": pid, "name": str(pid), "path_with_namespace": f"team/{pid}"}

    def sync(self):
        def publish(connection, pid, snap):
            self.feed["connection"] = connection
            self.snapshots[pid] = snap
        ticket_feed.read_projects(self.config, self.source, self.now, publish)
        self.feed["projects"] = list(self.snapshots.values())
        self.feed["revision"] += 1

    def test_incremental_failure_recovery_and_revocation(self):
        self.sync()
        previous = self.snapshots[202]["as_of"]
        self.now += timedelta(minutes=15)
        self.failure = "timeout"
        self.calls.clear()
        self.sync()
        self.assertEqual(self.snapshots[202]["as_of"], previous)
        self.assertEqual(self.snapshots[202]["status"], "stale")
        self.assertNotEqual(self.snapshots[101]["as_of"], previous)
        self.assertFalse(any(path.endswith("/notes") for path, _ in self.calls))
        self.assertEqual(next(q["updated_after"] for _, q in self.calls if "updated_after" in q),
                         "2026-11-10T09:00:00+00:00")
        self.failure = "forbidden"
        self.sync()
        self.assertNotIn("items", self.snapshots[202])
        self.failure = "timeout"
        self.sync()
        self.assertEqual(self.snapshots[202]["status"], "unknown")
        self.failure = None
        self.sync()
        self.assertEqual(self.snapshots[202]["status"], "ok")

    @staticmethod
    def mail(key, link="", flag="none"):
        m = MailMessage(id=key, subject="GITLAB-45" if link else "A", sender_name="",
                        task_flag=flag, body=link, entry_id=key, store_id="test")
        return {"id": key, "subject": "A", "category": "act",
                "task_flags": work.describe(Thread(id=key, subject="A", messages=[m]))}

    def test_same_number_two_projects_and_unlink(self):
        self.sync()
        url = "https://tickets.test/team/101/-/issues/45"
        threads = [self.mail("a", url), self.mail("b", url), self.mail("c", "45"),
                   self.mail("d", url.replace("tickets.", "other.")), self.mail("e", flag="flagged")]
        board = work.WorkBoard()
        view = {"threads": threads}
        board.present(self.config, self.feed, view, view)
        first, second, personal = view["work"]["items"]
        self.assertEqual([first["role"], second["role"], personal["role"]], ["review", "mine", "mine"])
        self.assertEqual(second["threads"], ["a", "b"])
        self.assertEqual(len(view["work"]["today"]), 2)
        self.assertNotIn("anonymous", json.dumps(view))
        board.change(self.config, self.feed, threads, {"action": "link", "thread_id": "a", "key": first["key"]})
        board.change(self.config, self.feed, threads, {"action": "unlink", "thread_id": "a", "key": second["key"]})
        board = work.WorkBoard()
        board.present(self.config, self.feed, view, view)
        self.assertEqual([x["threads"] for x in view["work"]["items"]], [["a"], ["b"], ["e"]])
        with closing(sqlite3.connect(self.root / "work.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM work_item_link").fetchone()[0], 3)
        self.feed["projects"].pop()
        self.feed["revision"] += 1
        board.present(self.config, self.feed, view, view)
        self.assertEqual(threads[2]["work_keys"], [])
        self.assertEqual(len(view["work"]["today"]), 1)

    def test_modified_read_message_worker_to_today_and_cache(self):
        flag, due = outlook_worker._task_flag(SimpleNamespace(
            IsMarkedAsTask=True, TaskDueDate=self.now, TaskCompletedDate=None))
        entry = {"id": "a", "store_id": "store", "entry_id": "entry", "subject": "A",
                 "received_at": self.now.isoformat(), "last_modified_at": self.now.isoformat(),
                 "unread": False, "due_hint": due, "task_flag": flag}
        result = json.dumps({"ok": True, "messages": [entry], "as_of": self.now.isoformat()})
        with patch.object(sources, "is_windows", return_value=True), patch.object(
                sources, "_run_worker", return_value=(0, result, "")):
            loaded = sources.load_live(self.config)
        self.assertEqual(loaded.messages[0].task_flag, "flagged")
        loaded.messages[0] = mail_cache._message_from(mail_cache._message_dict(loaded.messages[0]))
        full = build.build_view(self.config, mail_result=loaded, skip_ai=True, reuse_calendar=True)
        view = filter_view(full, 1)
        work.WorkBoard().present(self.config, {}, full, view)
        self.assertEqual(len(view["work"]["today"]), 1)
        self.assertEqual(view["work"]["items"][0]["due"], "2026-11-11")
        self.assertNotIn("entry", json.dumps(view["work"]))
        self.assertNotIn("store", json.dumps(view["work"]))

    def test_scope_legacy_and_rejected_configuration(self):
        cfg = self.config["sources"]["gitlab"]
        del cfg["project_ids"]
        cfg["project_id"] = "101"
        self.assertEqual(ticket_source.settings_view(self.config)["gitlab"]["project_ids"], [101])
        cfg["project_id"] = "A"
        self.assertEqual(ticket_source.settings_view(self.config)["gitlab"]["project_ids"], [])
        for value in ("http://tickets.test", "https://user@tickets.test", "https://tickets.test/?token=bad"):
            self.assertEqual(ticket_source.address(value), "")
        self.config["sources"]["redmine"]["enabled"] = True
        self.assertEqual(ticket_source.settings_view(self.config)["service"], "both")

    def test_both_services_keep_same_project_and_issue_ids_separate(self):
        self.sync()
        self.config["sources"]["redmine"]["enabled"] = True
        settings_pair = ticket_source.settings_view(self.config)
        saved = ticket_source.updates(self.config, settings_pair)
        self.assertTrue(saved["redmine"]["enabled"] and saved["gitlab"]["enabled"])
        self.feed["issue_revision"] = "git"
        snap = self.snapshots[101]
        raw = snap["items"][0]
        other = {**raw, "ref": "REDMINE-45", "key": "r45"}
        red = {**self.feed, "service": "redmine", "connection": "r", "issue_revision": "r",
               "projects": [{**snap, "items": [other]}]}
        mixed = ticket_feed.combine([self.feed, red])
        board = work.WorkBoard()
        msg = self.mail("example")
        msg["task_flags"][0]["refs"] = ["REDMINE-45"]
        msg["task_flags"][0]["urls"] = []
        view = {"threads": [msg]}
        board.present(self.config, mixed, view, view)
        self.assertEqual(msg["work_keys"], ["r45"])
        self.assertIn(raw["key"], {i["key"] for i in view["work"]["items"]})
        self.assertEqual({p["service"] for p in view["work"]["projects"]}, {"redmine", "gitlab"})
        with self.assertRaises(ValueError):
            board.propose(self.config, mixed, [msg], {"thread_id":msg["id"], "mode":"self", "project_id":101})
        with self.assertRaises(ValueError):
            board.propose(self.config, mixed, [msg], {"thread_id":msg["id"], "mode":"self", "project_id":101,
                                                      "service":"unknown"})
        with patch.object(ticket_source.TicketSource, "identify", side_effect=ticket_source.TicketError("auth")):
            reader = ticket_feed.TicketFeed()
            reader.sync(self.config, "redmine", settings_pair["redmine"], 0)
        with ticket_feed.cache(self.config, "gitlab") as db:
            self.addCleanup(db.close)
            self.assertTrue(ticket_feed.read(db, self.source.connection, 101, self.source.options["scope"]))

    def test_unrelated_settings_save_does_not_restart_project_scan(self):
        feed = ticket_feed.TicketFeed()
        with patch.object(ticket_feed.threading, "Thread"):
            feed.configure(self.config)
            feed.wake.clear()
            generation = feed.generation
            config = {**self.config, "logging":{"retention_days":14}}
            feed.configure(config)
            self.assertEqual(feed.generation, generation)
            self.assertFalse(feed.wake.is_set())
            feed.configure(config, disabled=True)
            self.assertTrue(feed.wake.is_set())

    def test_rotation_drops_old_result_and_rejects_late_generation(self):
        feed = ticket_feed.TicketFeed()
        feed.service, feed.options = "gitlab", self.view["gitlab"]
        with patch.object(ticket_source.TicketSource, "get", side_effect=self.gitlab):
            feed.sync(self.config, "gitlab", feed.options, 0)
            self.assertEqual(feed.snapshot()["projects"][0]["status"], "ok")
            feed.configure(self.config, disabled=True)
            feed.sync(self.config, "gitlab", self.view["gitlab"], 0)
            self.assertEqual(feed.snapshot(), {})

    def test_rebuild_six_roles_does_not_lose_items_outside_display_window(self):
        self.sync()
        first = self.snapshots[101]["items"][0]
        for n, role, due in [(1, "mine", "2026-11-14"), (2, "mine", None),
                             (3, "wait", "2026-11-11"), (4, "watch", "2026-11-11"),
                             (5, "done", "2026-11-09")]:
            self.snapshots[101]["items"].append({**first, "role": role, "due": due,
                "id": 100+n, "key": str(n), "number": 50+n, "ref": "GITLAB-" + str(50+n)})
        msg = self.mail("a", flag="flagged")
        msg["task_flags"][0]["due"] = "2026-11-13"
        dashboard = {"threads": []}
        work.WorkBoard().present(self.config, self.feed, {"threads": [msg]}, dashboard)
        jobs = dashboard["work"]
        self.assertEqual(sum(i["role"] != "done" for i in jobs["items"]), 7)
        order = {i["key"]: i["due"] for i in jobs["items"]}
        self.assertEqual([order[k] for k in jobs["today"]],
                         ["2026-11-10", "2026-11-11", "2026-11-13", "2026-11-14"])

    def test_local_task_and_no_duplicates_after_two_saves(self):
        board = work.WorkBoard()
        mail = self.mail("a")
        view = {"threads": [mail]}
        payload = {"action": "personal", "thread_id": "a"}
        for _ in range(2):
            board.change(self.config, {}, [mail], payload)
        board.present(self.config, {}, view, view)
        self.assertEqual(len(view["work"]["items"]), 1)
        board.change(self.config, {}, [mail], {**payload, "action": "remove"})
        board.present(self.config, {}, view, view)
        self.assertEqual(view["work"]["items"], [])

    def test_flags_are_not_inferred_from_due_date(self):
        for marked, completed, due, expected in [
            (False, None, None, ("none", None)), (True, None, None, ("flagged", None)),
            (True, None, self.now, ("flagged", "2026-11-11")),
            (True, self.now, self.now, ("completed", None)),
        ]:
            item = SimpleNamespace(IsMarkedAsTask=marked, TaskCompletedDate=completed, TaskDueDate=due)
            flag, value = outlook_worker._task_flag(item)
            self.assertEqual((flag, value), expected)
            msg = MailMessage(id="a", subject="A", sender_name="", task_flag=flag, due_hint=value,
                              received_at=self.now.isoformat())
            restored = mail_cache._message_from(mail_cache._message_dict(msg))
            self.assertEqual(restored.task_flag, flag)
        self.assertEqual(outlook_worker._task_flag(object()), ("unknown", None))

    def test_answer_without_number_uses_one_existing_job_not_another_due_candidate(self):
        self.sync()
        job = self.snapshots[101]["items"][0]
        job.update(role="wait", owner="担当者")
        self.config["identity"] = {"me_emails": ["me@example.invalid"], "me_names": ["自分"]}
        request = MailMessage(id="original", sender_name="自分", is_from_me=True, subject="GITLAB-45",
                              sender_email="me@example.invalid", to=["team@example.invalid"],
                              conversation_id="one", sent_at="2026-11-10T10:00:00+09:00",
                              body="開始時刻を教えてください。\nhttps://tickets.test/team/101/-/issues/45",
                              internet_message_id_hash="origin")
        answer = MailMessage(id="answer", sender_name="担当者", subject="Re: A", in_reply_to_hash="origin",
                             sender_email="team@example.invalid", to=["me@example.invalid"], conversation_id="one",
                             received_at="2026-11-10T10:05:00+09:00", body="10時からです。")
        thread, = build_threads([request, answer], self.config, self.now.isoformat())
        self.assertEqual(thread.category, "act")
        self.assertTrue(thread.rule_answered)
        board = work.WorkBoard()

        def show():
            row = {"id": "a", "category": "act", "due": "2026-11-12", "task_flags": work.describe(thread)}
            view = {"threads": [row]}
            board.present(self.config, self.feed, view, view)
            return view["work"]

        result = show()
        self.assertEqual(result["candidates"], [])
        self.assertEqual(result["today"].count(job["key"]), 1)
        target = next(x for x in result["items"] if x["key"] == job["key"])
        self.assertEqual((target["role"], target["owner"], target["state"], target["due"]),
                         ("review", "担当者", job["state"], job["due"]))
        self.assertTrue(target["mail_reply"])
        self.assertEqual(job["role"], "wait")
        with closing(sqlite3.connect(self.root / "work.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM work_item_link").fetchone()[0], 1)
        for attr, value in (("in_reply_to_hash", "other"), ("auto_submitted", True),
                            ("forwarded", True), ("notice_source", "gitlab"), ("subject", "GITLAB-46")):
            with self.subTest(attr=attr), patch.object(answer, attr, value):
                self.assertEqual(len(show()["candidates"]), 1)
        thread.rule_answered = False
        self.assertEqual(len(show()["candidates"]), 1)

    def test_manual_link_survives_reply_but_does_not_choose_between_two_jobs(self):
        self.sync()
        conversation = Thread(id="a", subject="A", messages=[
            MailMessage(id="first", subject="A", sender_name="", conversation_id="one")])
        board = work.WorkBoard()
        row = {"id": "a", "category": "act", "due": "2026-11-12", "task_flags": work.describe(conversation)}
        jobs = [s["items"][0]["key"] for s in self.feed["projects"]]
        for key in jobs:
            board.change(self.config, self.feed, [row], {"action": "link", "thread_id": "a", "key": key})
        conversation.messages.append(MailMessage(id="second", subject="Re: A", sender_name="", conversation_id="one"))
        conversation.rule_answered = True
        row["task_flags"] = work.describe(conversation)
        view = {"threads": [row]}
        board.present(self.config, self.feed, view, view)
        self.assertEqual([j["threads"] for j in view["work"]["items"]], [["a"], ["a"]])
        self.assertEqual(len(view["work"]["candidates"]), 1)
        board.change(self.config, self.feed, [row], {"action": "unlink", "thread_id": "a", "key": jobs[0]})
        board.present(self.config, self.feed, view, view)
        self.assertEqual(view["work"]["candidates"], [])
        self.assertEqual(row["work_keys"], [jobs[1]])

    def test_no_notification_needed_for_author_and_mine_plus_review_counted_once(self):
        def respond(path, **query):
            if path == "/todos":
                return [{"id": 1, "target_type": "Issue", "project": {"id": 101},
                         "target": {"iid": 45}, "action": "mentioned"}]
            if query.get("scope") == "created_by_me":
                return [{"id": 10000, "iid": 53, "project_id": 101, "author": {"id": 5}, "state": "opened",
                         "assignees": [{"id": 9}], "title": "B", "updated_at": self.now.isoformat()}]
            return self.gitlab(path, **query)

        self.api.side_effect = respond
        self.source.options["project_ids"] = [101]
        self.sync()
        dashboard = {"threads": []}
        work.WorkBoard().present(self.config, self.feed, dashboard, dashboard)
        first, second = dashboard["work"]["items"]
        self.assertEqual((first["role"], first["attention"]), ("mine", "review"))
        self.assertEqual(second["role"], "wait")
        self.assertEqual(dashboard["work"]["today"], [first["key"]])
        self.source.options["scope"] = "assigned"
        self.sync()
        self.assertEqual([item["id"] for item in self.snapshots[101]["items"]], [9001])

    def test_personal_task_remains_removable_after_new_message(self):
        board = work.WorkBoard()
        thread = Thread(id="a", subject="A", messages=[MailMessage(id="m1", subject="A", sender_name="")])
        row = {"id": "a", "task_flags": work.describe(thread)}
        board.change(self.config, {}, [row], {"action": "personal", "thread_id": "a"})
        thread.messages.append(MailMessage(id="m2", subject="Re: A", sender_name=""))
        row["task_flags"] = work.describe(thread)
        view = {"threads": [row]}
        board.present(self.config, {}, view, view)
        task, = view["work"]["items"]
        board.change(self.config, {}, [row], {"action": "remove", "thread_id": "a", "key": task["key"]})
        board.present(self.config, {}, view, view)
        self.assertEqual(view["work"]["items"], [])

    def test_parallel_manual_link_rollback_and_identity_change(self):
        from concurrent.futures import ThreadPoolExecutor

        self.sync()
        rows = [self.mail("a")]
        dashboard = {"threads": rows}
        target = self.snapshots[101]["items"][0]["key"]
        payload = {"action": "link", "thread_id": "a", "key": target}
        with closing(work._connect(self.config)) as db:
            db.execute("""CREATE TRIGGER interrupt BEFORE INSERT ON work_item_link
                          BEGIN SELECT RAISE(ABORT, 'fixture'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                work.WorkBoard().change(self.config, self.feed, rows, payload)
            self.assertEqual(db.execute("SELECT count(*) FROM work_item").fetchone()[0], 0)
            db.execute("DROP TRIGGER interrupt")
            with ThreadPoolExecutor(max_workers=2) as pool:
                calls = [pool.submit(work.WorkBoard().change, self.config, self.feed, rows, payload)
                         for _ in range(2)]
                for call in calls:
                    call.result(timeout=5)
            for table in ("work_item", "work_item_link"):
                self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 1)
            with self.assertRaises(sqlite3.IntegrityError), db:
                db.execute("INSERT INTO work_item(external_id) VALUES (1)")
        board = work.WorkBoard()
        board.present(self.config, self.feed, dashboard, dashboard)
        self.assertEqual(rows[0]["work_keys"], [target])
        board.present(self.config, {**self.feed, "connection": "second"}, dashboard, dashboard)
        self.assertEqual(rows[0]["work_keys"], [])
        board.present(self.config, self.feed, dashboard, dashboard)
        self.assertEqual(rows[0]["work_keys"], [target])

    def test_permutation_complete_reopen_and_remove_project(self):
        self.sync()
        first = self.snapshots[101]["items"][0]
        group = self.snapshots[101]["items"]
        group.extend({**first, "key": str(n), "id": n, "number": n, "ref": "GITLAB-" + str(n)}
                     for n in (60, 61))
        board = work.WorkBoard()

        def today():
            self.feed["revision"] += 1
            dashboard = {"threads": []}
            board.present(self.config, self.feed, dashboard, dashboard)
            return dashboard["work"]["today"]

        order = today()
        self.assertEqual(len(set(order)), 4)
        group.reverse()
        self.feed["projects"].reverse()
        self.assertEqual(today(), order)
        group[0]["role"] = "done"
        self.assertEqual(today(), [key for key in order if key != group[0]["key"]])
        group[0]["role"] = "mine"
        self.assertEqual(today(), order)
        self.feed["projects"] = [self.snapshots[101]]
        self.assertEqual(today(), order[1:])

    def test_changing_display_period_does_not_repeat_reconciliation_even_without_mail(self):
        self.sync()
        for rows in ([], [self.mail("a")]):
            with self.subTest(count=len(rows)):
                board = work.WorkBoard()
                with patch.object(board, "reconcile", wraps=board.reconcile) as reconcile:
                    full = {"threads": rows}
                    for filtered in ([], rows, []):
                        dashboard = {"threads": filtered}
                        board.present(self.config, self.feed, full, dashboard)
                        self.assertEqual(len(dashboard["work"]["today"]), 2)
                    self.assertEqual(reconcile.call_count, 1)
                    self.feed["revision"] += 1
                    board.present(self.config, self.feed, full, dashboard)
                    self.assertEqual(reconcile.call_count, 2)

    def test_replace_only_one_relation_atomically_and_do_not_restore_auto_link(self):
        self.sync()
        first, second = [s["items"][0]["key"] for s in self.feed["projects"]]
        rows = [self.mail("a", "https://tickets.test/team/101/-/issues/45"), self.mail("b")]
        board = work.WorkBoard()
        view = {"threads": rows}
        board.present(self.config, self.feed, view, view)
        payload = {"action": "replace", "previous_key": first, "thread_id": "a", "key": second}
        for change in ({"thread_id": "b"}, {"key": first}, {"key": "unknown"}):
            with self.assertRaises(ValueError):
                board.change(self.config, self.feed, rows, {**payload, **change})
        with closing(work._connect(self.config)) as db:
            db.execute("""CREATE TRIGGER fail_link BEFORE INSERT ON work_item_link
                          BEGIN SELECT RAISE(ABORT, 'fixture'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                board.change(self.config, self.feed, rows, payload)
            db.execute("DROP TRIGGER fail_link")
            self.assertEqual(db.execute("SELECT kind FROM work_item_link").fetchall(), [("auto",)])
        board.change(self.config, self.feed, rows, payload)
        work.WorkBoard().present(self.config, self.feed, view, view)
        self.assertEqual(rows[0]["work_keys"], [second])
        self.assertEqual(rows[1]["work_keys"], [])
        with self.assertRaises(ValueError):
            board.change(self.config, self.feed, rows, payload)
