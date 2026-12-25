"""分類・期限・チケット参照のテスト。

実データを使わず、匿名のメッセージだけで確かめる。
実行: PYTHONPATH=src python3 -m unittest tests.test_classify -v
"""

from __future__ import annotations

import hashlib
import json
import sys
import unittest
from unittest import mock
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import outlook_diag  # noqa: E402
from situation_board.classify import (  # noqa: E402
    build_threads,
    clean_subject,
    counts_of,
    enforce_direction_guard,
    extract_due,
    extract_ticket_refs,
    normalize_subject,
    reply_text,
)
from situation_board.models import MailMessage, Thread  # noqa: E402

AS_OF = "2026-11-11T09:00:00+09:00"
CONFIG = {"identity": {"me_emails": ["me@example.invalid"], "me_names": ["自分"]}}


def message(**overrides):
    base = {
        "id": "m1",
        "subject": "件名",
        "sender_name": "顧客A",
        "sender_email": "customer@example.invalid",
        "to": ["me@example.invalid"],
        "received_at": "2026-11-10T09:00:00+09:00",
        "body": "",
    }
    base.update(overrides)
    return MailMessage(**base)


class TicketRefTest(unittest.TestCase):
    def test_prefixed_native_and_multiple(self):
        refs = extract_ticket_refs("REDMINE-12345 [GITLAB-45] #123 と #123")
        self.assertEqual(refs, ["REDMINE-12345", "GITLAB-45", "#123"])

    def test_local_number_is_not_collected(self):
        self.assertEqual(extract_ticket_refs("SB-2026-001 の話"), [])

    def test_subject_normalization_keeps_ticket_refs_out(self):
        self.assertEqual(normalize_subject("Re: [REDMINE-12345] 見積の確認"), "見積の確認")
        self.assertEqual(normalize_subject("Fwd: [GITLAB-45] 別件"), "別件")

    def test_clean_subject_strips_nested_prefixes_and_keeps_case(self):
        self.assertEqual(clean_subject("RE: FWD: [REDMINE-10001] Re: 見積の確認"), "見積の確認")
        self.assertEqual(clean_subject("  転送: [GITLAB-45] 別件  "), "別件")
        self.assertEqual(clean_subject("Re[2]: 見積の確認"), "見積の確認")
        self.assertEqual(clean_subject(""), "")


class DueTest(unittest.TestCase):
    def test_iso_date(self):
        self.assertEqual(extract_due("2026-11-20 まで", date(2026, 11, 11)), "2026-11-20")

    def test_japanese_date(self):
        self.assertEqual(extract_due("2026年11月20日まで", date(2026, 11, 11)), "2026-11-20")
        self.assertEqual(extract_due("11月20日まで", date(2026, 11, 11)), "2026-11-20")

    def test_relative(self):
        self.assertEqual(extract_due("明日まで", date(2026, 11, 11)), "2026-11-12")
        self.assertEqual(extract_due("今日中", date(2026, 11, 11)), "2026-11-11")
        self.assertEqual(extract_due("月末まで", date(2026, 11, 11)), "2026-11-30")

    def test_weekday(self):
        self.assertEqual(extract_due("来週金曜日まで", date(2026, 11, 11)), "2026-11-20")

    def test_date_without_deadline_word_is_ignored(self):
        self.assertIsNone(extract_due("2026/12/01 10:00 打ち合わせ", date(2026, 11, 18)))
        self.assertIsNone(extract_due("先日は2025年3月10日の件、ありがとうございました。", date(2026, 11, 18)))
        self.assertIsNone(extract_due("明日の会議は10時からです。", date(2026, 11, 18)))

    def test_nearest_deadline_wins(self):
        text = "11月20日の会議について、12月1日までにご回答ください。"
        self.assertEqual(extract_due(text, date(2026, 11, 18)), "2026-12-01")

    def test_yearless_date_uses_nearest_year(self):
        self.assertEqual(extract_due("12月20日まで", date(2026, 1, 5)), "2025-12-20")
        self.assertEqual(extract_due("1月5日まで", date(2026, 11, 18)), "2027-01-05")

    def test_too_old_date_is_ignored(self):
        self.assertIsNone(extract_due("2025年3月10日が期限でした。", date(2026, 11, 18)))

    def test_slash_month_day(self):
        self.assertEqual(extract_due("【期限】11/20", date(2026, 11, 18)), "2026-11-20")


class AnswerCandidateTest(unittest.TestCase):
    """相手の返信が回答になっているかを、別の完了候補として確かめる。"""

    def _thread(self, sent_body: str, reply_body: str):
        sent = message(
            id="sent",
            conversation_id="answer-1",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["customer@example.invalid"],
            is_from_me=True,
            sent_at="2026-11-10T10:00:00+09:00",
            received_at=None,
            body=sent_body,
        )
        reply = message(
            id="reply",
            conversation_id="answer-1",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T10:05:00+09:00",
            body=reply_body,
        )
        return build_threads([sent, reply], CONFIG, AS_OF)[0]

    def test_answer_without_quote_is_act_candidate(self):
        thread = self._thread("明日の会議の開始時刻を教えてください。", "10時からです。")
        self.assertEqual(thread.category, "act")
        self.assertTrue(thread.answered_by_reply)
        self.assertEqual(thread.answer_source, "rule")
        self.assertEqual(thread.answer_basis, "10時からです。")
        self.assertFalse(thread.closed_by_reply)

    def test_answer_with_quoted_request_keeps_only_the_answer(self):
        thread = self._thread(
            "明日の会議の開始時刻を教えてください。",
            "10時からです。\n\n-----Original Message-----\n明日の会議の開始時刻を教えてください。",
        )
        self.assertTrue(thread.answered_by_reply)
        self.assertIn("10時からです。", thread.excerpt)
        self.assertNotIn("教えてください", thread.excerpt)

    def test_inline_original_question_is_removed(self):
        thread = self._thread(
            "明日の会議の開始時刻は何時からでしょうか。",
            "明日の会議の開始時刻は何時からでしょうか。\n10時からです。",
        )
        self.assertTrue(thread.answered_by_reply)
        self.assertNotIn("何時からでしょうか", thread.excerpt)
        self.assertEqual(thread.answer_basis, "10時からです。")

    def test_remaining_request_is_not_a_candidate(self):
        thread = self._thread(
            "明日の会議の開始時刻を教えてください。",
            "10時からです。追加で資料も送ってください。",
        )
        self.assertEqual(thread.category, "act")
        self.assertFalse(thread.answered_by_reply)
        self.assertIsNone(thread.answer_source)

    def test_pending_word_is_not_a_candidate(self):
        thread = self._thread(
            "明日の会議の開始時刻を教えてください。",
            "確認中です。少々お待ちください。",
        )
        self.assertEqual(thread.category, "act")
        self.assertFalse(thread.answered_by_reply)

    def test_auto_reply_is_not_a_candidate(self):
        thread = self._thread(
            "明日の会議の開始時刻を教えてください。",
            "自動返信: 不在にしております。",
        )
        self.assertEqual(thread.category, "wait")
        self.assertEqual(thread.reason_code, "open_outbound_request")
        self.assertFalse(thread.answered_by_reply)

    def test_closing_wins_over_answer(self):
        thread = self._thread(
            "明日の会議の開始時刻を教えてください。",
            "対応ありがとうございました。",
        )
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)
        self.assertFalse(thread.answered_by_reply)
        self.assertIsNone(thread.answer_source)

    def test_answer_after_my_ack_is_still_a_candidate(self):
        sent = message(
            id="sent1",
            conversation_id="answer-2",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["customer@example.invalid"],
            is_from_me=True,
            sent_at="2026-11-10T09:00:00+09:00",
            received_at=None,
            body="明日の会議の開始時刻を教えてください。",
        )
        first = message(
            id="reply1",
            conversation_id="answer-2",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T09:30:00+09:00",
            body="10時からです。",
        )
        ack = message(
            id="sent2",
            conversation_id="answer-2",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["customer@example.invalid"],
            is_from_me=True,
            sent_at="2026-11-10T10:00:00+09:00",
            received_at=None,
            body="では、その時刻で進めます。",
        )
        second = message(
            id="reply2",
            conversation_id="answer-2",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T10:05:00+09:00",
            body="はい、10時からです。",
        )
        thread = build_threads([sent, first, ack, second], CONFIG, AS_OF)[0]
        self.assertEqual(thread.last_message.id, "reply2")
        self.assertEqual(thread.category, "act")
        self.assertTrue(thread.answered_by_reply)
        self.assertEqual(thread.answer_basis, "はい、10時からです。")

    def test_bare_answer_word_is_not_a_request(self):
        thread = self._thread("回答は明日でよいですか。", "回答します。10時からです。")
        self.assertEqual(thread.category, "act")
        self.assertTrue(thread.answered_by_reply)

    def test_explicit_answer_request_still_blocks(self):
        thread = self._thread(
            "明日の会議の開始時刻を教えてください。",
            "10時からです。回答をお願いします。",
        )
        self.assertFalse(thread.answered_by_reply)

    def test_empty_or_short_reply_without_outbound_is_not_a_candidate(self):
        answer_only = message(id="only", body="はい")
        thread = build_threads([answer_only], CONFIG, AS_OF)[0]
        self.assertFalse(thread.answered_by_reply)

        empty = self._thread("明日の会議の開始時刻を教えてください。", "")
        self.assertFalse(empty.answered_by_reply)
        self.assertIsNone(empty.answer_basis)


