"""コミットメッセージの issue 参照のテスト。"""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from scripts.check_commit_message import check_message, main, split_message


class MessageTest(unittest.TestCase):
    def test_subject_reference_is_enough(self):
        self.assertIsNone(check_message("feat(ui): タスクを足す (#129)\n"))

    def test_body_reference_is_enough(self):
        self.assertIsNone(check_message("fix: 検索の不具合\n\nRefs #136\n"))
        self.assertIsNone(check_message("perf: 描画を速くする\n\nCloses #12\n"))
        self.assertIsNone(check_message("feat: 足す\n\nFixes: #12\n"))

    def test_code_commit_without_reference_fails(self):
        for subject in ("feat: 足す", "fix(ui): 直す", "perf!: 速くする", "refactor: 分ける"):
            with self.subTest(subject=subject):
                self.assertIsNotNone(check_message(subject))

    def test_non_code_prefix_passes(self):
        for subject in (
            "docs: 計画を直す",
            "chore: 版を上げる",
            "test: 足す",
            "ci: 直す",
            "build: 直す",
            "style: 整える",
        ):
            with self.subTest(subject=subject):
                self.assertIsNone(check_message(subject))

    def test_refactor_reference_passes(self):
        self.assertIsNone(check_message("refactor: 分ける (#139)"))
        self.assertIsNone(check_message("refactor: 分ける\n\nRefs #139\n"))

    def test_url_hash_is_not_a_reference(self):
        self.assertIsNotNone(check_message("feat: https://example.invalid/#123 を開く"))

    def test_merge_and_fixup_are_skipped(self):
        for subject in (
            "Merge branch 'main'",
            "Revert \"feat: x\"",
            "fixup! feat: x",
            "squash! feat: x",
            "amend! feat: x",
        ):
            with self.subTest(subject=subject):
                self.assertIsNone(check_message(subject))

    def test_empty_message_fails(self):
        self.assertIsNotNone(check_message(""))

    def test_comment_lines_are_not_body_references(self):
        self.assertIsNotNone(check_message("feat: 足す\n\n# Refs #12\n"))

    def test_split_message(self):
        subject, body = split_message("feat: x\n\nRefs #1\n# comment\n")
        self.assertEqual(subject, "feat: x")
        self.assertEqual(body, "Refs #1")


class MainTest(unittest.TestCase):
    def test_main_reads_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "COMMIT_EDITMSG"
            path.write_text("feat: 足す (#129)\n", encoding="utf-8")
            self.assertEqual(main([str(path)]), 0)

            path.write_text("feat: 足す\n", encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(path)]), 1)


if __name__ == "__main__":
    unittest.main()
