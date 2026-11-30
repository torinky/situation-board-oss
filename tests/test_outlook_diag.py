"""Outlook 診断ログのプライバシーと形式のテスト。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import outlook_diag, outlook_worker  # noqa: E402
from situation_board.models import Thread  # noqa: E402


class OutlookDiagTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = {"app": {"data_dir": self.tmp.name}, "logging": {"dir": str(Path(self.tmp.name) / "logs")}}

    def tearDown(self):
        self.tmp.cleanup()

    def test_salt_is_stable_and_changes_hash(self):
        salt1 = outlook_diag.get_salt(self.config)
        salt2 = outlook_diag.get_salt(self.config)
        self.assertEqual(salt1, salt2)
        self.assertEqual(outlook_diag.diag_hash(salt1, "same"), outlook_diag.diag_hash(salt1, "same"))
        self.assertNotEqual(outlook_diag.diag_hash(salt1, "same"), outlook_diag.diag_hash("other", "same"))

    def test_message_diag_does_not_contain_raw_content(self):
        raw = {
            "id": "mail:abc",
            "entry_id": "ENTRY-SECRET",
            "store_id": "STORE-SECRET",
            "conversation_id": "CONV-SECRET",
            "subject": "社外秘の件名",
            "sender_name": "山田 太郎",
            "sender_email": "taro@example.invalid",
            "to": ["a@example.invalid"],
            "cc": ["b@example.invalid"],
            "body": "-----Original Message-----\nFrom: 山田\n本文です。\n> 引用\n-- \n署名",
            "body_len": 80,
            "body_format": 1,
            "attachment_count": 2,
            "folder": "inbox",
            "is_from_me": False,
            "received_at": "2026-11-13T10:00:00+09:00",
        }
        diag = outlook_diag.message_diag(raw, outlook_diag.get_salt(self.config))
        text = json.dumps(diag, ensure_ascii=False)
        for secret in ("社外秘", "山田", "taro@", "ENTRY-SECRET", "STORE-SECRET", "本文です", "引用"):
            self.assertNotIn(secret, text)
        self.assertEqual(diag["subject_len"], len("社外秘の件名"))
        self.assertEqual(diag["to_count"], 1)
        self.assertEqual(diag["cc_count"], 1)
        self.assertEqual(diag["attachment_count"], 2)
        self.assertTrue(diag["has_original_message"])
        self.assertTrue(diag["has_from_header"])
        self.assertTrue(diag["has_gt_quote"])
        self.assertTrue(diag["has_signature"])
        self.assertTrue(diag["has_entry_id"])
        self.assertTrue(diag["has_store_id"])

    def test_thread_diag_counts_sources_and_latest(self):
        thread = Thread(id="t1", subject="件名", message_count=3)
        units = [
            {"id": "u1", "source": "message", "message_index": 2, "from_me": False, "action_needed": True},
            {"id": "u2", "source": "quote", "message_index": 0, "from_me": True, "action_needed": False},
        ]
        diag = outlook_diag.thread_diag(thread, units, outlook_diag.get_salt(self.config))
        self.assertEqual(diag["message_count"], 3)
        self.assertEqual(diag["unit_count"], 2)
        self.assertEqual(diag["source_counts"], {"message": 1, "quote": 1})
        self.assertTrue(diag["has_quote"])
        self.assertEqual(diag["action_count"], 1)
        self.assertEqual(diag["latest_message_index"], 2)

    def test_append_writes_jsonl(self):
        path = outlook_diag.append(self.config, "collect", {"message_count": 2})
        self.assertIsNotNone(path)
        record = json.loads(Path(path).read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(record["event"], "collect")
        self.assertEqual(record["message_count"], 2)


class ProbePrivacyTest(unittest.TestCase):
    def test_probe_does_not_return_inbox_name(self):
        class FakeCom:
            def CoUninitialize(self):
                return None

        class FakeInbox:
            Name = "極秘の受信トレイ"

        class FakeNamespace:
            def GetDefaultFolder(self, _id):
                return FakeInbox()

        class FakeApp:
            def GetNamespace(self, _name):
                return FakeNamespace()

        with mock.patch.object(outlook_worker, "_outlook", return_value=(FakeCom(), FakeApp())):
            result = outlook_worker._probe()
        self.assertTrue(result["ok"])
        self.assertNotIn("極秘", json.dumps(result, ensure_ascii=False))
        self.assertIn("文字", result["detail"])


class OutlookMessageIdTest(unittest.TestCase):
    class Parent:
        StoreID = "store-1"

    class Accessor:
        def __init__(self, value):
            self.value = value

        def GetProperty(self, _name):
            if isinstance(self.value, Exception):
                raise self.value
            return self.value

    def test_store_id_is_read_from_parent(self):
        item = type("Item", (), {"Parent": self.Parent(), "StoreID": ""})()
        self.assertEqual(outlook_worker._store_id(item), "store-1")

    def test_internet_id_is_read_from_property_accessor(self):
        item = type("Item", (), {"PropertyAccessor": self.Accessor("<mid@example.invalid>")})()
        self.assertEqual(outlook_worker._internet_message_id(item), "<mid@example.invalid>")

    def test_internet_id_falls_back_to_property(self):
        item = type(
            "Item",
            (),
            {"PropertyAccessor": self.Accessor(RuntimeError("missing")), "InternetMessageID": "fallback"},
        )()
        self.assertEqual(outlook_worker._internet_message_id(item), "fallback")

    def test_internet_message_id_is_stable_across_entry_id_changes(self):
        first, first_hash = outlook_worker._message_id("mid-1", "store", "entry-1")
        second, second_hash = outlook_worker._message_id("mid-1", "store", "entry-2")
        self.assertEqual(first, second)
        self.assertEqual(first_hash, second_hash)
        self.assertIsNotNone(first_hash)

    def test_fallback_uses_store_and_entry(self):
        first, first_hash = outlook_worker._message_id("", "store", "entry-1")
        second, second_hash = outlook_worker._message_id("", "store", "entry-2")
        self.assertNotEqual(first, second)
        self.assertIsNone(first_hash)
        self.assertIsNone(second_hash)


class OutlookTaskDueTest(unittest.TestCase):
    class Item:
        IsMarkedAsTask = False
        TaskDueDate = None

    def test_flag_without_date_has_no_due(self):
        self.assertIsNone(outlook_worker._task_due(self.Item()))

    def test_flag_due_is_read_as_date(self):
        item = self.Item()
        item.IsMarkedAsTask = True
        item.TaskDueDate = datetime(2026, 11, 20, 15, 30)
        self.assertEqual(outlook_worker._task_due(item), "2026-11-20")

    def test_empty_outlook_date_is_not_due(self):
        item = self.Item()
        item.IsMarkedAsTask = True
        item.TaskDueDate = datetime(4501, 1, 1)
        self.assertIsNone(outlook_worker._task_due(item))
        item.TaskDueDate = None
        self.assertIsNone(outlook_worker._task_due(item))

    def test_string_date_is_accepted(self):
        item = self.Item()
        item.IsMarkedAsTask = True
        item.TaskDueDate = "2026/11/20 00:00"
        self.assertEqual(outlook_worker._task_due(item), "2026-11-20")

    def test_completed_flag_is_not_a_due(self):
        item = self.Item()
        item.IsMarkedAsTask = True
        item.TaskDueDate = datetime(2026, 11, 20)
        item.TaskCompletedDate = datetime(2026, 11, 19)
        self.assertIsNone(outlook_worker._task_due(item))


class OutlookRecipientTest(unittest.TestCase):
    class Accessor:
        def __init__(self, value):
            self.value = value

        def GetProperty(self, _name):
            return self.value

    class Recipient:
        def __init__(self, address, kind, name=""):
            self.Type = kind
            self.Name = name
            self.PropertyAccessor = OutlookRecipientTest.Accessor(address)
            self.AddressEntry = None

    class Recipients:
        def __init__(self, values):
            self.values = values
            self.Count = len(values)

        def Item(self, index):
            return self.values[index - 1]

    def test_to_and_cc_are_read_from_recipients(self):
        item = type(
            "Item",
            (),
            {
                "Recipients": self.Recipients(
                    [
                        self.Recipient("member@example.invalid", 1, "Team Member"),
                        self.Recipient("observer@example.invalid", 2),
                    ]
                )
            },
        )()
        self.assertEqual(
            outlook_worker._recipients_from_item(item),
            (["Team Member <member@example.invalid>"], ["observer@example.invalid"]),
        )

    def test_recipient_failure_returns_none(self):
        item = type("Item", (), {})()
        self.assertIsNone(outlook_worker._recipients_from_item(item))


class OutlookSensitivityTest(unittest.TestCase):
    class Item:
        Sensitivity = 0

    def test_private_and_confidential_are_excluded(self):
        item = self.Item()
        item.Sensitivity = 2
        self.assertTrue(outlook_worker._excluded_sensitivity(item, {2, 3}))
        item.Sensitivity = 3
        self.assertTrue(outlook_worker._excluded_sensitivity(item, {2, 3}))

    def test_normal_is_not_excluded(self):
        item = self.Item()
        item.Sensitivity = 0
        self.assertFalse(outlook_worker._excluded_sensitivity(item, {2, 3}))


class OutlookCalendarTest(unittest.TestCase):
    class Item:
        def __init__(self, **values):
            self.Class = 26
            self.MeetingStatus = 0
            self.BusyStatus = 2
            self.Sensitivity = 0
            self.AllDayEvent = False
            self.GlobalAppointmentID = values.get("key", "key")
            self.EntryID = "entry"
            self.Subject = values.get("subject", "A案件 定例")
            self.Location = values.get("location", "会議室A")
            self.Body = values.get("body", "")
            self.Start = values.get("start", datetime(2026, 11, 11, 9, 30))
            self.End = values.get("end", datetime(2026, 11, 11, 11, 0))
            for name, value in values.items():
                setattr(self, name, value)

    class Items:
        def __init__(self, items):
            self.items = items
            self.index = -1
            self.IncludeRecurrences = False

        def Sort(self, _field):
            return None

        def Restrict(self, _query):
            return self

        def GetFirst(self):
            self.index = 0
            return self.items[0] if self.items else None

        def GetNext(self):
            self.index += 1
            return self.items[self.index] if self.index < len(self.items) else None

    class Folder:
        def __init__(self, items):
            self.Items = items

    class Namespace:
        def __init__(self, folder):
            self.folder = folder

        def GetDefaultFolder(self, _index):
            return self.folder

    class App:
        def __init__(self, namespace):
            self.namespace = namespace

        def GetNamespace(self, _name):
            return self.namespace

    def _run(self, items):
        folder = self.Folder(self.Items(items))
        app = self.App(self.Namespace(folder))
        with mock.patch.object(outlook_worker, "_outlook", return_value=(None, app)):
            return outlook_worker._calendar({"days_ahead": 7, "max_items": 10})

    def test_free_and_cancelled_events_are_skipped(self):
        result = self._run(
            [
                self.Item(key="busy"),
                self.Item(key="free", BusyStatus=0),
                self.Item(key="cancelled", MeetingStatus=5),
            ]
        )
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["events"]), 1)
        self.assertEqual(result["events"][0]["subject"], "A案件 定例")

    def test_private_event_hides_subject_and_location(self):
        result = self._run([self.Item(key="private", Sensitivity=2, BusyStatus=1)])
        event = result["events"][0]
        self.assertTrue(event["private"])
        self.assertTrue(event["tentative"])
        self.assertIsNone(event["location"])
        self.assertEqual(event["subject"], "予定あり")
        self.assertEqual(result["private_count"], 1)
        self.assertEqual(result["tentative_count"], 1)

    def test_teams_url_and_ticket_refs_are_extracted(self):
        result = self._run(
            [
                self.Item(
                    key="linked",
                    subject="A案件 定例 REDMINE-10001",
                    body="参加: https://teams.microsoft.com/l/meetup-join/mock-a?context=x",
                )
            ]
        )
        event = result["events"][0]
        self.assertEqual(event["ticket_refs"], ["REDMINE-10001"])
        self.assertEqual(
            event["online_meeting"],
            {
                "provider": "teams",
                "url": "https://teams.microsoft.com/l/meetup-join/mock-a?context=x",
            },
        )
        self.assertEqual(result["teams_url_count"], 1)

    def test_private_event_does_not_return_teams_url_or_refs(self):
        result = self._run(
            [
                self.Item(
                    key="linked-private",
                    Sensitivity=2,
                    subject="A案件 定例 REDMINE-10001",
                    body="https://teams.microsoft.com/l/meetup-join/mock-a",
                )
            ]
        )
        event = result["events"][0]
        self.assertEqual(event["ticket_refs"], [])
        self.assertIsNone(event["online_meeting"])
        self.assertEqual(result["teams_url_count"], 0)

    def test_event_id_is_hashed_and_stable(self):
        first = self._run([self.Item(key="same")])["events"][0]["id"]
        second = self._run([self.Item(key="same")])["events"][0]["id"]
        self.assertEqual(first, second)
        self.assertEqual(len(first), 16)
        self.assertNotIn("same", first)

    def test_all_day_and_location_counts(self):
        result = self._run([self.Item(key="all", AllDayEvent=True), self.Item(key="plain")])
        self.assertEqual(result["all_day_count"], 1)
        self.assertEqual(result["with_location_count"], 2)



if __name__ == "__main__":
    unittest.main()
