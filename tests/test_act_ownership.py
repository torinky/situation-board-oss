"""ACT の所有権の回帰テスト。

不具合の症状: 自分が次に動かないメール（部下の進捗報告や CC 共有）が、
話題の名詞、AI の分類、または分類キャッシュによって ACT に混ざる。

実データは使わず、匿名のメッセージと fixture だけで確かめる。
実行: PYTHONPATH=src python -m unittest tests.test_act_ownership -v
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import llm_tasks  # noqa: E402
from situation_board.build import build_view  # noqa: E402
from situation_board.classify import build_threads  # noqa: E402
from situation_board.config import load_config  # noqa: E402
from situation_board.llm import LLMClient  # noqa: E402
from situation_board.llm_tasks import (  # noqa: E402
    _apply_classification,
    apply_classification_cache,
    classification_entry,
    thread_signature,
)
from situation_board.models import MailMessage, Thread  # noqa: E402
from situation_board.sources import _dummy_messages  # noqa: E402

AS_OF = "2026-11-11T09:00:00+09:00"
CONFIG = {"identity": {"me_emails": ["me@example.invalid"], "me_names": ["自分"]}}
FIXTURES = ROOT / "fixtures" / "mail_scenarios"


def message(**overrides) -> MailMessage:
    base = {
        "id": "m1",
        "subject": "件名",
        "sender_name": "部下B",
        "sender_email": "member@example.invalid",
        "to": ["me@example.invalid"],
        "received_at": "2026-11-10T09:00:00+09:00",
        "body": "",
    }
    base.update(overrides)
    return MailMessage(**base)


def thread_of(*messages: MailMessage) -> Thread:
    return build_threads(list(messages), CONFIG, AS_OF)[0]


def fixture_thread(name: str, config: dict | None = None) -> Thread:
    payload = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    messages = _dummy_messages(payload)
    return build_threads(messages, config or CONFIG, str(payload["as_of"]))[0]


def apply_cache(thread: Thread, category: str) -> None:
    version = LLMClient(CONFIG).prompt_version("classify")
    entry = classification_entry(thread, version, CONFIG)
    entry["category"] = category
    applied = apply_classification_cache([thread], {thread.id: entry}, CONFIG)
    if applied != [thread.id]:
        raise AssertionError("分類キャッシュが適用されなかった")


def apply_ai(thread: Thread, category: str) -> None:
    item = {
        "id": thread.id,
        "category": category,
        "tags": ["要返信"] if category == "act" else ["共有"],
        "reason": "AI の判断",
    }
    applied = _apply_classification(LLMClient(CONFIG), [item], [thread], CONFIG)
    if applied != [thread.id]:
        raise AssertionError("AI 分類が適用されなかった")


class RuleOwnershipTest(unittest.TestCase):
    """ルール分類が、依頼の有無で ACT と READ を分ける。"""

    def test_subordinate_progress_report_with_topic_noun_is_read(self):
        thread = fixture_thread("subordinate_progress_report.json")
        self.assertEqual(thread.addressed, "to")
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "to_no_request")

    def test_announcement_with_topic_noun_is_read(self):
        thread = thread_of(
            message(
                subject="システム変更のお知らせ",
                body="見積システムの変更についてお知らせします。",
            )
        )
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "to_no_request")

    def test_progress_report_without_request_is_read(self):
        thread = thread_of(
            message(subject="進捗報告", body="作業は順調に進んでいます。来週も続けます。")
        )
        self.assertEqual(thread.category, "read")

    def test_review_request_from_subordinate_is_act(self):
        thread = thread_of(
            message(subject="レビュー依頼", body="レビューをお願いします。")
        )
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "open_inbound_request")

    def test_question_from_subordinate_is_act(self):
        thread = thread_of(
            message(subject="確認", body="この方針で進めてよいでしょうか？")
        )
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "open_inbound_request")

    def test_completion_report_from_subordinate_is_read(self):
        thread = thread_of(
            message(subject="完了報告", body="対応しました。ありがとうございます。")
        )
        self.assertEqual(thread.category, "read")
        self.assertTrue(thread.closed_by_reply)

    def test_cc_share_with_topic_noun_is_read(self):
        thread = fixture_thread("cc_share_progress.json")
        self.assertEqual(thread.addressed, "cc")
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "cc_share")

    def test_cc_with_action_word_is_act(self):
        thread = thread_of(
            message(
                to=["顧客A <customer@example.invalid>"],
                cc=["me@example.invalid"],
                body="至急ご対応ください。",
            )
        )
        self.assertEqual(thread.addressed, "cc")
        self.assertEqual(thread.category, "act")


class CacheAndAIGuardTest(unittest.TestCase):
    """AI と分類キャッシュは、決定論的な向きと所有権を上書きできない。"""

    def test_cached_act_on_cc_share_is_read(self):
        thread = fixture_thread("cc_share_progress.json")
        self.assertEqual(thread.category, "read")
        apply_cache(thread, "act")
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.addressed, "cc")

    def test_ai_act_on_cc_share_is_read(self):
        thread = fixture_thread("cc_share_progress.json")
        apply_ai(thread, "act")
        self.assertEqual(thread.category, "read")

    def test_cached_act_on_to_without_request_is_read(self):
        thread = fixture_thread("subordinate_progress_report.json")
        self.assertEqual(thread.category, "read")
        apply_cache(thread, "act")
        self.assertEqual(thread.category, "read")

    def test_ai_act_on_to_without_request_is_read(self):
        thread = fixture_thread("subordinate_progress_report.json")
        apply_ai(thread, "act")
        self.assertEqual(thread.category, "read")

    def test_cached_act_on_unaddressed_mail_is_not_act(self):
        thread = thread_of(
            message(
                to=["顧客A <customer@example.invalid>"],
                subject="お知らせ",
                body="見積システムの変更についてお知らせします。",
            )
        )
        self.assertEqual(thread.addressed, None)
        apply_cache(thread, "act")
        self.assertNotEqual(thread.category, "act")

    def test_cached_read_on_review_request_is_act(self):
        thread = thread_of(
            message(subject="レビュー依頼", body="レビューをお願いします。")
        )
        self.assertEqual(thread.category, "act")
        apply_cache(thread, "read")
        self.assertEqual(thread.category, "act")

    def test_cached_act_on_completion_report_is_read(self):
        thread = thread_of(
            message(subject="完了報告", body="対応しました。ありがとうございます。")
        )
        self.assertEqual(thread.category, "read")
        apply_cache(thread, "act")
        self.assertEqual(thread.category, "read")


class CacheSignatureTest(unittest.TestCase):
    """分類が変わらない入力の変化だけでは、キャッシュを再利用しない。"""

    def test_signature_changes_with_addressed(self):
        to_thread = thread_of(message(body="ご確認ください。"))
        cc_thread = thread_of(
            message(
                to=["顧客A <customer@example.invalid>"],
                cc=["me@example.invalid"],
                body="ご確認ください。",
            )
        )
        self.assertNotEqual(
            thread_signature(to_thread, CONFIG), thread_signature(cc_thread, CONFIG)
        )

    def test_signature_changes_with_last_direction(self):
        inbound_then_outbound = thread_of(
            message(
                id="in",
                conversation_id="c-direction-a",
                received_at="2026-11-10T09:00:00+09:00",
                body="承知しました。",
            ),
            message(
                id="out",
                conversation_id="c-direction-a",
                sender_name="自分",
                sender_email="me@example.invalid",
                to=["member@example.invalid"],
                is_from_me=True,
                received_at=None,
                sent_at="2026-11-10T10:00:00+09:00",
                body="承知しました。",
            ),
        )
        outbound_then_inbound = thread_of(
            message(
                id="out",
                conversation_id="c-direction-b",
                sender_name="自分",
                sender_email="me@example.invalid",
                to=["member@example.invalid"],
                is_from_me=True,
                received_at=None,
                sent_at="2026-11-10T09:00:00+09:00",
                body="承知しました。",
            ),
            message(
                id="in",
                conversation_id="c-direction-b",
                received_at="2026-11-10T10:00:00+09:00",
                body="承知しました。",
            ),
        )
        self.assertEqual(inbound_then_outbound.message_count, 2)
        self.assertEqual(outbound_then_inbound.message_count, 2)
        self.assertEqual(inbound_then_outbound.excerpt, outbound_then_inbound.excerpt)
        self.assertNotEqual(
            thread_signature(inbound_then_outbound, CONFIG),
            thread_signature(outbound_then_inbound, CONFIG),
        )

    def test_signature_changes_with_outbound_presence(self):
        with_outbound = thread_of(
            message(
                id="in-1",
                conversation_id="c-outbound-a",
                received_at="2026-11-10T08:00:00+09:00",
                body="了解しました。",
            ),
            message(
                id="out",
                conversation_id="c-outbound-a",
                sender_name="自分",
                sender_email="me@example.invalid",
                to=["member@example.invalid"],
                is_from_me=True,
                received_at=None,
                sent_at="2026-11-10T09:00:00+09:00",
                body="了解しました。",
            ),
            message(
                id="in-2",
                conversation_id="c-outbound-a",
                received_at="2026-11-10T10:00:00+09:00",
                body="了解しました。",
            ),
        )
        inbound_only = thread_of(
            message(
                id="in-1",
                conversation_id="c-outbound-b",
                received_at="2026-11-10T08:00:00+09:00",
                body="了解しました。",
            ),
            message(
                id="in-2",
                conversation_id="c-outbound-b",
                received_at="2026-11-10T09:00:00+09:00",
                body="了解しました。",
            ),
            message(
                id="in-3",
                conversation_id="c-outbound-b",
                received_at="2026-11-10T10:00:00+09:00",
                body="了解しました。",
            ),
        )
        self.assertEqual(with_outbound.message_count, inbound_only.message_count)
        self.assertEqual(with_outbound.excerpt, inbound_only.excerpt)
        self.assertNotEqual(
            thread_signature(with_outbound, CONFIG),
            thread_signature(inbound_only, CONFIG),
        )

    def test_signature_changes_with_request_body(self):
        thread = thread_of(message(body="確認します。"))
        before = thread_signature(thread, CONFIG)
        thread.request_body = not bool(thread.request_body)
        after = thread_signature(thread, CONFIG)
        self.assertNotEqual(before, after)


class BuildViewCacheRoundTripTest(unittest.TestCase):
    """保存時の作り直しでも、古い AI 分類が向きの補正を破らない。"""

    def _config(self, tmp: Path, fixture_name: str) -> dict:
        config_path = tmp / "config.json"
        config_path.write_text(
            json.dumps(
                {
                    "app": {"data_dir": str(tmp / "data"), "display_days": 7},
                    "identity": {
                        "me_emails": ["me@example.invalid"],
                        "me_names": ["自分"],
                    },
                    "sources": {
                        "outlook": {
                            "enabled": True,
                            "mode": "dummy",
                            "dummy_fixture": str(FIXTURES / fixture_name),
                            "cache_days": 30,
                        }
                    },
                    "ai": {
                        "enabled": True,
                        "base_url": "http://127.0.0.1:9/v1",
                        "model": "test-model",
                        "api_key_env": "",
                        "organize_days": 7,
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return load_config(config_path)

    def _rebuild_with_cached_act(self, fixture_name: str) -> dict:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            config = self._config(tmp, fixture_name)
            thread = fixture_thread(fixture_name, config)
            version = LLMClient(config).prompt_version("classify")
            entry = classification_entry(thread, version, config)
            entry["category"] = "act"
            entry["tags"] = ["要返信"]
            cache = {thread.id: entry}
            return build_view(
                config,
                force_dummy=True,
                skip_ai=True,
                preserve_summaries=True,
                summaries=False,
                ai_cache=cache,
            )

    def test_cached_act_on_cc_share_stays_read_after_rebuild(self):
        view = self._rebuild_with_cached_act("cc_share_progress.json")
        threads = view["threads"]
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0]["addressed"], "cc")
        self.assertEqual(threads[0]["category"], "read")

    def test_cached_act_on_progress_report_stays_read_after_rebuild(self):
        view = self._rebuild_with_cached_act("subordinate_progress_report.json")
        threads = view["threads"]
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0]["addressed"], "to")
        self.assertEqual(threads[0]["category"], "read")

    def test_cache_entry_signature_round_trips_through_view(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            config = self._config(tmp, "cc_share_progress.json")
            first = build_view(
                config,
                force_dummy=True,
                skip_ai=True,
                preserve_summaries=True,
                summaries=False,
            )
            thread = fixture_thread("cc_share_progress.json", config)
            item = first["threads"][0]
            self.assertEqual(
                llm_tasks._view_signature(item, config=config),
                thread_signature(thread, config),
            )


if __name__ == "__main__":
    unittest.main()
