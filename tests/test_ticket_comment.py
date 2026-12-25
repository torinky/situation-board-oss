"""本人が確認した既存課題1件へのコメント。匿名応答以外に接続しない。"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import timedelta
from io import BytesIO
from urllib.error import HTTPError
import json
from unittest.mock import patch
import unittest

import test_ticket_work as base
from situation_board import ticket_comment as comments, ticket_share, ticket_source as ts, work
from situation_board.llm import LLMCall


class CommentFlowTest(unittest.TestCase):
    gitlab = base.TicketTest.gitlab
    sync = base.TicketTest.sync
    mail = staticmethod(base.TicketTest.mail)

    def setUp(self):
        base.TicketTest.setUp(self)
        self.config["ai"]["enabled"] = False
        self.sync()
        self.options = self.config["sources"]["gitlab"]
        self.allow = {"base_url": self.source.base, "user_id": 5, "project_ids": [101]}
        self.options["comment_target"] = self.allow
        self.board = work.WorkBoard()
        self.job = self.snapshots[101]["items"][0]
        self.row = self.mail("inbound")
        self.row.update(sender_name="設計担当", sender_email="design@example.invalid")
        self.row.update(latest_received_at=self.now.isoformat(), latest_received_excerpt="確認が完了しました。再起動は不要です。")
        self.row["task_flags"][0]["answer"] = True
        self.args = {"thread_id": self.row["id"], "key": self.job["key"]}
        self.change("link")
        self.notes, self.writes = [], []
        self.issue = {"id": 9001, "project_id": 101, "iid": 45, "state": "opened", "title": "A",
                      "updated_at": "2026-11-10T09:00:00Z"}
        self.api_get = patch.object(ts.TicketSource, "get", side_effect=self.read).start()
        self.writer = patch.object(comments, "add_note", side_effect=self.record)
        self.send = self.writer.start()

    def change(self, action, **kw):
        self.board.change(self.config, self.feed, [self.row], {**self.args, "action": action, **kw})

    def read(self, path, **query):
        if path == "/projects/101/issues/45":
            return self.issue
        if path == "/projects/101/issues/45/notes":
            return self.notes
        return self.gitlab(path, **query)

    def record(self, source, item, text):
        self.writes.append(text)
        self.note(text, author=5)
        return self.notes[-1]["id"]

    def note(self, body, author=6, days=0):
        self.notes.append({"id": len(self.notes)+100, "body": body, "author": {"id": author},
                           "created_at": (self.now+timedelta(days=days)).isoformat()})

    def act(self, action, **kwargs):
        def current():
            return self.board.comment_target(self.config, self.feed, [self.row], self.args)
        return self.board.comments.run(action, kwargs, current)

    def approve(self, text=None):
        draft = self.act("draft")
        self.assertEqual(draft["status"], "draft")
        review = self.act("review", token=draft["token"], text=text or draft["text"], distinct=False)
        self.assertEqual(review["status"], "review")
        return review["token"]

    def test_edited_text_only_after_final_action_and_one_result(self):
        text = "確認は完了です。再起動は不要です。"
        token = self.approve(text)
        self.assertEqual(self.writes, [])
        self.assertEqual(self.act("send", token=token)["status"], "posted")
        self.assertEqual(len(self.writes), 1)
        self.assertTrue(self.writes[0].startswith("メールで受領｜送信者：設計担当 <design@example.invalid>｜受信："))
        self.assertEqual(self.writes[0].split("\n\n")[1], text)
        with self.assertRaises(ValueError):
            self.act("send", token=token)
        self.board = work.WorkBoard()
        self.assertEqual(self.act("draft")["status"], "posted")
        self.assertNotIn(text.encode(), (self.root / "work.sqlite3").read_bytes())

    def test_received_answer_keeps_sender_through_cache_and_thread_to_review(self):
        self.config["identity"] = {"me_emails": ["me@example.invalid"], "me_names": ["自分"]}
        request = base.MailMessage(
            id="original", sender_name="自分", is_from_me=True, subject="GITLAB-45",
            sender_email="me@example.invalid", to=["team@example.invalid"], conversation_id="one",
            sent_at="2026-11-10T10:00:00+09:00", internet_message_id_hash="origin",
            body="開始時刻を教えてください。\nhttps://tickets.test/team/101/-/issues/45")
        answer = base.MailMessage(
            id="answer", sender_name="担当者", subject="Re: A", in_reply_to_hash="origin",
            sender_email="team@example.invalid", to=["me@example.invalid"], conversation_id="one",
            received_at="2026-11-10T10:05:00+09:00",
            body="10時からです。金曜日に資料を送ります。\n\n-----Original Message-----\nFrom: 自分\n" + request.body)
        cached = [base.mail_cache._message_from(base.mail_cache._message_dict(m)) for m in (request, answer)]
        thread, = base.build_threads(cached, self.config, self.now.isoformat())
        self.row = {**thread.to_view(), "task_flags": work.describe(thread)}
        view = {"threads": [self.row]}
        self.board.present(self.config, self.feed, view, view)
        self.assertEqual(self.row["mail_reply_key"], self.job["key"])
        self.args = {"thread_id": self.row["id"], "key": self.job["key"]}
        self.note("10時からです。")
        draft = self.act("draft", version=self.row["comment_version"])
        self.assertEqual(draft["text"], "金曜日に資料を送ります。")
        review = self.act("review", token=draft["token"], text=draft["text"], distinct=True)
        self.assertIn("担当者 <team@example.invalid>", review["full_text"])
        self.assertNotIn("自分", review["full_text"])
        self.assertFalse(self.writes)

    def test_only_new_sentences_sent_to_composer_and_receipt_duplicate(self):
        self.note("結果は確認済みです。確認が完了しました。", days=8)
        self.note("検査を終えました。")
        self.row["latest_received_excerpt"] = "確認が完了しました。検査を終えました。金曜に連絡します。"
        with patch.object(ticket_share, "_ask", return_value={"keep": [0]}) as ask:
            draft = self.act("draft")
        self.assertEqual(draft["text"], "金曜に連絡します。")
        self.assertTrue(draft["ai"])
        self.assertEqual(ask.call_args.args[2], {"sentences": {0: draft["text"]}})
        self.assertNotIn("design@", str(ask.call_args_list))
        self.assertEqual(len(draft["covered"]), 2)
        self.assertFalse(self.writes)
        review = self.act("review", token=draft["token"], text=draft["text"], distinct=True)
        self.assertEqual(review["full_text"], draft["header"] + "\n\n金曜に連絡します。")
        self.assertFalse(self.writes)
        self.assertEqual(self.act("send", token=review["token"])["status"], "posted")
        self.assertEqual(self.writes, [review["full_text"]])
        self.row["task_flags"][0]["key"] = "another"
        self.change("link")
        self.assertEqual(self.act("draft")["status"], "duplicate")
        self.assertNotIn(b"design@", (self.root / "work.sqlite3").read_bytes())

    def test_semantic_coverage_guards_and_bad_model_preserve_delta(self):
        self.row["latest_received_excerpt"] = "検収は11月16日で確定です。金曜に報告します。"
        self.note("11月16日に検収することが決まりました。")
        for pair, text in (([0, 0], "金曜に報告します。"), ([1, 0], self.row["latest_received_excerpt"]),
                           ([0, 10], self.row["latest_received_excerpt"])):
            with patch.object(ticket_share, "_ask", side_effect=[{"covered": [pair]}, {"keep": [99]}]):
                draft = self.act("draft")
            self.assertEqual(draft["text"], text)
            self.assertFalse(draft["ai"])
        self.notes.clear()
        self.note("検収は11月16日で確定です。")
        self.assertEqual(self.act("draft")["text"], "金曜に報告します。")

    def test_sender_bound_and_no_reinsertion_of_known_facts(self):
        token = self.approve()
        with patch.dict(self.row, sender_email="other@example.invalid"), self.assertRaises(ValueError):
            self.act("send", token=token)
        for invalid in ({"sender_email": "bad"}, {"sender_email": "a@b.invalid\n/close"},
                        {"sender_name": "@all"}, {"sender_name": "A\r\nB"}):
            with patch.dict(self.row, invalid), self.assertRaises(ValueError):
                self.act("draft")
        self.note("確認が完了しました。")
        draft = self.act("draft")
        edit = dict(token=draft["token"], text=draft["text"], distinct=True)
        self.assertEqual(self.act("review", **{**edit, "text": self.row["latest_received_excerpt"]})["status"], "duplicate")
        with self.assertRaises(ValueError):
            self.act("review", **edit, header="差し替え")
        review = self.act("review", **edit, include_address=False)
        self.assertNotIn("@", review["full_text"])
        self.assertFalse(self.writes)

    def test_duplicate_and_late_delivery_even_outside_original_window(self):
        self.note(self.row["latest_received_excerpt"], days=5)
        self.assertEqual(self.act("draft")["status"], "duplicate")
        self.notes.clear()
        token = self.approve()
        self.note(self.row["latest_received_excerpt"])
        self.assertEqual(self.act("send", token=token)["status"], "changed")
        self.assertEqual(self.writes, [])

    def test_near_match_requires_explicit_distinction(self):
        self.note("確認が完了しました。再起動が必要です。")
        draft = self.act("draft")
        self.assertTrue(draft["matches"])
        args = {"token": draft["token"], "text": draft["text"]}
        self.assertEqual(self.act("review", **args, distinct=False)["status"], "similar")
        self.assertEqual(self.act("review", **args, distinct=True)["status"], "review")
        self.assertFalse(self.writes)

    def test_edit_cannot_add_commands_mentions_or_hide_same_text(self):
        self.note("別の記録です。")
        for text in ("", "a\n /close", "＠user", "user@example.invalid", "a"*1001, "/assign me", "a\u202eb"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.act("review", token=self.act("draft")["token"], text=text)
        self.assertEqual(self.act("review", token=self.act("draft")["token"], text="別の記録です。")["status"],
                         "duplicate")
        self.assertFalse(self.writes)

    def test_denied_unconfigured_moved_closed_or_hidden(self):
        for scope in ({}, {**self.allow, "project_ids": [202]}, {**self.allow, "user_id": 7},
                      {**self.allow, "base_url": "https://other.test"}):
            with patch.dict(self.options, comment_target=scope), self.assertRaises(ValueError):
                self.act("draft")
        for change in ({"hidden": True}, {"latest_received_excerpt": None, "excerpt": "自分の送信文"},
                       {"latest_received_excerpt": "長"*400}, {"latest_received_at": None}):
            with patch.dict(self.row, change), self.assertRaises(ValueError):
                self.act("draft")
        with patch.dict(self.issue, state="closed"), self.assertRaises(ValueError):
            self.act("draft")
        with patch.dict(self.issue, id=999), self.assertRaises(ValueError):
            self.act("draft")
        self.assertFalse(self.writes)

    def test_gitlab_api_suffix_keeps_identity_and_explicit_destination(self):
        api = self.source.base + "/api/v4"
        self.options["base_url"] = api
        self.feed["base_url"] = api
        self.allow["base_url"] = api
        self.assertTrue(comments.allowed(self.config, self.feed, self.job))
        self.assertEqual(self.act("draft")["status"], "draft")
        self.allow["base_url"] = "https://other.test/api/v4"
        self.assertFalse(comments.allowed(self.config, self.feed, self.job))

    def test_target_or_answer_change_revokes_approval(self):
        for changes in ({"latest_received_excerpt": "別の回答です。"}, {"latest_received_at": "2026-12-20T11:00:00Z"}):
            token = self.approve()
            with patch.dict(self.row, changes), self.assertRaises(ValueError):
                self.act("send", token=token)
        token = self.approve()
        self.change("unlink")
        with self.assertRaises(ValueError):
            self.act("send", token=token)
        self.assertFalse(self.writes)

    def test_scope_cannot_hide_ambiguous_association(self):
        self.change("link", key=self.snapshots[202]["items"][0]["key"])
        self.feed["projects"] = [self.snapshots[101]]
        with self.assertRaises(ValueError):
            self.act("draft")
        self.assertFalse(self.writes)

    def test_no_retry_after_timeout_or_missing_readback_even_after_restart(self):
        self.send.side_effect = TimeoutError()
        self.assertEqual(self.act("send", token=self.approve())["status"], "unknown")
        self.board = work.WorkBoard()
        self.assertEqual(self.act("draft")["status"], "unknown")
        self.send.assert_called_once()
        with closing(work._connect(self.config)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM work_comment").fetchone()[0], 1)

    def test_accepted_response_without_matching_author_and_id_is_unknown(self):
        def wrong_author(source, item, text):
            self.note(text, author=99)
            return self.notes[-1]["id"]

        self.send.side_effect = wrong_author
        self.assertEqual(self.act("send", token=self.approve())["status"], "unknown")
        self.assertEqual(self.act("draft")["status"], "unknown")
        self.send.assert_called_once()

    def test_denied_permission_needs_a_new_confirmation(self):
        self.send.side_effect = HTTPError("", 403, "forbidden", {}, None)
        token = self.approve()
        self.assertEqual(self.act("send", token=token)["status"], "denied")
        with self.assertRaises(ValueError):
            self.act("send", token=token)
        self.assertEqual(self.act("draft")["status"], "draft")
        self.send.assert_called_once()

    def test_unknown_time_and_incomplete_history_cannot_be_approved(self):
        self.note("更新があります。")
        del self.notes[0]["created_at"]
        with self.assertRaises(ValueError):
            self.act("draft")
        self.notes.clear()
        for i in range(61):
            self.note("履歴の確認")
        with self.assertRaises(ValueError):
            self.act("draft")
        self.assertFalse(self.writes)

    def test_last_confirmation_cannot_be_retargeted_or_edited(self):
        token = self.approve()
        with self.assertRaises(ValueError):
            self.act("send", token=token, text="差し替え")
        with self.assertRaises(ValueError):
            self.act("send", token=token)
        token = self.approve()
        self.allow["project_ids"] = [202]
        with self.assertRaises(ValueError):
            self.act("send", token=token)
        self.assertFalse(self.writes)

    def test_two_tabs_or_workers_cannot_send_twice(self):
        other = work.WorkBoard()
        def current():
            return other.comment_target(self.config, self.feed, [self.row], self.args)
        token = self.approve()
        draft = other.comments.run("draft", {}, current)
        second = other.comments.run("review", {"token": draft["token"], "text": draft["text"]}, current)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(self.act, "send", token=token)
            last = pool.submit(other.comments.run, "send", {"token": second["token"]}, current)
            statuses = [first.result()["status"], last.result()["status"]]
        self.assertIn("posted", statuses)
        self.assertEqual(len(self.writes), 1)

    def test_answer_body_hash_and_different_target_after_post(self):
        token = self.approve()
        with patch.dict(self.row["task_flags"][0], answer_hash="changed"), self.assertRaises(ValueError):
            self.act("send", token=token)
        self.assertFalse(self.writes)
        self.assertEqual(self.act("send", token=self.approve())["status"], "posted")
        self.change("unlink")
        other = self.snapshots[202]["items"][0]
        self.args["key"] = other["key"]
        self.allow["project_ids"].append(202)
        self.change("link")
        self.assertEqual(self.act("draft")["status"], "other")
        self.assertEqual(len(self.writes), 1)

    def test_edit_history_after_review_and_stale_token(self):
        self.note("別の記録です。")
        token = self.approve()
        self.notes[0]["body"] = "別の履歴です。"
        self.assertEqual(self.act("send", token=token)["status"], "changed")
        token = self.approve()
        with patch.object(comments.time, "monotonic", return_value=10**12), self.assertRaises(ValueError):
            self.act("send", token=token)
        self.assertFalse(self.writes)

    def test_model_selects_entire_sentences_and_cannot_invent_contents(self):
        msg = "ご連絡ありがとうございます。条件は未承認です。再起動は不要です。"
        with patch.object(ticket_share, "_ask", return_value={"keep":[1,2], "break_before":[2]}):
            self.assertEqual(comments.compose(self.config, msg), ("条件は未承認です。\n再起動は不要です。", True))
        for data, ok in (({"keep": [1, 2]}, True), ({"keep": [1]}, False), ({"keep": [2, 1]}, False),
                         ({"text": "承認です。"}, False), ({"keep": [0, 9]}, False)):
            with self.subTest(data=data), patch.object(ticket_share.LLMClient, "chat_json", return_value=LLMCall(True, data)):
                result, ai = comments.compose(self.config, msg)
                self.assertEqual(ai, ok)
                self.assertEqual(result, "条件は未承認です。再起動は不要です。" if ok else msg)

    def test_differences_include_inverted_signs_and_short_answers(self):
        self.note("メールで受領｜送信者：担当 <sample@example.invalid>｜受信：01/01 10:00\n\n確認中です。")
        with patch.object(ticket_share, "_ask", return_value={"similar":[]}) as ask:
            ticket_share.compare(self.config, "確認中です。", self.now.isoformat(), self.notes)
            self.assertEqual(ask.call_args.args[2], {"reply":"確認中です。", "comments":{"0":"確認中です。"}})
        for a,b in (("対応は火曜日です", "対応は木曜日です"), ("条件はA < 5", "条件はA > 5"), ("12/3", "12/4"), ("可", "不可"),
                    ("Aは未承認、Bは承認", "Aは承認、Bは未承認")):
            with self.subTest(a=a):
                result = ticket_share.compare(self.config, a, self.now.isoformat(), [{"body": b, "created_at": self.now.isoformat()}])
                self.assertEqual(result["matches"][0]["kind"], "difference")

    def test_single_request_exact_destinations_and_body(self):
        self.writer.stop()
        for git in (False, True):
            service = "gitlab" if git else "redmine"
            src = ts.TicketSource(self.config, service, self.view[service])
            result = BytesIO(b'{"id":25}' if git else b"")
            result.status = 201 if git else 204
            with patch.object(src.opener, "open", return_value=result) as send:
                self.assertEqual(comments.add_note(src, self.job, "確認しました。"), 25 if git else None)
                send.assert_called_once()
                req = send.call_args.args[0]
                self.assertEqual(req.get_method(), "POST" if git else "PUT")
                self.assertEqual(req.full_url, "https://tickets.test"+(
                    "/api/v4/projects/101/issues/45/notes" if git else "/issues/45.json"))
                self.assertEqual(json.loads(req.data), {"body": "確認しました。"} if git else
                                 {"issue": {"notes": "確認しました。"}})
            with patch.object(src.opener, "open", side_effect=TimeoutError()) as send, self.assertRaises(TimeoutError):
                comments.add_note(src, self.job, "確認しました。")
            send.assert_called_once()
