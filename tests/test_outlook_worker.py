"""Outlook ワーカーの返信ヘッダ抽出を、COM なしで確かめる。"""

from __future__ import annotations

import json
import io
import sys
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import outlook_worker  # noqa: E402


class WorkerTimingTest(unittest.TestCase):
    def test_read_workers_measure_process_time_without_opening_outlook(self):
        for mode, name in (("collect", "_collect"), ("calendar", "_calendar"), ("archive", "_archive_collect")):
            with self.subTest(mode=mode), mock.patch.object(outlook_worker, name, return_value={"ok": True}), \
                    mock.patch.object(sys, "stdin", io.StringIO(json.dumps({"mode": mode}))), \
                    mock.patch.object(sys, "stdout", io.StringIO()) as out, \
                    mock.patch.object(outlook_worker.time, "process_time_ns", return_value=42_123_456):
                self.assertEqual(outlook_worker.main(), 0)
                self.assertEqual(json.loads(out.getvalue()), {"ok": True, "worker_cpu_ms": 42})


class _Accessor:
    def __init__(self, values: dict[str, object], denied: set[str] | None = None):
        self.values = values
        self.denied = denied or set()

    def GetProperty(self, tag: str):
        if tag in self.denied:
            raise RuntimeError("denied")
        if tag in self.values:
            return self.values[tag]
        raise RuntimeError("missing")


class _Item:
    def __init__(self, values: dict[str, object], denied: set[str] | None = None):
        self.PropertyAccessor = _Accessor(values, denied)


