"""表示期間で view を絞るテスト。"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board.view_range import RANGE_OPTIONS, filter_view  # noqa: E402


def thread(thread_id: str, last_at: str, category: str = "read") -> dict:
    return {
        "id": thread_id,
        "last_at": last_at,
        "category": category,
        "changed": thread_id == "recent",
        "subject": thread_id,
    }


class ViewRangeTest(unittest.TestCase):
    def setUp(self):
        self.view = {
            "as_of": "2026-11-14T09:00:00+09:00",
            "period": {"start": "2026-10-01T09:00:00+09:00", "end": "2026-11-14T09:00:00+09:00"},
            "threads": [
                thread("recent", "2026-11-14T08:00:00+09:00", "act"),
                thread("week", "2026-11-10T08:00:00+09:00", "wait"),
                thread("old", "2026-10-20T08:00:00+09:00"),
            ],
            "splits": [
                {"thread_id": "recent", "topics": []},
                {"thread_id": "old", "topics": []},
            ],
            "counts": {"threads": 3, "new": 1, "act": 1, "wait": 1, "read": 1, "unknown": 0},
            "meta": {"display": {"summaries_days": 7}},
        }

    def test_calendar_days_include_midnight_exclude_future_and_avoid_double_count(self):
        from situation_board import triage
        from situation_board.build import _recent_threads
        from types import SimpleNamespace

        for end in (datetime.fromisoformat("2028-03-01T10:00:00+09:00"),
                    datetime.fromisoformat("2027-01-01T00:00:00+09:00")):
            for days in RANGE_OPTIONS:
                with self.subTest(days=days, end=end):
                    start = end.replace(hour=0) - timedelta(days=days - 1)
                    rows = [thread("before", (start - timedelta(seconds=1)).isoformat()),
                            thread("first", start.astimezone(timezone.utc).isoformat()),
                            thread("last", end.isoformat()),
                            thread("future", (end + timedelta(seconds=1)).isoformat()),
                            dict(thread("previous", ""), elapsed_days=days)]
                    rows[1].update(new=False, updated=True, changed=True)
                    source = {"as_of": end.isoformat(), "threads": rows}
                    view = filter_view(source, days)
                    self.assertEqual([row["id"] for row in view["threads"]], ["first", "last"])
                    self.assertEqual(view["period"]["start"], start.isoformat())
                    self.assertEqual(view["scope"]["label"], "今日" if days == 1 else f"{days}日")
                    self.assertEqual((view["counts"]["new"], view["counts"]["updated"]), (0, 1))
                    picked = _recent_threads([SimpleNamespace(elapsed_days=None, **r) if "elapsed_days" not in r
                                              else SimpleNamespace(**r) for r in rows], end.isoformat(), days)
                    self.assertEqual([row.id for row in picked], ["first", "last"])
                    self.assertEqual(triage.thread_counts(rows)["new"], 0)

    def test_naive_last_at_uses_snapshot_zone_and_rows_are_independent(self):
        self.view["threads"][0]["last_at"] = "2026-11-14T00:00:00"
        result = filter_view(self.view, 1)
        self.assertEqual(result["counts"]["threads"], 1)
        result["threads"][0]["hidden"] = True
        self.assertNotIn("hidden", self.view["threads"][0])

    def test_filters_threads_splits_and_counts(self):
        result = filter_view(self.view, 7)
        self.assertEqual([t["id"] for t in result["threads"]], ["recent", "week"])
        self.assertEqual([s["thread_id"] for s in result["splits"]], ["recent"])
        self.assertEqual(result["counts"]["threads"], 2)
        self.assertEqual(result["counts"]["new"], 1)
        self.assertEqual(result["counts"]["act"], 1)
        self.assertEqual(result["counts"]["wait"], 1)
        self.assertEqual(result["meta"]["display"]["days"], 7)
        self.assertEqual(result["meta"]["display"]["range_options"], list(RANGE_OPTIONS))
        self.assertEqual(result["meta"]["display"]["summaries_days"], 7)

    def test_does_not_modify_original(self):
        result = filter_view(self.view, 1)
        self.assertEqual(len(self.view["threads"]), 3)
        self.assertEqual(len(self.view["splits"]), 2)
        self.assertEqual(len(result["threads"]), 1)
        self.assertIsNot(result["threads"], self.view["threads"])

    def test_old_threads_are_kept_when_range_is_wide(self):
        result = filter_view(self.view, 30)
        self.assertEqual([t["id"] for t in result["threads"]], ["recent", "week", "old"])
        self.assertEqual(result["counts"]["threads"], 3)

    def test_ai_summary_survives_range_change(self):
        self.view["brief"] = {"status": "ok", "headline": "AIの今日"}
        self.view["weekly"] = {"status": "ok", "headline": "AIの今週"}
        self.view["range_summaries"] = {
            "1": {"brief": {"status": "fallback", "headline": "1日"}, "weekly": {"status": "fallback", "headline": "1日"}},
            "7": {"brief": {"status": "fallback", "headline": "7日"}, "weekly": {"status": "fallback", "headline": "7日"}},
            "30": {"brief": {"status": "fallback", "headline": "30日"}, "weekly": {"status": "fallback", "headline": "30日"}},
        }
        for days in (1, 3, 7, 14, 30):
            result = filter_view(self.view, days)
            self.assertEqual(result["brief"]["headline"], "AIの今日", days)
            self.assertEqual(result["weekly"]["headline"], "AIの今週", days)

    def test_missing_last_at_falls_back_to_elapsed_days(self):
        view = {
            "as_of": "2026-11-14T09:00:00+09:00",
            "threads": [{"id": "t", "elapsed_days": 20, "category": "read"}],
            "splits": [],
            "meta": {},
        }
        self.assertEqual(filter_view(view, 7)["counts"]["threads"], 0)
        self.assertEqual(filter_view(view, 30)["counts"]["threads"], 1)


if __name__ == "__main__":
    unittest.main()
