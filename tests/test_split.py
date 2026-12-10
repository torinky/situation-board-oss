"""チェーンメールの決定的な分割と、要処置のルール判定のテスト。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board.models import MailMessage, Thread  # noqa: E402
from situation_board.split import build_splits  # noqa: E402

AS_OF = "2026-11-13T09:00:00+09:00"


def message(
    message_id: str,
    body: str,
    *,
    sender: str = "相手",
    sender_email: str = "",
    from_me: bool = False,
    received_at: str = "2026-11-13T08:00:00+09:00",
    sent_at: str | None = None,
) -> MailMessage:
    return MailMessage(
        id=message_id,
        subject="テスト",
        sender_name=sender,
        sender_email=sender_email,
        received_at=received_at,
        sent_at=sent_at,
        body=body,
        is_from_me=from_me,
    )


CONFIG = {
    "identity": {
        "me_emails": ["me@example.invalid"],
        "me_names": ["自分"],
    }
}


class SplitTest(unittest.TestCase):
    def test_multiple_messages_are_units(self):
        thread = Thread(
            id="t1",
            subject="テスト",
            message_count=3,
            messages=[
                message("m1", "資料を送ってください。"),
                message("m2", "前回の件は確認済みです。"),
                message("m3", "明日の日程を決めたいです。"),
            ],
        )
        splits = build_splits([thread], AS_OF)
        self.assertEqual(len(splits), 1)
        topics = splits[0]["topics"]
        self.assertEqual(len(topics), 3)
        self.assertEqual([t["message_id"] for t in topics], ["m3", "m2", "m1"])
        self.assertEqual([t["source"] for t in topics], ["message", "message", "message"])
        self.assertTrue(topics[0]["is_latest"])
        self.assertFalse(topics[1]["is_latest"])
        self.assertEqual(splits[0]["latest_message_id"], "m3")
        self.assertEqual(splits[0]["latest_message_index"], 2)
        self.assertEqual(splits[0]["latest_message_total"], 3)
        self.assertEqual(splits[0]["action_count"], 2)
        self.assertIn("要処置 2", splits[0]["summary"])

    def test_latest_quote_only_message_is_kept_in_first_three(self):
        thread = Thread(
            id="t-quote-latest",
            subject="テスト",
            message_count=5,
            messages=[
                message("q1", "依頼1です。", received_at="2026-11-13T08:00:00+09:00"),
                message("q2", "依頼2です。", received_at="2026-11-13T08:10:00+09:00"),
                message("q3", "依頼3です。", received_at="2026-11-13T08:20:00+09:00"),
                message("q4", "依頼4です。", received_at="2026-11-13T08:30:00+09:00"),
                message(
                    "q5",
                    "-----Original Message-----\n"
                    "From: 相手\n"
                    "Sent: 2026-11-12\n"
                    "依頼1です。\n",
                    received_at="2026-11-13T08:40:00+09:00",
                ),
            ],
        )
        topics = build_splits([thread], AS_OF)[0]["topics"]
        self.assertEqual(topics[0]["message_id"], "q5")
        self.assertTrue(topics[0]["is_latest"])

    def test_empty_latest_body_gets_position_without_a_fake_topic(self):
        thread = Thread(
            id="t-empty",
            subject="テスト",
            message_count=2,
            messages=[
                message("m1", "資料を送ってください。"),
                message("m2", ""),
            ],
        )
        splits = build_splits([thread], AS_OF)
        self.assertEqual(len(splits), 1)
        self.assertEqual(splits[0]["latest_message_id"], "m2")
        self.assertEqual(splits[0]["latest_message_index"], 1)
        self.assertEqual(splits[0]["latest_message_total"], 2)
        self.assertEqual([t["message_id"] for t in splits[0]["topics"]], ["m1"])

    def test_uncovered_latest_is_kept_when_other_split_exists(self):
        empty_latest = Thread(
            id="t-empty-2",
            subject="テスト",
            message_count=2,
            messages=[
                message("e1", "資料を送ってください。"),
                message("e2", ""),
            ],
        )
        other = Thread(
            id="t-other",
            subject="テスト",
            message_count=3,
            messages=[
                message("o1", "資料を送ってください。"),
                message("o2", "確認しました。"),
                message("o3", "明日の日程を決めたいです。"),
            ],
        )
        splits = build_splits([empty_latest, other], AS_OF)
        self.assertEqual({s["thread_id"] for s in splits}, {"t-empty-2", "t-other"})
        target = next(s for s in splits if s["thread_id"] == "t-empty-2")
        self.assertEqual(target["latest_message_id"], "e2")
        self.assertEqual(target["latest_message_index"], 1)
        self.assertEqual(target["latest_message_total"], 2)
        self.assertEqual([t["message_id"] for t in target["topics"]], ["e1"])

    def test_quoted_chain_in_one_body_is_split(self):
        body = (
            "別件で、資料を送ってください。\n"
            "-----Original Message-----\n"
            "From: 相手\n"
            "Sent: 2026-11-12\n"
            "前回の件は確認済みです。\n"
        )
        thread = Thread(
            id="t2",
            subject="テスト",
            message_count=1,
            messages=[message("m1", body)],
        )
        splits = build_splits([thread], AS_OF)
        self.assertEqual(len(splits), 1)
        topics = splits[0]["topics"]
        self.assertEqual(len(topics), 2)
        self.assertTrue(topics[0]["action_needed"])
        self.assertFalse(topics[1]["action_needed"])
        self.assertIn("message", {t["source"] for t in topics})
        self.assertIn("quote", {t["source"] for t in topics})

    def test_single_topic_is_not_a_split(self):
        thread = Thread(
            id="t3",
            subject="テスト",
            message_count=1,
            messages=[message("m1", "共有です。")],
        )
        self.assertEqual(build_splits([thread], AS_OF), [])

    def test_outlook_classic_headers_are_not_topics(self):
        body = (
            "来週の打ち合わせについてです。資料を送ってください。\n"
            "\n"
            "________________________________\n"
            "From: 山田 太郎 <yamada@example.invalid>\n"
            "Sent: Friday, November 13, 2026 7:00 AM\n"
            "To: 自分 <me@example.invalid>\n"
            "Subject: 前回の件\n"
            "\n"
            "前回の件は確認済みです。\n"
        )
        thread = Thread(id="t4", subject="テスト", message_count=1, messages=[message("m1", body)])
        splits = build_splits([thread], AS_OF)
        self.assertEqual(len(splits), 1)
        topics = splits[0]["topics"]
        self.assertEqual(len(topics), 2)
        self.assertNotIn("From:", " ".join(t["excerpt"] for t in topics))
        self.assertNotIn("Sent:", " ".join(t["excerpt"] for t in topics))
        self.assertTrue(topics[0]["action_needed"])
        self.assertEqual(topics[0]["kind"], "request")

    def test_japanese_outlook_headers_are_skipped(self):
        body = (
            "別件で、見積をください。\n"
            "-----元のメッセージ-----\n"
            "差出人: 山田\n"
            "送信日時: 2026年11月12日\n"
            "宛先: 自分\n"
            "件名: 前回\n"
            "\n"
            "前回はありがとうございました。\n"
        )
        thread = Thread(id="t5", subject="テスト", message_count=1, messages=[message("m1", body)])
        topics = build_splits([thread], AS_OF)[0]["topics"]
        self.assertEqual(len(topics), 2)
        self.assertEqual(topics[0]["kind"], "request")
        self.assertIn("見積", topics[0]["excerpt"])
        self.assertNotIn("差出人", " ".join(t["excerpt"] for t in topics))

    def test_quoted_header_block_is_skipped(self):
        body = (
            "お世話になります。\n"
            "> From: 山田\n"
            "> Sent: 2026-11-12\n"
            "> 前回の本文です。\n"
            "\n"
            "今回の依頼です。資料を送ってください。\n"
        )
        thread = Thread(id="t6", subject="テスト", message_count=1, messages=[message("m1", body)])
        topics = build_splits([thread], AS_OF)[0]["topics"]
        self.assertTrue(any("今回の依頼" in t["excerpt"] for t in topics))
        self.assertFalse(any("From:" in t["excerpt"] for t in topics))
        self.assertFalse(any("Sent:" in t["excerpt"] for t in topics))

    def test_from_me_request_is_waiting_not_action(self):
        thread = Thread(
            id="t7",
            subject="テスト",
            message_count=2,
            messages=[
                message("m1", "資料を送ってください。", from_me=True),
                message("m2", "前回の件は確認済みです。"),
            ],
        )
        topics = build_splits([thread], AS_OF)[0]["topics"]
        self.assertEqual(topics[0]["who_acts"], "other")
        self.assertFalse(topics[0]["action_needed"])

    def test_bullet_list_becomes_topics(self):
        body = "・見積をください。\n・来週の日程を調整してください。\n"
        thread = Thread(id="t8", subject="テスト", message_count=1, messages=[message("m1", body)])
        topics = build_splits([thread], AS_OF)[0]["topics"]
        self.assertEqual(len(topics), 2)
        self.assertTrue(all(t["action_needed"] for t in topics))

    def test_forwarded_by_and_begin_forwarded_are_boundaries(self):
        body = (
            "今回の依頼です。資料を送ってください。\n"
            "-----Forwarded by 山田/営業----- \n"
            "From: 山田\n"
            "Sent: 2026-11-12\n"
            "前回の本文です。\n"
            "\n"
            "Begin forwarded message:\n"
            "From: 佐藤\n"
            "Subject: さらに前の件\n"
            "古い本文です。\n"
        )
        thread = Thread(id="t9", subject="テスト", message_count=1, messages=[message("m1", body)])
        topics = build_splits([thread], AS_OF)[0]["topics"]
        self.assertGreaterEqual(len(topics), 2)
        joined = " ".join(t["excerpt"] for t in topics)
        self.assertIn("今回の依頼", joined)
        self.assertIn("前回の本文", joined)
        self.assertNotIn("From:", joined)
        self.assertNotIn("Begin forwarded", joined)

    def test_outlook_signature_stops_the_body(self):
        body = (
            "別件で、資料を送ってください。\n"
            "次に、来週の日程を調整してください。\n"
            "Sent from Outlook\n"
            "この後に署名が続く。\n"
        )
        thread = Thread(id="t10", subject="テスト", message_count=1, messages=[message("m1", body)])
        topics = build_splits([thread], AS_OF)[0]["topics"]
        self.assertGreaterEqual(len(topics), 2)
        joined = " ".join(t["excerpt"] for t in topics)
        self.assertIn("資料を送ってください", joined)
        self.assertNotIn("署名", joined)

    def test_dummy_splits_are_kept(self):
        dummy = [{"thread_id": "t1", "topics": [{"title": "a"}, {"title": "b"}], "note": "x"}]
        result = build_splits([], AS_OF, dummy_splits=dummy)
        self.assertEqual(len(result), 1)
        self.assertEqual(len(result[0]["topics"]), 2)
        self.assertEqual(result[0]["note"], "x")
        self.assertIn("summary", result[0])

    def test_all_candidates_are_returned(self):
        threads = []
        for index in range(8):
            threads.append(
                Thread(
                    id=f"t{index}",
                    subject=f"案件{index}",
                    message_count=2,
                    messages=[
                        message(f"m{index}a", "資料を送ってください。"),
                        message(f"m{index}b", "明日の日程を決めたいです。"),
                    ],
                )
            )
        self.assertEqual(len(build_splits(threads, AS_OF)), 8)

    def _forward_thread(self) -> Thread:
        return Thread(
            id="tf",
            subject="テスト",
            message_count=2,
            messages=[
                message(
                    "f1",
                    "前回の依頼です。資料を送ってください。",
                    sender="顧客A",
                    sender_email="customer@example.invalid",
                ),
                message(
                    "f2",
                    (
                        "転送します。\n"
                        "-----Forwarded message-----\n"
                        "From: 顧客A <customer@example.invalid>\n"
                        "Sent: 2026-11-12\n"
                        "Subject: 見積\n\n"
                        "明日までに見積をください。\n"
                    ),
                    sender="自分",
                    sender_email="me@example.invalid",
                    from_me=True,
                    sent_at="2026-11-13T08:00:00+09:00",
                ),
            ],
        )

    def test_multi_message_forward_keeps_quotes(self):
        topics = build_splits([self._forward_thread()], AS_OF, config=CONFIG)[0]["topics"]
        self.assertTrue(any(topic["quoted"] for topic in topics))
        self.assertTrue(any("見積をください" in topic["excerpt"] for topic in topics))

    def test_sent_forward_direction_comes_from_quoted_identity(self):
        topics = build_splits([self._forward_thread()], AS_OF, config=CONFIG)[0]["topics"]
        quoted = next(topic for topic in topics if "見積をください" in topic["excerpt"])
        self.assertFalse(quoted["from_me"])
        self.assertTrue(quoted["action_needed"])
        self.assertEqual(quoted["sender"], "顧客A")
        self.assertEqual(quoted["message_index"], 1)
        self.assertEqual(quoted["thread_message_count"], 2)

    def test_quoted_self_request_is_waiting(self):
        body = (
            "問い合わせ対応をお願いします。\n"
            "-----Original Message-----\n"
            "From: 自分 <me@example.invalid>\n"
            "Sent: 2026-11-12\n\n"
            "明日までに資料を送ってください。\n"
        )
        thread = Thread(id="tq", subject="テスト", message_count=1, messages=[message("q1", body)])
        topics = build_splits([thread], AS_OF, config=CONFIG)[0]["topics"]
        quoted = next(topic for topic in topics if "資料を送ってください" in topic["excerpt"])
        self.assertTrue(quoted["from_me"])
        self.assertFalse(quoted["action_needed"])
        self.assertEqual(quoted["who_acts"], "other")

    def test_completed_returned_chain_suppresses_quoted_topics_only(self):
        body = (
            "-----Original Message-----\n"
            "From: 顧客A <customer@example.invalid>\n"
            "Sent: 2026-11-12\n\n"
            "見積をください。\n"
        )
        thread = Thread(
            id="tc",
            subject="テスト",
            message_count=2,
            closed_by_reply=True,
            messages=[
                message("c1", "対応します。", sender="自分", from_me=True),
                message("c2", body, sender="顧客A", sender_email="customer@example.invalid"),
            ],
        )
        topics = build_splits([thread], AS_OF, config=CONFIG)[0]["topics"]
        quoted = next(topic for topic in topics if topic["quoted"] and not topic["from_me"])
        self.assertFalse(quoted["action_needed"])
        self.assertEqual(quoted["action_reason"], "完了の返信済み。引用内の依頼は残っていない。")
        self.assertTrue(quoted["ai_action_locked"])
        own = next(topic for topic in topics if not topic["quoted"])
        self.assertTrue(own["action_needed"])
        self.assertNotIn("完了の返信済み", own["action_reason"])

    def test_japanese_send_date_header_is_not_a_topic(self):
        body = (
            "別件で、資料を送ってください。\n"
            "-----元のメッセージ-----\n"
            "送信日付: 2026年11月12日\n"
            "返信先: 相手 <customer@example.invalid>\n"
            "送信元: 相手 <customer@example.invalid>\n"
            "題名: 前回\n"
            "日時: 2026年11月12日 10:00\n\n"
            "前回の本文です。\n"
        )
        thread = Thread(id="tj", subject="テスト", message_count=1, messages=[message("j1", body)])
        topics = build_splits([thread], AS_OF, config=CONFIG)[0]["topics"]
        joined = " ".join(topic["excerpt"] for topic in topics)
        self.assertIn("資料を送ってください", joined)
        for header in ("送信日付", "返信先", "送信元", "題名", "日時"):
            self.assertNotIn(header, joined)

    def test_lone_from_header_is_not_a_topic(self):
        body = (
            "最初の依頼です。資料を送ってください。\n"
            "From: 相手\n\n"
            "今回の依頼です。回答をください。\n"
        )
        thread = Thread(id="tl", subject="テスト", message_count=1, messages=[message("l1", body)])
        topics = build_splits([thread], AS_OF, config=CONFIG)[0]["topics"]
        joined = " ".join(topic["excerpt"] for topic in topics)
        self.assertNotIn("From:", joined)
        self.assertIn("資料を送ってください", joined)

    def test_separator_keeps_following_body(self):
        body = (
            "最初の依頼です。資料を送ってください。\n"
            "--------------------\n"
            "続きの依頼です。回答をください。\n"
        )
        thread = Thread(id="ts", subject="テスト", message_count=1, messages=[message("s1", body)])
        topics = build_splits([thread], AS_OF, config=CONFIG)[0]["topics"]
        joined = " ".join(topic["excerpt"] for topic in topics)
        self.assertIn("資料を送ってください", joined)
        self.assertIn("続きの依頼", joined)

    def test_quote_position_uses_outer_message_index(self):
        topics = build_splits([self._forward_thread()], AS_OF, config=CONFIG)[0]["topics"]
        quoted = next(topic for topic in topics if topic["quoted"])
        self.assertEqual(quoted["message_index"], 1)
        self.assertEqual(quoted["quote_index"], 0)

    def test_single_message_quote_uses_outer_index_zero(self):
        body = (
            "別件で、資料を送ってください。\n"
            "-----Original Message-----\n"
            "From: 相手 <customer@example.invalid>\n"
            "Sent: 2026-11-12\n\n"
            "前回の本文です。\n"
        )
        thread = Thread(id="ti", subject="テスト", message_count=1, messages=[message("i1", body)])
        topics = build_splits([thread], AS_OF, config=CONFIG)[0]["topics"]
        quoted = next(topic for topic in topics if topic["quoted"])
        self.assertEqual(quoted["message_index"], 0)
        self.assertEqual(quoted["thread_message_count"], 1)

    def test_due_uses_quoted_sent_date(self):
        body = (
            "転送します。資料を確認してください。\n"
            "-----Forwarded message-----\n"
            "From: 顧客A <customer@example.invalid>\n"
            "Sent: 2026-11-12\n\n"
            "明日までに回答をください。\n"
        )
        thread = Thread(
            id="td",
            subject="テスト",
            message_count=1,
            messages=[message("d1", body, received_at="2026-11-20T08:00:00+09:00")],
        )
        topics = build_splits([thread], AS_OF, config=CONFIG)[0]["topics"]
        quoted = next(topic for topic in topics if "明日まで" in topic["excerpt"])
        self.assertEqual(quoted["due_hint"], "2026-11-13")

    def test_duplicate_chain_is_counted_once(self):
        thread = Thread(
            id="tu",
            subject="テスト",
            message_count=2,
            messages=[
                message(
                    "u1",
                    (
                        "対応をお願いします。\n"
                        "-----Original Message-----\n"
                        "From: 顧客A <customer@example.invalid>\n"
                        "Sent: 2026-11-12\n\n"
                        "見積をください。\n"
                    ),
                    sender="自分",
                    from_me=True,
                ),
                message(
                    "u2",
                    (
                        "再送します。\n"
                        "-----Original Message-----\n"
                        "From: 顧客A <customer@example.invalid>\n"
                        "Sent: 2026-11-12\n\n"
                        "見積をください。\n"
                    ),
                    sender="自分",
                    from_me=True,
                ),
            ],
        )
        topics = build_splits([thread], AS_OF, config=CONFIG)[0]["topics"]
        self.assertEqual(sum(1 for topic in topics if "見積をください" in topic["excerpt"]), 1)


if __name__ == "__main__":
    unittest.main()