class ThreadHeaderTest(unittest.TestCase):
    def test_direct_properties_and_transport_headers(self):
        parent = "parent@example.invalid"
        older = "older@example.invalid"
        newer = "newer@example.invalid"
        item = _Item(
            {
                outlook_worker._PROPERTY_IN_REPLY_TO: f"<{parent}>",
                outlook_worker._PROPERTY_REFERENCES: f"<{older}> <{newer}>",
                outlook_worker._PROPERTY_CONVERSATION_INDEX: b"\x01\x02\x03",
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    "List-Id: <list.example.invalid>\r\n"
                    "Auto-Submitted: auto-replied\r\n"
                    "Precedence: bulk\r\n"
                ),
            }
        )

        headers = outlook_worker._thread_headers(item, "Re: 件名")

        self.assertEqual(headers["in_reply_to_hash"], outlook_worker._internet_id_digest(parent))
        self.assertEqual(
            headers["references_hashes"],
            [
                outlook_worker._internet_id_digest(newer),
                outlook_worker._internet_id_digest(older),
            ],
        )
        self.assertIsNotNone(headers["conversation_index_hash"])
        self.assertIsNotNone(headers["list_id_hash"])
        self.assertTrue(headers["auto_submitted"])
        self.assertTrue(headers["precedence_bulk"])
        self.assertFalse(headers["forwarded"])

    def test_falls_back_to_transport_headers(self):
        parent = "fallback@example.invalid"
        item = _Item(
            {
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    f"In-Reply-To: <{parent}>\n"
                    "References: <one@example.invalid>\n"
                    "Auto-Submitted: no\n"
                    "Precedence: normal\n"
                )
            },
            denied={
                outlook_worker._PROPERTY_IN_REPLY_TO,
                outlook_worker._PROPERTY_REFERENCES,
                outlook_worker._PROPERTY_CONVERSATION_INDEX,
            },
        )

        headers = outlook_worker._thread_headers(item, "Fwd: 件名")

        self.assertEqual(headers["in_reply_to_hash"], outlook_worker._internet_id_digest(parent))
        self.assertEqual(
            headers["references_hashes"],
            [outlook_worker._internet_id_digest("one@example.invalid")],
        )
        self.assertIsNone(headers["conversation_index_hash"])
        self.assertFalse(headers["auto_submitted"])
        self.assertFalse(headers["precedence_bulk"])
        self.assertTrue(headers["forwarded"])

    def test_property_access_error_does_not_raise(self):
        item = _Item({}, denied={outlook_worker._PROPERTY_TRANSPORT_HEADERS})

        headers = outlook_worker._thread_headers(item, "件名")

        self.assertIsNone(headers["in_reply_to_hash"])
        self.assertEqual(headers["references_hashes"], [])
        self.assertFalse(headers["auto_submitted"])

    def test_references_are_limited_to_newest_twenty(self):
        ids = [f"id-{index}@example.invalid" for index in range(21)]
        value = " ".join(f"<{item}>" for item in ids)

        hashes = outlook_worker._reference_digests(value)

        self.assertEqual(len(hashes), 20)
        self.assertEqual(hashes[0], outlook_worker._internet_id_digest(ids[20]))
        self.assertEqual(hashes[-1], outlook_worker._internet_id_digest(ids[1]))
        self.assertNotIn(outlook_worker._internet_id_digest(ids[0]), hashes)

    def test_raw_headers_are_not_returned(self):
        sentinel = "sentinel-header-value@example.invalid"
        item = _Item(
            {
                outlook_worker._PROPERTY_IN_REPLY_TO: f"<{sentinel}>",
                outlook_worker._PROPERTY_REFERENCES: f"<{sentinel}>",
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    f"List-Id: <{sentinel}>\n"
                    f"In-Reply-To: <{sentinel}>\n"
                    f"References: <{sentinel}>\n"
                ),
            }
        )

        rendered = json.dumps(outlook_worker._thread_headers(item, sentinel))

        self.assertNotIn(sentinel, rendered)

    def test_redmine_watcher_notice_is_not_mine(self):
        item = _Item(
            {
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    "X-Redmine-Issue-Id: 123\r\n"
                    "X-Redmine-Issue-Assignee: other-login\r\n"
                    "X-Redmine-Sender: other-login\r\n"
                )
            }
        )

        headers = outlook_worker._thread_headers(
            item, "チケット更新", {"redmine": ["my-login"]}
        )

        self.assertEqual(headers["notice_source"], "redmine")
        self.assertEqual(headers["notice_role"], "other")
        self.assertEqual(headers["notice_reason"], "watched")

    def test_redmine_assignee_matches_my_login_without_case(self):
        item = _Item(
            {
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    "X-Redmine-Issue-Assignee: My-Login\r\n"
                    "X-Redmine-Sender: other-login\r\n"
                )
            }
        )

        headers = outlook_worker._thread_headers(
            item, "チケット更新", {"redmine": ["my-login"]}
        )

        self.assertEqual(headers["notice_role"], "me")
        self.assertEqual(headers["notice_reason"], "assigned")

    def test_redmine_own_action_wins_over_assignee(self):
        item = _Item(
            {
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    "X-Redmine-Issue-Assignee: other-login\r\n"
                    "X-Redmine-Sender: my-login\r\n"
                )
            }
        )

        headers = outlook_worker._thread_headers(
            item, "チケット更新", {"redmine": ["my-login"]}
        )

        self.assertEqual(headers["notice_role"], "own")
        self.assertEqual(headers["notice_reason"], "own_activity")

    def test_redmine_without_my_login_stays_unknown(self):
        item = _Item(
            {
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    "X-Redmine-Issue-Assignee: other-login\r\n"
                )
            }
        )

        headers = outlook_worker._thread_headers(item, "チケット更新", {})

        self.assertEqual(headers["notice_role"], "unknown")

    def test_redmine_forum_post_by_someone_else_is_other(self):
        item = _Item(
            {
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    "X-Mailer: Redmine\r\n"
                    "X-Redmine-Project: sample\r\n"
                    "X-Redmine-Topic-Id: 42\r\n"
                    "X-Redmine-Sender: other-login\r\n"
                )
            }
        )

        headers = outlook_worker._thread_headers(
            item, "フォーラム更新", {"redmine": ["my-login"]}
        )

        self.assertEqual(headers["notice_source"], "redmine")
        self.assertEqual(headers["notice_role"], "other")
        self.assertEqual(headers["notice_reason"], "forum_posted")

    def test_redmine_forum_post_by_me_is_own(self):
        item = _Item(
            {
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    "X-Redmine-Project: sample\r\n"
                    "X-Redmine-Topic-Id: 42\r\n"
                    "X-Redmine-Sender: My-Login\r\n"
                )
            }
        )

        headers = outlook_worker._thread_headers(
            item, "フォーラム更新", {"redmine": ["my-login"]}
        )

        self.assertEqual(headers["notice_role"], "own")
        self.assertEqual(headers["notice_reason"], "own_activity")

    def test_redmine_forum_post_without_my_login_is_unknown(self):
        item = _Item(
            {
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    "X-Redmine-Project: sample\r\n"
                    "X-Redmine-Topic-Id: 42\r\n"
                    "X-Redmine-Sender: other-login\r\n"
                )
            }
        )

        headers = outlook_worker._thread_headers(item, "フォーラム更新", {})

        self.assertEqual(headers["notice_role"], "unknown")

    def test_redmine_unassigned_issue_without_assignee_stays_unknown(self):
        item = _Item(
            {
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    "X-Redmine-Issue-Id: 123\r\n"
                    "X-Redmine-Sender: other-login\r\n"
                )
            }
        )

        headers = outlook_worker._thread_headers(
            item, "チケット更新", {"redmine": ["my-login"]}
        )

        self.assertEqual(headers["notice_role"], "unknown")

    def test_gitlab_notification_reason_sets_role(self):
        cases = {
            "subscribed": "other",
            "assigned": "me",
            "review_requested": "me",
            "mentioned": "me",
            "own_activity": "own",
        }
        for reason, role in cases.items():
            with self.subTest(reason=reason):
                item = _Item(
                    {
                        outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                            f"X-GitLab-NotificationReason: {reason}\r\n"
                        )
                    }
                )
                headers = outlook_worker._thread_headers(item, "チケット更新")
                self.assertEqual(headers["notice_source"], "gitlab")
                self.assertEqual(headers["notice_role"], role)

    def test_github_manual_notice_is_not_mine(self):
        item = _Item(
            {
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    "List-Id: <repo.example.github.com>\r\n"
                    "Cc: user <manual@noreply.github.com>\r\n"
                )
            }
        )

        headers = outlook_worker._thread_headers(item, "チケット更新")

        self.assertEqual(headers["notice_source"], "github")
        self.assertEqual(headers["notice_role"], "other")
        self.assertEqual(headers["notice_reason"], "manual")

    def test_tracker_logins_are_not_returned(self):
        item = _Item(
            {
                outlook_worker._PROPERTY_TRANSPORT_HEADERS: (
                    "X-Redmine-Issue-Assignee: private-assignee\r\n"
                    "X-Redmine-Sender: private-sender\r\n"
                )
            }
        )

        rendered = json.dumps(
            outlook_worker._thread_headers(
                item,
                "チケット更新",
                {"redmine": ["private-assignee", "private-sender"]},
            )
        )

        self.assertNotIn("private-assignee", rendered)
        self.assertNotIn("private-sender", rendered)

    def test_message_id_uses_the_same_digest_as_references(self):
        message = "same@example.invalid"

        message_id, digest = outlook_worker._message_id(message, "store", "entry")

        self.assertEqual(message_id, f"mail:{outlook_worker._internet_id_digest(message)}")
        self.assertEqual(digest, outlook_worker._internet_id_digest(message))

    def test_reply_hash_matches_parent_message_id_hash(self):
        parent = "parent@example.invalid"
        item = _Item({outlook_worker._PROPERTY_IN_REPLY_TO: f"<{parent}>"})

        headers = outlook_worker._thread_headers(item, "Re: 件名")
        _, parent_hash = outlook_worker._message_id(parent, "store", "entry")

        self.assertEqual(headers["in_reply_to_hash"], parent_hash)

    def test_digest_ignores_angle_brackets(self):
        self.assertEqual(
            outlook_worker._internet_id_digest("<same@example.invalid>"),
            outlook_worker._internet_id_digest("same@example.invalid"),
        )

    def test_forward_prefixes(self):
        self.assertTrue(outlook_worker._is_forward_subject("Fwd: 件名"))
        self.assertTrue(outlook_worker._is_forward_subject("FW：件名"))
        self.assertTrue(outlook_worker._is_forward_subject("転送: 件名"))
        self.assertFalse(outlook_worker._is_forward_subject("Re: Fwd: 件名"))
        self.assertFalse(outlook_worker._is_forward_subject("件名"))

    def test_parse_headers_joins_folded_lines(self):
        parsed = outlook_worker._parse_headers(
            "References: <one@example.invalid>\r\n <two@example.invalid>\r\n"
            "List-Id: <list.example.invalid>\r\n"
        )

        self.assertEqual(
            parsed["references"], "<one@example.invalid> <two@example.invalid>"
        )
        self.assertEqual(parsed["list-id"], "<list.example.invalid>")