class CompletionAcrossDirectionsTest(unittest.TestCase):
    """完了の根拠を、最新の受信と最新の送信で別々に見る。"""

    def _thread(self, bodies: list[tuple[str, str, str]]):
        messages = []
        for index, (direction, body, at) in enumerate(bodies, start=1):
            from_me = direction == "out"
            messages.append(
                message(
                    id=f"m{index}",
                    conversation_id="cross-1",
                    sender_name="自分" if from_me else "顧客A",
                    sender_email="me@example.invalid" if from_me else "customer@example.invalid",
                    to=["customer@example.invalid"] if from_me else ["me@example.invalid"],
                    is_from_me=from_me,
                    sent_at=at if from_me else None,
                    received_at=None if from_me else at,
                    body=body,
                )
            )
        return build_threads(messages, CONFIG, AS_OF)[0]

    def test_inbound_completion_then_my_short_ack_stays_closed(self):
        thread = self._thread(
            [
                ("out", "ご確認をお願いします。", "2026-11-10T09:00:00+09:00"),
                ("in", "対応しました。", "2026-11-10T10:00:00+09:00"),
                ("out", "ありがとうございました。", "2026-11-10T10:05:00+09:00"),
            ]
        )
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.completion_direction, "inbound")
        self.assertEqual(thread.completion_basis, "対応しました")
        self.assertEqual(thread.reason_code, "closing_inbound_ack_outbound")
        self.assertTrue(thread.latest_inbound_closed)

    def test_completion_only_in_sent_message_stays_closed(self):
        thread = self._thread(
            [
                ("in", "ご確認をお願いします。", "2026-11-10T09:00:00+09:00"),
                ("out", "対応しました。", "2026-11-10T10:00:00+09:00"),
            ]
        )
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.completion_direction, "outbound")
        self.assertEqual(thread.reason_code, "closing_outbound")

    def test_new_request_in_my_latest_message_does_not_close_on_inbound_completion(self):
        thread = self._thread(
            [
                ("out", "ご確認をお願いします。", "2026-11-10T09:00:00+09:00"),
                ("in", "対応しました。", "2026-11-10T10:00:00+09:00"),
                ("out", "追加で資料を送ってください。", "2026-11-10T10:05:00+09:00"),
            ]
        )
        self.assertFalse(thread.closed_by_reply)
        self.assertEqual(thread.category, "wait")
        self.assertEqual(thread.completion_direction, "none")

    def test_subject_request_does_not_veto_answered_by_reply(self):
        sent = message(
            id="sent",
            conversation_id="subject-answer",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["customer@example.invalid"],
            is_from_me=True,
            sent_at="2026-11-10T09:00:00+09:00",
            received_at=None,
            body="開始時刻をお願いします。",
        )
        reply = message(
            id="reply",
            conversation_id="subject-answer",
            subject="Re: ご確認ください",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T10:00:00+09:00",
            body="10時からです。",
        )
        thread = build_threads([sent, reply], CONFIG, AS_OF)[0]
        self.assertTrue(thread.request_subject)
        self.assertFalse(thread.request_body)
        self.assertTrue(thread.answered_by_reply)
        self.assertEqual(thread.answer_basis, "10時からです。")

    def test_action_promise_does_not_close_even_with_acknowledgement(self):
        thread = self._thread(
            [
                ("out", "ご確認をお願いします。", "2026-11-10T09:00:00+09:00"),
                ("in", "承知しました。対応します。", "2026-11-10T10:00:00+09:00"),
            ]
        )
        self.assertFalse(thread.closed_by_reply)
        self.assertFalse(thread.latest_inbound_closed)
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.completion_direction, "none")

    def test_past_action_completion_still_closes(self):
        thread = self._thread(
            [
                ("out", "ご確認をお願いします。", "2026-11-10T09:00:00+09:00"),
                ("in", "対応しました。", "2026-11-10T10:00:00+09:00"),
            ]
        )
        self.assertTrue(thread.closed_by_reply)
        self.assertTrue(thread.latest_inbound_closed)
        self.assertEqual(thread.category, "read")

    def test_extended_closing_markers_close_without_blockers(self):
        markers = (
            "対応しました",
            "対応いたしました",
            "対応済みです",
            "完了しています",
            "完了しております",
            "了解です",
            "承知いたしました",
            "かしこまりました",
            "作業完了です",
        )
        for marker in markers:
            with self.subTest(marker=marker):
                thread = self._thread([("in", f"{marker}。", "2026-11-10T10:00:00+09:00")])
                self.assertTrue(thread.closed_by_reply)
                self.assertEqual(thread.category, "read")

    def test_extended_closing_marker_with_blocker_stays_open(self):
        for marker in ("対応しました", "完了しています", "了解です"):
            with self.subTest(marker=marker):
                thread = self._thread(
                    [("in", f"{marker}。追加でご確認ください。", "2026-11-10T10:00:00+09:00")]
                )
                self.assertFalse(thread.closed_by_reply)
                self.assertEqual(thread.category, "act")

    def test_grouping_records_conversation_key_kind(self):
        with_conversation = build_threads(
            [message(id="m1", conversation_id="conv-1")], CONFIG, AS_OF
        )[0]
        self.assertEqual(with_conversation.conversation_key_kind, "conversation_id")
        self.assertTrue(with_conversation.has_conversation_id)
        self.assertEqual(with_conversation.conversation_id_distinct_count, 1)

        by_subject = build_threads(
            [message(id="m2", conversation_id=None, subject="Re: 件名だけ")], CONFIG, AS_OF
        )[0]
        self.assertEqual(by_subject.conversation_key_kind, "subject")
        self.assertFalse(by_subject.has_conversation_id)

        by_id = build_threads(
            [message(id="m3", conversation_id=None, subject="")], CONFIG, AS_OF
        )[0]
        self.assertEqual(by_id.conversation_key_kind, "message_id")

    def test_latest_message_folder_wins(self):
        older = message(
            id="m-old",
            conversation_id="conv-folder",
            received_at="2026-11-10T09:00:00+09:00",
            folder="inbox",
            folder_name="古いフォルダ",
            folder_path="\\古い",
        )
        newer = message(
            id="m-new",
            conversation_id="conv-folder",
            received_at="2026-11-11T09:00:00+09:00",
            folder="sent",
            folder_name="例の送信",
            folder_path="\\例\\送信",
        )
        thread = build_threads([older, newer], CONFIG, AS_OF)[0]
        view = thread.to_view()
        self.assertEqual(view["folder_name"], "例の送信")
        self.assertEqual(view["folder_path"], "\\例\\送信")

    def test_thread_without_folder_has_null_fields(self):
        thread = build_threads([message(id="m1", conversation_id="conv-none")], CONFIG, AS_OF)[0]
        view = thread.to_view()
        self.assertIsNone(view["folder_name"])
        self.assertIsNone(view["folder_path"])


