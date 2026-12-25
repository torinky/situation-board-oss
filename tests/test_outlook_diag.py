"""Outlook 診断ログのプライバシーと形式のテスト。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import outlook_diag, outlook_worker  # noqa: E402
from situation_board.models import MailMessage, Thread  # noqa: E402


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
    def test_thread_decision_diag_has_version_and_presence_without_content(self):
        sent = MailMessage(
            id="m1",
            subject="SECRET SUBJECT",
            sender_name="SECRET NAME",
            sender_email="secret@example.invalid",
            sent_at="2026-11-12T09:00:00+09:00",
            body="SECRET OUTBOUND BODY",
            folder="sent",
            is_from_me=True,
        )
        received = MailMessage(
            id="m2",
            subject="SECRET SUBJECT",
            sender_name="SECRET NAME",
            sender_email="secret@example.invalid",
            received_at="2026-11-12T09:30:00+09:00",
            body="SECRET INBOUND BODY",
            folder="inbox",
        )
        thread = Thread(
            id="t1",
            subject="SECRET SUBJECT",
            messages=[sent, received],
            excerpt="SECRET INBOUND BODY",
            message_count=2,
        )
        thread.latest_outbound_closed = True
        thread.unresolved_owner = "none"
        diag = outlook_diag.thread_decision_diag(
            thread,
            self.config,
            outlook_diag.get_salt(self.config),
            as_of="2026-11-13",
            ai_enabled=True,
            ai_applied=True,
            prompt_version="classify-v7",
        )
        self.assertEqual(diag["prompt_version"], "classify-v7")
        self.assertIsNone(diag["notice_source"])
        self.assertIsNone(diag["notice_role"])
        self.assertTrue(diag["latest_inbound_present"])
        self.assertTrue(diag["latest_outbound_present"])
        self.assertTrue(diag["latest_outbound_closed"])
        text = json.dumps(diag, ensure_ascii=False)
        for secret in ("SECRET", "secret@"):
            self.assertNotIn(secret, text)
    def test_thread_decision_diag_reports_notice_role_without_login(self):
        notice = MailMessage(
            id="m1",
            subject="SECRET SUBJECT",
            sender_name="Redmine",
            sender_email="redmine@example.invalid",
            received_at="2026-11-12T09:00:00+09:00",
            body="SECRET BODY",
            folder="inbox",
            notice_source="redmine",
            notice_role="other",
            notice_reason="watched",
        )
        thread = Thread(
            id="t1",
            subject="SECRET SUBJECT",
            messages=[notice],
            excerpt="SECRET BODY",
            message_count=1,
        )
        diag = outlook_diag.thread_decision_diag(
            thread,
            self.config,
            outlook_diag.get_salt(self.config),
            as_of="2026-11-13",
        )
        self.assertEqual(diag["notice_source"], "redmine")
        self.assertEqual(diag["notice_role"], "other")
        text = json.dumps(diag, ensure_ascii=False)
        self.assertNotIn("SECRET", text)
        self.assertNotIn("redmine@example.invalid", text)

    def test_thread_decision_diag_reports_signals_without_content(self):
        first = MailMessage(
            id="m1",
            subject="SECRET SUBJECT",
            sender_name="SECRET NAME",
            sender_email="secret@example.invalid",
            received_at="2026-11-12T09:00:00+09:00",
            body="SECRET BODY",
            folder="inbox",
            internet_message_id_hash="parent-hash-secret",
            conversation_index_hash="index-hash-secret",
            list_id_hash="list-hash-secret",
            auto_submitted=True,
            ticket_refs=["REDMINE-10001"],
        )
        second = MailMessage(
            id="m2",
            subject="SECRET SUBJECT",
            sender_name="SECRET NAME",
            sender_email="secret@example.invalid",
            received_at="2026-11-12T10:00:00+09:00",
            body="SECRET BODY",
            folder="inbox",
            internet_message_id_hash="child-hash-secret",
            in_reply_to_hash="parent-hash-secret",
            references_hashes=["parent-hash-secret"],
            ticket_refs=["REDMINE-10002"],
        )
        thread = Thread(id="t1", subject="SECRET SUBJECT", messages=[first, second])
        thread.thread_key_kind = "manual"
        diag = outlook_diag.thread_decision_diag(
            thread,
            self.config,
            outlook_diag.get_salt(self.config),
            as_of="2026-11-13",
        )
        self.assertEqual(diag["thread_signal"], "manual")
        self.assertEqual(diag["reference_depth"], 1)
        self.assertTrue(diag["has_in_reply_to"])
        self.assertTrue(diag["has_references"])
        self.assertTrue(diag["has_conversation_index"])
        self.assertTrue(diag["list_id_present"])
        self.assertTrue(diag["auto_submitted"])
        self.assertEqual(diag["headers_used_count"], 5)
        self.assertTrue(diag["ticket_conflict"])
        self.assertTrue(diag["manual_override"])
        text = json.dumps(diag, ensure_ascii=False)
        for secret in ("SECRET", "secret@", "parent-hash", "child-hash", "list-hash", "index-hash"):
            self.assertNotIn(secret, text)

    def test_thread_signal_matches_reference_grouping_and_summary_is_safe(self):
        from situation_board.classify import build_threads

        parent = MailMessage(
            id="mail:parent",
            subject="SECRET SUBJECT",
            sender_name="SECRET NAME",
            sender_email="secret@example.invalid",
            received_at="2026-11-11T09:00:00+09:00",
            body="SECRET BODY",
            internet_message_id_hash="parent-secret",
        )
        child = MailMessage(
            id="mail:child",
            subject="SECRET CHANGED SUBJECT",
            sender_name="SECRET NAME",
            sender_email="secret@example.invalid",
            received_at="2026-11-12T09:00:00+09:00",
            body="SECRET BODY",
            references_hashes=["parent-secret"],
        )
        threads = build_threads([parent, child], self.config, "2026-11-13")
        diag = outlook_diag.thread_decision_diag(
            threads[0],
            self.config,
            outlook_diag.get_salt(self.config),
            as_of="2026-11-13",
        )
        self.assertEqual(diag["thread_signal"], "reference")
        summary = outlook_diag.thread_decisions_summary(
            threads,
            ai_enabled=False,
            cache_hits=0,
            ai_applied=0,
            emitted=1,
            prompt_version="classify-v7",
        )
        text = json.dumps({"diag": diag, "summary": summary}, ensure_ascii=False)
        for secret in ("SECRET", "secret@", "parent-secret", "child"):
            self.assertNotIn(secret, text)

    def test_answer_block_reason_is_logged_without_content(self):
        thread = Thread(id="t1", subject="SECRET SUBJECT", message_count=1)
        thread.answer_block_reason = "cc"
        diag = outlook_diag.thread_decision_diag(
            thread,
            self.config,
            outlook_diag.get_salt(self.config),
            as_of="2026-11-13",
        )
        self.assertEqual(diag["answer_block_reason"], "cc")
        summary = outlook_diag.thread_decisions_summary(
            [thread],
            ai_enabled=False,
            cache_hits=0,
            ai_applied=0,
            emitted=1,
        )
        self.assertEqual(summary["answer_block_reasons"], {"cc": 1})
        text = json.dumps({"diag": diag, "summary": summary}, ensure_ascii=False)
        self.assertNotIn("SECRET", text)

    def test_hidden_thread_diag_reports_new_inbound_after_hidden(self):
        sent = MailMessage(
            id="m1",
            subject="SECRET SUBJECT",
            sender_name="SECRET NAME",
            sender_email="secret@example.invalid",
            sent_at="2026-11-12T09:00:00+09:00",
            body="SECRET OUTBOUND BODY",
            folder="sent",
            is_from_me=True,
        )
        received = MailMessage(
            id="m2",
            subject="SECRET SUBJECT",
            sender_name="SECRET NAME",
            sender_email="secret@example.invalid",
            received_at="2026-11-12T10:00:00+09:00",
            body="SECRET INBOUND BODY",
            folder="inbox",
        )
        thread = Thread(id="t1", subject="SECRET SUBJECT", messages=[sent, received])
        thread.answer_block_reason = "closing"
        preview = {
            "hidden_reason_code": "done",
            "thread_hidden_at": "2026-11-12T09:30:00+09:00",
        }
        diag = outlook_diag.hidden_thread_diag(
            thread,
            preview,
            outlook_diag.get_salt(self.config),
            as_of="2026-11-13",
        )
        self.assertTrue(diag["new_inbound_after_hidden"])
        self.assertEqual(diag["hidden_reason_code"], "done")
        summary = outlook_diag.hidden_threads_summary([diag], emitted=1)
        self.assertEqual(summary["hidden_with_new_inbound"], 1)
        text = json.dumps({"diag": diag, "summary": summary}, ensure_ascii=False)
        for secret in ("SECRET", "secret@"):
            self.assertNotIn(secret, text)

    def test_thread_decisions_summary_includes_prompt_version(self):
        thread = Thread(id="t1", subject="件名", message_count=1)
        summary = outlook_diag.thread_decisions_summary(
            [thread],
            ai_enabled=True,
            cache_hits=0,
            ai_applied=1,
            emitted=1,
            prompt_version="classify-v7",
        )
        self.assertEqual(summary["prompt_version"], "classify-v7")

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
            self.StoreID = values.get("store_id", "store")
            self.Subject = values.get("subject", "A案件 定例")
            self.Location = values.get("location", "会議室A")
            self.Categories = values.get("categories", "")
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

    def test_working_elsewhere_is_kept_with_its_show_as(self):
        result = self._run(
            [
                self.Item(key="busy"),
                self.Item(key="elsewhere", BusyStatus=4, location="顧客先"),
            ]
        )
        self.assertEqual(len(result["events"]), 2)
        elsewhere = result["events"][1]
        self.assertEqual(elsewhere["show_as"], "working_elsewhere")
        self.assertFalse(elsewhere["tentative"])
        self.assertEqual(elsewhere["location"], "顧客先")
        self.assertEqual(result["working_elsewhere_count"], 1)

    def test_show_as_follows_busy_status(self):
        result = self._run(
            [
                self.Item(key="busy", BusyStatus=2),
                self.Item(key="tentative", BusyStatus=1),
                self.Item(key="away", BusyStatus=3),
            ]
        )
        self.assertEqual(
            [event["show_as"] for event in result["events"]],
            ["busy", "tentative", "out_of_office"],
        )
        self.assertEqual(result["out_of_office_count"], 1)

    def test_categories_are_split_and_dropped_when_private(self):
        result = self._run(
            [
                self.Item(key="tagged", Categories="顧客, 社内 ; 顧客"),
                self.Item(key="private", Sensitivity=2, Categories="顧客"),
            ]
        )
        self.assertEqual(result["events"][0]["categories"], ["顧客", "社内"])
        self.assertEqual(result["events"][1]["categories"], [])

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

    def test_event_reads_start_and_fallback_id_once(self):
        class Item(self.Item):
            pass

        item = Item(key="")
        start = mock.PropertyMock(return_value=item.Start)
        entry = mock.PropertyMock(return_value=item.EntryID)
        Item.Start = start
        Item.EntryID = entry
        self.assertEqual(len(self._run([item])["events"]), 1)
        start.assert_called_once()
        entry.assert_called_once()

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

    def test_event_record_has_ids_but_no_content_fields(self):
        result = self._run(
            [
                self.Item(
                    key="open",
                    EntryID="ENTRY-SECRET",
                    StoreID="STORE-SECRET",
                    body="SECRET-BODY",
                )
            ]
        )
        event = result["events"][0]
        self.assertEqual(event["entry_id"], "ENTRY-SECRET")
        self.assertEqual(event["store_id"], "STORE-SECRET")
        for key in ("body", "attendees", "organizer", "to", "cc"):
            self.assertNotIn(key, event)


class _FakeItems:
    """Items の最小の代用。Restrict と Sort と走査だけを持つ。"""

    def __init__(
        self,
        items,
        *,
        count=None,
        restrict_count=None,
        sort_error=False,
        count_error=False,
        restrict_count_error=False,
        restrict_filter=None,
    ):
        self._items = list(items)
        self._count = count
        self._restrict_count = restrict_count
        self._sort_error = sort_error
        self._count_error = count_error
        self._restrict_count_error = restrict_count_error
        self._restrict_filter = restrict_filter
        self._index = -1

    @property
    def Count(self):
        if self._count_error:
            raise RuntimeError("count")
        return self._count if self._count is not None else len(self._items)

    def Restrict(self, criteria):
        items = self._items
        if self._restrict_filter is not None:
            items = [item for item in items if self._restrict_filter(item, criteria)]
        count = self._restrict_count
        if count is None and not self._count_error and not self._restrict_count_error:
            count = len(items) if self._restrict_filter is not None else self.Count
        return _FakeItems(
            items,
            count=count,
            sort_error=self._sort_error,
            count_error=self._restrict_count_error,
        )

    def Sort(self, _field, _descending):
        if self._sort_error:
            raise RuntimeError("sort")

    def GetFirst(self):
        self._index = 0
        return self._items[0] if self._items else None

    def GetNext(self):
        self._index += 1
        if self._index < len(self._items):
            return self._items[self._index]
        return None


class _FakeFolder:
    def __init__(self, items, name="", path=""):
        self.Items = items
        self.Name = name
        self.FolderPath = path


class _FakeItem:
    Attachments = None
    Parent = type("Parent", (), {"StoreID": "store-example"})()

    def __init__(self, **values):
        self.Class = 43
        self.Sensitivity = 0
        self.EntryID = ""
        self.ConversationID = "conv-1"
        self.ConversationTopic = "topic"
        self.InternetMessageID = ""
        self.Subject = "subject"
        self.SenderName = "sender"
        self.SenderEmailAddress = "sender@example.invalid"
        self.To = ""
        self.CC = ""
        self.ReceivedTime = None
        self.SentOn = None
        self.Unread = False
        self.Importance = 1
        self.LastModificationTime = None
        self.IsMarkedAsTask = False
        self.BodyFormat = 1
        self.Body = "body"
        for key, value in values.items():
            setattr(self, key, value)


class _ExplodingItem:
    """1件の読み取りで例外になるアイテム。"""

    Class = 43
    Sensitivity = 0

    def __getattr__(self, _name):
        raise RuntimeError("boom")


class OutlookCollectAuditTest(unittest.TestCase):
    def _run(self, payload, folders):
        class FakeCom:
            def CoUninitialize(self):
                return None

        class FakeNamespace:
            def GetDefaultFolder(self, folder_id):
                return folders[folder_id]

        class FakeApp:
            def GetNamespace(self, _name):
                return FakeNamespace()

        with mock.patch.object(outlook_worker, "_outlook", return_value=(FakeCom(), FakeApp())):
            return outlook_worker._collect(payload)

    def _payload(self, **extra):
        payload = {
            "max_items_per_folder": 20,
            "body_excerpt_chars": 100,
            "overlap_days": 7,
            "exclude_sensitivity": [2, 3],
            "diag_salt": "salt",
        }
        payload.update(extra)
        return payload

    def _folders(
        self,
        items,
        *,
        count=12,
        restrict_count=10,
        sort_error=False,
        count_error=False,
        restrict_count_error=False,
    ):
        return {
            6: _FakeFolder(
                _FakeItems(
                    items,
                    count=count,
                    restrict_count=restrict_count,
                    sort_error=sort_error,
                    count_error=count_error,
                    restrict_count_error=restrict_count_error,
                ),
                name="例の受信トレイ",
                path="\\例\\受信",
            ),
            5: _FakeFolder(_FakeItems([], count=0, restrict_count=0), name="例の送信", path="\\例\\送信"),
        }

    def test_duplicate_skips_body_and_recipients_and_scan_continues(self):
        class Duplicate(_FakeItem):
            pass

        duplicate = Duplicate(EntryID="same")
        body = mock.PropertyMock()
        recipients = mock.PropertyMock()
        Duplicate.Body = body
        Duplicate.Recipients = recipients
        items = [_FakeItem(EntryID="same"), duplicate, _FakeItem(EntryID="next")]
        result = self._run(self._payload(), self._folders(items))
        self.assertEqual([m["entry_id"] for m in result["messages"]], ["same", "next"])
        self.assertEqual(result["audit"]["totals"]["duplicates"], 1)
        body.assert_not_called()
        recipients.assert_not_called()

    def test_mail_reads_shared_properties_once_and_keeps_headers(self):
        class Item(_FakeItem):
            pass

        item = Item(EntryID="one")
        accessor = mock.Mock()
        accessor.GetProperty.side_effect = lambda tag: {
            outlook_worker._PROPERTY_IN_REPLY_TO: "<parent>",
        }.get(tag)
        props = {
            "PropertyAccessor": mock.PropertyMock(return_value=accessor),
            "Sensitivity": mock.PropertyMock(return_value=0),
            "SenderName": mock.PropertyMock(return_value="A"),
        }
        for name, prop in props.items():
            setattr(Item, name, prop)
        result = self._run(self._payload(), self._folders([item]))
        self.assertTrue(result["messages"][0]["in_reply_to_hash"])
        for prop in props.values():
            prop.assert_called_once()

    def test_counts_omissions_without_stopping(self):
        items = [
            _FakeItem(EntryID="e1", ConversationID="c1"),
            _FakeItem(EntryID="e1", ConversationID="c1"),  # duplicate
            _FakeItem(Class=42),  # non-mail
            _FakeItem(Sensitivity=2),  # excluded by sensitivity
            _FakeItem(EntryID="", InternetMessageID="<mid5@example.invalid>"),
            _FakeItem(EntryID="e6", ConversationID=""),
            _FakeItem(EntryID="e7", ConversationID="c7", Body=""),
            _ExplodingItem(),
            _FakeItem(EntryID="e9", ConversationID="c9"),
            _FakeItem(EntryID="e10", ConversationID="c10"),
        ]
        result = self._run(self._payload(), self._folders(items))
        self.assertTrue(result["ok"])
        audit = result["audit"]
        inbox = audit["folders"][0]
        self.assertEqual(inbox["role"], "inbox")
        self.assertEqual(inbox["name"], "例の受信トレイ")
        self.assertEqual(inbox["path"], "\\例\\受信")
        self.assertEqual(inbox["total"], 12)
        self.assertEqual(inbox["restricted"], 10)
        self.assertEqual(inbox["window_out"], 2)
        self.assertEqual(inbox["scanned"], 10)
        self.assertEqual(inbox["kept"], 6)
        self.assertEqual(inbox["window_days"], 7)
        self.assertEqual(inbox["max_items"], 20)
        self.assertEqual(inbox["max_scanned"], 40)
        self.assertEqual(inbox["cap_reason"], "none")
        self.assertFalse(inbox["cap_hit"])
        self.assertEqual(inbox["non_mail"], 1)
        self.assertEqual(inbox["sensitivity"], 1)
        self.assertEqual(inbox["item_error"], 1)
        self.assertEqual(inbox["missing_entry_id"], 1)
        self.assertEqual(inbox["missing_conversation_id"], 1)
        self.assertEqual(inbox["missing_body"], 1)
        self.assertEqual(inbox["duplicates"], 1)
        self.assertFalse(inbox["sort_skipped"])
        self.assertEqual(inbox["path_hash"], outlook_diag.diag_hash("salt", "\\例\\受信"))
        self.assertEqual(audit["totals"]["kept"], 6)
        self.assertEqual(audit["totals"]["window_out"], 2)
        self.assertFalse(audit["totals"]["cap_hit"])

    def test_cap_sort_and_unknown_window(self):
        items = [
            _FakeItem(EntryID="e1", ConversationID="c1"),
            _FakeItem(EntryID="e2", ConversationID="c2"),
            _FakeItem(EntryID="e3", ConversationID="c3"),
        ]
        folders = self._folders(
            items, count_error=True, restrict_count_error=True, sort_error=True
        )
        result = self._run(
            self._payload(max_items_per_folder=2),
            {6: folders[6], 5: _FakeFolder(_FakeItems([], count=0, restrict_count=0))},
        )
        inbox = result["audit"]["folders"][0]
        self.assertIsNone(inbox["total"])
        self.assertIsNone(inbox["restricted"])
        self.assertIsNone(inbox["window_out"])
        self.assertEqual(inbox["scanned"], 2)
        self.assertTrue(inbox["cap_hit"])
        self.assertTrue(inbox["sort_skipped"])
        # 取れなかった数を 0 で埋めない。
        totals = result["audit"]["totals"]
        self.assertIsNone(totals["total"])
        self.assertIsNone(totals["restricted"])
        self.assertIsNone(totals["window_out"])

    def test_cap_hit_needs_a_remaining_item(self):
        exactly = [
            _FakeItem(EntryID="e1", ConversationID="c1"),
            _FakeItem(EntryID="e2", ConversationID="c2"),
        ]
        folders = self._folders(exactly, count=2, restrict_count=2)
        result = self._run(
            self._payload(max_items_per_folder=2),
            {6: folders[6], 5: _FakeFolder(_FakeItems([], count=0, restrict_count=0))},
        )
        inbox = result["audit"]["folders"][0]
        self.assertEqual(inbox["kept"], 2)
        self.assertEqual(inbox["scanned"], 2)
        self.assertFalse(inbox["cap_hit"])

        more = exactly + [_FakeItem(EntryID="e3", ConversationID="c3")]
        folders = self._folders(more, count=3, restrict_count=3)
        result = self._run(
            self._payload(max_items_per_folder=2),
            {6: folders[6], 5: _FakeFolder(_FakeItems([], count=0, restrict_count=0))},
        )
        inbox = result["audit"]["folders"][0]
        self.assertEqual(inbox["kept"], 2)
        self.assertEqual(inbox["scanned"], 2)
        self.assertTrue(inbox["cap_hit"])

    def test_body_disabled_does_not_count_missing_body(self):
        items = [_FakeItem(EntryID="e1", ConversationID="c1", Body="")]
        result = self._run(
            self._payload(body_excerpt_chars=0),
            self._folders(items, count=1, restrict_count=1),
        )
        inbox = result["audit"]["folders"][0]
        self.assertEqual(inbox["kept"], 1)
        self.assertIsNone(inbox["missing_body"])
        self.assertIsNone(result["audit"]["totals"]["missing_body"])

    def test_records_keep_folder_name_and_path(self):
        items = [_FakeItem(EntryID="e1", ConversationID="c1")]
        result = self._run(self._payload(), self._folders(items, count=1, restrict_count=1))
        record = result["messages"][0]
        self.assertEqual(record["folder"], "inbox")
        self.assertEqual(record["folder_name"], "例の受信トレイ")
        self.assertEqual(record["folder_path"], "\\例\\受信")

    @staticmethod
    def _within_window(item, field, criteria):
        cutoff = datetime.strptime(criteria.split("'")[1], "%Y-%m-%d %H:%M")
        value = getattr(item, field, None)
        return isinstance(value, datetime) and value >= cutoff

    def _windowed_folder(self, items, field, name, path):
        return _FakeFolder(
            _FakeItems(
                items,
                count=len(items),
                restrict_filter=lambda item, criteria: self._within_window(
                    item, field, criteria
                ),
            ),
            name=name,
            path=path,
        )

    def test_sent_window_is_separate_from_inbox_window(self):
        now = datetime.now()
        inbox_items = [
            _FakeItem(
                EntryID="inbox-old",
                ConversationID="c-old",
                Subject="inbox-old",
                ReceivedTime=now - timedelta(days=20),
            ),
            _FakeItem(
                EntryID="inbox-new",
                ConversationID="c-new",
                Subject="inbox-new",
                ReceivedTime=now - timedelta(days=1),
            ),
        ]
        sent_items = [
            _FakeItem(
                EntryID="sent-old",
                ConversationID="c-sent-old",
                Subject="sent-old",
                SentOn=now - timedelta(days=20),
            ),
            _FakeItem(
                EntryID="sent-new",
                ConversationID="c-sent-new",
                Subject="sent-new",
                SentOn=now - timedelta(days=1),
            ),
        ]
        folders = {
            6: self._windowed_folder(inbox_items, "ReceivedTime", "受信", "\\受信"),
            5: self._windowed_folder(sent_items, "SentOn", "送信", "\\送信"),
        }
        result = self._run(
            self._payload(
                inbox_overlap_days=2,
                sent_overlap_days=30,
                inbox_max_items=10,
                sent_max_items=10,
                max_scanned_per_folder=20,
                folders=["inbox", "sent"],
            ),
            folders,
        )
        subjects = {message["subject"] for message in result["messages"]}
        self.assertNotIn("inbox-old", subjects)
        self.assertIn("inbox-new", subjects)
        # 20日前の送信は、30日の送信ウィンドウの中なので取れる。
        self.assertIn("sent-old", subjects)
        self.assertIn("sent-new", subjects)
        self.assertEqual(result["audit"]["window_days_by_role"]["inbox"], 2)
        self.assertEqual(result["audit"]["window_days_by_role"]["sent"], 30)

    def test_separate_kept_caps_and_scan_cap(self):
        inbox_items = [
            _FakeItem(Class=42),
            _FakeItem(Class=42),
            _FakeItem(Class=42),
            _FakeItem(EntryID="i1", ConversationID="ci1"),
            _FakeItem(EntryID="i2", ConversationID="ci2"),
            _FakeItem(EntryID="i3", ConversationID="ci3"),
        ]
        sent_items = [
            _FakeItem(EntryID="s1", ConversationID="cs1"),
            _FakeItem(EntryID="s2", ConversationID="cs2"),
        ]
        folders = {
            6: _FakeFolder(
                _FakeItems(inbox_items, count=6, restrict_count=6), name="受信", path="\\受信"
            ),
            5: _FakeFolder(
                _FakeItems(sent_items, count=2, restrict_count=2), name="送信", path="\\送信"
            ),
        }
        result = self._run(
            self._payload(
                inbox_max_items=2,
                sent_max_items=1,
                max_scanned_per_folder=10,
                folders=["inbox", "sent"],
            ),
            folders,
        )
        inbox, sent = result["audit"]["folders"]
        # メール以外は kept の上限を消費しない。走査だけ進む。
        self.assertEqual(inbox["non_mail"], 3)
        self.assertEqual(inbox["kept"], 2)
        self.assertEqual(inbox["scanned"], 5)
        self.assertEqual(inbox["cap_reason"], "kept")
        self.assertTrue(inbox["cap_hit"])
        self.assertEqual(sent["kept"], 1)
        self.assertEqual(sent["scanned"], 1)
        self.assertEqual(sent["cap_reason"], "kept")
        self.assertTrue(sent["cap_hit"])

    def test_scan_cap_stops_non_mail(self):
        items = [_FakeItem(Class=42) for _ in range(10)]
        result = self._run(
            self._payload(
                inbox_max_items=5,
                max_scanned_per_folder=4,
                folders=["inbox"],
            ),
            {6: self._folders(items, count=10, restrict_count=10)[6]},
        )
        inbox = result["audit"]["folders"][0]
        self.assertEqual(inbox["scanned"], 4)
        self.assertEqual(inbox["kept"], 0)
        self.assertEqual(inbox["max_scanned"], 4)
        self.assertEqual(inbox["cap_reason"], "scan")
        self.assertTrue(inbox["cap_hit"])

    def test_unsupported_role_is_counted_not_read(self):
        result = self._run(
            self._payload(folders=["inbox", "archive", "sent"]),
            self._folders([], count=0, restrict_count=0),
        )
        scope = result["audit"]["scope"]
        self.assertEqual(scope["declared"], ["inbox", "archive", "sent"])
        self.assertEqual(scope["read"], ["inbox", "sent"])
        self.assertEqual(scope["unsupported"], ["archive"])
        self.assertEqual(
            [folder["role"] for folder in result["audit"]["folders"]],
            ["inbox", "sent"],
        )

    def test_missing_folder_setting_reads_both_roles(self):
        result = self._run(self._payload(), self._folders([], count=0, restrict_count=0))
        scope = result["audit"]["scope"]
        self.assertEqual(scope["declared"], ["inbox", "sent"])
        self.assertEqual(scope["read"], ["inbox", "sent"])
        self.assertEqual(scope["unsupported"], [])


class ThreadLinkDiagTest(unittest.TestCase):
    def test_same_topic_pair_is_logged_without_content(self):
        salt = "salt"
        sent = MailMessage(
            id="m1",
            subject="非公開の件名",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["a@example.invalid"],
            is_from_me=True,
            sent_at="2026-12-09T09:00:00+09:00",
            body="SECRET BODY",
        )
        received = MailMessage(
            id="m2",
            subject="非公開の件名",
            sender_name="顧客A",
            sender_email="a@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-12-09T10:00:00+09:00",
            body="SECRET BODY",
        )
        left = Thread(id="t1", subject="非公開の件名", messages=[sent])
        left.conversation_topic = "非公開の件名"
        left.category = "wait"
        left.counterpart = "customer"
        right = Thread(id="t2", subject="非公開の件名", messages=[received])
        right.conversation_topic = "非公開の件名"
        right.category = "act"
        right.counterpart = "customer"
        links = outlook_diag.thread_link_diags(
            [left, right], set(), salt, as_of="2026-12-09T12:00:00+09:00"
        )
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["reason"], "single_opposite_unmerged")
        text = json.dumps(links, ensure_ascii=False)
        self.assertNotIn("非公開の件名", text)
        self.assertNotIn("SECRET", text)
        self.assertIn("topic_hash", links[0])

    def test_reply_link_reports_parent_in_other_thread_without_content(self):
        sent = MailMessage(
            id="m1",
            subject="非公開の件名",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["a@example.invalid"],
            is_from_me=True,
            sent_at="2026-12-09T09:00:00+09:00",
            body="SECRET BODY",
            internet_message_id_hash="parent-hash",
            conversation_id="conv-sent",
        )
        reply = MailMessage(
            id="m2",
            subject="非公開の件名",
            sender_name="顧客A",
            sender_email="a@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-12-09T10:00:00+09:00",
            body="SECRET BODY",
            in_reply_to_hash="parent-hash",
            conversation_id="conv-reply",
        )
        parent = Thread(id="t1", subject="非公開の件名", messages=[sent])
        parent.category = "wait"
        parent.counterpart = "customer"
        reply_thread = Thread(id="t2", subject="非公開の件名", messages=[reply])
        reply_thread.category = "act"
        reply_thread.counterpart = "customer"
        links = outlook_diag.reply_link_diags(
            [parent, reply_thread],
            {"t2"},
            as_of="2026-12-09T12:00:00+09:00",
        )
        self.assertEqual(len(links), 1)
        self.assertFalse(links[0]["same_thread"])
        self.assertTrue(links[0]["parent_found"])
        self.assertEqual(links[0]["parent_thread_id"], "t1")
        self.assertTrue(links[0]["reply_hidden"])
        self.assertEqual(links[0]["reference_kind"], "in_reply_to")
        self.assertEqual(links[0]["reason"], "reply_hidden")
        summary = outlook_diag.reply_link_summary(links)
        self.assertEqual(summary["reply_hidden"], 1)
        text = json.dumps(links, ensure_ascii=False)
        self.assertNotIn("非公開の件名", text)
        self.assertNotIn("SECRET", text)
        self.assertNotIn("a@example.invalid", text)

    def test_reply_link_reports_missing_parent(self):
        reply = MailMessage(
            id="m2",
            subject="非公開の件名",
            sender_name="顧客A",
            sender_email="a@example.invalid",
            received_at="2026-12-09T10:00:00+09:00",
            body="SECRET BODY",
            in_reply_to_hash="missing-parent",
        )
        thread = Thread(id="t2", subject="非公開の件名", messages=[reply])
        thread.category = "read"
        links = outlook_diag.reply_link_diags(
            [thread], set(), as_of="2026-12-09T12:00:00+09:00"
        )
        self.assertEqual(len(links), 1)
        self.assertFalse(links[0]["parent_found"])
        self.assertEqual(links[0]["reason"], "parent_missing")
        summary = outlook_diag.reply_link_summary(links)
        self.assertEqual(summary["parent_missing"], 1)

    def test_split_diag_reports_latest_topic_position(self):
        latest = {
            "message_id": "m5",
            "message_index": 4,
            "quoted": True,
            "is_latest": True,
        }
        split = {
            "thread_id": "t1",
            "topics": [
                {"message_id": "m2", "message_index": 1},
                {"message_id": "m3", "message_index": 2},
                {"message_id": "m4", "message_index": 3},
                latest,
            ],
            "latest_at": "2026-12-09T10:00:00+09:00",
            "latest_message_id": "m5",
            "latest_message_index": 4,
            "latest_message_total": 5,
            "latest_is_from_me": False,
        }
        thread = Thread(id="t1", subject="非公開の件名", messages=[])
        thread.latest_received_at = "2026-12-09T10:00:00+09:00"
        item = outlook_diag.split_diag(split, thread, "2026-12-09T12:00:00+09:00")
        self.assertTrue(item["latest_topic_present"])
        self.assertEqual(item["latest_topic_index"], 3)
        self.assertFalse(item["latest_topic_in_first3"])
        self.assertTrue(item["latest_topic_is_quote"])
        summary = outlook_diag.split_summary([item])
        self.assertEqual(summary["latest_topic_not_in_first3"], 1)

    def test_split_diag_reports_latest_inbound_not_used(self):
        sent = MailMessage(
            id="m1",
            subject="非公開の件名",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["a@example.invalid"],
            is_from_me=True,
            sent_at="2026-12-09T11:00:00+09:00",
            body="SECRET BODY",
        )
        received = MailMessage(
            id="m2",
            subject="非公開の件名",
            sender_name="顧客A",
            sender_email="a@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-12-09T10:00:00+09:00",
            body="SECRET BODY",
        )
        thread = Thread(id="mail:thread:t1", subject="非公開の件名", messages=[received, sent])
        thread.latest_received_at = "2026-12-09T10:00:00+09:00"
        thread.category = "wait"
        split = {
            "thread_id": thread.id,
            "topics": [{"id": "u1"}],
            "latest_at": "2026-12-09T11:00:00+09:00",
            "latest_is_from_me": True,
            "latest_message_index": 1,
            "latest_message_total": 2,
        }
        item = outlook_diag.split_diag(split, thread, "2026-12-09T12:00:00+09:00")
        self.assertTrue(item["latest_is_from_me"])
        self.assertTrue(item["latest_inbound_present"])
        self.assertFalse(item["latest_inbound_is_latest"])
        summary = outlook_diag.split_summary([item])
        self.assertEqual(summary["latest_outbound"], 1)
        self.assertEqual(summary["missing_latest_inbound"], 1)


if __name__ == "__main__":
    unittest.main()
