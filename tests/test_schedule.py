"""予定と空き時間、fit の材料、日次要約への予定の受け渡しのテスト。

実在の会議は使わない。fixture は匿名のものだけを使う。
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import build as build_module  # noqa: E402
from situation_board import calendar_cache, digest, schedule, sources  # noqa: E402
from situation_board.build import build_view  # noqa: E402
from situation_board.config import load_config  # noqa: E402
from situation_board.llm import LLMClient  # noqa: E402
from situation_board.llm_tasks import (  # noqa: E402
    _apply_classification,
    _classify_batch,
    apply_classification_cache,
    classification_entry,
    daily_brief,
    load_classification_cache,
    weekly_summary,
)
from situation_board.models import CalendarEvent, Thread  # noqa: E402

WEB_JS = ROOT / "src" / "situation_board" / "web" / "sb.js"
WEB_CSS = ROOT / "src" / "situation_board" / "web" / "sb.css"
MOCK_JS = ROOT / "mock" / "sb.js"


def _event(
    start: str,
    end: str | None,
    subject: str = "A案件 作業",
    *,
    all_day: bool = False,
    private: bool = False,
    tentative: bool = False,
    location: str | None = None,
    ticket_refs: list[str] | None = None,
    online_meeting: dict[str, str] | None = None,
    entry_id: str | None = None,
    store_id: str | None = None,
    show_as: str = "busy",
    categories: list[str] | None = None,
) -> CalendarEvent:
    return CalendarEvent(
        id=f"{start}|{subject}",
        start_at=start,
        end_at=end,
        subject=subject,
        all_day=all_day,
        private=private,
        tentative=tentative,
        location=location,
        ticket_refs=ticket_refs or [],
        online_meeting=online_meeting,
        entry_id=entry_id,
        store_id=store_id,
        show_as=show_as,
        categories=categories or [],
    )


class ScheduleCalculationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # ローカルの site/config.json を読まない。テストは同梱の既定だけで回す。
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.config["sources"]["outlook"]["mode"] = "dummy"
        # 予定表も dummy にする。config.example.json は auto なので、Windows では
        # Outlook の COM ワーカーへ進み、pywin32 がない環境で失敗する。
        self.config["sources"]["outlook_calendar"]["mode"] = "dummy"
        self.config["sources"]["outlook_calendar"]["enabled"] = True

    def tearDown(self):
        self.tmp.cleanup()

    def _fixture_calendar(self) -> dict:
        return calendar_cache.refresh(self.config)

    def test_normal_fixture_free_largest_and_next_start(self):
        current = schedule.build(self.config, self._fixture_calendar())
        self.assertEqual(current["status"], "ok")
        self.assertTrue(current["enabled"])
        self.assertEqual(current["as_of"], "2026-11-11T09:10:00+09:00")
        self.assertEqual(current["workday"], {"start": "09:00", "end": "18:00"})
        self.assertEqual(current["today"]["date"], "2026-11-11")
        self.assertEqual(current["today"]["free_minutes"], 240)
        self.assertEqual(current["today"]["largest_gap_minutes"], 150)
        self.assertEqual(current["today"]["next_start"], "2026-11-11T09:30:00+09:00")
        self.assertEqual(len(current["today"]["events"]), 7)
        self.assertEqual(current["min_block_minutes"], 10)
        self.assertFalse(current["count_tentative"])
        self.assertEqual(len(current["week"]), 7)
        self.assertEqual(current["week"][0]["date"], "2026-11-12")
        self.assertIsNone(current["error"])

    def test_schedule_has_free_blocks_and_day_events(self):
        current = schedule.build(self.config, self._fixture_calendar())
        self.assertEqual(
            sum(block["minutes"] for block in current["today"]["free_blocks"]),
            current["today"]["free_minutes"],
        )
        self.assertTrue(current["week"][0]["events"])
        self.assertEqual(current["week"][0]["status"], "ok")
        self.assertEqual(
            sum(block["minutes"] for block in current["week"][0]["free_blocks"]),
            current["week"][0]["free_minutes"],
        )
        self.assertTrue(current["ai_summary"])
        self.assertIn("重なる", current["ai_summary"])

    def test_event_view_has_ticket_refs_and_online_meeting(self):
        event = _event(
            "2026-11-11T09:30:00+09:00",
            "2026-11-11T10:00:00+09:00",
            "A案件 定例 REDMINE-10001",
            ticket_refs=["REDMINE-10001"],
            online_meeting={
                "provider": "teams",
                "url": "https://teams.microsoft.com/l/meetup-join/mock-a",
            },
        )
        current = schedule.build(
            self.config,
            {
                "status": "ok",
                "as_of": "2026-11-11T09:10:00+09:00",
                "events": [event],
            },
        )
        view = current["today"]["events"][0]
        self.assertEqual(view["ticket_refs"], ["REDMINE-10001"])
        self.assertEqual(
            view["online_meeting"],
            {
                "provider": "teams",
                "url": "https://teams.microsoft.com/l/meetup-join/mock-a",
            },
        )

    def test_private_event_view_drops_links_and_refs(self):
        event = _event(
            "2026-11-11T09:30:00+09:00",
            "2026-11-11T10:00:00+09:00",
            "A案件 定例 REDMINE-10001",
            private=True,
            ticket_refs=["REDMINE-10001"],
            online_meeting={
                "provider": "teams",
                "url": "https://teams.microsoft.com/l/meetup-join/mock-a",
            },
        )
        current = schedule.build(
            self.config,
            {
                "status": "ok",
                "as_of": "2026-11-11T09:10:00+09:00",
                "events": [event],
            },
        )
        view = current["today"]["events"][0]
        self.assertEqual(view["ticket_refs"], [])
        self.assertIsNone(view["online_meeting"])

    def _build(self, events: list[CalendarEvent]) -> dict:
        return schedule.build(
            self.config,
            {
                "status": "ok",
                "as_of": "2026-11-11T09:10:00+09:00",
                "events": events,
            },
        )

    def test_working_elsewhere_blocks_time_but_is_not_a_meeting(self):
        current = self._build(
            [
                _event("2026-11-11T09:00:00+09:00", "2026-11-11T10:00:00+09:00",
                       "顧客先で作業", show_as="working_elsewhere", location="顧客先"),
                _event("2026-11-11T10:00:00+09:00", "2026-11-11T11:00:00+09:00",
                       "A案件 定例"),
            ]
        )
        # 場所の予定も時間をふさぐ。空きは 11:00 以降だけになる。
        self.assertEqual(current["today"]["next_start"], "2026-11-11T10:00:00+09:00")
        today = current["today"]
        self.assertEqual(
            today["free_minutes"],
            sum(block["minutes"] for block in today["free_blocks"]),
        )
        self.assertFalse(
            any(
                block["start_at"] < "2026-11-11T11:00:00+09:00"
                and block["end_at"] > "2026-11-11T09:00:00+09:00"
                for block in today["free_blocks"]
            )
        )
        self.assertEqual(
            [event["show_as"] for event in today["events"]],
            ["working_elsewhere", "busy"],
        )

    def test_working_elsewhere_is_not_the_next_meeting(self):
        current = self._build(
            [
                _event("2026-11-11T09:30:00+09:00", "2026-11-11T10:30:00+09:00",
                       "顧客先で作業", show_as="working_elsewhere"),
            ]
        )
        self.assertIsNone(current["today"]["next_start"])

    def test_week_meetings_exclude_working_elsewhere(self):
        current = self._build(
            [
                _event("2026-11-11T09:00:00+09:00", "2026-11-11T10:00:00+09:00",
                       "顧客先で作業", show_as="working_elsewhere"),
                _event("2026-11-12T09:00:00+09:00", "2026-11-12T10:00:00+09:00",
                       "顧客先で作業", show_as="working_elsewhere"),
                _event("2026-11-12T10:00:00+09:00", "2026-11-12T11:00:00+09:00",
                       "A案件 定例"),
            ]
        )
        self.assertEqual(current["week"][0]["date"], "2026-11-12")
        self.assertEqual(current["week"][0]["meetings"], 1)

    def test_event_view_carries_show_as_and_categories(self):
        current = self._build(
            [
                _event("2026-11-11T09:30:00+09:00", "2026-11-11T10:30:00+09:00",
                       "A案件 定例", show_as="out_of_office", categories=["顧客", "社内"]),
            ]
        )
        view = current["today"]["events"][0]
        self.assertEqual(view["show_as"], "out_of_office")
        self.assertEqual(view["categories"], ["顧客", "社内"])

    def test_private_event_view_hides_show_as_and_categories(self):
        current = self._build(
            [
                _event("2026-11-11T09:30:00+09:00", "2026-11-11T10:30:00+09:00",
                       "A案件 定例", private=True, show_as="out_of_office",
                       categories=["顧客"]),
            ]
        )
        view = current["today"]["events"][0]
        self.assertEqual(view["show_as"], "busy")
        self.assertEqual(view["categories"], [])

    def test_ai_input_skips_working_elsewhere(self):
        current = self._build(
            [
                _event("2026-11-11T09:00:00+09:00", "2026-11-11T10:00:00+09:00",
                       "顧客先で作業", show_as="working_elsewhere"),
                _event("2026-11-11T10:00:00+09:00", "2026-11-11T11:00:00+09:00",
                       "A案件 定例"),
            ]
        )
        material = schedule.ai_input(current)
        self.assertEqual(material["count"], 1)
        self.assertEqual([event["subject"] for event in material["events"]], ["A案件 定例"])

    def test_event_view_has_local_action_when_ids_exist(self):
        event = _event(
            "2026-11-11T09:30:00+09:00",
            "2026-11-11T10:00:00+09:00",
            "A案件 定例",
            entry_id="ENTRY-SECRET",
            store_id="STORE-SECRET",
        )
        current = schedule.build(
            self.config,
            {
                "status": "ok",
                "as_of": "2026-11-11T09:10:00+09:00",
                "events": [event],
            },
        )
        view = current["today"]["events"][0]
        self.assertEqual(
            view["local_action"],
            {
                "kind": "open_event",
                "entry_id": "ENTRY-SECRET",
                "store_id": "STORE-SECRET",
            },
        )
        self.assertNotIn("entry_id", view)
        self.assertNotIn("store_id", view)

    def test_event_view_omits_local_action_without_ids(self):
        event = _event(
            "2026-11-11T09:30:00+09:00",
            "2026-11-11T10:00:00+09:00",
            "A案件 定例",
        )
        current = schedule.build(
            self.config,
            {
                "status": "ok",
                "as_of": "2026-11-11T09:10:00+09:00",
                "events": [event],
            },
        )
        view = current["today"]["events"][0]
        self.assertNotIn("local_action", view)

    def test_tentative_counts_when_enabled_on_normal_fixture(self):
        self.config["sources"]["outlook_calendar"]["count_tentative"] = True
        current = schedule.build(self.config, self._fixture_calendar())
        self.assertEqual(current["today"]["free_minutes"], 165)
        self.assertEqual(current["today"]["largest_gap_minutes"], 60)
        self.assertEqual(current["today"]["next_start"], "2026-11-11T09:30:00+09:00")

    def test_all_day_event_is_listed_but_not_taken_from_free(self):
        data = self._fixture_calendar()
        current = schedule.build(self.config, data)
        all_day = [e for e in data["events"] if e.all_day]
        self.assertEqual(len(all_day), 1)
        listed = [e for e in current["today"]["events"] if e["all_day"]]
        self.assertEqual(len(listed), 1)
        self.assertIsNotNone(listed[0]["start_at"])
        without = {**data, "events": [e for e in data["events"] if not e.all_day]}
        other = schedule.build(self.config, without)
        self.assertEqual(
            current["today"]["free_minutes"], other["today"]["free_minutes"]
        )
        self.assertEqual(
            current["today"]["largest_gap_minutes"],
            other["today"]["largest_gap_minutes"],
        )

    def test_empty_calendar_is_whole_workday(self):
        self.config["sources"]["outlook"]["dummy_fixture"] = str(
            ROOT / "fixtures" / "mock" / "calendar_empty.json"
        )
        current = schedule.build(self.config, self._fixture_calendar())
        self.assertEqual(current["status"], "empty")
        self.assertEqual(current["today"]["free_minutes"], 540)
        self.assertEqual(current["today"]["largest_gap_minutes"], 540)
        self.assertIsNone(current["today"]["next_start"])
        self.assertEqual(current["today"]["events"], [])

    def test_failed_without_previous_has_null_numbers(self):
        current = schedule.build(
            self.config,
            {"status": "failed", "error": "com_timeout", "as_of": None, "events": []},
        )
        self.assertEqual(current["status"], "failed")
        self.assertEqual(current["error"], "com_timeout")
        self.assertIsNone(current["today"]["free_minutes"])
        self.assertIsNone(current["today"]["largest_gap_minutes"])
        self.assertIsNone(current["today"]["next_start"])

    def test_failed_with_previous_keeps_as_of_and_numbers(self):
        data = self._fixture_calendar()
        current = schedule.build(
            self.config,
            {
                "status": "failed",
                "error": "com_timeout",
                "as_of": data["as_of"],
                "events": data["events"][1:],
            },
        )
        self.assertEqual(current["status"], "failed")
        self.assertEqual(current["as_of"], data["as_of"])
        self.assertEqual(current["today"]["free_minutes"], 240)
        self.assertEqual(len(current["today"]["events"]), 6)
        self.assertEqual(current["week"], [])

    def test_disabled_has_no_numbers(self):
        self.config["sources"]["outlook_calendar"]["enabled"] = False
        current = schedule.build(
            self.config,
            {"status": "disabled", "error": None, "as_of": None, "events": []},
        )
        self.assertEqual(current["status"], "disabled")
        self.assertFalse(current["enabled"])
        self.assertIsNone(current["today"]["free_minutes"])
        self.assertIsNone(current["error"])

    def test_tentative_is_excluded_by_default_and_private_is_busy(self):
        events = [
            _event(
                "2026-11-11T09:00:00+09:00",
                "2026-11-11T10:00:00+09:00",
                tentative=True,
            ),
            _event(
                "2026-11-11T10:00:00+09:00",
                "2026-11-11T11:00:00+09:00",
                private=True,
            ),
        ]
        current = schedule.build(
            self.config,
            {"status": "ok", "as_of": "2026-11-11T09:00:00+09:00", "events": events},
        )
        self.assertEqual(current["today"]["free_minutes"], 480)
        self.assertEqual(current["today"]["largest_gap_minutes"], 420)

        self.config["sources"]["outlook_calendar"]["count_tentative"] = True
        counted = schedule.build(
            self.config,
            {"status": "ok", "as_of": "2026-11-11T09:00:00+09:00", "events": events},
        )
        self.assertEqual(counted["today"]["free_minutes"], 420)
        self.assertEqual(counted["today"]["largest_gap_minutes"], 420)

    def test_min_block_ignores_shorter_gaps(self):
        events = [
            _event("2026-11-11T09:00:00+09:00", "2026-11-11T17:55:00+09:00")
        ]
        current = schedule.build(
            self.config,
            {"status": "ok", "as_of": "2026-11-11T09:00:00+09:00", "events": events},
        )
        # 17:55-18:00 の5分は空きに数えない。
        self.assertEqual(current["today"]["free_minutes"], 0)
        self.assertEqual(current["today"]["largest_gap_minutes"], 0)

        exactly = [
            _event("2026-11-11T09:00:00+09:00", "2026-11-11T17:50:00+09:00")
        ]
        other = schedule.build(
            self.config,
            {"status": "ok", "as_of": "2026-11-11T09:00:00+09:00", "events": exactly},
        )
        self.assertEqual(other["today"]["free_minutes"], 10)
        self.assertEqual(other["today"]["largest_gap_minutes"], 10)

    def test_private_event_hides_subject_and_location(self):
        events = [
            _event(
                "2026-11-11T09:00:00+09:00",
                "2026-11-11T10:00:00+09:00",
                subject="生の件名",
                private=True,
                location="会議室X",
            )
        ]
        current = schedule.build(
            self.config,
            {"status": "ok", "as_of": "2026-11-11T09:00:00+09:00", "events": events},
        )
        shown = current["today"]["events"][0]
        self.assertEqual(shown["subject"], "予定あり")
        self.assertIsNone(shown["location"])
        self.assertTrue(shown["private"])

    def test_next_start_skips_all_day_events(self):
        events = [
            _event(
                "2026-11-11T00:00:00+09:00",
                "2026-11-12T00:00:00+09:00",
                all_day=True,
            ),
            _event("2026-11-11T13:00:00+09:00", "2026-11-11T14:00:00+09:00"),
        ]
        current = schedule.build(
            self.config,
            {"status": "ok", "as_of": "2026-11-11T09:00:00+09:00", "events": events},
        )
        self.assertEqual(current["today"]["next_start"], "2026-11-11T13:00:00+09:00")

    def test_next_start_uses_confirmed_basis(self):
        events = [
            _event(
                "2026-11-11T09:00:00+09:00",
                "2026-11-11T10:00:00+09:00",
                tentative=True,
            ),
            _event("2026-11-11T13:00:00+09:00", "2026-11-11T14:00:00+09:00"),
        ]
        current = schedule.build(
            self.config,
            {"status": "ok", "as_of": "2026-11-11T09:00:00+09:00", "events": events},
        )
        self.assertEqual(current["today"]["next_start"], "2026-11-11T13:00:00+09:00")

        self.config["sources"]["outlook_calendar"]["count_tentative"] = True
        counted = schedule.build(
            self.config,
            {"status": "ok", "as_of": "2026-11-11T09:00:00+09:00", "events": events},
        )
        self.assertEqual(counted["today"]["next_start"], "2026-11-11T09:00:00+09:00")

    def test_events_on_other_days_are_not_today(self):
        events = [_event("2026-11-12T09:00:00+09:00", "2026-11-12T10:00:00+09:00")]
        current = schedule.build(
            self.config,
            {"status": "ok", "as_of": "2026-11-11T09:00:00+09:00", "events": events},
        )
        self.assertEqual(current["today"]["events"], [])
        self.assertEqual(current["today"]["free_minutes"], 540)


class EffortAndViewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # ローカルの site/config.json を読まない。テストは同梱の既定だけで回す。
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.config["sources"]["outlook"]["mode"] = "dummy"

    def tearDown(self):
        self.tmp.cleanup()

    def test_decorate_resolves_default_model(self):
        view = {"threads": [{"id": "a"}, {"id": "b", "effort_model": None}]}
        schedule.decorate(view, {"status": "disabled"}, self.config)
        for thread in view["threads"]:
            self.assertEqual(thread["effort_minutes"], 30)
            self.assertEqual(thread["effort_model"], "review")
            self.assertEqual(thread["effort_model_label"], "確認・判断")

    def test_decorate_resolves_valid_and_invalid_models(self):
        view = {
            "threads": [
                {"id": "a", "effort_model": "consult"},
                {"id": "b", "effort_model": "unknown-model"},
            ]
        }
        schedule.decorate(view, {"status": "disabled"}, self.config)
        self.assertEqual(view["threads"][0]["effort_minutes"], 60)
        self.assertEqual(view["threads"][0]["effort_model_label"], "相談・調整")
        self.assertEqual(view["threads"][1]["effort_minutes"], 30)
        self.assertEqual(view["threads"][1]["effort_model"], "review")

    def test_no_models_uses_default_minutes_without_label(self):
        self.config["workflow"].pop("effort_models", None)
        self.config["workflow"]["default_effort_minutes"] = 25
        view = {"threads": [{"id": "a", "effort_model": "consult"}]}
        schedule.decorate(view, {"status": "disabled"}, self.config)
        self.assertEqual(view["threads"][0]["effort_minutes"], 25)
        self.assertIsNone(view["threads"][0]["effort_model"])
        self.assertIsNone(view["threads"][0]["effort_model_label"])

    def test_unset_default_minutes_is_null_when_no_models(self):
        self.config["workflow"].pop("effort_models", None)
        self.config["workflow"]["default_effort_minutes"] = None
        view = {"threads": [{"id": "a"}]}
        schedule.decorate(view, {"status": "disabled"}, self.config)
        self.assertIsNone(view["threads"][0]["effort_minutes"])

    def test_build_view_has_schedule_and_effort(self):
        view = build_view(self.config, force_dummy=True, skip_ai=True, summaries=False)
        self.assertEqual(view["schema_version"], 20)
        self.assertEqual(view["schedule"]["status"], "disabled")
        self.assertEqual(view["default_effort_model"], "review")
        self.assertEqual(
            [model["id"] for model in view["effort_models"]],
            ["reply", "review", "consult", "admin"],
        )
        for thread in view["threads"]:
            self.assertEqual(thread["effort_minutes"], 30)
            self.assertEqual(thread["effort_model"], "review")
            self.assertEqual(thread["effort_model_label"], "確認・判断")
            self.assertEqual(thread["effort_source"], "default")

    def test_calendar_failure_still_shows_today_and_actions(self):
        self.config["sources"]["outlook_calendar"]["enabled"] = True
        with mock.patch.object(
            sources, "load_calendar", side_effect=sources.SourceError("com_timeout")
        ):
            view = build_view(self.config, force_dummy=True, skip_ai=True, summaries=False)
        self.assertEqual(view["schedule"]["status"], "failed")
        self.assertEqual(view["schedule"]["error"], "com_timeout")
        self.assertIsNone(view["schedule"]["today"]["free_minutes"])
        self.assertEqual(view["schedule"]["week"], [])
        self.assertTrue(view["threads"])
        self.assertTrue(view["actions"])
        self.assertTrue(view["brief"]["headline"])

    def test_calendar_failure_with_previous_keeps_as_of(self):
        self.config["sources"]["outlook_calendar"]["enabled"] = True
        first = build_view(self.config, force_dummy=True, skip_ai=True, summaries=False)
        self.assertEqual(first["schedule"]["status"], "ok")
        with mock.patch.object(
            sources, "load_calendar", side_effect=sources.SourceError("com_timeout")
        ):
            second = build_view(self.config, force_dummy=True, skip_ai=True, summaries=False)
        self.assertEqual(second["schedule"]["status"], "failed")
        self.assertEqual(second["schedule"]["as_of"], first["schedule"]["as_of"])
        self.assertEqual(second["schedule"]["week"], [])
        self.assertEqual(
            [e["start_at"] for e in second["schedule"]["today"]["events"]],
            [e["start_at"] for e in first["schedule"]["today"]["events"]],
        )
        self.assertEqual(
            second["schedule"]["today"]["free_minutes"],
            first["schedule"]["today"]["free_minutes"],
        )

    def test_ranking_does_not_change_with_calendar(self):
        off = build_view(self.config, force_dummy=True, skip_ai=True, summaries=False)
        self.config["sources"]["outlook_calendar"]["enabled"] = True
        on = build_view(self.config, force_dummy=True, skip_ai=True, summaries=False)
        self.assertEqual(
            [a["id"] for a in off["actions"]], [a["id"] for a in on["actions"]]
        )
        self.assertEqual(
            [a["rank"] for a in off["actions"]], [a["rank"] for a in on["actions"]]
        )


class WeekTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # ローカルの site/config.json を読まない。テストは同梱の既定だけで回す。
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.config["sources"]["outlook"]["mode"] = "dummy"
        # 予定表も dummy にする。config.example.json は auto なので、Windows では
        # Outlook の COM ワーカーへ進み、pywin32 がない環境で失敗する。
        self.config["sources"]["outlook_calendar"]["mode"] = "dummy"
        self.config["sources"]["outlook_calendar"]["enabled"] = True

    def tearDown(self):
        self.tmp.cleanup()

    def test_week_is_next_seven_days_and_counts_visible_due(self):
        data = calendar_cache.refresh(self.config)
        threads = [
            {"id": "a", "due": "2026-11-12"},
            {"id": "b", "due": "2026-11-12", "hidden": True},
            {"id": "c", "due": "2026-11-14"},
            {"id": "d", "due": None},
        ]
        current = schedule.build(self.config, data, threads=threads)
        self.assertEqual(
            [day["date"] for day in current["week"]],
            [
                "2026-11-12", "2026-11-13", "2026-11-14", "2026-11-15",
                "2026-11-16", "2026-11-17", "2026-11-18",
            ],
        )
        self.assertEqual([day["due"] for day in current["week"]], [1, 0, 1, 0, 0, 0, 0])
        self.assertEqual(
            [day["free_minutes"] for day in current["week"]],
            [300, 45, 240, 540, 180, 300, 420],
        )
        self.assertEqual([day["meetings"] for day in current["week"]], [2, 4, 1, 0, 3, 2, 1])
        self.assertEqual([len(day["events"]) for day in current["week"]], [2, 4, 1, 0, 3, 2, 1])
        for day in current["week"]:
            self.assertEqual(
                sum(block["minutes"] for block in day["free_blocks"]),
                day["free_minutes"],
            )
            self.assertEqual(
                day["largest_gap_minutes"],
                max([block["minutes"] for block in day["free_blocks"]] or [0]),
            )
        self.assertEqual(
            sum(block["minutes"] for block in current["today"]["free_blocks"]),
            current["today"]["free_minutes"],
        )

    def test_fixture_has_a_tight_day_from_thread_effort(self):
        data = json.loads(
            (ROOT / "fixtures" / "mock" / "normal.json").read_text(encoding="utf-8")
        )
        due = [
            t for t in data["threads"]
            if str(t.get("due") or "")[:10] == "2026-11-13"
        ]
        self.assertGreaterEqual(len(due), 1)
        effort = sum(
            int(t["effort_minutes"]) if isinstance(t.get("effort_minutes"), int) else 30
            for t in due
        )
        day = next(d for d in data["schedule"]["week"] if d["date"] == "2026-11-13")
        self.assertGreater(effort, day["free_minutes"])

    def test_week_uses_same_tentative_basis(self):
        events = [
            _event("2026-11-12T09:00:00+09:00", "2026-11-12T10:00:00+09:00"),
            _event(
                "2026-11-12T10:00:00+09:00",
                "2026-11-12T11:00:00+09:00",
                tentative=True,
            ),
        ]
        calendar = {"status": "ok", "as_of": "2026-11-11T09:00:00+09:00", "events": events}
        current = schedule.build(self.config, calendar)
        self.assertEqual(current["week"][0]["meetings"], 1)
        self.assertEqual(current["week"][0]["free_minutes"], 480)

        self.config["sources"]["outlook_calendar"]["count_tentative"] = True
        counted = schedule.build(self.config, calendar)
        self.assertEqual(counted["week"][0]["meetings"], 2)
        self.assertEqual(counted["week"][0]["free_minutes"], 420)

    def test_weekly_fallback_has_schedule_summary(self):
        current = schedule.build(self.config, calendar_cache.refresh(self.config))
        weekly = digest.build_weekly([], {"threads": 0, "new": 0}, schedule=current)
        summary = weekly["schedule"]
        self.assertEqual(summary["status"], "ok")
        self.assertIn("予定", summary["text"])
        self.assertGreater(summary["meetings"], 0)

    def test_fallback_summaries_show_cause_only(self):
        brief = digest.build_brief(
            [],
            {"threads": 0, "new": 0, "act": 0, "wait": 0, "read": 0},
            ai_available=False,
            fallback_cause="unavailable",
        )
        self.assertEqual(brief["status"], "fallback")
        self.assertEqual(brief["notice"], "AI を利用できないため、ルールで要約した。")
        self.assertEqual(brief["notice_cause"], "unavailable")
        self.assertEqual(brief["unknowns"], [])
        weekly = digest.build_weekly(
            [],
            {"threads": 0, "new": 0},
            ai_available=False,
            fallback_cause="disabled",
        )
        self.assertEqual(weekly["notice"], "AI を使わない設定です。")
        self.assertEqual(weekly["notice_cause"], "disabled")
        self.assertEqual(weekly["unknowns"], [])

    def test_failed_and_disabled_have_empty_week(self):
        failed = schedule.build(
            self.config,
            {"status": "failed", "error": "com_timeout", "as_of": None, "events": []},
        )
        self.assertEqual(failed["week"], [])
        self.config["sources"]["outlook_calendar"]["enabled"] = False
        disabled = schedule.build(self.config, {"status": "disabled", "events": []})
        self.assertEqual(disabled["week"], [])


class EffortModelTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # ローカルの site/config.json を読まない。テストは同梱の既定だけで回す。
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_ai_adopts_configured_model_only(self):
        client = SimpleNamespace(agreement=0, classified=0, confidence_total=0)
        thread = Thread(id="t1", subject="件名", excerpt="本文", category="act")
        _apply_classification(
            client,
            [{"id": "t1", "category": "act", "effort_model": "consult"}],
            [thread],
            self.config,
        )
        self.assertEqual(thread.effort_model, "consult")

        other = Thread(id="t2", subject="件名", excerpt="本文", category="act")
        _apply_classification(
            client,
            [{"id": "t2", "category": "act", "effort_model": "not-configured"}],
            [other],
            self.config,
        )
        self.assertIsNone(other.effort_model)

    def test_ai_null_uses_default_model_at_decorate(self):
        client = SimpleNamespace(agreement=0, classified=0, confidence_total=0)
        thread = Thread(id="t1", subject="件名", excerpt="本文", category="act")
        _apply_classification(
            client, [{"id": "t1", "category": "act", "effort_model": None}], [thread], self.config
        )
        self.assertIsNone(thread.effort_model)
        view = {"threads": [thread.to_view()]}
        schedule.decorate(view, {"status": "disabled"}, self.config)
        self.assertEqual(view["threads"][0]["effort_minutes"], 30)
        self.assertEqual(view["threads"][0]["effort_model"], "review")

    def test_classification_entry_and_cache_keep_effort_model(self):
        thread = Thread(
            id="t1", subject="件名", excerpt="本文", category="act", effort_model="consult"
        )
        entry = classification_entry(thread, config=self.config)
        self.assertEqual(entry["effort_model"], "consult")

        view = {
            "threads": [
                {
                    "id": "t1",
                    "subject": "件名",
                    "message_count": 0,
                    "excerpt": "本文",
                    "decided_by": "llm",
                    "category": "act",
                    "effort_model": "consult",
                }
            ],
            "meta": {
                "prompt_versions": {"classify": LLMClient(self.config).prompt_version("classify")},
                "classification_context": entry["context_fingerprint"],
            },
        }
        cache = load_classification_cache(view, self.config)
        self.assertEqual(cache["t1"]["effort_model"], "consult")
        restored = Thread(id="t1", subject="件名", excerpt="本文", category="act")
        self.assertEqual(apply_classification_cache([restored], cache, self.config), ["t1"])
        self.assertEqual(restored.effort_model, "consult")

    def test_classify_payload_has_effort_models(self):
        captured: dict = {}

        def chat_json(task, payload, max_tokens=0):
            captured.update(payload)
            return SimpleNamespace(
                ok=True,
                data={"threads": []},
                usage={},
                truncated=False,
            )

        client = SimpleNamespace(
            chat_json=chat_json,
            fallback=lambda reason: None,
            prompt_version=lambda task: "classify-v5",
        )
        thread = Thread(id="t1", subject="件名", excerpt="本文", category="act")
        _classify_batch(client, [thread], self.config, as_of="2026-11-11T09:00:00+09:00")
        self.assertEqual(
            [item["id"] for item in captured["effort_models"]],
            ["reply", "review", "consult", "admin"],
        )
        self.assertEqual(captured["default_effort_model"], "review")


class DailyScheduleInputTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # ローカルの site/config.json を読まない。テストは同梱の既定だけで回す。
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.config["sources"]["outlook"]["mode"] = "dummy"
        # 予定表も dummy にする。config.example.json は auto なので、Windows では
        # Outlook の COM ワーカーへ進み、pywin32 がない環境で失敗する。
        self.config["sources"]["outlook_calendar"]["mode"] = "dummy"
        self.config["sources"]["outlook_calendar"]["enabled"] = True

    def tearDown(self):
        self.tmp.cleanup()

    def _current(self) -> dict:
        data = calendar_cache.refresh(self.config)
        return schedule.build(self.config, data)

    def test_ai_input_has_subjects_count_and_free_only(self):
        payload = schedule.ai_input(self._current())
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["count"], 7)
        self.assertEqual(payload["free_minutes"], 240)
        text = json.dumps(payload, ensure_ascii=False)
        self.assertIn("予定あり", text)
        self.assertNotIn("location", text)
        self.assertNotIn("organizer", text)
        self.assertNotIn("主催", text)

    def test_ai_input_is_unavailable_when_failed(self):
        payload = schedule.ai_input(
            {"status": "failed", "today": {"events": [{"subject": "A"}]}}
        )
        self.assertEqual(payload, {"status": "unavailable"})

    def test_daily_brief_receives_schedule(self):
        client = LLMClient(self.config)
        self.assertTrue(client.prompt_version("daily").startswith("daily-v7+"))
        captured: dict = {}

        def fake_chat(task, payload, max_tokens=0):
            captured.update(payload)
            return SimpleNamespace(
                ok=True,
                data={
                    "headline": "A案件の返信を先に進める。",
                    "bullets": [],
                    "activity": [
                        {"text": "A案件の返信を進める", "thread_id": None, "evidence": None}
                    ],
                    "report": [],
                    "insights": [],
                    "work": {},
                    "unknowns": [],
                },
                usage={},
            )

        thread = Thread(id="mail:thread:001", subject="A案件 相談", excerpt="本文")
        with mock.patch.object(client, "enabled", return_value=True), mock.patch.object(
            client, "chat_json", side_effect=fake_chat
        ):
            result = daily_brief(
                client,
                [thread],
                {"threads": 1},
                self.config,
                schedule=schedule.ai_input(self._current()),
            )
        self.assertIsNotNone(result)
        self.assertIn("schedule", captured)
        self.assertEqual(captured["schedule"]["free_minutes"], 240)
        self.assertNotIn("location", json.dumps(captured["schedule"], ensure_ascii=False))

    def test_ai_week_input_has_counts_free_due_and_event_names(self):
        payload = schedule.ai_week_input(self._current())
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(len(payload["week"]), 7)
        self.assertEqual(
            set(payload["week"][0]), {"date", "meetings", "due", "free_minutes", "largest_gap_minutes", "events"}
        )
        self.assertEqual(
            set(payload["today"]),
            {"date", "count", "free_minutes", "largest_gap_minutes", "events"},
        )
        text = json.dumps(payload, ensure_ascii=False)
        self.assertNotIn("location", text)
        self.assertNotIn("organizer", text)
        self.assertNotIn("ticket_refs", text)
        self.assertNotIn("online_meeting", text)
        self.assertIn("予定あり", text)

    def test_ai_week_input_is_unavailable_when_failed(self):
        payload = schedule.ai_week_input({"status": "failed", "week": [{"date": "2026-11-26"}]})
        self.assertEqual(payload, {"status": "unavailable"})

    def test_weekly_brief_receives_schedule(self):
        client = LLMClient(self.config)
        self.assertTrue(client.prompt_version("weekly").startswith("weekly-v8+"))
        captured: dict = {}

        def fake_chat(task, payload, max_tokens=0):
            captured.update(payload)
            return SimpleNamespace(
                ok=True,
                data={
                    "headline": "A案件の停滞を先に解く。",
                    "bullets": [],
                    "activity": [
                        {"text": "A案件の返信を進める", "thread_id": None, "evidence": None}
                    ],
                    "report": [],
                    "insights": [],
                    "work": {},
                    "unknowns": [],
                },
                usage={},
            )

        thread = Thread(id="mail:thread:001", subject="A案件 相談", excerpt="本文")
        with mock.patch.object(client, "enabled", return_value=True), mock.patch.object(
            client, "chat_json", side_effect=fake_chat
        ):
            result = weekly_summary(
                client,
                [thread],
                {"threads": 1},
                self.config,
                schedule=schedule.ai_week_input(self._current()),
            )
        self.assertIsNotNone(result)
        self.assertIn("schedule", captured)
        self.assertEqual(len(captured["schedule"]["week"]), 7)
        self.assertNotIn("location", json.dumps(captured["schedule"], ensure_ascii=False))


class WeeklyScheduleCompareTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # ローカルの site/config.json を読まない。テストは同梱の既定だけで回す。
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.config["sources"]["outlook"]["mode"] = "dummy"
        # 予定表も dummy にする。config.example.json は auto なので、Windows では
        # Outlook の COM ワーカーへ進み、pywin32 がない環境で失敗する。
        self.config["sources"]["outlook_calendar"]["mode"] = "dummy"
        self.config["sources"]["outlook_calendar"]["enabled"] = True

    def tearDown(self):
        self.tmp.cleanup()

    def _captured_weekly_call(self, enabled: bool) -> dict:
        self.config["workflow"]["calendar_compare"] = enabled
        captured: dict = {}
        client = SimpleNamespace(
            enabled=lambda: True,
            model="test-model",
            stats=lambda: {},
            prompt_version=lambda task: f"{task}-v1",
        )

        def fake_weekly(*args, **kwargs):
            captured.update(kwargs)
            return None

        with mock.patch.object(build_module, "classify_threads", return_value={}), \
            mock.patch.object(
                build_module, "apply_classification_cache", return_value=[]
            ), \
            mock.patch.object(
                build_module, "_update_daily_digests", return_value=[]
            ), \
            mock.patch.object(build_module, "build_splits", return_value=[]), \
            mock.patch.object(
                build_module, "weekly_summary", side_effect=fake_weekly
            ):
            build_view(self.config, force_dummy=True, llm_client=client)
        return captured

    def test_calendar_compare_off_does_not_send_schedule(self):
        self.assertIsNone(self._captured_weekly_call(False).get("schedule"))

    def test_calendar_compare_on_sends_week_counts(self):
        payload = self._captured_weekly_call(True)["schedule"]
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(len(payload["week"]), 7)
        self.assertEqual(
            set(payload["week"][0]), {"date", "meetings", "due", "free_minutes", "largest_gap_minutes", "events"}
        )


class ScheduleUiContractTest(unittest.TestCase):
    def test_today_and_agenda_share_the_remaining_gaps(self):
        text = WEB_JS.read_text(encoding="utf-8")
        self.assertIn("add(pair, actionPanel(d, byId, remaining), agendaPanel(d, remaining))", text)
        self.assertIn("disclosure('schedule', 'calendar', '7日間の予定')", text)
        self.assertIn("panelHead('SCHEDULE', '今日の予定')", text)

    def test_four_states_have_fixed_wording(self):
        text = WEB_JS.read_text(encoding="utf-8")
        for phrase in (
            "予定は使っていません。期限だけで3手を出します。",
            "前回の予定を出しています（as of ",
            "前回の予定はありません。",
            "今日の予定はありません。空きは勤務時間の全体です。",
            "前回の次の予定 ",
            "前回の空き ",
            "今日の空き ",
            "次の予定 ",
            "（最長 ",
            "勤務時間は終わっています。",
            "これから予定",
            "工数はモデルの見積り。直した値はこの端末だけに保存します。予定は読むだけで、時間の割り当てはしません。",
        ):
            self.assertIn(phrase, text)

    def test_fit_is_computed_in_the_screen(self):
        text = WEB_JS.read_text(encoding="utf-8")
        self.assertIn("function fitOf", text)
        self.assertIn("effort <= gap", text)
        self.assertIn("'空きに入る'", text)
        self.assertIn("'空きに入らない'", text)
        self.assertIn("'空き ' + DASH", text)
        self.assertIn("見積り ' + duration", text)
        self.assertIn("'重複'", text)
        self.assertIn("'進行中'", text)
        self.assertIn("'? は未回答の予定です。' + tentativeNote(s)", text)
        self.assertIn("未回答の予定も空き時間から除きます。", text)
        self.assertIn("未回答の予定だけなら空きとして数えます。", text)
        self.assertIn("function remainingOf", text)
        self.assertIn("setInterval", text)
        self.assertNotIn('"fit"', text)

    def test_mock_failed_without_previous_does_not_say_zero(self):
        text = MOCK_JS.read_text(encoding="utf-8")
        self.assertIn(
            "'予定を取得できませんでした（' + show(s.error) + '）。前回の予定はありません。'",
            text,
        )
        self.assertIn("if (s.status !== 'failed') {", text)
        self.assertIn("'? は未回答の予定です。' + tentativeNote(s)", text)
        self.assertIn("function dueEffort", text)
        self.assertIn("setInterval", text)

    def test_state_icons_and_event_detail_are_present(self):
        text = WEB_JS.read_text(encoding="utf-8")
        for phrase in (
            "function labelledChip",
            "labelledChip('play', '進行中'",
            "labelledChip('layers', relation",
            "labelledChip('pin', '外出中'",
            "labelledChip('alert', '詰まり'",
            "icon('lock')",
            "function eventDetail",
            "aria-expanded",
            "aria-controls",
            "'Teams で開く'",
            "'関連メール '",
            "target = '_blank'",
            "rel = 'noopener noreferrer'",
            "function toggleEventDetail",
            "function prepareThread",
        ):
            self.assertIn(phrase, text)

    def test_card_overlap_chip_ignores_single_event_cluster(self):
        # 1件だけの塊は重なりではない。数は自分を除く。
        for path in (WEB_JS, MOCK_JS):
            text = path.read_text(encoding="utf-8")
            self.assertIn(
                "var overlap = count > 1 ? {",
                text,
                msg=str(path),
            )
            self.assertIn(
                "count: sched2DirectOverlapCount(cluster, item),",
                text,
                msg=str(path),
            )
            self.assertIn(
                "line.appendChild(sched2StatusChips(e, isLive, isPast, overlap, false));",
                text,
                msg=str(path),
            )
            self.assertNotIn(
                "line.appendChild(sched2StatusChips(e, isLive, isPast, count > 1 ? count : 0, false));",
                text,
                msg=str(path),
            )

    def test_card_jump_does_not_fall_back_to_mail(self):
        text = WEB_JS.read_text(encoding="utf-8")
        self.assertNotIn("if (!revealThread(thread.id))", text)
        self.assertIn("function cardJumpButton", text)
        self.assertIn("cardJumpButton(str(a.thread_id)", text)
        self.assertIn("if (!revealThread(str(threadId)))", text)
        self.assertIn("UI_STATE.pages[key] = Math.floor(index / size);", text)

    def test_card_jump_explains_when_card_is_unavailable(self):
        text = WEB_JS.read_text(encoding="utf-8")
        for phrase in (
            "function threadAvailability",
            "このメールは一覧にありません。一覧を更新してください。",
            "このメールは非表示です。HIDDEN で戻すとカードを開けます。",
            "このメールのカードを表示できません。",
            "function markControlDisabled",
            "aria-disabled",
            "var available = threadAvailability(str(t.id));",
        ):
            self.assertIn(phrase, text)
        css = WEB_CSS.read_text(encoding="utf-8")
        self.assertIn('.sb-icon-btn[aria-disabled="true"]', css)
        self.assertIn('.sb-sched-mail-jump[aria-disabled="true"]', css)
        mock = MOCK_JS.read_text(encoding="utf-8")
        for phrase in (
            "function threadAvailability",
            "function markJumpDisabled",
            "このメールは一覧にありません。一覧を更新してください。",
            "このメールは非表示です。HIDDEN で戻すとカードを開けます。",
        ):
            self.assertIn(phrase, mock)

    def test_today_labels_and_buttons_are_right_aligned(self):
        text = WEB_CSS.read_text(encoding="utf-8")
        self.assertIn(".sb-action-labels", text)
        self.assertIn("justify-content: flex-end;", text)
        self.assertIn("margin-left: auto;", text)
        self.assertIn(".sb-action-buttons", text)
        self.assertIn(".sb-action .sb-icon-btn { margin-left: 0; }", text)

    def test_css_has_schedule_and_fit_classes(self):
        text = WEB_CSS.read_text(encoding="utf-8")
        for name in (
            ".sb-sched-line",
            ".sb-sched-events",
            ".sb-sched-event.is-allday",
            ".sb-sched-body",
            ".sb-sched-detail",
            ".sb-sched-teams",
            ".sb-fit.is-in",
            ".sb-fit.is-out",
            ".sb-fit.is-unknown",
            ".sb-today-line",
            ".sb-action-labels",
        ):
            self.assertIn(name, text)

    def test_effort_editor_is_in_web_mock_and_api(self):
        web = WEB_JS.read_text(encoding="utf-8")
        app = (ROOT / "src" / "situation_board" / "web" / "app.js").read_text(encoding="utf-8")
        mock = MOCK_JS.read_text(encoding="utf-8")
        css = WEB_CSS.read_text(encoding="utf-8")
        mock_css = (ROOT / "mock" / "sb.css").read_text(encoding="utf-8")
        for phrase in (
            "function effortEditor",
            "工数を直す",
            "effort_source === 'manual'",
            "sb-effort-form",
        ):
            self.assertIn(phrase, web)
            self.assertIn(phrase, mock)
        self.assertIn("0.25〜8時間", web)
        self.assertIn("0.25〜8時間", mock)
        self.assertIn("window.SB_EFFORT = function", app)
        self.assertIn("post('/api/effort'", app)
        self.assertIn("/api/effort", app)
        self.assertIn(".sb-effort-form.is-open", css)
        self.assertIn(".sb-effort-form.is-open", mock_css)


if __name__ == "__main__":
    unittest.main()
