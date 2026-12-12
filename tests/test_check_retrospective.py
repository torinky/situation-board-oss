from __future__ import annotations

import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "check_retrospective", ROOT / "scripts" / "check_retrospective.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def valid_text() -> str:
    answers = "\n".join(f"| {number} | q | a |" for number in range(1, 6))
    friction = "\n".join(f"| {number} | q | a |" for number in range(1, 5))
    return f"""---
status: active
type: retrospective
owner: test
updated: 2026-12-08
applies_to: v0.1.52
supersedes: []
superseded_by: null
---
# Test 振り返り

## 1. 事実

- 事実

## 2. 5問の回答

| # | 問い | 回答 |
|---|---|---|
{answers}

## 3. 良かったこと

- 良い

## 4. 手戻り・混乱

- 手戻り

## 5. 上書きされた指示

- なし

## 6. AI エージェントの摩擦

| # | 問い | 回答 |
|---|---|---|
{friction}

## 7. 学びの分類と行き先

| 学び | 分類 | 行き先 | 状態 |
|---|---|---|---|
| 学び | reusable | `docs/foo.md` | 完了 |

## 8. 次の行動

| 行動 | 完了条件 | 期限 | 状態 |
|---|---|---|---|
| 行動 | `python -m unittest` | 2026-12-08 | 完了 |

## 9. 未了・申し送り

- なし
"""


def git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(proc.stderr)
    return proc.stdout.strip()