class _ExchangeUser:
    def __init__(self, smtp: str):
        self.PrimarySmtpAddress = smtp


class _AddressEntry:
    def __init__(self, exchange_smtp: str = ""):
        self._exchange_smtp = exchange_smtp

    def GetExchangeUser(self):
        if not self._exchange_smtp:
            return None
        return _ExchangeUser(self._exchange_smtp)


class _Sender:
    def __init__(
        self,
        *,
        smtp_property: str = "",
        exchange_smtp: str = "",
        address: str = "",
        name: str = "",
    ):
        tag = "http://schemas.microsoft.com/mapi/proptag/0x39FE001F"
        self.PropertyAccessor = _Accessor({tag: smtp_property} if smtp_property else {})
        self.AddressEntry = _AddressEntry(exchange_smtp)
        self.Address = address
        self.Name = name


class _SenderItem:
    def __init__(self, sender: object | None, raw_sender_email: str = ""):
        self.Sender = sender
        self.SenderEmailAddress = raw_sender_email


class SenderAddressTest(unittest.TestCase):
    def test_uses_smtp_property_before_raw_sender_email(self):
        item = _SenderItem(
            _Sender(smtp_property="person@example.invalid"),
            "/O=EXCHANGELABS/CN=person",
        )

        self.assertEqual(outlook_worker._smtp_sender(item), "person@example.invalid")

    def test_uses_exchange_user_primary_smtp(self):
        item = _SenderItem(
            _Sender(exchange_smtp="member@example.invalid"),
            "/O=EXCHANGELABS/CN=member",
        )

        self.assertEqual(outlook_worker._smtp_sender(item), "member@example.invalid")

    def test_falls_back_to_raw_sender_email_when_smtp_is_unavailable(self):
        item = _SenderItem(
            _Sender(address="/O=EXCHANGELABS/CN=member"),
            "fallback@example.invalid",
        )

        self.assertEqual(outlook_worker._smtp_sender(item), "fallback@example.invalid")

    def test_handles_missing_sender(self):
        item = _SenderItem(None, "fallback@example.invalid")

        self.assertEqual(outlook_worker._smtp_sender(item), "fallback@example.invalid")

    def test_reports_when_smtp_was_resolved(self):
        item = _SenderItem(
            _Sender(smtp_property="person@example.invalid"),
            "/O=EXCHANGELABS/CN=person",
        )

        self.assertEqual(
            outlook_worker._sender_smtp(item),
            ("person@example.invalid", True),
        )

    def test_reports_when_smtp_fell_back(self):
        item = _SenderItem(
            _Sender(address="/O=EXCHANGELABS/CN=member"),
            "fallback@example.invalid",
        )

        self.assertEqual(
            outlook_worker._sender_smtp(item),
            ("fallback@example.invalid", False),
        )


