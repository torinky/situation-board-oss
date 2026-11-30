"""予定の明示番号と Teams 参加 URL の検証テスト。

実在の会議や URL は使わない。匿名の文字列だけを使う。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import calendar_links  # noqa: E402


class CalendarLinksTest(unittest.TestCase):
    def test_event_ticket_refs_are_prefixed_and_deduped(self):
        refs = calendar_links.event_ticket_refs(
            "A案件 REDMINE-10001 と GITLAB-45、redmine-10001、#123"
        )
        self.assertEqual(refs, ["REDMINE-10001", "GITLAB-45"])

    def test_event_ticket_refs_ignore_bare_numbers(self):
        self.assertEqual(calendar_links.event_ticket_refs("#123 と 123"), [])

    def test_clean_ticket_refs_parses_subject_when_missing(self):
        self.assertEqual(
            calendar_links.clean_ticket_refs(None, "B案件 SUPPORT-9"), ["SUPPORT-9"]
        )

    def test_private_ticket_refs_are_empty(self):
        self.assertEqual(
            calendar_links.clean_ticket_refs(["REDMINE-1"], "REDMINE-1", True), []
        )

    def test_safe_teams_url_allows_expected_hosts(self):
        for host in (
            "teams.microsoft.com",
            "teams.live.com",
            "teams.cloud.microsoft",
            "teams.microsoft.us",
            "x.teams.microsoft.us",
        ):
            url = f"https://{host}/l/meetup-join/abc"
            self.assertEqual(calendar_links.safe_teams_url(url), url)

    def test_safe_teams_url_rejects_other_hosts_and_schemes(self):
        for url in (
            "http://teams.microsoft.com/l/meetup-join/abc",
            "https://teams.example.com/l/meetup-join/abc",
            "https://teams.microsoft.com.evil.example/l/meetup-join/abc",
            "https://evilteams.microsoft.us/l/meetup-join/abc",
            "https://user:@teams.microsoft.com/l/meetup-join/abc",
            "https://teams.microsoft.com:8443/l/meetup-join/abc",
        ):
            self.assertIsNone(calendar_links.safe_teams_url(url), url)

    def test_extract_teams_url_strips_trailing_punctuation(self):
        body = "参加はこちら: https://teams.microsoft.com/l/meetup-join/abc?context=x)."
        self.assertEqual(
            calendar_links.extract_teams_url(body),
            "https://teams.microsoft.com/l/meetup-join/abc?context=x",
        )

    def test_extract_teams_url_unescapes_html_entities(self):
        body = "https://teams.microsoft.com/l/meetup-join/abc?a=1&amp;b=2"
        self.assertEqual(
            calendar_links.extract_teams_url(body),
            "https://teams.microsoft.com/l/meetup-join/abc?a=1&b=2",
        )

    def test_extract_teams_url_ignores_unlisted_link(self):
        body = "https://example.invalid/l/meetup-join/abc"
        self.assertIsNone(calendar_links.extract_teams_url(body))

    def test_online_meeting_requires_teams_provider(self):
        url = "https://teams.microsoft.com/l/meetup-join/abc"
        self.assertEqual(
            calendar_links.online_meeting_of({"provider": "teams", "url": url}),
            {"provider": "teams", "url": url},
        )
        self.assertIsNone(
            calendar_links.online_meeting_of({"provider": "zoom", "url": url})
        )


if __name__ == "__main__":
    unittest.main()
