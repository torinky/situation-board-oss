"""予定キャッシュの保存と、失敗時に前回を残すことのテスト。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import calendar_cache, schedule, sources  # noqa: E402
from situation_board.build import build_view  # noqa: E402
from situation_board.config import load_config  # noqa: E402
from situation_board.models import CalendarEvent, CalendarLoadResult  # noqa: E402


class CalendarCacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.config["sources"]["outlook"]["mode"] = "dummy"
        self.config["sources"]["outlook_calendar"] = {
            "enabled": True,
            "days_ahead": 7,
            "max_items": 200,
            "retention_days": 30,
            "workday": {"start": "09:00", "end": "18:00"},
        }

    def tearDown(self):
        self.tmp.cleanup()

    def test_refresh_reads_dummy_and_saves_without_private_details(self):
        with mock.patch.object(calendar_cache, "_read", wraps=calendar_cache._read) as read:
            data = calendar_cache.refresh(self.config)
        read.assert_not_called()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(len(data["events"]), 20)
        private = [e for e in data["events"] if e.private]
        self.assertEqual(len(private), 1)
        self.assertEqual(private[0].subject, "予定あり")
        self.assertIsNone(private[0].location)
        self.assertTrue(calendar_cache.cache_path(self.config).exists())
        again = calendar_cache.load(self.config)
        self.assertEqual(data, again)
        self.assertEqual(len(again["events"]), 20)
        self.assertEqual(again["as_of"], data["as_of"])

    def test_worker_show_as_and_categories_reach_schedule_and_cache(self):
        self.config["sources"]["outlook_calendar"]["mode"] = "live"
        response = {
            "ok": True,
            "as_of": "2026-11-11T09:10:00+09:00",
            "events": [
                {"id": "a", "start_at": "2026-11-11T09:30:00+09:00", "end_at": "2026-11-11T10:00:00+09:00",
                 "show_as": "working_elsewhere", "categories": ["A", "A", "B"]},
                {"id": "b", "start_at": "2026-11-11T11:00:00+09:00", "end_at": "2026-11-11T12:00:00+09:00",
                 "private": True, "categories": ["C"]},
            ],
        }
        with (
            mock.patch.object(sources, "is_windows", return_value=True),
            mock.patch.object(sources, "_run_worker", return_value=(0, json.dumps(response), "")),
        ):
            data = calendar_cache.refresh(self.config)
        self.assertEqual(data, calendar_cache.load(self.config))
        self.assertEqual(data["events"][0].categories, ["A", "B"])
        self.assertEqual(data["events"][1].categories, [])
        today = schedule.build(self.config, data)["today"]
        self.assertEqual(today["events"][0]["show_as"], "working_elsewhere")
        self.assertEqual(today["next_start"], "2026-11-11T11:00:00+09:00")

    def test_show_as_and_categories_survive_the_cache(self):
        event = CalendarEvent(
            id="x",
            start_at="2026-11-11T09:00:00+09:00",
            end_at="2026-11-11T10:00:00+09:00",
            subject="顧客先で作業",
            show_as="working_elsewhere",
            categories=["顧客", "社内"],
        )
        raw = calendar_cache._event_dict(event)
        again = calendar_cache._event_from(raw)
        assert again is not None
        self.assertEqual(again.show_as, "working_elsewhere")
        self.assertEqual(again.categories, ["顧客", "社内"])

    def test_old_cache_entry_without_show_as_reads_as_busy(self):
        raw = {
            "id": "x",
            "start_at": "2026-11-11T09:00:00+09:00",
            "end_at": "2026-11-11T10:00:00+09:00",
            "subject": "A案件 定例",
        }
        again = calendar_cache._event_from(raw)
        assert again is not None
        self.assertEqual(again.show_as, "busy")
        self.assertEqual(again.categories, [])

    def test_private_cache_entry_drops_categories(self):
        event = CalendarEvent(
            id="x",
            start_at="2026-11-11T09:00:00+09:00",
            end_at="2026-11-11T10:00:00+09:00",
            subject="予定あり",
            private=True,
            categories=["顧客"],
        )
        raw = calendar_cache._event_dict(event)
        self.assertEqual(raw["categories"], [])
        again = calendar_cache._event_from(raw)
        assert again is not None
        self.assertEqual(again.categories, [])

    def test_build_refreshes_calendar_when_enabled(self):
        view = build_view(self.config, force_dummy=True, skip_ai=True, summaries=False)
        self.assertEqual(view["counts"]["threads"], 30)
        data = calendar_cache.load(self.config)
        self.assertEqual(len(data["events"]), 20)
        self.assertEqual(data["status"], "ok")

    def test_empty_calendar_is_reported_as_empty(self):
        self.config["sources"]["outlook"]["dummy_fixture"] = str(
            ROOT / "fixtures" / "mock" / "calendar_empty.json"
        )
        data = calendar_cache.refresh(self.config)
        self.assertEqual(data["status"], "empty")
        self.assertEqual(data["events"], [])

    def test_failure_keeps_previous_snapshot(self):
        first = calendar_cache.refresh(self.config)
        self.assertEqual(first["status"], "ok")
        with (
            mock.patch.object(sources, "load_calendar", side_effect=sources.SourceError("com_timeout")),
            mock.patch.object(calendar_cache, "_read", wraps=calendar_cache._read) as read,
        ):
            data = calendar_cache.refresh(self.config)
        read.assert_called_once()
        self.assertEqual(data["status"], "failed")
        self.assertEqual(data["error"], "com_timeout")
        self.assertTrue(data["stale"])
        self.assertEqual(len(data["events"]), 20)
        self.assertEqual(data["as_of"], first["as_of"])

    def test_failed_save_uses_last_persisted_snapshot(self):
        first = calendar_cache.refresh(self.config)
        empty = CalendarLoadResult(events=[], as_of="2026-11-12T12:00:00+09:00")
        with (
            mock.patch.object(sources, "load_calendar", return_value=empty),
            mock.patch.object(calendar_cache, "_write", side_effect=OSError),
        ):
            self.assertEqual(calendar_cache.refresh(self.config), first)

    def test_disabled_does_not_read_or_save(self):
        self.config["sources"]["outlook_calendar"]["enabled"] = False
        with mock.patch.object(calendar_cache, "_read") as read:
            data = calendar_cache.refresh(self.config)
        read.assert_not_called()
        self.assertEqual(data["status"], "disabled")
        self.assertFalse(calendar_cache.cache_path(self.config).exists())

    def test_teams_url_and_ticket_refs_round_trip(self):
        result = CalendarLoadResult(
            events=[
                CalendarEvent(
                    id="ev-1",
                    start_at="2026-11-11T09:00:00+09:00",
                    end_at="2026-11-11T09:30:00+09:00",
                    subject="A案件 定例 REDMINE-10001",
                    ticket_refs=["REDMINE-10001"],
                    online_meeting={
                        "provider": "teams",
                        "url": "https://teams.microsoft.com/l/meetup-join/mock-a",
                    },
                )
            ],
            as_of="2026-11-11T09:10:00+09:00",
        )
        calendar_cache.save(self.config, result)
        data = calendar_cache.load(self.config)
        event = data["events"][0]
        self.assertEqual(event.ticket_refs, ["REDMINE-10001"])
        self.assertEqual(
            event.online_meeting,
            {
                "provider": "teams",
                "url": "https://teams.microsoft.com/l/meetup-join/mock-a",
            },
        )

    def test_private_event_cache_has_no_links_or_refs(self):
        result = CalendarLoadResult(
            events=[
                CalendarEvent(
                    id="ev-private",
                    start_at="2026-11-11T09:00:00+09:00",
                    end_at="2026-11-11T09:30:00+09:00",
                    subject="予定あり",
                    private=True,
                    ticket_refs=["REDMINE-10001"],
                    online_meeting={
                        "provider": "teams",
                        "url": "https://teams.microsoft.com/l/meetup-join/mock-a",
                    },
                )
            ],
            as_of="2026-11-11T09:10:00+09:00",
        )
        calendar_cache.save(self.config, result)
        data = calendar_cache.load(self.config)
        event = data["events"][0]
        self.assertEqual(event.ticket_refs, [])
        self.assertIsNone(event.online_meeting)

    def test_event_ids_round_trip(self):
        result = CalendarLoadResult(
            events=[
                CalendarEvent(
                    id="ev-open",
                    start_at="2026-11-11T09:00:00+09:00",
                    end_at="2026-11-11T09:30:00+09:00",
                    subject="A案件 定例",
                    entry_id="ENTRY-SECRET",
                    store_id="STORE-SECRET",
                )
            ],
            as_of="2026-11-11T09:10:00+09:00",
        )
        calendar_cache.save(self.config, result)
        data = calendar_cache.load(self.config)
        event = data["events"][0]
        self.assertEqual(event.entry_id, "ENTRY-SECRET")
        self.assertEqual(event.store_id, "STORE-SECRET")
        self.assertEqual(event.id, "ev-open")

    def test_old_cache_without_links_reads_as_null(self):
        path = calendar_cache.cache_path(self.config)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            '{"version":3,"as_of":"2026-11-11T09:10:00+09:00","events":'
            '[{"id":"old","start_at":"2026-11-11T09:00:00+09:00",'
            '"subject":"古い","private":false}]}',
            encoding="utf-8",
        )
        data = calendar_cache.load(self.config)
        event = data["events"][0]
        self.assertEqual(event.ticket_refs, [])
        self.assertIsNone(event.online_meeting)
        self.assertIsNone(event.entry_id)
        self.assertIsNone(event.store_id)

    def test_old_cache_version_is_ignored(self):
        path = calendar_cache.cache_path(self.config)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            '{"version":2,"as_of":"2026-11-11T09:10:00+09:00","events":'
            '[{"id":"old","start_at":"2026-11-11T09:00:00+09:00",'
            '"subject":"古い","private":false}]}',
            encoding="utf-8",
        )
        data = calendar_cache.load(self.config)
        self.assertEqual(data["events"], [])
        self.assertEqual(data["status"], "na")

    def test_duplicate_events_are_collapsed(self):
        result = CalendarLoadResult(
            events=[
                CalendarEvent(id="same", start_at="2026-11-11T09:00:00+09:00", end_at=None, subject="A"),
                CalendarEvent(id="same", start_at="2026-11-11T09:00:00+09:00", end_at=None, subject="A"),
            ],
            as_of="2026-11-11T09:10:00+09:00",
        )
        data = calendar_cache.save(self.config, result)
        self.assertEqual(len(data["events"]), 1)

    def test_retention_drops_old_events(self):
        result = CalendarLoadResult(
            events=[
                CalendarEvent(id="old", start_at="2026-01-01T09:00:00+09:00", end_at=None, subject="古い"),
                CalendarEvent(id="new", start_at="2026-11-11T09:00:00+09:00", end_at=None, subject="新しい"),
            ],
            as_of="2026-11-11T09:10:00+09:00",
        )
        data = calendar_cache.save(self.config, result)
        self.assertEqual([e["id"] for e in data["events"]], ["new"])


if __name__ == "__main__":
    unittest.main()
