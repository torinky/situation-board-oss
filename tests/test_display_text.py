"""表示文から分類 ID を除く処理のテスト。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board.display_text import (  # noqa: E402
    reason_fallback,
    sanitize_display_text,
)
from situation_board.models import Thread  # noqa: E402


class SanitizeDisplayTextTest(unittest.TestCase):
    def test_key_at_start_is_removed(self):
        self.assertEqual(
            sanitize_display_text("ACT: 返信が必要", fallback="代替"), "返信が必要"
        )

    def test_key_inside_parentheses_is_removed(self):
        self.assertEqual(
            sanitize_display_text("返信が必要（wait）", fallback="代替"), "返信が必要"
        )

    def test_key_in_the_middle_is_removed_with_its_label(self):
        self.assertEqual(
            sanitize_display_text("判定は read。相手の返信を待つ", fallback="代替"),
            "相手の返信を待つ",
        )

    def test_full_width_key_is_removed(self):
        self.assertEqual(
            sanitize_display_text("ＡＣＴ のメールが3件", fallback="代替"),
            "メールが3件",
        )

    def test_key_only_text_uses_fallback(self):
        self.assertEqual(sanitize_display_text("AIの見立て：ACT", fallback="代替"), "代替")

    def test_english_text_without_key_uses_fallback(self):
        self.assertEqual(
            sanitize_display_text("waiting for reply", fallback="代替"), "代替"
        )

    def test_japanese_text_is_kept_as_is(self):
        self.assertEqual(sanitize_display_text("共有のみ。", fallback="代替"), "共有のみ。")

    def test_internal_prompt_keys_use_fallback(self):
        for text in (
            "open_items.owner が me で inbound_requests が残っているため",
            "owner が me のため",
            "notice.role は other のため",
        ):
            self.assertEqual(sanitize_display_text(text, fallback="代替"), "代替")

    def test_period_is_kept_after_parenthetical_key(self):
        self.assertEqual(
            sanitize_display_text("返信が必要です (ACT)。", fallback="代替"),
            "返信が必要です。",
        )

    def test_custom_category_id_is_removed(self):
        config = {
            "workflow": {
                "categories": [
                    {"id": "custom-abcd1234", "label": "確認", "role": "read"}
                ]
            }
        }
        self.assertEqual(
            sanitize_display_text(
                "custom-abcd1234: 内容を確認する", fallback="代替", config=config
            ),
            "内容を確認する",
        )

    def test_reserved_term_is_removed(self):
        self.assertEqual(
            sanitize_display_text(
                "internal-zzzz を見る", fallback="代替", reserved=["internal-zzzz"]
            ),
            "見る",
        )

    def test_reason_fallback_uses_category(self):
        self.assertEqual(reason_fallback("wait"), "相手の返信を待っている。")
        self.assertEqual(reason_fallback("custom"), "判断の理由を表示できない。")


class ThreadViewTest(unittest.TestCase):
    def test_view_sanitizes_reason_and_tags(self):
        thread = Thread(
            id="t1",
            subject="件名",
            category="wait",
            reason="ACT",
            tags=["act", "要返信", "READ 確認"],
        )
        view = thread.to_view()
        self.assertEqual(view["reason"], "相手の返信を待っている。")
        self.assertEqual(view["tags"], ["要返信", "確認"])


if __name__ == "__main__":
    unittest.main()
