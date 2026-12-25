"""段階5。外部の登録、担当、完了は変更しない。"""
from contextlib import closing
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import unittest

import test_ticket_work as base
from situation_board import ticket_share, work
from situation_board.llm import LLMCall


class SharingTest(unittest.TestCase):
    def setUp(self):
        base.TicketTest.setUp(self)
        self.config["ai"]["enabled"] = False

    gitlab = base.TicketTest.gitlab
    sync = base.TicketTest.sync
    mail = staticmethod(base.TicketTest.mail)

    def start(self, handoff=False):
        self.sync()
        self.board = work.WorkBoard()
        self.thread = self.mail("source")
        self.thread.update(subject="検収の確認", excerpt="期限までに確認をお願いします。", due="2026-11-13")
        self.rows = [self.thread]
        self.job = self.snapshots[101]["items"][0]
        self.payload = {"action": "propose", "mode": "handoff" if handoff else "self",
                        "project_id": 101, "thread_id": "source"}
        self.view = {"threads": self.rows}
        self.show()

    def show(self):
        self.board.present(self.config, self.feed, self.view, self.view)
        return self.view["work"]["items"]

    def act(self, action, **kw):
        return self.board.change(self.config, self.feed, self.rows, {**self.payload, "action": action, **kw})

    def prepare(self):
        with patch.object(ticket_share, "project_data", return_value={"members": {5: "本人", 6: "担当者"},
                          "trackers": {}, "user_id": 5, "priorities": {}}):
            return self.board.propose(self.config, self.feed, self.rows, self.payload)

    def open(self):
        offer = self.prepare()
        url = self.act("open", token=offer["token"])
        self.assertIn("/team/101/-/work_items/new?", url)
        with self.assertRaises(ValueError):
            self.act("open", token=offer["token"])
        self.show()
        return self.thread["pending_share"]["id"]

    def test_pending_local_cancel_after_service_disabled(self):
        self.start()
        sid = self.open()
        self.feed = {}
        self.show()
        self.assertFalse(self.thread["pending_share"]["available"])
        with self.assertRaises(ValueError):
            self.act("cancel", pending_id="wrong", local_only=True)
        with self.assertRaises(ValueError):
            self.act("cancel", pending_id=sid)
        self.act("cancel", pending_id=sid, local_only=True)
        self.show()
        self.assertIsNone(self.thread["pending_share"])

    def test_open_resume_cancel_same_item_and_undo(self):
        self.start()
        self.act("personal")
        with closing(work._connect(self.config)) as db:
            original = db.execute("SELECT id FROM work_item WHERE personal_key IS NOT NULL").fetchone()
        self.open()
        self.board = work.WorkBoard()
        self.assertEqual(len(self.show()), 3)
        self.act("cancel", pending_id=self.thread["pending_share"]["id"])
        self.assertEqual(len(self.show()), 3)
        sid = self.open()
        self.act("confirm", pending_id=sid, key=self.job["key"])
        self.assertEqual(len(self.show()), 2)
        with closing(work._connect(self.config)) as db:
            self.assertEqual(original, db.execute("SELECT id FROM work_item WHERE external_id=9001").fetchone())
        self.assertEqual(self.thread["work_keys"], [self.job["key"]])
        with self.assertRaises(ValueError):
            self.act("confirm", pending_id=sid, key=self.job["key"])
        self.act("unlink", key=self.job["key"])
        self.assertEqual(len(self.show()), 3)

    def test_other_owner_wait_mail_review_acknowledgment(self):
        self.start(True)
        sid = self.open()
        for owner in ("mine", "unknown"):
            self.job.update(owner_kind=owner)
            self.feed["revision"] += 1
            with self.assertRaises(ValueError):
                self.act("confirm", key=self.job["key"], pending_id=sid)
            self.assertEqual(len(self.show()), 3)
        self.job.update(owner_kind="other", owner="担当者", role="wait")
        self.feed["revision"] += 1
        key = self.job["key"]
        self.act("confirm", key=key, pending_id=sid)

        def target():
            return next(x for x in self.show() if x["key"] == key)

        self.assertEqual(target()["role"], "watch")
        self.act("follow", key=key, check_at="2026-11-12T15:00")
        self.board = work.WorkBoard()
        self.assertEqual(target()["role"], "wait")
        self.assertEqual(target()["due"], self.job["due"])
        self.assertIn("15:00", target()["next"])
        self.thread["task_flags"][0]["answer"] = True
        self.assertEqual(target()["role"], "review")
        self.act("ack", key=key, signal=target()["signal"])
        self.assertEqual(target()["role"], "watch")
        self.assertEqual(self.job["owner"], "担当者")
        self.assertEqual(self.job["role"], "wait")
        self.assertFalse(self.job["closed"])

    def test_reject_stale_offer_unselected_wrong_project_and_duplicate(self):
        self.start()
        self.payload["project_id"] = 303
        with self.assertRaises(ValueError):
            self.prepare()
        self.payload["project_id"] = 101
        offer = self.prepare()
        self.feed["revision"] += 1
        with self.assertRaises(ValueError):
            self.act("open", token=offer["token"])
        sid = self.open()
        with self.assertRaises(ValueError):
            self.act("confirm", pending_id=sid, key=self.snapshots[202]["items"][0]["key"])
        with self.assertRaises(ValueError):
            self.act("link", key=self.job["key"])
        self.snapshots[101]["status"] = "stale"
        self.feed["revision"] += 1
        with self.assertRaises(ValueError):
            self.act("confirm", pending_id=sid, key=self.job["key"])
        self.assertFalse(any(x.get("pending_share", {}).get("available") for x in self.show()))
        self.act("cancel", pending_id=sid)
        self.assertEqual(len(self.show()), 2)

    def test_only_project_members_validated_ai_and_copy_fallback(self):
        self.start(True)
        context = {"members": {7: "担当者"}, "trackers": {3: "作業"}, "user_id": 5, "priorities": {4: "通常"}}
        project = {"id": 101, "name": "A", "path": "team/101"}
        feed = {**self.feed, "service": "redmine", "web_url": "https://web.test"}
        valid = {"title": "検収の確認", "description": "期限までに確認", "assignee_id": 7,
                 "tracker_id": 3, "priority_id": 4}
        for data, ai in ((valid, True), ({**valid, "assignee_id": 8}, False),
                         ({**valid, "description": "別の指示"}, False), ({**valid, "tracker_id": 100}, False)):
            with patch.object(ticket_share.LLMClient, "chat_json", return_value=LLMCall(True, data)):
                result = ticket_share.build_offer(self.config, feed, project, self.thread, "handoff", context)
            params = parse_qs(urlsplit(result["url"]).query)
            self.assertEqual(result["ai"], ai)
            self.assertEqual(urlsplit(result["url"]).netloc, "web.test")
            self.assertEqual(urlsplit(result["url"]).path, "/projects/101/issues/new")
            self.assertEqual(params.get("issue[assigned_to_id]"), ["7"] if ai else None)
            self.assertNotIn("anonymous", result["url"])
        with patch.object(ticket_share.LLMClient, "chat_json", side_effect=TimeoutError):
            result = ticket_share.build_offer(self.config, self.feed, project,
                {**self.thread, "excerpt": "あ" * 800}, "self", context)
        self.assertFalse(result["ai"])
        self.assertLessEqual(len(result["url"]), 1800)
        self.assertNotIn("issue[description]", parse_qs(urlsplit(result["url"]).query))
        self.assertIn("本文", [field["label"] for field in result["manual"]])
        self.assertNotIn("assignee", result["url"])

    def test_offer_cannot_drop_negation_number_or_condition_from_substring(self):
        ctx = {"members": {}, "trackers": {}, "priorities": {}}
        draft = {"title": "検収", "description": "承認です。"}
        for body in ("未承認です。", "上限は15件。承認です。", "木曜までは保留。承認です。", "条件付きの承認です。"):
            self.assertFalse(ticket_share._valid(draft, "検収", body, ctx))
        self.assertFalse(ticket_share._valid(draft, "未承認の検収", draft["description"], ctx))
        self.assertTrue(ticket_share._valid({**draft, "description": "未承認です。"}, "Re: 検収",
                                            "お世話になります。未承認です。よろしくお願いします。", ctx))

    def test_compare_nearby_comments_handles_partial_history_and_changed_dates(self):
        original = "検収の期限は12月15日です。確認が完了しました。"
        recent = self.now + timedelta(hours=4)
        notes = [{"id": 1, "body": "確認が完了しました。検収の期限は12月15日です。", "created_at": recent.isoformat()},
                 {"id": 2, "body": original.replace("15", "16"), "created_at": self.now.isoformat()},
                 {"id": 3, "body": original, "created_at": (self.now - timedelta(days=30)).isoformat()},
                 {"id": 4, "body": original, "created_at": recent.isoformat(), "system": True}]
        with patch.object(ticket_share.LLMClient, "chat_json", return_value=LLMCall(False)):
            result = ticket_share.compare(self.config, original, self.now.isoformat(), notes)
            self.assertEqual([m["kind"] for m in result["matches"]], ["similar", "difference"])
            self.assertTrue(result["complete"])
            notes.append({"id": 5, "body": "別件"})
            self.assertFalse(ticket_share.compare(self.config, original, self.now.isoformat(), notes)["complete"])

    def test_project_api_version_and_safe_paths(self):
        self.start()
        project = self.snapshots[101]["project"]

        def demo(path, **query):
            if path == "/version":
                return {"version": "17.0.2"}
            if path.endswith("/members/all"):
                return [{"id": 5, "name": "本人"}]
            return self.gitlab(path, **query)

        with patch.object(ticket_share.TicketSource, "get", side_effect=demo):
            meta = ticket_share.project_data(self.config, self.feed, project)
        offer = ticket_share.build_offer(self.config, self.feed, project, self.thread, "self", meta)
        self.assertIn("/team/101/-/issues/new?", offer["url"])
        for path in ("../wrong", "other?x=1", "a//b", "a/%2e", "//example.test"):
            with self.assertRaises(ValueError):
                ticket_share.build_offer(self.config, self.feed, {**project, "path": path}, self.thread, "self", meta)

    def test_pending_identity_and_personal_origin_after_reply(self):
        self.start()
        self.act("personal")
        self.thread["task_flags"][0]["latest"] = False
        self.thread["task_flags"].extend(self.mail("second")["task_flags"])
        self.feed["revision"] += 1
        sid = self.open()
        self.assertEqual(len(self.show()), 3)
        other = {**self.feed, "connection": "new"}
        with self.assertRaises(ValueError):
            self.board.change(self.config, other, self.rows, {"action": "cancel", "thread_id": "source", "pending_id": sid})
        self.act("confirm", key=self.job["key"], pending_id=sid)
        self.assertEqual(len(self.show()), 2)
        self.assertIn("source", next(x for x in self.show() if x["key"] == self.job["key"])["threads"])
        self.assertEqual(self.thread["work_keys"], [self.job["key"]])
        self.assertEqual(self.view["work"]["candidates"], [])
        self.assertEqual(self.view["work"]["today"].count(self.job["key"]), 1)
        self.thread["task_flags"][-1]["refs"] = ["GITLAB-71"]
        self.feed["revision"] += 1
        self.show()
        self.assertEqual(len(self.view["work"]["candidates"]), 1)

    def test_review_signals_follow_new_answer_and_external_changes(self):
        self.start(True)
        self.job.update(role="wait", owner_kind="other", owner="担当者", comment_key="v1")
        self.feed["revision"] += 1
        key = self.job["key"]
        sid = self.open()
        self.act("confirm", key=key, pending_id=sid)
        self.act("follow", key=key, check_at="2026-11-12T15:00")

        def task():
            return next(x for x in self.show() if x["key"] == key)

        self.assertEqual(task()["role"], "wait")
        self.job.update(comment_key="v2")
        self.feed["revision"] += 1
        self.assertEqual(task()["role"], "review")
        self.thread["task_flags"][0]["answer"] = True
        older = task()["signal"]
        self.act("ack", key=key, signal=older)
        self.assertEqual(task()["role"], "watch")
        self.job.update(role="review", attention="review")
        self.feed["revision"] += 1
        self.assertEqual(task()["role"], "review")
        with self.assertRaises(ValueError):
            self.act("ack", key=key, signal=older)
        self.act("ack", key=key, signal=task()["signal"])
        self.assertEqual(task()["role"], "watch")

    def test_dates_numbers_denial_semantics_and_time_limits(self):
        def check(first, second, offset=0, semantic=None):
            when = self.now + timedelta(seconds=offset)
            note = {"id": 40, "body": second, "created_at": when.isoformat()}
            with patch.object(ticket_share.LLMClient, "chat_json",
                              return_value=LLMCall(True, {"similar": semantic or []})):
                return ticket_share.compare(self.config, first, self.now.isoformat(), [note])

        for a, b in (("1.5", "15"), ("12/3", "1/23"), ("承認", "未承認"), ("+1", "-1")):
            result = check("確認の結果は" + a, "確認の結果は" + b)
            self.assertEqual(result["matches"][0]["kind"], "difference")
        self.assertEqual(check("確認済みです", "確認済みです", 72*3600)["count"], 1)
        self.assertEqual(check("確認済みです", "確認済みです", -72*3600-1)["count"], 0)
        self.assertEqual(check("実施します", "対応予定です", semantic=["0"])["matches"][0]["kind"], "similar")
        self.assertFalse(check("実施します", "別の内容", semantic=[99])["semantic"])
        self.assertFalse(check("同意します", "同意します" + "x"*2100)["complete"])
        self.assertFalse(ticket_share.compare(self.config, "A", "2026-11-11T10:00:00", [])["complete"])

    def test_offer_expires_when_draft_source_or_target_changes(self):
        self.start()
        offer = self.prepare()
        self.thread["excerpt"] = "別の入力"
        with self.assertRaises(ValueError):
            self.act("open", token=offer["token"])
        self.thread["excerpt"] = "対応を確認します。"
        prior = self.prepare()
        self.payload["project_id"] = 202
        self.prepare()
        self.payload["project_id"] = 101
        with self.assertRaises(ValueError):
            self.act("open", token=prior["token"])

    def test_ticket_prompts_use_no_persistent_ai_cache(self):
        self.config["ai"].update(enabled=True, model="test", base_url="https://tickets.test")
        client = ticket_share.LLMClient(self.config)
        for task, content in (("ticket_comment", '{"keep":[0]}'), ("ticket_compare", '{"similar":["0"]}'),
                              ("ticket_delta", '{"covered":[]}'),
                              ("ticket_offer", '{"title":"確認","description":"見本"}')):
            response = {"choices": [{"message": {"content": content}, "finish_reason": "stop"}]}
            with self.subTest(task=task), patch.object(client, "_post", return_value=(response, "")) as send, \
                    patch.object(client.cache, "get") as read, patch.object(client.cache, "put") as write:
                result = client.chat_json(task, {"title": "確認", "excerpt": "見本"})
                self.assertTrue(result.ok)
                send.assert_called_once()
                read.assert_not_called()
                write.assert_not_called()

    def test_redmine_compares_journals_for_confirmed_issue_only(self):
        self.config["sources"]["gitlab"]["enabled"] = False
        self.config["sources"]["redmine"]["enabled"] = True
        feed = {"service": "redmine", "connection": work.digest("redmine", "https://tickets.test", 5)}
        item = {"project_id": 101, "number": 42, "id": 42}
        thread = {"latest_received_excerpt": "更新を確認しました。", "latest_received_at": self.now.isoformat()}
        journals = [{"notes": "", "created_on": self.now.isoformat()},
                    {"notes": "更新を確認しました。", "created_on": self.now.isoformat()},
                    {"notes": "更新を確認していません。", "created_on": self.now.isoformat()}]
        issue = {"project": {"id": 101}, "id": 42, "journals": journals}

        def respond(path, **params):
            if path == "/users/current.json":
                return {"user": {"id": 5}}
            self.assertEqual(path, "/issues/42.json")
            self.assertIn("journals", params["include"])
            return {"issue": issue}

        with patch.object(ticket_share.TicketSource, "get", side_effect=respond):
            result = ticket_share.compare_history(self.config, feed, item, thread)
            self.assertEqual(result["count"], 2)
            self.assertEqual([m["kind"] for m in result["matches"]], ["same", "difference"])
            issue["project"]["id"] = 202
            with self.assertRaisesRegex(ticket_share.TicketError, "project"):
                ticket_share.compare_history(self.config, feed, item, thread)

    def test_compare_stops_at_history_budget_and_marks_shortened_reply(self):
        self.start()
        thread = {"latest_received_excerpt": "要確認", "latest_received_at": self.now.isoformat()}
        pages = []

        def respond(path, **query):
            if path.endswith("/notes"):
                pages.append(query["page"])
                self.assertEqual(query["order_by"], "updated_at")
                return [{"id": query["page"]*100+i, "system": True} for i in range(100)]
            if path.endswith("issues/45"):
                return {"id": 9001, "project_id": 101, "iid": 45}
            return self.gitlab(path, **query)

        with patch.object(ticket_share.TicketSource, "get", side_effect=respond):
            result = ticket_share.compare_history(self.config, self.feed, self.job, thread)
            self.assertEqual(pages, [1, 2, 3])
            self.assertFalse(result["complete"])
            with patch.object(ticket_share.TicketSource, "pages", return_value=[]):
                thread["latest_received_excerpt"] = "字"*400
                self.assertFalse(ticket_share.compare_history(self.config, self.feed, self.job, thread)["complete"])

    def test_out_of_range_and_edited_comments_and_ai_on_demand(self):
        now = self.now
        thread = {"excerpt": "納期を変更することになりました。", "last_at": now.isoformat()}
        self.start()
        self.job.update(role="wait")
        comments = [{"body": "期限を延ばします。", "id": 8, "created_at": (now-timedelta(days=10)).isoformat(),
                     "updated_at": now.isoformat()}]
        def respond(path, **query):
            if path.endswith("/notes"):
                return comments
            if path.endswith("issues/45"):
                return self.job_raw
            return self.gitlab(path, **query)
        self.job_raw = {"id": 9001, "project_id": 101, "iid": 45}
        with patch.object(ticket_share.TicketSource, "get", side_effect=respond), patch.object(
                ticket_share.LLMClient, "chat_json", return_value=LLMCall(True, {"similar": [0]})) as llm:
            result = ticket_share.compare_history(self.config, self.feed, self.job, thread)
            llm.assert_called_once()
            self.assertTrue(result["semantic"])
            self.assertEqual(result["matches"][0]["kind"], "similar")
            self.job_raw["id"] = 9002
            with self.assertRaises(ValueError):
                ticket_share.compare_history(self.config, self.feed, self.job, thread)
            llm.assert_called_once()
