from __future__ import annotations

import json
import re
import tempfile
import threading
import time
import unittest
from unittest import mock
from pathlib import Path

from situation_board import config as config_module
from situation_board import llm_tasks
from situation_board import logging_util
from situation_board.models import MailLoadResult, MailMessage, Thread
from situation_board import server, settings, triage
from situation_board.categories import category_defs, normalize_categories

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "config" / "config.example.json"


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        # 同梱の既定だけを読む。開発機の site/config.json を混ぜない。
        self.config = config_module.load_config(EXAMPLE, root=ROOT)
        self.config["_meta"]["user_config_path"] = str(self.root / "site" / "config.json")
        self.config["_meta"]["root"] = str(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_config_comes_from_bundled_example(self):
        """開発機の site/config.json を読むと、結果が環境で変わる。"""
        self.assertTrue(self.config["_meta"]["explicit_config"])
        self.assertEqual(Path(self.config["_meta"]["config_path"]), EXAMPLE)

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

    def test_settings_view_reports_missing_default_keys(self):
        (self.root / "config").mkdir()
        (self.root / "config" / "config.example.json").write_text(
            json.dumps({"app": {"port": 8765, "bind": "127.0.0.1"}}),
            encoding="utf-8",
        )
        path = Path(self.config["_meta"]["user_config_path"])
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"app": {"port": 9000}}), encoding="utf-8")
        view = settings.settings_view(self.config)
        self.assertEqual(view["missing_keys"], ["app.bind"])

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

    def _identity(self, **overrides):
        value = {
            "me": {"addresses": ["me@example.invalid"], "names": ["自分"]},
            "team": {"addresses": ["member@example.invalid"], "names": ["部下B"]},
            "internal": {
                "addresses": ["internal.example.invalid"],
                "names": ["社内"],
            },
            "customer": {
                "addresses": ["customer.example.invalid"],
                "names": ["顧客A"],
            },
            "partner": {"addresses": [], "names": []},
        }
        for group, item in overrides.items():
            value[group] = item
        return value

    def test_identity_view_defaults_match_mode_to_domain(self):
        self.config["identity"].pop("internal_match_mode", None)
        self.config["identity"].pop("customer_match_mode", None)
        self.config["identity"].pop("partner_match_mode", None)
        view = settings.settings_view(self.config)
        for group in ("internal", "customer", "partner"):
            self.assertEqual(view["identity"][group]["match_mode"], "domain")
        self.assertNotIn("match_mode", view["identity"]["me"])
        self.assertNotIn("match_mode", view["identity"]["team"])

    def test_identity_saves_email_mode_and_reads_it_back(self):
        path = Path(self.config["_meta"]["user_config_path"])
        payload = self._payload()
        payload["identity"] = self._identity(
            customer={
                "match_mode": "email",
                "addresses": ["person@customer.example.invalid"],
                "names": ["顧客A"],
            }
        )
        result = settings.save_settings(self.config, payload)
        self.assertEqual(result["identity"]["customer"]["match_mode"], "email")
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["identity"]["customer_match_mode"], "email")
        self.assertEqual(saved["identity"]["customer_values"], ["person@customer.example.invalid"])
        self.assertEqual(saved["identity"]["internal_match_mode"], "domain")
        self.assertEqual(saved["identity"]["partner_match_mode"], "domain")

    def test_identity_save_removes_old_storage_keys(self):
        path = Path(self.config["_meta"]["user_config_path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "identity": {
                        "internal_domain": "old.example.invalid",
                        "internal_domains": ["old.example.invalid"],
                        "customer_domains": ["old.example.invalid"],
                        "partner_domains": ["old.example.invalid"],
                    }
                }
            ),
            encoding="utf-8",
        )
        payload = self._payload()
        payload["identity"] = self._identity()
        settings.save_settings(self.config, payload)
        saved = json.loads(path.read_text(encoding="utf-8"))
        identity = saved["identity"]
        self.assertIn("internal_values", identity)
        self.assertIn("customer_values", identity)
        self.assertIn("partner_values", identity)
        for old in ("internal_domain", "internal_domains", "customer_domains", "partner_domains"):
            self.assertNotIn(old, identity)

    def test_identity_missing_match_mode_defaults_to_domain(self):
        payload = self._payload()
        payload["identity"] = self._identity()
        result = settings.save_settings(self.config, payload)
        self.assertEqual(result["identity"]["internal"]["match_mode"], "domain")
        self.assertEqual(result["identity"]["customer"]["match_mode"], "domain")

    def test_identity_email_mode_rejects_domain_values(self):
        with self.assertRaisesRegex(ValueError, "identity_email_mode_invalid"):
            settings.validate_identity(
                self._identity(
                    customer={
                        "match_mode": "email",
                        "addresses": ["customer.example.invalid"],
                        "names": ["顧客A"],
                    }
                )
            )

    def test_identity_domain_mode_rejects_email_values(self):
        with self.assertRaisesRegex(ValueError, "identity_domain"):
            settings.validate_identity(
                self._identity(
                    customer={
                        "match_mode": "domain",
                        "addresses": ["person@customer.example.invalid"],
                        "names": ["顧客A"],
                    }
                )
            )

    def test_identity_duplicate_values_are_rejected_per_mode(self):
        with self.assertRaisesRegex(ValueError, "identity_email_mode_duplicate"):
            settings.validate_identity(
                self._identity(
                    customer={
                        "match_mode": "email",
                        "addresses": [
                            "person@customer.example.invalid",
                            "person@customer.example.invalid",
                        ],
                        "names": ["顧客A", "顧客B"],
                    }
                )
            )
        with self.assertRaisesRegex(ValueError, "identity_domain_duplicate"):
            settings.validate_identity(
                self._identity(
                    customer={
                        "match_mode": "domain",
                        "addresses": ["customer.example.invalid", "customer.example.invalid"],
                        "names": ["顧客A", "顧客B"],
                    }
                )
            )

    def test_identity_rejects_unknown_match_mode(self):
        with self.assertRaisesRegex(ValueError, "identity_match_mode"):
            settings.validate_identity(
                self._identity(
                    customer={
                        "match_mode": "suffix",
                        "addresses": ["customer.example.invalid"],
                        "names": ["顧客A"],
                    }
                )
            )

    def test_identity_uses_mode_neutral_values_and_ignores_old_keys(self):
        domain = settings.validate_identity(
            self._identity(
                internal={
                    "match_mode": "domain",
                    "addresses": ["internal.example.invalid"],
                    "names": ["社内"],
                }
            )
        )
        self.assertEqual(domain["internal_values"], ["internal.example.invalid"])
        self.assertNotIn("internal_domain", domain)
        self.assertNotIn("internal_domains", domain)
        email = settings.validate_identity(
            self._identity(
                internal={
                    "match_mode": "email",
                    "addresses": ["person@internal.example.invalid"],
                    "names": ["社内"],
                }
            )
        )
        self.assertEqual(email["internal_values"], ["person@internal.example.invalid"])
        self.config["identity"]["customer_domains"] = ["legacy.example.invalid"]
        self.config["identity"]["customer_values"] = []
        self.config["identity"]["customer_names"] = ["顧客A"]
        view = settings.settings_view(self.config)
        self.assertEqual(view["identity"]["customer"]["addresses"], ["legacy.example.invalid"])

    def test_legacy_identity_domains_are_migrated_on_load(self):
        path = self.root / "legacy.json"
        path.write_text(
            json.dumps(
                {
                    "identity": {
                        "internal_domains": ["old-internal.example.invalid"],
                        "customer_domains": ["old-customer.example.invalid"],
                        "partner_domains": ["old-partner.example.invalid"],
                        "internal_names": ["社内"],
                        "customer_names": ["顧客A"],
                        "partner_names": ["パートナーA"],
                    }
                }
            ),
            encoding="utf-8",
        )
        loaded = config_module.load_config(
            path, root=Path(__file__).resolve().parents[1]
        )
        self.assertEqual(
            loaded["identity"]["internal_values"], ["old-internal.example.invalid"]
        )
        self.assertEqual(
            loaded["identity"]["customer_values"], ["old-customer.example.invalid"]
        )
        self.assertEqual(
            loaded["identity"]["partner_values"], ["old-partner.example.invalid"]
        )

    def test_identity_view_keeps_address_and_label_on_the_same_row(self):
        self.config["identity"]["customer_values"] = [
            "customer-a.example.invalid",
            "customer-b.example.invalid",
        ]
        self.config["identity"]["customer_names"] = ["顧客A"]
        view = settings.settings_view(self.config)
        self.assertEqual(
            view["identity"]["customer"]["addresses"],
            ["customer-a.example.invalid", "customer-b.example.invalid"],
        )
        self.assertEqual(view["identity"]["customer"]["names"], ["顧客A", ""])

    def test_identity_save_keeps_all_keys_and_migrates_legacy_domains(self):
        path = Path(self.config["_meta"]["user_config_path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        existing = {
            "identity": {
                "me_emails": ["me@example.invalid"],
                "me_names": ["自分"],
                "team_emails": ["member@example.invalid"],
                "team_names": ["部下B"],
                "internal_names": ["社内"],
                "customer_names": ["顧客A"],
                "partner_names": ["パートナーA"],
                "customer_domains": ["old-customer.example.invalid"],
            }
        }
        path.write_text(json.dumps(existing, ensure_ascii=False), encoding="utf-8")
        self.config["identity"].update(existing["identity"])
        view = settings.settings_view(self.config)
        payload = self._payload()
        payload["identity"] = {
            group: {
                "addresses": list(view["identity"][group]["addresses"]),
                "names": list(view["identity"][group]["names"]),
            }
            for group in ("me", "team", "internal", "customer", "partner")
        }
        for group in ("internal", "customer", "partner"):
            payload["identity"][group]["match_mode"] = "domain"
        settings.save_settings(self.config, payload)
        saved = json.loads(path.read_text(encoding="utf-8"))["identity"]
        self.assertEqual(
            saved["customer_values"], ["old-customer.example.invalid"]
        )
        self.assertNotIn("customer_domains", saved)
        for key in (
            "me_emails",
            "me_names",
            "team_emails",
            "team_names",
            "internal_values",
            "internal_names",
            "customer_values",
            "customer_names",
            "partner_values",
            "partner_names",
        ):
            self.assertIn(key, saved)
        diagnostics = settings.identity_diagnostics(self.config)
        self.assertEqual(diagnostics["legacy_present"], 0)
        self.assertGreaterEqual(diagnostics["keys_present"], 10)

    def test_identity_save_without_identity_payload_keeps_saved_keys(self):
        path = Path(self.config["_meta"]["user_config_path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        existing = {
            "identity": {
                "me_emails": ["me@example.invalid"],
                "me_names": ["自分"],
                "team_emails": ["member@example.invalid"],
                "team_names": ["部下B"],
                "internal_values": ["internal.example.invalid"],
                "internal_names": ["社内"],
                "customer_values": [],
                "customer_names": ["顧客A"],
                "partner_values": [],
                "partner_names": ["パートナーA"],
            }
        }
        path.write_text(json.dumps(existing, ensure_ascii=False), encoding="utf-8")
        settings.save_settings(self.config, self._payload())
        saved = json.loads(path.read_text(encoding="utf-8"))["identity"]
        self.assertEqual(saved, existing["identity"])


class SettingsViewStateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.states: list[server.ViewState] = []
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
        for state in reversed(self.states):
            state.stop_background()
        logging_util.close_logs()
        self.tmp.cleanup()

    def _state(self) -> server.ViewState:
        state = server.ViewState(self.config, force_dummy=True, skip_ai=True)
        self.states.append(state)
        return state

    def _mail_result(self) -> MailLoadResult:
        as_of = "2026-12-05T09:00:00+09:00"
        return MailLoadResult(
            messages=[
                MailMessage(
                    id="m1",
                    subject="見積の依頼",
                    sender_name="外部の人",
                    sender_email="person@customer.test",
                    received_at=as_of,
                    conversation_id="mail:thread:900",
                    body="見積をお願いします。",
                ),
                MailMessage(
                    id="m2",
                    subject="進捗の確認",
                    sender_name="別の人",
                    sender_email="other@vendor.test",
                    received_at=as_of,
                    conversation_id="mail:thread:901",
                    body="進捗を教えてください。",
                ),
                MailMessage(
                    id="m3",
                    subject="完了した連絡",
                    sender_name="三人目",
                    sender_email="third@vendor.test",
                    received_at=as_of,
                    conversation_id="mail:thread:902",
                    body="完了しました。",
                ),
            ],
            as_of=as_of,
            period_start="2026-11-28T00:00:00+09:00",
            period_end=as_of,
            source_status="go",
            is_dummy=False,
        )

    def test_save_settings_reflects_workday_in_schedule_immediately(self):
        state = self._state()
        payload = settings.settings_view(state.config)
        payload["workday"] = {"start": "07:30", "end": "16:45"}
        result = state.save_settings(payload)
        expected = {"start": "07:30", "end": "16:45"}
        self.assertEqual(result["view"]["schedule"]["workday"], expected)
        saved = json.loads((self.root / "data" / "view.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["schedule"]["workday"], expected)

    def test_save_settings_reloads_categories_without_restart(self):
        state = self._state()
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

    def test_save_settings_updates_default_effort_model(self):
        state = self._state()
        payload = settings.settings_view(state.config)
        payload["default_effort_model"] = "consult"
        result = state.save_settings(payload)
        self.assertEqual(result["settings"]["default_effort_model"], "consult")
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(saved["workflow"]["default_effort_model"], "consult")

    def test_save_settings_rejects_unknown_default_effort_model(self):
        state = self._state()
        payload = settings.settings_view(state.config)
        payload["default_effort_model"] = "unknown"
        with self.assertRaises(ValueError):
            state.save_settings(payload)

    def test_save_settings_round_trips_email_match_mode(self):
        state = self._state()
        payload = settings.settings_view(state.config)
        payload["identity"]["customer"] = {
            "match_mode": "email",
            "addresses": ["person@customer.example.invalid"],
            "names": ["顧客A"],
        }
        result = state.save_settings(payload)
        self.assertEqual(result["settings"]["identity"]["customer"]["match_mode"], "email")
        self.assertEqual(
            state.config["identity"]["customer_values"],
            ["person@customer.example.invalid"],
        )
        self.assertEqual(state.config["identity"]["customer_match_mode"], "email")
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(saved["identity"]["customer_match_mode"], "email")

    def test_save_settings_logs_classification_impact_without_values(self):
        state = self._state()
        payload = settings.settings_view(state.config)
        payload["identity"]["customer"] = {
            "match_mode": "email",
            "addresses": ["person@customer.example.invalid"],
            "names": ["顧客A"],
        }
        with (
            mock.patch.object(server.ViewState, "start_refresh", return_value=0),
            mock.patch.object(server.ViewState, "start_organizer", return_value=True),
        ):
            state.save_settings(payload)
        events_path = logging_util.logs_dir(state.config) / "events.jsonl"
        events = [
            json.loads(line)
            for line in events_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        event = next(item for item in reversed(events) if item.get("event") == "settings_apply")
        self.assertTrue(event["classification_changed"])
        self.assertIn(event["summary_refresh"], {"started", "unavailable", "not_needed"})
        self.assertEqual(event["match_modes"], {"domain": 2, "email": 1})
        self.assertIn("applied", event)
        self.assertIn("reason", event)
        for key in (
            "identity_keys_before",
            "identity_legacy_before",
            "identity_keys_after",
            "identity_legacy_after",
        ):
            self.assertIsInstance(event[key], int)
        self.assertIsInstance(event["identity_migrated"], bool)
        text = json.dumps(event, ensure_ascii=False)
        for value in ("person@customer.example.invalid", "customer.example.invalid", "顧客A"):
            self.assertNotIn(value, text)
        classify = next(item for item in reversed(events) if item.get("event") == "classify")
        for key in (
            "team_emails_count",
            "team_names_count",
            "classified_team",
            "classified_total",
            "sender_smtp_resolved",
            "sender_smtp_total",
        ):
            self.assertIsInstance(classify[key], int)
        self.assertIsInstance(classify["source"], dict)
        classify_text = json.dumps(classify, ensure_ascii=False)
        for value in ("person@customer.example.invalid", "customer.example.invalid", "顧客A"):
            self.assertNotIn(value, classify_text)

    def test_save_settings_logs_folder_counts_without_paths(self):
        state = self._state()
        payload = settings.settings_view(state.config)
        payload["connection"]["folder_paths"] = ["受信トレイ/顧客A"]
        payload["connection"]["folder_setup_done"] = True
        with (
            mock.patch.object(server.ViewState, "start_refresh", return_value=0),
            mock.patch.object(server.ViewState, "start_organizer", return_value=True),
        ):
            state.save_settings(payload)
        events_path = logging_util.logs_dir(state.config) / "events.jsonl"
        events = [
            json.loads(line)
            for line in events_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        event = next(item for item in reversed(events) if item.get("event") == "settings")
        self.assertEqual(event["folder_mode"], "selected")
        self.assertEqual(event["folder_path_count"], 1)
        self.assertIs(event["folder_setup_done"], True)
        text = json.dumps(event, ensure_ascii=False)
        self.assertNotIn("受信トレイ", text)

    def test_summary_event_records_status_without_text(self):
        state = self._state()
        state._log_summary_event(
            {
                "brief": {"status": "fallback", "notice_cause": "unavailable"},
                "weekly": {"status": "ok", "notice_cause": None},
                "meta": {"metrics": {"ai": {"fallback_reasons": ["truncated", "timeout"]}}},
            }
        )
        events_path = logging_util.logs_dir(state.config) / "events.jsonl"
        events = [
            json.loads(line)
            for line in events_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        event = next(item for item in reversed(events) if item.get("event") == "summary")
        self.assertEqual(event["status"], "partial")
        self.assertEqual(event["brief_status"], "fallback")
        self.assertEqual(event["weekly_status"], "ok")
        self.assertEqual(event["notice_cause"], "unavailable")
        self.assertTrue(event["ai_available"])
        self.assertEqual(event["fallback_reasons"], ["truncated", "timeout"])
        self.assertNotIn("headline", json.dumps(event, ensure_ascii=False))

    def test_save_settings_applies_counterpart_from_last_mail_snapshot(self):
        state = self._state()
        state.last_mail_result = self._mail_result()
        triage.set_thread_status(state.config, "mail:thread:902", "done")
        triage.set_thread_effort(state.config, "mail:thread:901", minutes=75)
        payload = settings.settings_view(state.config)
        payload["identity"]["customer"] = {
            "match_mode": "email",
            "addresses": ["person@customer.test"],
            "names": ["顧客A"],
        }
        with (
            mock.patch("situation_board.server.LLMClient.enabled", return_value=False),
            mock.patch.object(server.ViewState, "start_refresh", return_value=1) as start_refresh,
            mock.patch.object(server.ViewState, "start_organizer", return_value=True),
            mock.patch("situation_board.build.load_mail") as load_mail,
            mock.patch("situation_board.build.mail_cache.update") as cache_update,
            mock.patch("situation_board.build.calendar_cache.refresh") as calendar_refresh,
            mock.patch("situation_board.build.classify_threads") as classify_threads,
            mock.patch("situation_board.build.LLMClient.chat_json") as chat_json,
        ):
            result = state.save_settings(payload)
            load_mail.assert_not_called()
            cache_update.assert_not_called()
            calendar_refresh.assert_not_called()
            classify_threads.assert_not_called()
            chat_json.assert_not_called()
            start_refresh.assert_called_once()
            self.assertFalse(start_refresh.call_args.kwargs["summaries"])
        self.assertTrue(result["applied_immediately"])
        self.assertIsNone(result["apply_reason"])
        self.assertEqual(result["summary_refresh"], "unavailable")
        threads = {item["id"]: item for item in result["view"]["threads"]}
        self.assertEqual(threads["mail:thread:900"]["counterpart"], "customer")
        self.assertEqual(threads["mail:thread:901"]["counterpart"], "external")
        self.assertEqual(threads["mail:thread:901"]["effort_minutes"], 75)
        self.assertIn(
            "mail:thread:902",
            [item["id"] for item in result["view"]["hidden"]["threads"]],
        )

    def test_save_settings_keeps_previous_ai_summaries_when_ai_available(self):
        state = self._state()
        state.last_mail_result = self._mail_result()
        state.view["brief"] = {
            "status": "ok",
            "headline": "前回のAI要約",
            "bullets": ["AIの要点"],
            "activity": [],
            "report": [],
            "insights": [],
            "overview": {
                "activity": None,
                "report": None,
                "insights": None,
                "work": {"done": None, "received": None, "doing": None, "blocked": None},
            },
        }
        state.view["weekly"] = dict(state.view["brief"], headline="前回の週次AI要約")
        state.view["range_summaries"] = {"1": {"brief": {"headline": "AIの範囲要約"}}}
        state.view["report_lines"] = [{"text": "前回のAI報告"}]
        payload = settings.settings_view(state.config)
        payload["identity"]["customer"] = {
            "match_mode": "email",
            "addresses": ["person@customer.test"],
            "names": ["顧客A"],
        }
        with (
            mock.patch("situation_board.server.LLMClient.enabled", return_value=True),
            mock.patch.object(server.ViewState, "start_refresh", return_value=1) as start_refresh,
            mock.patch.object(server.ViewState, "start_organizer", return_value=True),
            mock.patch("situation_board.build.load_mail") as load_mail,
            mock.patch("situation_board.build.classify_threads") as classify_threads,
            mock.patch("situation_board.build.LLMClient.chat_json") as chat_json,
        ):
            result = state.save_settings(payload)
            load_mail.assert_not_called()
            classify_threads.assert_not_called()
            chat_json.assert_not_called()
            start_refresh.assert_called_once()
            self.assertTrue(start_refresh.call_args.kwargs["summaries"])
            self.assertTrue(start_refresh.call_args.kwargs["preserve_summaries_on_failure"])
        self.assertTrue(result["applied_immediately"])
        self.assertEqual(result["summary_refresh"], "started")
        threads = {item["id"]: item for item in result["view"]["threads"]}
        self.assertEqual(threads["mail:thread:900"]["counterpart"], "customer")
        self.assertEqual(result["view"]["brief"]["headline"], "前回のAI要約")
        self.assertEqual(result["view"]["brief"]["bullets"], ["AIの要点"])
        self.assertEqual(result["view"]["weekly"]["headline"], "前回の週次AI要約")
        self.assertEqual(result["view"]["range_summaries"], {"1": {"brief": {"headline": "AIの範囲要約"}}})
        self.assertEqual(result["view"]["report_lines"], [{"text": "前回のAI報告"}])

    def test_save_settings_uses_ai_less_summary_when_ai_unavailable(self):
        state = self._state()
        state.last_mail_result = self._mail_result()
        state.view["brief"] = {
            "status": "ok",
            "headline": "前回のAI要約",
            "bullets": ["AIの要点"],
        }
        state.view["weekly"] = dict(state.view["brief"], headline="前回の週次AI要約")
        payload = settings.settings_view(state.config)
        payload["identity"]["customer"] = {
            "match_mode": "email",
            "addresses": ["person@customer.test"],
            "names": ["顧客A"],
        }
        with (
            mock.patch("situation_board.server.LLMClient.enabled", return_value=False),
            mock.patch.object(server.ViewState, "start_refresh", return_value=1) as start_refresh,
            mock.patch.object(server.ViewState, "start_organizer", return_value=True),
            mock.patch("situation_board.build.load_mail") as load_mail,
            mock.patch("situation_board.build.LLMClient.chat_json") as chat_json,
        ):
            result = state.save_settings(payload)
            load_mail.assert_not_called()
            chat_json.assert_not_called()
            start_refresh.assert_called_once()
            self.assertFalse(start_refresh.call_args.kwargs["summaries"])
            self.assertFalse(start_refresh.call_args.kwargs["preserve_summaries_on_failure"])
        self.assertTrue(result["applied_immediately"])
        self.assertEqual(result["summary_refresh"], "unavailable")
        threads = {item["id"]: item for item in result["view"]["threads"]}
        self.assertEqual(threads["mail:thread:900"]["counterpart"], "customer")
        self.assertNotEqual(result["view"]["brief"]["headline"], "前回のAI要約")
        self.assertEqual(result["view"]["brief"]["status"], "fallback")
        self.assertNotEqual(result["view"]["weekly"]["headline"], "前回の週次AI要約")

    def test_save_settings_does_not_refresh_summaries_without_classification_change(self):
        state = self._state()
        state.last_mail_result = self._mail_result()
        state.view["brief"] = {"status": "ok", "headline": "前回のAI要約", "bullets": ["AIの要点"]}
        state.view["weekly"] = dict(state.view["brief"], headline="前回の週次AI要約")
        payload = settings.settings_view(state.config)
        payload["workday"] = {"start": "07:30", "end": "16:45"}
        with (
            mock.patch("situation_board.server.LLMClient.enabled", return_value=True),
            mock.patch.object(server.ViewState, "start_refresh", return_value=1) as start_refresh,
            mock.patch.object(server.ViewState, "start_organizer", return_value=True),
        ):
            result = state.save_settings(payload)
            start_refresh.assert_called_once()
            self.assertFalse(start_refresh.call_args.kwargs["summaries"])
        self.assertTrue(result["applied_immediately"])
        self.assertEqual(result["summary_refresh"], "not_needed")
        self.assertEqual(result["view"]["brief"]["headline"], "前回のAI要約")
        self.assertEqual(result["view"]["weekly"]["headline"], "前回の週次AI要約")

    def test_flag_setting_uses_snapshot_without_mail_rebuild_or_refresh(self):
        state = self._state()
        state.last_mail_result = self._mail_result()
        state.view.update(threads=[], as_of=state.last_mail_result.as_of)
        payload = settings.settings_view(state.config)
        payload["connection"]["flag_sync"] = "explicit"
        with (mock.patch.object(state, "_rebuild_from_mail_snapshot") as rebuild,
              mock.patch.object(state, "start_refresh") as refresh,
              mock.patch.object(state, "start_organizer") as organize):
            result = state.save_settings(payload)
        self.assertTrue(result["applied_immediately"])
        self.assertFalse(result["refresh_started"])
        self.assertEqual(result["settings"]["connection"]["flag_sync"], "explicit")
        rebuild.assert_not_called()
        refresh.assert_not_called()
        organize.assert_not_called()

    def test_flag_completion_does_not_take_the_background_build_lock(self):
        state = self._state()
        state.force_dummy = False
        state.last_mail_result = self._mail_result()
        with (mock.patch.object(state, "_build_guard", side_effect=AssertionError("build lock")),
              mock.patch.object(server.flag_sync, "complete_many", return_value=[{"status":"ok"}]) as run):
            _, result = state.change_flag({"action":"complete_batch", "items":[{"key":"mail-unit","version":"1"}]}, 7)
        self.assertEqual(result, ["ok"])
        self.assertIs(run.call_args.args[3], state.view)
        self.assertIs(run.call_args.args[4], state.last_mail_result.messages)

    def test_save_settings_without_snapshot_reports_not_applied(self):
        state = self._state()
        state.last_mail_result = None
        payload = settings.settings_view(state.config)
        result = state.save_settings(payload)
        self.assertFalse(result["applied_immediately"])
        self.assertEqual(result["apply_reason"], "no_mail_snapshot")
        self.assertTrue(result["refresh_started"])

    def test_save_settings_falls_back_when_rebuild_fails(self):
        state = self._state()
        state.last_mail_result = self._mail_result()
        state.view["settings_sentinel"] = "keep"
        payload = settings.settings_view(state.config)
        payload["workday"] = {"start": "07:30", "end": "16:45"}

        def fail(*args, **kwargs):
            raise RuntimeError("boom")

        with (
            mock.patch.object(server, "build_view", side_effect=fail),
            mock.patch.object(server.ViewState, "start_refresh", return_value=1) as start_refresh,
            mock.patch.object(server.ViewState, "start_organizer", return_value=True),
        ):
            result = state.save_settings(payload)
        self.assertFalse(result["applied_immediately"])
        self.assertEqual(result["apply_reason"], "rebuild_failed")
        self.assertEqual(state.view.get("settings_sentinel"), "keep")
        start_refresh.assert_called_once()

    def test_save_settings_reports_port_restart(self):
        state = self._state()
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

    def test_save_settings_returns_before_background_refresh(self):
        state = self._state()
        # 断面が無いときは同期の作り直しをせず、従来どおり裏の更新を待たない。
        state.last_mail_result = None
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
                self.assertFalse(result["applied_immediately"])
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
        counts = triage.thread_counts(threads, category_defs({
            "workflow": {"categories": [
                {"id": "act", "label": "動く", "role": "act", "builtin": True},
                {"id": "custom-1", "label": "見積", "role": "act", "builtin": False},
            ]}
        }))
        self.assertEqual(counts["custom-1"], 1)
        self.assertEqual(counts["act"], 1)


class TestConfigIsolationTest(unittest.TestCase):
    def test_tests_do_not_load_ambient_site_config(self):
        """引数なしで設定を読むと、開発機の site/config.json が混ざる。"""
        pattern = re.compile(r"load_config\(\)")
        offenders = sorted(
            path.name
            for path in Path(__file__).parent.glob("test_*.py")
            if pattern.search(path.read_text(encoding="utf-8"))
        )
        self.assertEqual(offenders, [])


class CategoryAITest(unittest.TestCase):
    def setUp(self):
        self.config = config_module.load_config(EXAMPLE, root=ROOT)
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


class FolderSelectionSettingsTest(unittest.TestCase):
    def test_selected_folder_paths_are_saved(self):
        result = settings.validate_connection(
            {
                "outlook": True,
                "calendar": False,
                "count_tentative": False,
                "port": 8765,
                "folder_paths": ["Inbox/CustomerA", "Sent"],
                "folder_setup_done": True,
            }
        )
        outlook = result["sources"]["outlook"]
        self.assertEqual(outlook["folder_paths"], ["Inbox/CustomerA", "Sent"])
        self.assertTrue(outlook["folder_setup_done"])

    def test_folder_paths_reject_control_characters(self):
        with self.assertRaises(ValueError):
            settings.validate_connection(
                {
                    "outlook": True,
                    "calendar": False,
                    "count_tentative": False,
                    "port": 8765,
                    "folder_paths": ["bad\npath"],
                }
            )


if __name__ == "__main__":
    unittest.main()
