from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from unittest import mock
from pathlib import Path

from situation_board import config as config_module
from situation_board import llm_tasks
from situation_board import logging_util
from situation_board.models import Thread
from situation_board import server, settings, triage
from situation_board.categories import category_defs, normalize_categories


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = config_module.load_config()
        self.config["_meta"]["user_config_path"] = str(self.root / "site" / "config.json")
        self.config["_meta"]["root"] = str(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _payload(self):
        view = settings.settings_view(self.config)
        categories = [dict(item) for item in view["categories"]]
        categories.append(
            {"id": "custom-1", "label": "見積", "role": "act", "builtin": False}
        )
        models = [dict(item) for item in view["effort_models"]]
        for item in models:
            if item["id"] == "consult":
                item["minutes"] = 75
        return {
            "categories": categories,
            "workday": {"start": "08:30", "end": "17:30"},
            "effort_models": models,
            "connection": {
                "outlook": True,
                "calendar": False,
                "count_tentative": False,
                "port": 8765,
            },
        }

    def test_save_writes_only_settings_and_keeps_other_keys(self):
        path = Path(self.config["_meta"]["user_config_path"])
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps(
                {"ai": {"api_key": "dummy-key"}, "workflow": {"draft_enabled": True}},
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        result = settings.save_settings(self.config, self._payload())
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["ai"]["api_key"], "dummy-key")
        self.assertTrue(saved["workflow"]["draft_enabled"])
        self.assertEqual(saved["sources"]["outlook_calendar"]["workday"]["start"], "08:30")
        self.assertFalse(saved["sources"]["outlook_calendar"]["enabled"])
        self.assertEqual(saved["app"]["port"], 8765)
        self.assertEqual(
            [item["minutes"] for item in saved["workflow"]["effort_models"] if item["id"] == "consult"],
            [75],
        )
        self.assertEqual(result["workday"]["end"], "17:30")
        self.assertTrue(path.with_name("config.json.bak").is_file())

    def test_organize_view_and_save_display_mode(self):
        path = Path(self.config["_meta"]["user_config_path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        view = settings.settings_view(self.config)
        self.assertEqual(view["organize"]["display"], "compact")
        self.assertEqual(view["organize"]["interval"], 60)
        payload = self._payload()
        payload["organize"] = {
            "enabled": True,
            "days": 14,
            "interval": 120,
            "summary": 900,
            "diff": 180,
            "batch": 5,
            "display": "panel",
        }
        result = settings.save_settings(self.config, payload)
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["ai"]["organize_interval_seconds"], 120)
        self.assertEqual(saved["ai"]["organize_days"], 14)
        self.assertEqual(saved["app"]["auto_refresh_display"], "panel")
        self.assertEqual(saved["sources"]["outlook_calendar"]["workday"]["start"], "08:30")
        self.assertEqual(saved["app"]["port"], 8765)
        self.assertEqual(result["organize"]["display"], "panel")

        for key, value in (("interval", 3601), ("days", 0), ("batch", 51)):
            bad = dict(payload["organize"])
            bad[key] = value
            with self.assertRaises(ValueError):
                settings.validate_organize(bad)
        bad = dict(payload["organize"])
        bad["display"] = "big"
        with self.assertRaises(ValueError):
            settings.validate_organize(bad)

    def test_all_sections_save_together(self):
        path = Path(self.config["_meta"]["user_config_path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        view = settings.settings_view(self.config)
        payload = self._payload()
        payload["organize"] = {
            "enabled": True,
            "days": 10,
            "interval": 120,
            "summary": 900,
            "diff": 180,
            "batch": 5,
            "display": "panel",
        }
        payload["connection"] = {
            "outlook": False,
            "calendar": True,
            "count_tentative": True,
            "port": 8899,
        }
        payload["ai"] = dict(view["ai"])
        payload["ai"]["enabled"] = False
        payload["logging"] = {"retention_days": 14}
        result = settings.save_settings(self.config, payload)
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(result["workday"], {"start": "08:30", "end": "17:30"})
        self.assertEqual(saved["sources"]["outlook_calendar"]["workday"]["start"], "08:30")
        self.assertFalse(saved["sources"]["outlook"]["enabled"])
        self.assertTrue(saved["sources"]["outlook_calendar"]["enabled"])
        self.assertEqual(saved["app"]["port"], 8899)
        self.assertEqual(saved["app"]["auto_refresh_display"], "panel")
        self.assertEqual(saved["ai"]["organize_interval_seconds"], 120)
        self.assertFalse(saved["ai"]["enabled"])
        self.assertEqual(saved["logging"]["retention_days"], 14)
        self.assertIn("custom-1", [item["id"] for item in saved["workflow"]["categories"]])

    def test_builtin_label_and_role_cannot_change(self):
        payload = self._payload()
        payload["categories"][0]["label"] = "別名"
        with self.assertRaises(ValueError):
            settings.save_settings(self.config, payload)
        payload = self._payload()
        payload["categories"][0]["role"] = "read"
        with self.assertRaises(ValueError):
            settings.save_settings(self.config, payload)

    def test_builtin_cannot_be_deleted(self):
        payload = self._payload()
        payload["categories"] = [c for c in payload["categories"] if c["id"] != "wait"]
        with self.assertRaises(ValueError):
            settings.save_settings(self.config, payload)

    def test_duplicate_label_is_rejected(self):
        payload = self._payload()
        payload["categories"][-1]["label"] = "動く"
        with self.assertRaises(ValueError):
            settings.save_settings(self.config, payload)

    def test_workday_order_and_format_are_checked(self):
        payload = self._payload()
        payload["workday"] = {"start": "18:00", "end": "09:00"}
        with self.assertRaises(ValueError):
            settings.save_settings(self.config, payload)
        payload["workday"] = {"start": "9:00", "end": "18:00"}
        with self.assertRaises(ValueError):
            settings.save_settings(self.config, payload)

    def test_effort_minutes_range_is_checked(self):
        payload = self._payload()
        payload["effort_models"][0]["minutes"] = 0
        with self.assertRaises(ValueError):
            settings.save_settings(self.config, payload)
        payload = self._payload()
        payload["effort_models"][0]["minutes"] = 481
        with self.assertRaises(ValueError):
            settings.save_settings(self.config, payload)

    def test_new_custom_id_is_generated_when_missing(self):
        payload = self._payload()
        payload["categories"][-1]["id"] = ""
        result = settings.save_settings(self.config, payload)
        custom = [item for item in result["categories"] if item["label"] == "見積"]
        self.assertEqual(len(custom), 1)
        self.assertTrue(custom[0]["id"].startswith("custom-"))

    def test_category_limit_is_checked(self):
        payload = self._payload()
        base = payload["categories"]
        payload["categories"] = base + [
            {"id": f"custom-{i}", "label": f"分類{i}", "role": "read", "builtin": False}
            for i in range(2, 20)
        ]
        with self.assertRaises(ValueError):
            settings.save_settings(self.config, payload)


class SettingsViewStateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        base = json.loads((Path(__file__).resolve().parent.parent / "config" / "config.example.json").read_text(encoding="utf-8"))
        base["app"]["data_dir"] = str(self.root / "data")
        self.path = self.root / "config.json"
        self.path.write_text(json.dumps(base, ensure_ascii=False), encoding="utf-8")
        self.config = config_module.load_config(self.path)
        self.config["app"]["data_dir"] = str(self.root / "data")
        data = self.root / "data"
        data.mkdir(parents=True, exist_ok=True)
        (data / "calendar-cache.json").write_text(
            json.dumps(
                {
                    "version": 2,
                    "as_of": "2026-11-30T09:00:00+09:00",
                    "status": "empty",
                    "events": [],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    def tearDown(self):
        logging_util.close_logs()
        self.tmp.cleanup()

    def test_save_settings_reflects_workday_in_schedule_immediately(self):
        state = server.ViewState(self.config, force_dummy=True, skip_ai=True)
        payload = settings.settings_view(state.config)
        payload["workday"] = {"start": "07:30", "end": "16:45"}
        result = state.save_settings(payload)
        expected = {"start": "07:30", "end": "16:45"}
        self.assertEqual(result["view"]["schedule"]["workday"], expected)
        saved = json.loads((self.root / "data" / "view.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["schedule"]["workday"], expected)

    def test_save_settings_reloads_categories_without_restart(self):
        state = server.ViewState(self.config, force_dummy=True, skip_ai=True)
        payload = settings.settings_view(state.config)
        payload["categories"] = payload["categories"] + [
            {"id": "custom-1", "label": "見積", "role": "act", "builtin": False}
        ]
        for item in payload["effort_models"]:
            if item["id"] == "consult":
                item["minutes"] = 75
        result = state.save_settings(payload)
        self.assertTrue(result["refresh_started"])
        # 保存の応答と保存済み view の両方に、すぐ反映する。
        self.assertIn("custom-1", [item["id"] for item in result["view"]["categories"]])
        self.assertIn(
            75,
            [item["minutes"] for item in result["view"]["effort_models"] if item["id"] == "consult"],
        )
        saved = json.loads((self.root / "data" / "view.json").read_text(encoding="utf-8"))
        self.assertIn("custom-1", [item["id"] for item in saved["categories"]])
        self.assertIn(
            75,
            [item["minutes"] for item in saved["effort_models"] if item["id"] == "consult"],
        )
        config_saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertIn("custom-1", [item["id"] for item in config_saved["workflow"]["categories"]])
        self.assertTrue(self.path.with_name("config.json.bak").is_file())

    def test_save_settings_reports_port_restart(self):
        state = server.ViewState(self.config, force_dummy=True, skip_ai=True)
        payload = settings.settings_view(state.config)
        payload["connection"] = {
            "outlook": True,
            "calendar": False,
            "count_tentative": False,
            "port": 8899,
        }
        result = state.save_settings(payload)
        self.assertTrue(result["restart_required"])
        payload["connection"]["port"] = 8899
        result = state.save_settings(payload)
        self.assertFalse(result["restart_required"])

    def test_save_settings_returns_before_rebuild(self):
        state = server.ViewState(self.config, force_dummy=True, skip_ai=True)
        payload = settings.settings_view(state.config)
        started = threading.Event()
        release = threading.Event()

        def slow_build(*args, **kwargs):
            started.set()
            release.wait(3)
            return state.view

        try:
            with mock.patch.object(server, "build_view", side_effect=slow_build):
                before = time.monotonic()
                result = state.save_settings(payload)
                elapsed = time.monotonic() - before
                self.assertTrue(result["refresh_started"])
                self.assertTrue(started.wait(1))
                self.assertLess(elapsed, 1.0)
        finally:
            release.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if state.refresh_status()["status"] != "running":
                break
            time.sleep(0.05)
        self.assertNotEqual(state.refresh_status()["status"], "running")


class CategoryUseTest(unittest.TestCase):
    def test_custom_act_category_uses_role_for_today(self):
        view = {
            "as_of": "2026-11-25T09:00:00+09:00",
            "categories": [
                {"id": "act", "label": "動く", "role": "act", "builtin": True},
                {"id": "wait", "label": "待つ", "role": "wait", "builtin": True},
                {"id": "read", "label": "読む", "role": "read", "builtin": True},
                {"id": "unknown", "label": "不明", "role": "unknown", "builtin": True},
                {"id": "custom-1", "label": "見積", "role": "act", "builtin": False},
            ],
        }
        threads = [
            {
                "id": "t1",
                "category": "custom-1",
                "subject": "見積の依頼",
                "due": "2026-11-25",
                "elapsed_days": 3,
                "case_ids": [],
                "hidden": False,
            }
        ]
        actions = triage.build_actions(threads, [], view)
        self.assertEqual(len(actions), 1)
        self.assertEqual(actions[0]["category"], "custom-1")
        self.assertFalse(actions[0]["candidate"])

    def test_custom_category_is_kept_in_counts(self):
        threads = [{"category": "custom-1"}, {"category": "act"}]
        counts = triage._counts(threads, category_defs({
            "workflow": {"categories": [
                {"id": "act", "label": "動く", "role": "act", "builtin": True},
                {"id": "custom-1", "label": "見積", "role": "act", "builtin": False},
            ]}
        }))
        self.assertEqual(counts["custom-1"], 1)
        self.assertEqual(counts["act"], 1)


class CategoryAITest(unittest.TestCase):
    def setUp(self):
        self.config = config_module.load_config()
        self.config["workflow"]["categories"] = [
            {"id": "act", "label": "動く", "role": "act", "builtin": True},
            {"id": "wait", "label": "待つ", "role": "wait", "builtin": True},
            {"id": "read", "label": "読む", "role": "read", "builtin": True},
            {"id": "unknown", "label": "不明", "role": "unknown", "builtin": True},
            {"id": "custom-1", "label": "見積", "role": "act", "builtin": False},
        ]

    class Client:
        def __init__(self):
            self.agreement = 0
            self.classified = 0
            self.confidence_total = 0.0

    def test_ai_can_return_configured_custom_category(self):
        thread = Thread(id="t1", subject="見積の依頼", excerpt="見積をお願いします。")
        client = self.Client()
        applied = llm_tasks._apply_classification(
            client, [{"id": "t1", "category": "custom-1"}], [thread], self.config
        )
        self.assertEqual(applied, ["t1"])
        self.assertEqual(thread.category, "custom-1")

    def test_ai_cannot_return_category_not_in_config(self):
        thread = Thread(id="t1", subject="見積の依頼", excerpt="見積をお願いします。")
        client = self.Client()
        applied = llm_tasks._apply_classification(
            client, [{"id": "t1", "category": "not-configured"}], [thread], self.config
        )
        self.assertEqual(applied, [])


class CategoryModelTest(unittest.TestCase):
    def test_defaults_when_missing(self):
        self.assertEqual([item["id"] for item in category_defs({})], ["act", "wait", "read", "unknown"])

    def test_invalid_custom_entries_are_dropped(self):
        items = normalize_categories(
            [
                {"id": "act", "label": "動く", "role": "act", "builtin": True},
                {"id": "bad id", "label": "X", "role": "act"},
                {"id": "custom-1", "label": "見積", "role": "act"},
                {"id": "custom-2", "label": "重複", "role": "unknown"},
                {"id": "custom-2", "label": "重複2", "role": "unknown"},
            ]
        )
        self.assertEqual([item["id"] for item in items], ["act", "wait", "read", "unknown", "custom-1", "custom-2"])


if __name__ == "__main__":
    unittest.main()