class SentLastIntentAndOpenItemTest(unittest.TestCase):
    """最後が自分のときの意図と、スレッド全体の開いた項目を確かめる。"""

    def _thread(self, bodies: list[tuple[str, str]]):
        messages = []
        for index, (direction, body) in enumerate(bodies):
            from_me = direction == "out"
            minute = index * 5
            messages.append(
                message(
                    id=f"m{index + 1}",
                    conversation_id="intent-1",
                    subject="打ち合わせの件",
                    sender_name="自分" if from_me else "顧客A",
                    sender_email="me@example.invalid" if from_me else "customer@example.invalid",
                    to=["customer@example.invalid"] if from_me else ["me@example.invalid"],
                    is_from_me=from_me,
                    sent_at=f"2026-11-10T09:{minute:02d}:00+09:00" if from_me else None,
                    received_at=None if from_me else f"2026-11-10T09:{minute:02d}:00+09:00",
                    body=body,
                )
            )
        return build_threads(messages, CONFIG, AS_OF)[0]

    def test_sent_promise_is_act(self):
        thread = self._thread([("out", "明日送ります。")])
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "sent_promise")
        self.assertEqual(thread.sent_last_intent, "promise")
        self.assertEqual(thread.unresolved_owner, "me")
        self.assertIn("要返信", thread.tags)

    def test_sent_question_is_wait(self):
        thread = self._thread([("out", "いかがでしょうか。")])
        self.assertEqual(thread.category, "wait")
        self.assertEqual(thread.reason_code, "sent_request")
        self.assertEqual(thread.sent_last_intent, "request")

    def test_sent_informational_is_read(self):
        thread = self._thread([("out", "以上です。")])
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "sent_informational")
        self.assertEqual(thread.sent_last_intent, "informational")

    def test_sent_pure_ack_is_read_not_act(self):
        thread = self._thread([("out", "はい。")])
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "sent_informational")
        self.assertNotEqual(thread.category, "act")

    def test_inbound_request_with_my_informational_non_answer_stays_act(self):
        thread = self._thread(
            [
                ("in", "開始時刻をご確認ください。"),
                ("out", "はい。"),
            ]
        )
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "open_inbound_request")
        self.assertEqual(thread.open_inbound_requests, 1)
        self.assertEqual(thread.unresolved_owner, "me")

    def test_inbound_request_with_my_answer_is_read(self):
        thread = self._thread(
            [
                ("in", "開始時刻を教えてください。"),
                ("out", "10時からです。"),
            ]
        )
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "sent_informational")
        self.assertEqual(thread.open_inbound_requests, 0)
        self.assertEqual(thread.unresolved_owner, "none")

    def test_inbound_request_with_answer_and_promise_stays_act(self):
        thread = self._thread(
            [
                ("in", "開始時刻を教えてください。"),
                ("out", "10時からです。確認します。"),
            ]
        )
        self.assertEqual(thread.category, "act")
        self.assertGreaterEqual(thread.open_outbound_promises, 1)
        self.assertEqual(thread.unresolved_owner, "me")

    def test_completion_retained_after_my_ack(self):
        thread = self._thread(
            [
                ("in", "開始時刻を教えてください。"),
                ("out", "10時からです。"),
                ("in", "ありがとうございました。"),
                ("out", "はい。"),
            ]
        )
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.completion_direction, "inbound")

    def test_my_question_and_inbound_answer_is_read(self):
        thread = self._thread(
            [
                ("out", "開始時刻を教えてください。"),
                ("in", "10時からです。ありがとうございました。"),
            ]
        )
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.open_outbound_requests, 0)

    def test_promise_then_inbound_thanks_stays_act(self):
        thread = self._thread(
            [
                ("out", "明日送ります。"),
                ("in", "ありがとうございました。"),
            ]
        )
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "open_outbound_promise")
        self.assertEqual(thread.open_outbound_promises, 1)
        self.assertFalse(thread.closed_by_reply)

    def test_owner_me_priority_over_later_thanks(self):
        thread = self._thread(
            [
                ("in", "見積をお願いします。"),
                ("in", "ありがとうございました。"),
            ]
        )
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "open_inbound_request")
        self.assertFalse(thread.closed_by_reply)
        self.assertNotIn("完了", thread.tags)

    def test_outbound_counter_question_keeps_inbound_request_act(self):
        thread = self._thread(
            [
                ("in", "見積をお願いします。"),
                ("out", "予算はいくらでしょうか。"),
            ]
        )
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "open_inbound_request")
        self.assertEqual(thread.open_inbound_requests, 1)
        self.assertEqual(thread.open_outbound_requests, 1)

    def test_topic_noun_sent_informational_is_read(self):
        thread = self._thread([("out", "見積の内容です。以上です。")])
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "sent_informational")

    def test_sent_question_with_promise_word_is_wait(self):
        thread = self._thread([("out", "確認しますか?")])
        self.assertEqual(thread.category, "wait")
        self.assertEqual(thread.reason_code, "sent_request")
        self.assertEqual(thread.sent_last_intent, "request")

    def test_completion_with_new_question_outbound_is_wait(self):
        thread = self._thread([("out", "対応しました。次はどうしましょうか。")])
        self.assertEqual(thread.category, "wait")
        self.assertEqual(thread.reason_code, "sent_request")
        self.assertFalse(thread.closed_by_reply)
        self.assertEqual(thread.open_outbound_requests, 1)

    def test_completion_with_new_request_inbound_is_act(self):
        thread = self._thread([("in", "対応しました。次はどうしましょうか。")])
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "open_inbound_request")
        self.assertEqual(thread.open_inbound_requests, 1)
        self.assertFalse(thread.closed_by_reply)

    def test_normal_completion_without_open_item_is_read(self):
        thread = self._thread(
            [
                ("in", "開始時刻を教えてください。"),
                ("out", "10時からです。"),
                ("in", "ありがとうございました。"),
            ]
        )
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.unresolved_owner, "none")

    def test_my_sent_completion_clears_promise(self):
        thread = self._thread(
            [
                ("out", "明日送ります。"),
                ("out", "送付しました。"),
            ]
        )
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.open_outbound_promises, 0)

    def test_auto_reply_does_not_close_my_request(self):
        thread = self._thread(
            [
                ("out", "開始時刻を教えてください。"),
                ("in", "自動返信: 不在にしております。"),
            ]
        )
        self.assertEqual(thread.category, "wait")
        self.assertEqual(thread.reason_code, "open_outbound_request")
        self.assertEqual(thread.open_outbound_requests, 1)

    def test_cc_question_without_action_is_read(self):
        thread = build_threads(
            [
                message(
                    subject="周知の件",
                    to=["others@example.invalid"],
                    cc=["me@example.invalid"],
                    body="いかがでしょうか。",
                    received_at="2026-11-10T09:00:00+09:00",
                )
            ],
            CONFIG,
            AS_OF,
        )[0]
        self.assertEqual(thread.addressed, "cc")
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "cc_share")

    def test_acknowledgement_after_inbound_request_stays_act(self):
        thread = self._thread(
            [
                ("in", "開始時刻をご確認ください。"),
                ("out", "承知しました。"),
            ]
        )
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "open_inbound_request")
        self.assertFalse(thread.closed_by_reply)


class TrackerNoticeClassificationTest(unittest.TestCase):
    """チケット通知を、依頼の語ではなく自分の役割で分類する。"""

    def _thread(self, messages):
        return build_threads(messages, CONFIG, AS_OF)[0]

    def _notice(
        self,
        role: str,
        *,
        conversation_id: str = "notice-1",
        subject: str = "チケット更新",
        body: str = "ご対応ください。",
        minute: int = 5,
    ):
        return message(
            id=f"n-{role}",
            conversation_id=conversation_id,
            subject=subject,
            sender_name="Redmine",
            sender_email="redmine@example.invalid",
            received_at=f"2026-11-10T09:{minute:02d}:00+09:00",
            body=body,
            notice_source="redmine",
            notice_role=role,
            notice_reason="watched",
        )

    def test_redmine_forum_notice_explains_forum(self):
        msg = self._notice("other", subject="フォーラム更新", body="質問です。ご対応ください。")
        msg.notice_reason = "forum_posted"
        thread = self._thread([msg])
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "ticket_notice_watched")
        self.assertIn("フォーラム", thread.reason)
        self.assertIn("通知", thread.tags)

    def test_watched_ticket_with_request_words_is_read(self):
        thread = self._thread([self._notice("other")])
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "ticket_notice_watched")
        self.assertIn("監視中", thread.reason)
        self.assertIn("通知", thread.tags)
        self.assertNotIn("要返信", thread.tags)
        self.assertEqual(thread.open_inbound_requests, 0)

    def test_notice_reason_wins_over_noise_words(self):
        thread = self._thread(
            [self._notice("other", body="自動配信のチケット更新です。ご対応ください。")]
        )
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "ticket_notice_watched")
        self.assertNotEqual(thread.reason_code, "noise")

    def test_own_activity_notice_is_read(self):
        thread = self._thread([self._notice("own")])
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "ticket_notice_own_activity")
        self.assertIn("自分の操作", thread.reason)

    def test_assigned_to_me_notice_stays_act(self):
        thread = self._thread([self._notice("me")])
        self.assertEqual(thread.category, "act")
        self.assertIn("要返信", thread.tags)
        self.assertIn("通知", thread.tags)

    def test_unknown_role_does_not_downgrade(self):
        thread = self._thread([self._notice("unknown")])
        self.assertEqual(thread.category, "act")
        self.assertIn("通知", thread.tags)

    def test_notice_does_not_close_an_open_human_request(self):
        thread = self._thread(
            [
                message(
                    id="m1",
                    conversation_id="notice-open",
                    subject="見積",
                    received_at="2026-11-10T09:00:00+09:00",
                    body="見積をお願いします。",
                ),
                self._notice("other", conversation_id="notice-open", subject="見積"),
            ]
        )
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "open_inbound_request")
        self.assertEqual(thread.open_inbound_requests, 1)
        self.assertIn("通知", thread.tags)

    def test_notice_does_not_close_my_open_request(self):
        thread = self._thread(
            [
                message(
                    id="m1",
                    conversation_id="notice-wait",
                    subject="確認",
                    sender_name="自分",
                    sender_email="me@example.invalid",
                    to=["customer@example.invalid"],
                    is_from_me=True,
                    sent_at="2026-11-10T09:00:00+09:00",
                    received_at=None,
                    body="確認してください。",
                ),
                self._notice("other", conversation_id="notice-wait", subject="確認"),
            ]
        )
        self.assertEqual(thread.category, "wait")
        self.assertEqual(thread.reason_code, "open_outbound_request")
        self.assertEqual(thread.open_outbound_requests, 1)

    def test_notice_does_not_close_my_promise(self):
        thread = self._thread(
            [
                message(
                    id="m1",
                    conversation_id="notice-promise",
                    subject="提出",
                    sender_name="自分",
                    sender_email="me@example.invalid",
                    to=["customer@example.invalid"],
                    is_from_me=True,
                    sent_at="2026-11-10T09:00:00+09:00",
                    received_at=None,
                    body="明日送ります。",
                ),
                self._notice("other", conversation_id="notice-promise", subject="提出"),
            ]
        )
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "open_outbound_promise")
        self.assertEqual(thread.open_outbound_promises, 1)

    def test_direction_guard_keeps_ai_from_making_notice_act(self):
        thread = Thread(
            id="t1",
            subject="件名",
            category="act",
            reason="返信が必要。",
            reason_code="to_unanswered",
            messages=[self._notice("other")],
        )
        thread.addressed = "to"
        enforce_direction_guard(thread, CONFIG)
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "ticket_notice_watched")
        self.assertIn("監視中", thread.reason)


