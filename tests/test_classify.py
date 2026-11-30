"""分類・期限・チケット参照のテスト。

実データを使わず、匿名のメッセージだけで確かめる。
実行: PYTHONPATH=src python3 -m unittest tests.test_classify -v
"""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board.classify import (  # noqa: E402
    build_threads,
    clean_subject,
    counts_of,
    extract_due,
    extract_ticket_refs,
    normalize_subject,
)
from situation_board.models import MailMessage  # noqa: E402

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
        self.assertEqual(thread.category, "act")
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
            body="了解です。",
        )
        thread = build_threads([sent, reply], CONFIG, AS_OF)[0]
        self.assertEqual(thread.last_message.id, "reply")
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.last_from, "顧客A")
        self.assertIn("了解です", thread.excerpt)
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

    def test_last_from_me_is_wait(self):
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

    def test_sent_to_team_domain_is_team(self):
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
            to=["another@team.example.invalid"],
            received_at=None,
            sent_at="2026-11-10T09:00:00+09:00",
        )
        self.assertEqual(build_threads([sent], config, AS_OF)[0].counterpart, "team")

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
                "customer_domains": ["customer.example.invalid"],
                "internal_domains": ["internal.example.invalid"],
            }
        }
        customer = message(sender_name="担当", sender_email="person@customer.example.invalid")
        internal = message(sender_name="担当", sender_email="person@internal.example.invalid")
        external = message(sender_name="担当", sender_email="person@other.invalid")
        self.assertEqual(build_threads([customer], config, AS_OF)[0].counterpart, "customer")
        self.assertEqual(build_threads([internal], config, AS_OF)[0].counterpart, "internal")
        self.assertEqual(build_threads([external], config, AS_OF)[0].counterpart, "external")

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


if __name__ == "__main__":
    unittest.main()
