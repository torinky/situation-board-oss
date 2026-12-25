"""issue 点検スクリプトのテスト。"""

from __future__ import annotations

import unittest
from datetime import date

from scripts.issue_audit import (
    Commit,
    audit,
    checkbox_counts,
    is_code_commit,
    is_fully_checked,
    last_review_date,
    parse_git_log,
    parse_refs,
    render,
)


def issue(number: int, body: str = "- [ ] やる", **overrides) -> dict:
    value = {
        "number": number,
        "title": f"issue {number}",
        "state": "OPEN",
        "milestone": {"title": "P6 Windows"},
        "labels": [{"name": "area:windows"}],
        "updatedAt": "2026-12-08T00:00:00Z",
        "body": body,
    }
    value.update(overrides)
    return value


class RefsTest(unittest.TestCase):
    def test_parse_refs_ignores_headings_and_hex(self):
        text = "## 0.1.55\nfixes #12 and #34, commit ffb4371, &#56;"
        self.assertEqual(parse_refs(text), {12, 34})

    def test_code_commit_prefixes(self):
        self.assertTrue(is_code_commit("feat: add search"))
        self.assertTrue(is_code_commit("fix(server)!: stop heartbeat"))
        self.assertTrue(is_code_commit("perf: faster sort"))
        self.assertFalse(is_code_commit("docs: update roadmap"))
        self.assertFalse(is_code_commit("test: add case"))
        self.assertFalse(is_code_commit("chore: bump version"))

    def test_parse_git_log_keeps_body(self):
        raw = "abc123\x1f2026-12-09\x1ffix: x\x1frefs #7\n\nmore\x1e"
        commits = parse_git_log(raw)
        self.assertEqual(len(commits), 1)
        self.assertEqual(commits[0].refs, {7})
        self.assertIn("more", commits[0].body)