class ClassifyTest(unittest.TestCase):
    def test_request_to_me_is_act(self):
        msg = message(
            subject="Re: 見積の確認",
            body="明日までにご回答ください。REDMINE-12345",
            unread=True,
            importance=2,
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.due, "2026-11-11")
        self.assertEqual(thread.due_source, "rule")
        self.assertEqual(thread.ticket_refs, ["REDMINE-12345"])
        self.assertIn("要返信", thread.tags)
        self.assertIn("期限あり", thread.tags)
        self.assertIn("重要", thread.tags)
        self.assertEqual(thread.importance, "high")
        self.assertIsNotNone(thread.evidence)
        self.assertIn(thread.evidence, thread.excerpt)

    def test_received_reply_uses_received_time_and_returns_to_act(self):
        sent = message(
            id="sent",
            conversation_id="c1",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["customer@example.invalid"],
            is_from_me=True,
            sent_at="2026-11-10T10:00:00+09:00",
            received_at=None,
            body="ご確認ください。",
        )
        reply = message(
            id="reply",
            conversation_id="c1",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            sent_at="2026-11-10T09:58:00+09:00",
            received_at="2026-11-10T10:05:00+09:00",
            body="10時からです。",
        )
        thread = build_threads([sent, reply], CONFIG, AS_OF)[0]
        self.assertEqual(thread.last_message.id, "reply")
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.last_from, "顧客A")
        self.assertIn("10時からです", thread.excerpt)
        self.assertIn("往復の最後", thread.reason)

    def test_received_thanks_after_my_send_is_completion(self):
        sent = message(
            id="sent",
            conversation_id="c2",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["customer@example.invalid"],
            is_from_me=True,
            sent_at="2026-11-10T10:00:00+09:00",
            received_at=None,
            body="ご確認ください。",
        )
        reply = message(
            id="reply",
            conversation_id="c2",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T10:05:00+09:00",
            body="対応ありがとうございました。",
        )
        thread = build_threads([sent, reply], CONFIG, AS_OF)[0]
        self.assertEqual(thread.last_message.id, "reply")
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)

    def test_addressed_uses_latest_received_message(self):
        sent = message(
            id="sent",
            conversation_id="c3",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["customer@example.invalid"],
            is_from_me=True,
            sent_at="2026-11-10T10:00:00+09:00",
            received_at=None,
            body="ご確認ください。",
        )
        older = message(
            id="older",
            conversation_id="c3",
            to=["me@example.invalid"],
            received_at="2026-11-10T08:00:00+09:00",
            body="途中経過です。",
        )
        latest = message(
            id="latest",
            conversation_id="c3",
            to=["someone@example.invalid"],
            cc=["me@example.invalid"],
            received_at="2026-11-10T10:05:00+09:00",
            body="共有します。",
        )
        thread = build_threads([sent, older, latest], CONFIG, AS_OF)[0]
        self.assertEqual(thread.addressed, "cc")
        self.assertEqual(thread.category, "read")

    def test_last_from_me_request_is_wait(self):
        msg = message(
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["customer@example.invalid"],
            is_from_me=True,
            sent_at="2026-11-10T09:00:00+09:00",
            body="ご確認ください。",
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "wait")
        self.assertEqual(thread.reason_code, "sent_request")
        self.assertIn("返信待ち", thread.tags)

    def test_received_thanks_is_read(self):
        msg = message(body="ご対応ありがとうございました。助かりました。")
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)
        self.assertIn("完了", thread.tags)
        self.assertIn("返信は不要", thread.reason)

    def test_sent_thanks_is_not_wait(self):
        msg = message(
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["customer@example.invalid"],
            is_from_me=True,
            sent_at="2026-11-10T09:00:00+09:00",
            body="対応ありがとうございました。以上で完了です。",
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)
        self.assertNotIn("返信待ち", thread.tags)

    def test_thanks_with_request_is_still_act(self):
        msg = message(body="ご対応ありがとうございました。追加で1点ご確認ください。")
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "act")
        self.assertFalse(thread.closed_by_reply)

    def test_quoted_thanks_is_ignored(self):
        msg = message(
            body="ご確認ください。\n\n-----Original Message-----\nありがとうございました。",
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "act")
        self.assertFalse(thread.closed_by_reply)

    def test_thanks_with_courtesy_is_read(self):
        msg = message(body="ありがとうございました。今後ともよろしくお願いします。")
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)

    def test_thanks_with_intermediary_is_read(self):
        msg = message(
            to=["intermediary@example.invalid"],
            cc=["me@example.invalid"],
            body="無事完了できました。ご確認いただきありがとうございました。",
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.addressed, "cc")
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.completion_source, "rule")

    def test_request_to_intermediary_does_not_block_completion(self):
        msg = message(
            to=["自分 <me@example.invalid>", "仲介者 <intermediary@example.invalid>"],
            body="無事完了できました。ありがとうございました。仲介者様、ご確認をお願いいたします。",
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)

    def test_request_to_me_still_blocks_completion(self):
        msg = message(
            to=["自分 <me@example.invalid>"],
            body="完了しました。自分様、ご確認をお願いいたします。",
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "act")
        self.assertFalse(thread.closed_by_reply)

    def test_unaddressed_request_still_blocks_completion(self):
        msg = message(body="完了しました。ご確認をお願いいたします。")
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "act")
        self.assertFalse(thread.closed_by_reply)

    def test_classic_outlook_quote_is_ignored_for_completion(self):
        msg = message(
            body=(
                "お世話になっております。\n"
                "無事完了できました。ありがとうございました。\n\n"
                "________________________________\n"
                "差出人: 自分\n"
                "送信日時: 2026年11月19日 10:00\n"
                "宛先: 仲介者; 自分\n"
                "件名: テスト\n\n"
                "完了しました。ご確認ください。"
            )
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)

    def test_bottom_posted_classic_outlook_reply_is_read(self):
        msg = message(
            body=(
                "-----Original Message-----\n"
                "差出人: 自分\n"
                "送信日時: 2026年11月19日 10:00\n"
                "宛先: 相手\n"
                "件名: テスト\n\n"
                "資料を送ってください。\n\n"
                "お世話になっております。\n"
                "対応ありがとうございました。無事完了しました。"
            )
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)
        self.assertIn("無事完了", thread.excerpt)

    def test_quote_only_returned_thanks_does_not_close(self):
        # 返戻・再送で引用だけが返ってきたメール。古い感謝を最新本文にしない。
        msg = message(
            body=(
                "-----Original Message-----\n"
                "差出人: 顧客A\n"
                "送信日時: 2026年11月10日\n"
                "宛先: 自分\n"
                "件名: 前回\n\n"
                "ご対応ありがとうございました。\n"
            )
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertFalse(thread.closed_by_reply)

    def test_bottom_posted_reply_still_closes(self):
        msg = message(
            body=(
                "-----Original Message-----\n"
                "差出人: 顧客A\n"
                "送信日時: 2026年11月10日\n"
                "宛先: 自分\n"
                "件名: 前回\n\n"
                "資料を送ってください。\n\n"
                "お世話になっております。\n"
                "対応ありがとうございました。無事完了しました。\n"
            )
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertTrue(thread.closed_by_reply)
        self.assertIn("無事完了", thread.excerpt)

    def test_past_thanks_do_not_hide_a_later_request(self):
        msg = message(body="ご確認いただきありがとうございました。追加でご確認ください。")
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "act")
        self.assertFalse(thread.closed_by_reply)

    def test_conditional_contact_is_not_a_request(self):
        msg = message(
            body="無事完了できました。ありがとうございました。また何かありましたらご連絡ください。"
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)

    def test_unknown_point_contact_is_not_a_request(self):
        msg = message(body="完了しました。ご不明な点がありましたらご連絡ください。")
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)

    def test_noise_is_read(self):
        msg = message(
            sender_name="配信",
            sender_email="news@example.invalid",
            body="メルマガ 配信元 お得な情報",
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "read")
        self.assertIn("自動配信", thread.reason)

    def test_shared_without_request_is_read(self):
        msg = message(body="共有します。参考まで。")
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "read")

    def test_unknown_when_not_addressed(self):
        msg = message(to=[], cc=[], sender_name="不明", sender_email="", body="")
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.category, "unknown")

    def test_team_email_exact_is_team(self):
        config = {
            "identity": {
                "me_emails": ["me@self.invalid"],
                "team_emails": ["member@team.invalid"],
            }
        }
        received = message(
            sender_name="担当",
            sender_email="MEMBER@TEAM.INVALID",
        )
        self.assertEqual(build_threads([received], config, AS_OF)[0].counterpart, "team")

    def test_other_address_on_team_domain_is_not_team(self):
        config = {
            "identity": {
                "me_emails": ["me@self.invalid"],
                "team_emails": ["member@team.invalid"],
            }
        }
        received = message(
            sender_name="担当",
            sender_email="other@team.invalid",
        )
        self.assertNotEqual(build_threads([received], config, AS_OF)[0].counterpart, "team")

    def test_placeholder_names_are_not_default_rules(self):
        config = {"identity": {"me_emails": ["me@self.invalid"]}}
        for name in ("部下B", "上長C", "顧客A", "他部門D"):
            received = message(
                sender_name=name,
                sender_email="someone@else.invalid",
            )
            self.assertNotIn(
                build_threads([received], config, AS_OF)[0].counterpart,
                {"team", "customer", "internal"},
                name,
            )

    def test_sent_to_team_member_is_team(self):
        config = {
            "identity": {
                "me_emails": ["me@example.invalid"],
                "team_emails": ["member@team.example.invalid"],
            }
        }
        sent = message(
            is_from_me=True,
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["member@team.example.invalid"],
            received_at=None,
            sent_at="2026-11-10T09:00:00+09:00",
        )
        self.assertEqual(build_threads([sent], config, AS_OF)[0].counterpart, "team")

    def test_sent_to_other_address_on_team_domain_is_not_team(self):
        config = {
            "identity": {
                "me_emails": ["me@self.invalid"],
                "team_emails": ["member@team.invalid"],
            }
        }
        sent = message(
            is_from_me=True,
            sender_name="自分",
            sender_email="me@self.invalid",
            to=["another@team.invalid"],
            received_at=None,
            sent_at="2026-11-10T09:00:00+09:00",
        )
        self.assertNotEqual(build_threads([sent], config, AS_OF)[0].counterpart, "team")

    def test_sent_to_team_display_name_is_team(self):
        config = {
            "identity": {
                "me_emails": ["me@example.invalid"],
                "team_names": ["Team Member"],
            }
        }
        sent = message(
            is_from_me=True,
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["Ｔｅａｍ　Ｍｅｍｂｅｒ 様"],
            received_at=None,
            sent_at="2026-11-10T09:00:00+09:00",
        )
        self.assertEqual(build_threads([sent], config, AS_OF)[0].counterpart, "team")

    def test_counterpart_uses_domains_without_guessing(self):
        config = {
            "identity": {
                "me_emails": ["me@example.invalid"],
                "customer_values": ["customer.example.invalid"],
                "internal_values": ["internal.example.invalid"],
            }
        }
        customer = message(sender_name="担当", sender_email="person@customer.example.invalid")
        internal = message(sender_name="担当", sender_email="person@internal.example.invalid")
        external = message(sender_name="担当", sender_email="person@other.invalid")
        self.assertEqual(build_threads([customer], config, AS_OF)[0].counterpart, "customer")
        self.assertEqual(build_threads([internal], config, AS_OF)[0].counterpart, "internal")
        self.assertEqual(build_threads([external], config, AS_OF)[0].counterpart, "external")

    def test_counterpart_match_mode_switches_domain_and_email(self):
        for group in ("internal", "customer", "partner"):
            with self.subTest(group=group):
                base = {
                    "identity": {
                        "me_emails": ["me@self.invalid"],
                        "me_names": ["自分"],
                        "internal_names": [],
                        "customer_names": [],
                        "partner_names": [],
                    }
                }
                domain_config = {
                    "identity": dict(
                        base["identity"],
                        **{
                            f"{group}_match_mode": "domain",
                            f"{group}_values": [f"{group}.invalid"],
                        },
                    )
                }
                email_config = {
                    "identity": dict(
                        base["identity"],
                        **{
                            f"{group}_match_mode": "email",
                            f"{group}_values": [f"person@{group}.invalid"],
                        },
                    )
                }
                same_domain = message(
                    sender_name="担当",
                    sender_email=f"other@{group}.invalid",
                )
                exact = message(
                    sender_name="担当",
                    sender_email=f"person@{group}.invalid",
                )
                self.assertEqual(build_threads([same_domain], domain_config, AS_OF)[0].counterpart, group)
                self.assertNotEqual(
                    build_threads([same_domain], email_config, AS_OF)[0].counterpart,
                    group,
                )
                self.assertEqual(build_threads([exact], email_config, AS_OF)[0].counterpart, group)

    def test_sent_recipients_follow_counterpart_match_mode(self):
        for group in ("internal", "customer", "partner"):
            with self.subTest(group=group):
                identity = {
                    "me_emails": ["me@self.invalid"],
                    "me_names": ["自分"],
                    "internal_names": [],
                    "customer_names": [],
                    "partner_names": [],
                    f"{group}_match_mode": "email",
                    f"{group}_values": [f"person@{group}.invalid"],
                }
                exact = message(
                    is_from_me=True,
                    sender_name="自分",
                    sender_email="me@self.invalid",
                    to=[f"person@{group}.invalid"],
                    received_at=None,
                    sent_at="2026-11-10T09:00:00+09:00",
                )
                other = message(
                    is_from_me=True,
                    sender_name="自分",
                    sender_email="me@self.invalid",
                    to=[f"other@{group}.invalid"],
                    received_at=None,
                    sent_at="2026-11-10T09:00:00+09:00",
                )
                self.assertEqual(
                    build_threads([exact], {"identity": identity}, AS_OF)[0].counterpart,
                    group,
                )
                self.assertNotEqual(
                    build_threads([other], {"identity": identity}, AS_OF)[0].counterpart,
                    group,
                )
                identity[f"{group}_match_mode"] = "domain"
                identity[f"{group}_values"] = [f"{group}.invalid"]
                self.assertEqual(
                    build_threads([other], {"identity": identity}, AS_OF)[0].counterpart,
                    group,
                )

    def test_quoted_deadline_is_ignored(self):
        msg = message(
            body="共有します。\n\n-----Original Message-----\n期限は2026年11月10日です。",
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertIsNone(thread.due)

    def test_relative_deadline_uses_message_date(self):
        msg = message(
            received_at="2026-10-01T09:00:00+09:00",
            body="明日までにご連絡ください。",
        )
        thread = build_threads([msg], CONFIG, AS_OF)[0]
        self.assertEqual(thread.due, "2026-10-02")


class ThreadTest(unittest.TestCase):
    def test_same_conversation_is_grouped(self):
        first = message(
            id="a",
            subject="Re: 見積",
            conversation_id="c1",
            received_at="2026-11-09T09:00:00+09:00",
            body="最初の共有です。",
        )
        second = message(
            id="b",
            subject="見積",
            conversation_id="c1",
            received_at="2026-11-10T09:00:00+09:00",
            body="共有します。",
        )
        other = message(
            id="c",
            subject="別件",
            conversation_id="c2",
            received_at="2026-11-10T10:00:00+09:00",
            body="別件です。",
        )
        threads = build_threads([first, second, other], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)
        counts = counts_of(threads)
        self.assertEqual(counts["threads"], 2)
        self.assertEqual(counts["act"] + counts["wait"] + counts["read"] + counts["unknown"], 2)
        self.assertEqual(len({t.id for t in threads}), 2)


    def test_open_mail_action_does_not_require_store_id(self):
        thread = build_threads(
            [message(entry_id="entry-1", store_id="")], CONFIG, AS_OF
        )[0]
        self.assertEqual(thread.local_action, {"kind": "open_mail", "entry_id": "entry-1"})

    def test_open_mail_action_keeps_store_id_when_present(self):
        thread = build_threads(
            [message(entry_id="entry-1", store_id="store-1")], CONFIG, AS_OF
        )[0]
        self.assertEqual(
            thread.local_action,
            {"kind": "open_mail", "entry_id": "entry-1", "store_id": "store-1"},
        )


class WaitCardRecipientsTest(unittest.TestCase):
    """最後の送信が自分のときの宛先と、最新の受信メールを確かめる。"""

    def _sent(self, **overrides):
        base = {
            "id": "sent",
            "conversation_id": "recipients-1",
            "sender_name": "自分",
            "sender_email": "me@example.invalid",
            "to": [],
            "cc": [],
            "is_from_me": True,
            "sent_at": "2026-11-10T10:00:00+09:00",
            "received_at": None,
            "body": "見積の根拠資料を送ります。",
        }
        base.update(overrides)
        return message(**base)

    def test_sent_last_records_display_names_and_deduplicates(self):
        sent = self._sent(
            to=[
                "部下B <teammate-b@example.invalid>",
                "上司C <boss-c@example.invalid>",
                "部下B <teammate-b2@example.invalid>",
                "customer@example.invalid",
            ],
            cc=[
                "顧客A <customer-a@example.invalid>",
                "顧客A <customer-a2@example.invalid>",
            ],
        )
        thread = build_threads([sent], CONFIG, AS_OF)[0]
        self.assertEqual(thread.last_from, "自分")
        self.assertEqual(thread.last_to, ["部下B", "上司C", "customer@example.invalid"])
        self.assertEqual(thread.last_cc, ["顧客A"])
        self.assertNotIn("entry", " ".join(thread.last_to))
        # 表示名と同じ並びでアドレスを持つ。カードから分類するときに使う。
        self.assertEqual(
            thread.last_to_emails,
            [
                "teammate-b@example.invalid",
                "boss-c@example.invalid",
                "customer@example.invalid",
            ],
        )
        self.assertEqual(thread.last_cc_emails, ["customer-a@example.invalid"])

    def test_sent_recipient_without_address_keeps_empty_string(self):
        sent = self._sent(to=["表示名だけの相手"])
        thread = build_threads([sent], CONFIG, AS_OF)[0]
        self.assertEqual(thread.last_to, ["表示名だけの相手"])
        self.assertEqual(thread.last_to_emails, [""])

    def test_latest_received_fields_use_newest_inbound(self):
        inbound = message(
            id="in-1",
            conversation_id="recipients-2",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T09:00:00+09:00",
            body="資料を確認しました。",
        )
        sent = message(
            id="out-1",
            conversation_id="recipients-2",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["顧客A <customer@example.invalid>"],
            is_from_me=True,
            sent_at="2026-11-10T10:00:00+09:00",
            received_at=None,
            body="では送ります。",
        )
        thread = build_threads([inbound, sent], CONFIG, AS_OF)[0]
        self.assertEqual(thread.latest_received_at, "2026-11-10T09:00:00+09:00")
        self.assertEqual(thread.latest_received_from, "顧客A")
        self.assertEqual(thread.latest_received_excerpt, "資料を確認しました。")
        self.assertEqual(thread.last_to, ["顧客A"])
        self.assertEqual(thread.last_to_emails, ["customer@example.invalid"])

    def test_no_latest_received_leaves_fields_empty(self):
        thread = build_threads(
            [self._sent(conversation_id="recipients-3")], CONFIG, AS_OF
        )[0]
        self.assertEqual(thread.last_to, [])
        self.assertEqual(thread.last_cc, [])
        self.assertEqual(thread.last_to_emails, [])
        self.assertEqual(thread.last_cc_emails, [])
        self.assertIsNone(thread.latest_received_at)
        self.assertIsNone(thread.latest_received_from)
        self.assertIsNone(thread.latest_received_excerpt)
        # 送信のみのスレッドは「自分宛」ではない。詳細の宛先行は出さない。
        self.assertIsNone(thread.addressed)

    def test_sent_reply_keeps_the_latest_received_addressed(self):
        inbound = message(
            id="in-cc",
            conversation_id="recipients-4",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            to=["部下B <teammate-b@example.invalid>"],
            cc=["me@example.invalid"],
            received_at="2026-11-10T09:00:00+09:00",
            body="共有します。",
        )
        sent = self._sent(conversation_id="recipients-4")
        thread = build_threads([inbound, sent], CONFIG, AS_OF)[0]
        # 最後は自分でも、addressed は最新の受信メールの宛先種別を保つ。
        self.assertEqual(thread.addressed, "cc")


class ThreadGroupingTest(unittest.TestCase):
    def test_only_matching_topics_reach_distinct_id_comparison(self):
        from situation_board import classify

        rows = [message(id=str(i), conversation_id=str(i), conversation_topic=f"案件{i}")
                for i in range(80)]
        rows.extend(message(id=f"r{i}", conversation_id=f"r{i}",
                            conversation_topic=f"Re: 案件{i}", subject="Re: 確認")
                    for i in (78, 79))
        with mock.patch.object(classify, "_thread_group_can_merge_distinct_ids",
                               wraps=classify._thread_group_can_merge_distinct_ids) as compare:
            threads = build_threads(rows, CONFIG, AS_OF)
        self.assertEqual(len(threads), 80)
        self.assertEqual(sorted(sorted(m.id for m in t.messages) for t in threads
                                if len(t.messages) > 1), [["78", "r78"], ["79", "r79"]])
        self.assertEqual(compare.call_count, 2)

    """ConversationID がない・混ざる・件名が変わる場合のまとめ方。"""

    def _thread_id(self, key: str) -> str:
        return "mail:thread:" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]

    def test_changed_subject_same_conversation_id_stays_one_thread(self):
        first = message(
            id="g1-a",
            conversation_id="g1",
            conversation_topic="見積の確認",
            subject="見積の確認",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="g1-b",
            conversation_id="g1",
            conversation_topic="見積の確認",
            subject="見積の確認（修正）",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["顧客A <customer@example.invalid>"],
            is_from_me=True,
            sent_at="2026-11-02T09:00:00+09:00",
            received_at=None,
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        thread = threads[0]
        self.assertEqual(thread.conversation_key_kind, "conversation_id")
        self.assertEqual(thread.thread_key_kind, "conversation_id")
        self.assertEqual(thread.conversation_id_distinct_count, 1)
        self.assertEqual(thread.merged_from_count, 1)
        self.assertIsNone(thread.merge_guard)

    def test_missing_id_same_topic_and_participants_is_one_thread(self):
        first = message(
            id="g2-a",
            conversation_id=None,
            conversation_topic="納期確認",
            subject="Re: 納期確認",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="g2-b",
            conversation_id=None,
            conversation_topic="納期確認",
            subject="Re[2]: 納期確認",
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        thread = threads[0]
        self.assertEqual(thread.conversation_key_kind, "conversation_topic")
        self.assertEqual(thread.conversation_id_distinct_count, 0)
        self.assertEqual(thread.merged_from_count, 2)
        self.assertEqual(
            thread.merge_guard, "participants+time+direction+store+reply+ticket+list+forward"
        )
        self.assertEqual(thread.id, self._thread_id("topic:納期確認"))

    def test_mixed_ids_attach_to_the_id_anchor(self):
        first = message(
            id="g3-a",
            conversation_id="g3",
            conversation_topic="資料共有",
            subject="資料共有",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="g3-b",
            conversation_id=None,
            conversation_topic="資料共有",
            subject="Re: 資料共有",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["顧客A <customer@example.invalid>"],
            is_from_me=True,
            sent_at="2026-11-02T09:00:00+09:00",
            received_at=None,
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        thread = threads[0]
        self.assertEqual(thread.conversation_key_kind, "conversation_id")
        self.assertEqual(thread.conversation_id_distinct_count, 1)
        self.assertEqual(thread.merged_from_count, 2)
        self.assertEqual(
            thread.merge_guard, "participants+time+direction+store+reply+ticket+list+forward"
        )

    def test_forward_to_another_counterpart_stays_separate(self):
        first = message(
            id="g4-a",
            conversation_id=None,
            conversation_topic="見積",
            subject="見積",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="g4-b",
            conversation_id=None,
            conversation_topic="見積",
            subject="Fwd: 見積",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["担当B <teammate-b@example.invalid>"],
            is_from_me=True,
            sent_at="2026-11-02T09:00:00+09:00",
            received_at=None,
            body="転送します。",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)
        self.assertTrue(
            all(thread.conversation_key_kind == "message_id" for thread in threads)
        )

    def test_same_subject_different_counterpart_stays_separate(self):
        first = message(
            id="g5-a",
            conversation_id=None,
            conversation_topic="ご確認",
            subject="ご確認",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="g5-b",
            conversation_id=None,
            conversation_topic="ご確認",
            subject="ご確認",
            sender_name="顧客B",
            sender_email="customer-b@example.invalid",
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)

    def test_monthly_gap_over_fourteen_days_stays_separate(self):
        first = message(
            id="g6-a",
            conversation_id=None,
            conversation_topic="定例",
            subject="定例",
            received_at="2026-01-01T09:00:00+09:00",
        )
        second = message(
            id="g6-b",
            conversation_id=None,
            conversation_topic="定例",
            subject="定例",
            received_at="2026-03-01T09:00:00+09:00",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)

    def test_distinct_ids_with_same_topic_and_reply_marker_merge(self):
        first = message(
            id="g7-a",
            conversation_id="g7-a",
            conversation_topic="件名F",
            subject="件名F",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="g7-b",
            conversation_id="g7-b",
            conversation_topic="件名F",
            subject="Re: 件名F（変更）",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["顧客A <customer@example.invalid>"],
            is_from_me=True,
            sent_at="2026-11-03T09:00:00+09:00",
            received_at=None,
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        thread = threads[0]
        self.assertEqual(thread.conversation_key_kind, "merged_conversation_topic")
        self.assertEqual(thread.thread_key_kind, "merged_conversation_topic")
        self.assertEqual(thread.conversation_id_distinct_count, 2)
        self.assertEqual(thread.merged_from_count, 2)
        self.assertEqual(
            thread.merge_guard,
            "participants+time+direction+store+reply_or_history+ticket+list+forward+distinct_id",
        )
        self.assertEqual(thread.id, self._thread_id("topic:件名f"))

    def test_single_outbound_then_single_inbound_with_same_topic_merge(self):
        sent = message(
            id="gr-a",
            conversation_id="gr-a",
            conversation_topic="匿名の依頼",
            subject="匿名の依頼",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["顧客A <customer@example.invalid>"],
            is_from_me=True,
            sent_at="2026-11-01T09:00:00+09:00",
            received_at=None,
        )
        reply = message(
            id="gr-b",
            conversation_id="gr-b",
            conversation_topic="匿名の依頼",
            subject="匿名の依頼",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-01T10:00:00+09:00",
            body="対応しました。",
        )
        threads = build_threads([sent, reply], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0].conversation_id_distinct_count, 2)
        self.assertEqual(sum(1 for m in threads[0].messages if m.is_from_me), 1)
        self.assertEqual(sum(1 for m in threads[0].messages if not m.is_from_me), 1)

    def test_single_inbound_then_single_outbound_with_same_topic_stays_separate(self):
        received = message(
            id="gr-c",
            conversation_id="gr-c",
            conversation_topic="匿名の連絡",
            subject="匿名の連絡",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-01T09:00:00+09:00",
            body="共有します。",
        )
        sent = message(
            id="gr-d",
            conversation_id="gr-d",
            conversation_topic="匿名の連絡",
            subject="匿名の連絡",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["顧客A <customer@example.invalid>"],
            is_from_me=True,
            sent_at="2026-11-01T10:00:00+09:00",
            received_at=None,
        )
        threads = build_threads([received, sent], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)

    def test_empty_subject_and_topic_uses_message_id(self):
        first = message(
            id="g8-a",
            conversation_id=None,
            conversation_topic="",
            subject="",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="g8-b",
            conversation_id=None,
            conversation_topic="",
            subject="",
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)
        self.assertTrue(all(thread.conversation_key_kind == "message_id" for thread in threads))
        self.assertEqual(
            {thread.id for thread in threads},
            {self._thread_id(first.id), self._thread_id(second.id)},
        )

    def test_idless_same_subject_without_reply_marker_stays_separate(self):
        first = message(
            id="h1-a",
            conversation_id=None,
            conversation_topic="件名H",
            subject="件名H",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="h1-b",
            conversation_id=None,
            conversation_topic="件名H",
            subject="件名H",
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)
        self.assertTrue(all(thread.conversation_key_kind == "message_id" for thread in threads))
        self.assertEqual(
            {thread.id for thread in threads},
            {self._thread_id(first.id), self._thread_id(second.id)},
        )

    def test_reply_marker_allows_fallback_and_later_reply_attaches(self):
        first = message(
            id="h2-a",
            conversation_id=None,
            conversation_topic="件名I",
            subject="件名I",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="h2-b",
            conversation_id=None,
            conversation_topic="件名I",
            subject="Re: 件名I",
            received_at="2026-11-02T09:00:00+09:00",
        )
        third = message(
            id="h2-c",
            conversation_id=None,
            conversation_topic="件名I",
            subject="Re[2]: 件名I",
            received_at="2026-11-03T09:00:00+09:00",
        )
        threads = build_threads([first, second, third], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        thread = threads[0]
        self.assertEqual(thread.conversation_key_kind, "message_id")
        self.assertEqual(thread.message_count, 3)
        self.assertEqual(thread.merged_from_count, 3)
        self.assertEqual(
            thread.merge_guard, "participants+time+direction+store+reply+ticket+list+forward"
        )

    def test_forward_without_reply_marker_stays_separate(self):
        first = message(
            id="h3-a",
            conversation_id=None,
            conversation_topic="件名J",
            subject="件名J",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="h3-b",
            conversation_id=None,
            conversation_topic="件名J",
            subject="Fwd: 件名J",
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)
        self.assertTrue(all(thread.conversation_key_kind == "message_id" for thread in threads))

    def test_reply_and_forward_markers_together_allow_fallback(self):
        first = message(
            id="h4-a",
            conversation_id=None,
            conversation_topic="件名K",
            subject="件名K",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="h4-b",
            conversation_id=None,
            conversation_topic="件名K",
            subject="Re: Fwd: 件名K",
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0].conversation_key_kind, "message_id")
        self.assertEqual(threads[0].merged_from_count, 2)

    def test_disjoint_ticket_refs_block_subject_fallback(self):
        first = message(
            id="h5-a",
            conversation_id=None,
            subject="Re: 件名L",
            ticket_refs=["REDMINE-10001"],
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="h5-b",
            conversation_id=None,
            subject="Re: 件名L",
            ticket_refs=["REDMINE-10002"],
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)
        self.assertTrue(all(thread.conversation_key_kind == "subject" for thread in threads))
        self.assertEqual(
            {tuple(thread.ticket_refs) for thread in threads},
            {("REDMINE-10001",), ("REDMINE-10002",)},
        )

    def test_same_ticket_refs_allow_subject_fallback(self):
        first = message(
            id="h6-a",
            conversation_id=None,
            subject="Re: [REDMINE-10001] 件名M",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="h6-b",
            conversation_id=None,
            subject="Re: [REDMINE-10001] 件名M",
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0].conversation_key_kind, "subject")
        self.assertEqual(threads[0].merged_from_count, 2)

    def test_distinct_ids_with_disjoint_tickets_do_not_merge(self):
        first = message(
            id="h7-a",
            conversation_id="h7-a",
            conversation_topic="件名N",
            subject="件名N",
            ticket_refs=["GITLAB-45"],
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="h7-b",
            conversation_id="h7-b",
            conversation_topic="件名N",
            subject="Re: 件名N",
            ticket_refs=["GITLAB-46"],
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["顧客A <customer@example.invalid>"],
            is_from_me=True,
            sent_at="2026-11-02T09:00:00+09:00",
            received_at=None,
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)
        self.assertTrue(
            all(thread.conversation_key_kind != "merged_conversation_topic" for thread in threads)
        )

    def test_distinct_ids_with_same_tickets_merge(self):
        first = message(
            id="h8-a",
            conversation_id="h8-a",
            conversation_topic="件名O",
            subject="件名O",
            ticket_refs=["GITLAB-47"],
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="h8-b",
            conversation_id="h8-b",
            conversation_topic="件名O",
            subject="Re: 件名O",
            ticket_refs=["GITLAB-47"],
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["顧客A <customer@example.invalid>"],
            is_from_me=True,
            sent_at="2026-11-02T09:00:00+09:00",
            received_at=None,
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0].conversation_key_kind, "merged_conversation_topic")
        self.assertEqual(threads[0].conversation_id_distinct_count, 2)

        # プロジェクトを特定できない場合は、同じ番号でも別の仕事として残す。
        cfg = {**CONFIG, "sources": {"gitlab": {"enabled": True, "base_url": "https://tickets.test"}}}
        self.assertEqual(len(build_threads([first, second], cfg, AS_OF)), 2)
        first.body = "https://tickets.test/a/-/issues/47"
        second.body = "https://tickets.test/b/-/issues/47"
        self.assertEqual(len(build_threads([first, second], cfg, AS_OF)), 2)
        second.body = first.body
        self.assertEqual(len(build_threads([first, second], cfg, AS_OF)), 1)

    def test_changed_subject_reply_uses_references(self):
        parent = message(
            id="r1-p",
            conversation_id="r1",
            subject="見積",
            received_at="2026-11-01T09:00:00+09:00",
            internet_message_id_hash="parent-r1",
        )
        child = message(
            id="r1-c",
            subject="全く違う件名",
            received_at="2026-11-02T09:00:00+09:00",
            references_hashes=["parent-r1"],
        )
        threads = build_threads([parent, child], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0].thread_key_kind, "reference")
        self.assertEqual(threads[0].message_count, 2)
        self.assertEqual(threads[0].merged_from_count, 2)
        self.assertEqual(
            threads[0].merge_guard,
            "reference+participants+counterpart+time+direction+store+ticket+list+forward",
        )
        self.assertNotIn("見積", threads[0].merge_guard)
        self.assertNotIn("customer@example.invalid", threads[0].merge_guard)

    def test_references_merge_distinct_conversation_ids(self):
        parent = message(
            id="r8-p",
            conversation_id="r8-a",
            subject="見積",
            received_at="2026-11-01T09:00:00+09:00",
            internet_message_id_hash="parent-r8",
        )
        child = message(
            id="r8-c",
            conversation_id="r8-b",
            subject="別の件名",
            received_at="2026-11-02T09:00:00+09:00",
            in_reply_to_hash="parent-r8",
        )
        threads = build_threads([parent, child], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0].thread_key_kind, "reference")
        self.assertEqual(threads[0].conversation_id_distinct_count, 2)
        self.assertEqual(threads[0].message_count, 2)

    def test_references_fall_back_to_the_next_parent(self):
        older = message(
            id="r2-o",
            subject="元の件名",
            received_at="2026-11-01T09:00:00+09:00",
            internet_message_id_hash="older-r2",
        )
        child = message(
            id="r2-c",
            subject="別の件名",
            received_at="2026-11-02T09:00:00+09:00",
            references_hashes=["missing-r2", "older-r2"],
        )
        threads = build_threads([older, child], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0].thread_key_kind, "reference")
        self.assertEqual(threads[0].message_count, 2)

    def test_forward_without_reply_header_stays_separate_even_with_same_participants(self):
        parent = message(
            id="r3-p",
            subject="見積",
            received_at="2026-11-01T09:00:00+09:00",
        )
        forwarded = message(
            id="r3-f",
            subject="Fwd: 見積",
            forwarded=True,
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([parent, forwarded], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)
        self.assertTrue(all(thread.message_count == 1 for thread in threads))

    def test_different_list_ids_block_subject_fallback(self):
        first = message(
            id="r4-a",
            subject="Re: 件名L",
            list_id_hash="list-a",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="r4-b",
            subject="Re: 件名L",
            list_id_hash="list-b",
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)

    def test_auto_reply_uses_only_reply_headers(self):
        parent = message(
            id="r5-p",
            subject="件名A",
            received_at="2026-11-01T09:00:00+09:00",
            internet_message_id_hash="parent-r5",
        )
        without_header = message(
            id="r5-a",
            subject="Re: 件名A",
            auto_submitted=True,
            received_at="2026-11-02T09:00:00+09:00",
        )
        self.assertEqual(len(build_threads([parent, without_header], CONFIG, AS_OF)), 2)

        with_header = message(
            id="r5-b",
            subject="Re: 件名A",
            auto_submitted=True,
            in_reply_to_hash="parent-r5",
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([parent, with_header], CONFIG, AS_OF)
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0].thread_key_kind, "reference")

    def test_different_store_ids_block_subject_fallback(self):
        first = message(
            id="r6-a",
            subject="Re: 件名S",
            store_id="store-a",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="r6-b",
            subject="Re: 件名S",
            store_id="store-b",
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads([first, second], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)

    def test_reference_without_dates_stays_separate(self):
        parent = message(
            id="r9-p",
            subject="件名",
            received_at=None,
            sent_at=None,
            internet_message_id_hash="parent-r9",
        )
        child = message(
            id="r9-c",
            subject="Re: 件名",
            received_at=None,
            sent_at=None,
            in_reply_to_hash="parent-r9",
        )
        threads = build_threads([parent, child], CONFIG, AS_OF)
        self.assertEqual(len(threads), 2)

    def test_merge_gap_boundary_and_configuration(self):
        first = message(
            id="r7-a",
            subject="件名T",
            received_at="2026-11-01T09:00:00+09:00",
        )
        for day, expected in (("2026-11-14T09:00:00+09:00", 1),
                              ("2026-11-15T09:00:00+09:00", 1),
                              ("2026-11-16T09:00:00+09:00", 2)):
            second = message(id=f"r7-{day[:10]}", subject="Re: 件名T", received_at=day)
            with self.subTest(day=day):
                self.assertEqual(len(build_threads([first, second], CONFIG, AS_OF)), expected)

        short_config = {
            "identity": CONFIG["identity"],
            "sources": {"outlook": {"thread_merge_max_gap_days": 3}},
        }
        second = message(
            id="r7-short",
            subject="Re: 件名T",
            received_at="2026-11-05T09:00:00+09:00",
        )
        self.assertEqual(len(build_threads([first, second], short_config, AS_OF)), 2)

        for invalid in (14.9, True, "abc"):
            invalid_config = {
                "identity": CONFIG["identity"],
                "sources": {"outlook": {"thread_merge_max_gap_days": invalid}},
            }
            late = message(
                id=f"r7-invalid-{invalid}",
                subject="Re: 件名T",
                received_at="2026-11-16T09:00:00+09:00",
            )
            with self.subTest(invalid=invalid):
                self.assertEqual(
                    len(build_threads([first, late], invalid_config, AS_OF)), 2
                )

    def test_manual_message_threads_override_grouping(self):
        first = message(
            id="manual-a",
            conversation_id="manual-c",
            subject="同じ会話",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="manual-b",
            conversation_id="manual-c",
            subject="同じ会話",
            received_at="2026-11-02T09:00:00+09:00",
        )
        threads = build_threads(
            [first, second],
            CONFIG,
            AS_OF,
            message_threads={first.id: "mail:thread:manual-split"},
        )
        self.assertEqual(len(threads), 2)
        manual = [t for t in threads if t.thread_key_kind == "manual"]
        self.assertEqual(len(manual), 1)
        self.assertEqual(manual[0].id, "mail:thread:manual-split")
        self.assertEqual(manual[0].message_count, 1)
        again = build_threads(
            [first, second],
            CONFIG,
            AS_OF,
            message_threads={first.id: "mail:thread:manual-split"},
        )
        self.assertEqual({t.id for t in again}, {t.id for t in threads})

    def test_address_alias_groups_same_person(self):
        first = message(
            id="alias-a",
            subject="Re: 件名",
            sender_email="customer@example.invalid",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="alias-b",
            subject="Re: 件名",
            sender_email="alias@example.invalid",
            received_at="2026-11-02T09:00:00+09:00",
        )
        self.assertEqual(len(build_threads([first, second], CONFIG, AS_OF)), 2)
        aliased = {
            "identity": {
                "me_emails": CONFIG["identity"]["me_emails"],
                "me_names": CONFIG["identity"]["me_names"],
                "address_aliases": {
                    "alias@example.invalid": "customer@example.invalid",
                },
            }
        }
        threads = build_threads([first, second], aliased, AS_OF)
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0].message_count, 2)

    def test_topic_text_is_not_in_diagnostics(self):
        first = message(
            id="g9-a",
            conversation_id=None,
            conversation_topic="非公開の話題",
            subject="Re: 非公開の話題",
            received_at="2026-11-01T09:00:00+09:00",
        )
        second = message(
            id="g9-b",
            conversation_id=None,
            conversation_topic="非公開の話題",
            subject="Re[2]: 非公開の話題",
            received_at="2026-11-02T09:00:00+09:00",
        )
        thread = build_threads([first, second], CONFIG, AS_OF)[0]
        diag = outlook_diag.thread_decision_diag(thread, CONFIG, "salt", as_of=AS_OF)
        text = json.dumps(diag, ensure_ascii=False)
        self.assertNotIn("非公開の話題", text)
        self.assertTrue(diag["conversation_topic_present"])
        self.assertFalse(diag["merged_by_topic"])
        self.assertEqual(diag["conversation_key_kind"], "conversation_topic")
        self.assertEqual(diag["conversation_id_distinct_count"], 0)
        self.assertEqual(
            diag["merge_guard"], "participants+time+direction+store+reply+ticket+list+forward"
        )


