"""Outlook ワーカーの返信ヘッダ抽出を、COM なしで確かめる。"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import outlook_worker  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