class AuditTest(unittest.TestCase):
    def test_flags_missing_milestone_area_and_acceptance(self):
        issues = [
            issue(1, body="説明だけ", milestone=None, labels=[]),
            issue(2),
        ]
        report = audit(issues, [], date(2026, 12, 9))
        self.assertEqual(report["no_milestone"], [1])
        self.assertEqual(report["no_area"], [1])
        self.assertEqual(report["no_acceptance"], [1])
        self.assertEqual(report["open_count"], 2)

    def test_fully_checked_only_when_all_boxes_checked(self):
        self.assertTrue(is_fully_checked("- [x] a\n- [X] b"))
        self.assertFalse(is_fully_checked("- [x] a\n- [ ] b"))
        self.assertFalse(is_fully_checked("チェックなし"))

        issues = [
            issue(1, body="- [x] done"),
            issue(2, body="- [x] done\n- [ ] real machine"),
            issue(3, body="チェックなし"),
        ]
        report = audit(issues, [], date(2026, 12, 9))
        self.assertEqual(report["fully_checked"], [1])

    def test_open_with_commits_and_unreferenced_code(self):
        commits = [
            Commit("a" * 40, "2026-12-09", "fix: search crash", "refs #7"),
            Commit("b" * 40, "2026-12-09", "feat: add panel", ""),
            Commit("c" * 40, "2026-12-09", "docs: update roadmap", ""),
        ]
        report = audit([issue(7)], commits, date(2026, 12, 9))
        self.assertEqual(report["open_with_commits"], [{"number": 7, "commits": ["a" * 12]}])
        self.assertEqual(
            report["commits_without_issue"],
            [{"hash": "b" * 12, "subject": "feat: add panel"}],
        )

    def test_checkbox_counts_and_all_unchecked(self):
        issues = [
            issue(1, body="- [x] done\n- [ ] real machine"),
            issue(2, body="- [ ] not started"),
            issue(3, body="チェックなし"),
        ]
        report = audit(issues, [], date(2026, 12, 9))
        self.assertEqual(checkbox_counts("- [x] a\n- [ ] b"), (1, 2))
        self.assertEqual(
            report["checkboxes"],
            [
                {"number": 1, "checked": 1, "total": 2},
                {"number": 2, "checked": 0, "total": 1},
            ],
        )
        self.assertEqual(report["all_unchecked"], [2])

    def test_checked_without_commits(self):
        issues = [
            issue(1, body="- [x] done"),
            issue(2, body="- [x] done"),
            issue(3, body="- [ ] not yet"),
        ]
        commits = [Commit("a" * 40, "2026-12-09", "fix: one", "refs #1")]
        report = audit(issues, commits, date(2026, 12, 9))
        self.assertEqual(report["checked_without_commits"], [2])

    def test_unpushed_refs_do_not_count_as_evidence(self):
        issues = [issue(7, body="- [x] done")]
        unpushed = [Commit("u" * 40, "2026-12-09", "feat: seven", "refs #7")]
        report = audit(
            issues,
            [],
            date(2026, 12, 9),
            unpushed_commits=unpushed,
            ahead=1,
        )
        self.assertEqual(report["checked_without_commits"], [7])
        self.assertEqual(
            report["unpushed_with_refs"],
            [{"number": 7, "commits": ["u" * 12]}],
        )
        self.assertEqual(report["ahead"], 1)

    def test_unreferenced_code_uses_recent_commits(self):
        old = [Commit("a" * 40, "2026-01-01", "feat: old", "")]
        report = audit(
            [issue(1)],
            old,
            date(2026, 12, 9),
            recent_commits=[],
        )
        self.assertEqual(report["commits_without_issue"], [])

    def test_render_shows_reference_and_unpushed(self):
        report = audit(
            [issue(1, body="- [x] done")],
            [],
            date(2026, 12, 9),
            unpushed_commits=[
                Commit("u" * 40, "2026-12-09", "feat: x", "refs #1")
            ],
            ref="origin/main",
            ahead=1,
            behind=2,
        )
        text = render(report)
        self.assertIn("正本: origin/main", text)
        self.assertIn("未push 1", text)
        self.assertIn("遅れ 2", text)
        self.assertIn("未pushの参照コミット", text)

    def test_review_marker_freshness(self):
        fresh = [{"createdAt": "2026-12-08T00:00:00Z", "body": "<!-- issue-sync:2026-12-08 -->"}]
        old = [{"createdAt": "2026-11-01T00:00:00Z", "body": "<!-- issue-sync:2026-11-01 -->"}]
        issues = [
            issue(1, comments=fresh),
            issue(2, comments=old),
            issue(3),
        ]
        self.assertEqual(last_review_date(issues[0]), date(2026, 12, 8))
        report = audit(issues, [], date(2026, 12, 9), review_days=7)
        self.assertEqual(report["unreviewed"], [2, 3])

    def test_stale_uses_stale_days(self):
        issues = [
            issue(1, updatedAt="2026-11-01T00:00:00Z"),
            issue(2, updatedAt="2026-12-08T00:00:00Z"),
        ]
        report = audit(issues, [], date(2026, 12, 9), stale_days=30)
        self.assertEqual([item["number"] for item in report["stale"]], [1])

    def test_closed_issue_is_not_counted(self):
        report = audit([issue(1, state="CLOSED")], [], date(2026, 12, 9))
        self.assertEqual(report["open_count"], 0)

    def test_render_lists_sections(self):
        report = audit(
            [issue(1, milestone=None), issue(2, body="- [x] done")],
            [Commit("b" * 40, "2026-12-09", "feat: x", "")],
            date(2026, 12, 9),
        )
        text = render(report)
        self.assertIn("マイルストーンなし", text)
        self.assertIn("#1", text)
        self.assertIn("issue を参照しない feat/fix", text)
        self.assertIn("チェックが 0 件", text)
        self.assertIn("#1: 0/1", text)


if __name__ == "__main__":
    unittest.main()