class _FolderCollection:
    def __init__(self, folders: list["_Folder"]):
        self.folders = folders

    @property
    def Count(self):
        return len(self.folders)

    def Item(self, index: int):
        return self.folders[index - 1]


class _Store:
    def __init__(self, root: "_Folder"):
        self.root = root

    def GetRootFolder(self):
        return self.root


class _Folder:
    def __init__(self, name: str, entry_id: str, children: list["_Folder"] | None = None):
        self.Name = name
        self.EntryID = entry_id
        self.Folders = _FolderCollection(children or [])
        self.Store = _Store(self)


class _Namespace:
    def __init__(
        self,
        root: _Folder,
        inbox: _Folder,
        sent: _Folder,
        extras: dict[int, _Folder] | None = None,
    ):
        self.inbox = inbox
        self.sent = sent
        self.Folders = _FolderCollection([root])
        self.extras = extras or {}

    def GetDefaultFolder(self, folder_id: int):
        folders = {6: self.inbox, 5: self.sent, **self.extras}
        return folders[folder_id]


class FolderSpecTest(unittest.TestCase):
    def setUp(self):
        child = _Folder("顧客A", "child")
        junk = _Folder("迷惑メール", "junk")
        self.inbox = _Folder("受信トレイ", "inbox", [child])
        self.sent = _Folder("送信済み", "sent")
        root = _Folder("Root", "root", [self.inbox, self.sent, junk])
        store = _Store(root)
        for folder in (root, self.inbox, self.sent, child, junk):
            folder.Store = store
        self.namespace = _Namespace(root, self.inbox, self.sent, {23: junk})
        self.windows = {"inbox": 7, "sent": 30, "other": 7}
        self.max_items = {"inbox": 500, "sent": 500, "other": 500}

    def test_all_includes_subfolders_and_keeps_default_roles(self):
        specs = outlook_worker._folder_specs(
            self.namespace, ["all"], self.windows, self.max_items
        )
        roles = [(spec[0].Name, spec[1]) for spec in specs]
        self.assertIn(("受信トレイ", "inbox"), roles)
        self.assertIn(("送信済み", "sent"), roles)
        self.assertIn(("顧客A", "other"), roles)
        self.assertEqual(len(roles), len(set(roles)))

    def test_all_skips_system_folders(self):
        specs = outlook_worker._folder_specs(
            self.namespace, ["all"], self.windows, self.max_items
        )
        names = [spec[0].Name for spec in specs]
        self.assertNotIn("迷惑メール", names)

    def test_selected_paths_keep_only_chosen_folders(self):
        specs = outlook_worker._folder_specs(
            self.namespace,
            ["all"],
            self.windows,
            self.max_items,
            selected_paths=["顧客A"],
        )
        self.assertEqual([spec[0].Name for spec in specs], ["顧客A"])

    def test_all_can_include_system_folders_when_requested(self):
        specs = outlook_worker._folder_specs(
            self.namespace,
            ["all"],
            self.windows,
            self.max_items,
            skip_system_folders=False,
        )
        self.assertIn("迷惑メール", [spec[0].Name for spec in specs])

    def test_all_reads_inbox_and_sent_before_other_folders(self):
        specs = outlook_worker._folder_specs(
            self.namespace, ["all"], self.windows, self.max_items
        )
        self.assertEqual([spec[1] for spec in specs[:2]], ["inbox", "sent"])

    def test_all_with_inbox_does_not_duplicate(self):
        specs = outlook_worker._folder_specs(
            self.namespace, ["all", "inbox"], self.windows, self.max_items
        )
        names = [spec[0].Name for spec in specs]
        self.assertEqual(names.count("受信トレイ"), 1)

    def test_inbox_only_does_not_include_subfolders(self):
        specs = outlook_worker._folder_specs(
            self.namespace, ["inbox"], self.windows, self.max_items
        )
        self.assertEqual([spec[0].Name for spec in specs], ["受信トレイ"])

    def test_all_role_is_audited_as_other_window(self):
        self.assertEqual(
            outlook_worker._window_days_by_role(
                ["all"], self.windows
            ),
            {"other": 7},
        )

    def test_message_direction_uses_sender_for_moved_mail(self):
        me = {"me@example.invalid"}
        self.assertTrue(
            outlook_worker._message_is_from_me(
                "other", "ME@example.invalid", me
            )
        )
        self.assertFalse(
            outlook_worker._message_is_from_me(
                "other", "customer@example.invalid", me
            )
        )
        self.assertTrue(outlook_worker._message_is_from_me("sent", "", me))
        self.assertTrue(
            outlook_worker._message_is_from_me(
                "other", "", me, "自分", {"自分"}
            )
        )


if __name__ == "__main__":
    unittest.main()
