"""issue_drift.py の判定のテスト。"""

from __future__ import annotations

import datetime as dt
import unittest

from scripts.issue_drift import analyse, refs, report


UTC = dt.timezone.utc


def issue(number: int, body: str = "- [ ] やる", **overrides) -> dict:
    value = {
        "number": number,
        "title": f"issue {number}",
        "body": body,
        "updatedAt": "2026-01-01T00:00:00Z",
        "labels": [],
    }
    value.update(overrides)
    return value


def commit(hash_: str, date: dt.datetime, subject: str, body: str = "") -> dict:
    return {"hash": hash_, "date": date, "subject": subject, "body": body}


class RefsTest(unittest.TestCase):
    def test_url_hash_is_not_a_reference(self):
        self.assertEqual(refs("https://example.invalid/#123"), set())

    def test_numbers_in_text_are_references(self):
        self.assertEqual(refs("Closes #12 and refs #34"), {12, 34})


class AnalyseTest(unittest.TestCase):
    def test_code_commit_without_reference(self):
        findings = analyse([], [commit("abc1234", dt.datetime(2026, 2, 1, tzinfo=UTC), "feat: 足す")], [],
                           dt.datetime(2026, 3, 1, tzinfo=UTC))
        self.assertEqual(len(findings["no-ref"]), 1)

    def test_refactor_without_reference(self):
        findings = analyse([], [commit("abc1234", dt.datetime(2026, 2, 1, tzinfo=UTC), "refactor: 分ける")], [],
                           dt.datetime(2026, 3, 1, tzinfo=UTC))
        self.assertEqual(len(findings["no-ref"]), 1)

    def test_stale_body(self):
        findings = analyse(
            [issue(1)],
            [commit("abc1234", dt.datetime(2026, 2, 1, tzinfo=UTC), "feat: 足す (#1)")],
            [],
            dt.datetime(2026, 3, 1, tzinfo=UTC),
        )
        self.assertEqual(len(findings["stale-body"]), 1)

    def test_all_checked(self):
        findings = analyse([issue(1, "- [x] 済み")], [], [], dt.datetime(2026, 3, 1, tzinfo=UTC))
        self.assertEqual(len(findings["all-checked"]), 1)

    def test_checked_with_todo_is_not_all_checked(self):
        findings = analyse([issue(1, "- [x] 済み\n- [ ] 残り")], [], [], dt.datetime(2026, 3, 1, tzinfo=UTC))
        self.assertEqual(findings["all-checked"], [])

    def test_stale_progress_by_label(self):
        findings = analyse(
            [issue(1, labels=[{"name": "status:in-progress"}], updatedAt="2026-01-01T00:00:00Z")],
            [],
            [],
            dt.datetime(2026, 3, 1, tzinfo=UTC),
        )
        self.assertEqual(len(findings["stale-progress"]), 1)

    def test_criteria_doc(self):
        findings = analyse(
            [issue(1)],
            [],
            [{"hash": "abc1234", "date": dt.datetime(2026, 2, 1, tzinfo=UTC),
              "file": "docs/plans/x.md", "issue": 1}],
            dt.datetime(2026, 3, 1, tzinfo=UTC),
        )
        self.assertEqual(len(findings["criteria-doc"]), 1)

    def test_report_lists_all_sections(self):
        findings = {k: [] for k in ("no-ref", "stale-body", "all-checked", "stale-progress", "criteria-doc")}
        text = report(findings, "2026-01-01", "origin/main", 1, 2)
        self.assertIn("origin/main", text)
        self.assertIn("ずれの照合", text)


if __name__ == "__main__":
    unittest.main()