class CheckRetrospectiveTest(unittest.TestCase):
    def setUp(self) -> None:
        self.checker = load_checker()
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        folder = self.root / "docs" / "retrospectives"
        folder.mkdir(parents=True)
        (self.root / "docs" / "foo.md").write_text("# foo\n", encoding="utf-8")
        self.path = folder / "2026-12-08-test.md"
        self.path.write_text(valid_text(), encoding="utf-8")
        (folder / "README.md").write_text(
            "| 日付 | 記録 |\n|---|---|\n| 2026-12-08 | [test](2026-12-08-test.md) |\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_valid_file_passes(self) -> None:
        self.assertEqual(self.checker.check_file(self.path, root=self.root), [])

    def test_missing_answer_fails(self) -> None:
        text = valid_text().replace("| 5 | q | a |\n", "")
        self.path.write_text(text, encoding="utf-8")
        errors = self.checker.check_file(self.path, root=self.root)
        self.assertTrue(any("5問" in error for error in errors))

    def test_missing_reusable_destination_fails(self) -> None:
        text = valid_text().replace("`docs/foo.md`", "`docs/missing.md`")
        self.path.write_text(text, encoding="utf-8")
        errors = self.checker.check_file(self.path, root=self.root)
        self.assertTrue(any("実在しない" in error for error in errors))

    def test_too_many_actions_fails(self) -> None:
        text = valid_text().replace(
            "| 行動 | `python -m unittest` | 2026-12-08 | 完了 |",
            "\n".join(
                f"| 行動{number} | `python -m unittest` | 2026-12-08 | 完了 |"
                for number in range(1, 5)
            ),
        )
        self.path.write_text(text, encoding="utf-8")
        errors = self.checker.check_file(self.path, root=self.root)
        self.assertTrue(any("3件を超え" in error for error in errors))

    def test_missing_index_entry_fails(self) -> None:
        (self.path.parent / "README.md").write_text("# 振り返り\n", encoding="utf-8")
        errors = self.checker.check_file(self.path, root=self.root)
        self.assertTrue(any("README" in error for error in errors))

    def test_require_covers_accepts_docs_only_after_commit(self) -> None:
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "test@example.invalid")
        git(self.root, "config", "user.name", "test")
        git(self.root, "add", "docs/foo.md")
        git(self.root, "commit", "-q", "-m", "initial")
        covers = git(self.root, "rev-parse", "HEAD")
        self.path.write_text(
            valid_text().replace("applies_to: v0.1.52", f"applies_to: v0.1.52\ncovers_commit: {covers}"),
            encoding="utf-8",
        )
        git(self.root, "add", "docs")
        git(self.root, "commit", "-q", "-m", "retrospective")
        self.assertEqual(
            self.checker.check_file(self.path, root=self.root, require_covers="HEAD"),
            [],
        )

    def test_require_covers_rejects_code_after_commit(self) -> None:
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "test@example.invalid")
        git(self.root, "config", "user.name", "test")
        git(self.root, "add", "docs")
        git(self.root, "commit", "-q", "-m", "initial")
        covers = git(self.root, "rev-parse", "HEAD")
        self.path.write_text(
            valid_text().replace("applies_to: v0.1.52", f"applies_to: v0.1.52\ncovers_commit: {covers}"),
            encoding="utf-8",
        )
        (self.root / "scripts").mkdir()
        (self.root / "scripts" / "change.py").write_text("x = 1\n", encoding="utf-8")
        git(self.root, "add", "scripts/change.py", "docs")
        git(self.root, "commit", "-q", "-m", "code")
        errors = self.checker.check_file(self.path, root=self.root, require_covers="HEAD")
        self.assertTrue(any("コード変更" in error for error in errors))

    def test_require_covers_rejects_dirty_code(self) -> None:
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "test@example.invalid")
        git(self.root, "config", "user.name", "test")
        git(self.root, "add", "docs")
        git(self.root, "commit", "-q", "-m", "initial")
        covers = git(self.root, "rev-parse", "HEAD")
        self.path.write_text(
            valid_text().replace("applies_to: v0.1.52", f"applies_to: v0.1.52\ncovers_commit: {covers}"),
            encoding="utf-8",
        )
        (self.root / "scripts").mkdir()
        (self.root / "scripts" / "change.py").write_text("x = 1\n", encoding="utf-8")
        errors = self.checker.check_file(self.path, root=self.root, require_covers="HEAD")
        self.assertTrue(any("未コミット" in error for error in errors))

    def test_require_covers_requires_field(self) -> None:
        errors = self.checker.check_file(self.path, root=self.root, require_covers="HEAD")
        self.assertTrue(any("covers_commit" in error for error in errors))

    def test_filename_rejects_z_padding_and_bad_topic(self) -> None:
        padded = self.path.parent / "2026-12-08-zz-test.md"
        padded.write_text(valid_text(), encoding="utf-8")
        errors, count = self.checker.check_names(self.path.parent)
        self.assertEqual(count, 2)
        self.assertTrue(any("z の連続" in error for error in errors))

        bad = self.path.parent / "2026-12-08-Bad_Topic.md"
        bad.write_text(valid_text(), encoding="utf-8")
        errors, _ = self.checker.check_names(self.path.parent)
        self.assertTrue(any("YYYY-MM-DD-<topic>.md" in error for error in errors))

    def test_filename_accepts_version_dots(self) -> None:
        dotted = self.path.parent / "2026-12-08-release-0.1.52.md"
        dotted.write_text(valid_text(), encoding="utf-8")
        self.assertEqual(self.checker.check_name(dotted), [])

    def test_check_file_rejects_bad_filename(self) -> None:
        bad = self.path.parent / "2026-12-08-zz-test.md"
        bad.write_text(valid_text(), encoding="utf-8")
        (self.path.parent / "README.md").write_text(
            f"| 2026-12-08 | [test]({bad.name}) |\n", encoding="utf-8"
        )
        errors = self.checker.check_file(bad, root=self.root)
        self.assertTrue(any("z の連続" in error for error in errors))

    def test_latest_uses_updated_date(self) -> None:
        later = self.path.parent / "2026-12-09-later.md"
        later.write_text(
            valid_text().replace("updated: 2026-12-08", "updated: 2026-12-09"),
            encoding="utf-8",
        )
        self.assertEqual(self.checker.latest(self.root), later)

    def test_latest_uses_covers_commit_before_filename(self) -> None:
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "test@example.invalid")
        git(self.root, "config", "user.name", "test")
        docs = self.root / "docs"
        (docs / "foo.md").write_text("one\n", encoding="utf-8")
        git(self.root, "add", "docs/foo.md")
        self._commit_at("one", "2026-12-08T10:00:00+0900")
        first = git(self.root, "rev-parse", "HEAD")
        (docs / "foo.md").write_text("two\n", encoding="utf-8")
        git(self.root, "add", "docs/foo.md")
        self._commit_at("two", "2026-12-08T11:00:00+0900")
        second = git(self.root, "rev-parse", "HEAD")

        older = self.path.parent / "2026-12-08-aaa.md"
        newer = self.path.parent / "2026-12-08-bbb.md"
        older.write_text(
            valid_text().replace(
                "applies_to: v0.1.52", f"applies_to: v0.1.52\ncovers_commit: {first}"
            ),
            encoding="utf-8",
        )
        newer.write_text(
            valid_text().replace(
                "applies_to: v0.1.52", f"applies_to: v0.1.52\ncovers_commit: {second}"
            ),
            encoding="utf-8",
        )
        self.assertEqual(self.checker.latest(self.root), newer)

    def _commit_at(self, message: str, date: str) -> None:
        env = os.environ.copy()
        env["GIT_AUTHOR_DATE"] = date
        env["GIT_COMMITTER_DATE"] = date
        subprocess.run(
            ["git", "commit", "-q", "-m", message],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )


if __name__ == "__main__":
    unittest.main()