class RawReplyExtractionTest(unittest.TestCase):
    """生本文の引用形ごとに、回答だけを切り出せるかを固定する。"""

    def _reply_text(self, body: str) -> str:
        sent = message(
            id="raw-sent",
            conversation_id="raw-1",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["customer@example.invalid"],
            is_from_me=True,
            sent_at="2026-12-09T09:00:00+09:00",
            received_at=None,
            body="見積の件、ご対応をお願いします。",
        )
        reply = message(
            id="raw-reply",
            conversation_id="raw-1",
            in_reply_to_hash="hash-raw-sent",
            body=body,
            received_at="2026-12-09T10:00:00+09:00",
        )
        thread = Thread(id="raw-thread", subject="件名", messages=[sent, reply])
        return reply_text(reply, thread)

    def test_top_post_with_english_headers(self):
        body = (
            "金額は問題ありません。ありがとうございます。\n\n"
            "-----Original Message-----\n"
            "From: 自分\nSent: 2026-12-09 09:00\nTo: 顧客A\n"
            "Subject: 匿名の依頼 10006\n\n"
            "見積の件、ご対応をお願いします。"
        )
        self.assertEqual(
            self._reply_text(body), "金額は問題ありません。ありがとうございます。"
        )

    def test_bottom_post_with_english_headers(self):
        body = (
            "-----Original Message-----\n"
            "From: 自分\nSent: 2026-12-09 09:00\nTo: 顧客A\n"
            "Subject: 匿名の依頼 10007\n\n"
            "見積の件、ご対応をお願いします。\n\n"
            "対応しました。ありがとうございます。"
        )
        self.assertEqual(
            self._reply_text(body), "対応しました。ありがとうございます。"
        )

    def test_outlook_classic_from_sent_headers(self):
        body = (
            "test\n \n\n"
            "From: 自分 <me@example.invalid>\n"
            "Sent: Monday, December 7, 2026 10:06 AM\n"
            "To: 顧客A <customer@example.invalid>\n"
            "Subject: 匿名の依頼 10011\n\n"
            " \nああああ"
        )
        self.assertEqual(self._reply_text(body), "test")

    def test_quoted_subject_header_is_not_an_answer(self):
        body = (
            "From: 自分 <me@example.invalid>\n"
            "Sent: Monday, December 7, 2026 10:06 AM\n"
            "To: 顧客A <customer@example.invalid>\n"
            "Subject: test\n\n"
            "見積の件、ご対応をお願いします。"
        )
        self.assertEqual(self._reply_text(body), "")

    def test_top_post_with_japanese_headers(self):
        body = (
            "金額は問題ありません。\n\n"
            "差出人: 自分\n送信日時: 2026年12月9日 9:00\n"
            "宛先: 顧客A\n件名: 匿名の依頼 10008\n\n"
            "見積の件、ご対応をお願いします。"
        )
        self.assertEqual(self._reply_text(body), "金額は問題ありません。")

    @unittest.expectedFailure
    def test_bottom_post_below_quoted_lines(self):
        # #99: `>` 引用の下に回答がある形は、いま切り出せない。
        body = (
            "On 2026-12-09 09:00, 自分 wrote:\n"
            "> 見積の件、ご対応をお願いします。\n\n"
            "対応しました。ありがとうございます。"
        )
        self.assertEqual(
            self._reply_text(body), "対応しました。ありがとうございます。"
        )

    @unittest.expectedFailure
    def test_reply_without_blank_line_after_quote(self):
        # #99: 引用本文の直後に空行なしで回答が続く形は、いま切り出せない。
        body = (
            "-----Original Message-----\n"
            "From: 自分\nSent: 2026-12-09 09:00\nTo: 顧客A\n"
            "Subject: 匿名の依頼 10010\n\n"
            "見積の件、ご対応をお願いします。\n"
            "対応しました。ありがとうございます。"
        )
        self.assertEqual(
            self._reply_text(body), "対応しました。ありがとうございます。"
        )


if __name__ == "__main__":
    unittest.main()
