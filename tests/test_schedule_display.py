"""予定パネルの表示規則を、本番の sb.js とモックの両方で確かめる。

数え方と重なりの種類は、Python の計算ではなく画面の関数が決める。
Node がある環境だけ実行し、無い環境では飛ばす。
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board.models import SHOW_AS_VALUES  # noqa: E402

HARNESS = ROOT / "tests" / "js" / "check_schedule_display.js"
TARGETS = [
    ROOT / "mock" / "sb.js",
    ROOT / "src" / "situation_board" / "web" / "sb.js",
]
FIXTURES = ROOT / "fixtures" / "mock"
SCHEDULE_EVENT_KEYS = {
    "id",
    "start_at",
    "end_at",
    "subject",
    "all_day",
    "private",
    "tentative",
    "location",
    "ticket_refs",
    "online_meeting",
    "local_action",
    "detail",
    "show_as",
    "categories",
}


def _schedule_days(data):
    schedule = data.get("schedule") or {}
    days = [schedule.get("today") or {}]
    days.extend(schedule.get("week") or [])
    return days


class ScheduleDisplayTest(unittest.TestCase):
    def test_rule_scripts_expose_the_same_functions(self):
        for path in TARGETS:
            text = path.read_text(encoding="utf-8")
            self.assertIn("window.SB_SCHEDULE", text, str(path))
            for name in (
                "meetingCount",
                "relationOfCluster",
                "relationLabel",
                "directOverlapCount",
                "showAsLabel",
                "sameSeries",
                "eventCategory",
            ):
                self.assertIn(name + ":", text, str(path))

    def test_event_category_comes_from_the_categories_list(self):
        # Outlook の分類は複数付く。画面は categories の先頭を1つだけ出す。
        for path in TARGETS:
            text = path.read_text(encoding="utf-8")
            self.assertIn("function sched2EventCategory(e)", text, str(path))
            self.assertIn("Array.isArray(e.categories)", text, str(path))
            self.assertIn("sched2EventCategory(e)", text, str(path))
            self.assertIn("sched2CategoryChip(sched2EventCategory(e))", text, str(path))
            self.assertIn("category: sched2EventCategory(e)", text, str(path))

    def test_place_band_and_narrow_labels_are_in_the_stylesheet(self):
        text = (ROOT / "src" / "situation_board" / "web" / "sb.css").read_text(
            encoding="utf-8"
        )
        self.assertIn(".sb-sched2-places", text)
        self.assertIn(".sb-sched2-place", text)
        self.assertIn(".sb-dup-short", text)
        narrow = text.split("@media (max-width: 760px)", 1)
        self.assertEqual(len(narrow), 2)
        self.assertIn(".sb-sched2-event .sb-dup-long { display: none; }", narrow[1])

    def test_fixture_events_follow_the_view_schema(self):
        # fixture と view schema の項目名がずれると、画面だけが空になる。
        import json

        for path in sorted(FIXTURES.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            for day in _schedule_days(data):
                for event in day.get("events") or []:
                    unknown = set(event) - SCHEDULE_EVENT_KEYS
                    self.assertEqual(unknown, set(), f"{path.name}: 未知の項目 {unknown}")
                    self.assertNotIn(
                        "category", event, f"{path.name}: 分類は categories の配列で書く"
                    )
                    if "categories" in event:
                        self.assertIsInstance(event["categories"], list, path.name)
                        for name in event["categories"]:
                            self.assertIsInstance(name, str, path.name)
                    self.assertIn(
                        event.get("show_as", "busy"),
                        SHOW_AS_VALUES,
                        f"{path.name}: show_as が範囲外 {event.get('show_as')}",
                    )

    def test_node_harness_passes_for_production_and_mock(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node が無い")
        result = subprocess.run(
            [node, str(HARNESS)] + [str(path) for path in TARGETS],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(
            result.returncode,
            0,
            "予定の表示規則が変わりました:\n" + result.stdout + result.stderr,
        )
        self.assertIn('"ok":true', result.stdout.replace(" ", ""))


if __name__ == "__main__":
    unittest.main()
