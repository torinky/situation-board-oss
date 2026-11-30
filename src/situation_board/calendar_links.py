"""予定の件名と本文から、明示番号と Teams 参加 URL だけを取り出す。

本文は Teams の参加 URL を探すためだけに読み、保存しない。
URL は https と許可したホストだけを通す。
"""

from __future__ import annotations

import html
import re
from typing import Any
from urllib.parse import urlsplit, urlunsplit

TEAMS_HOSTS = frozenset(
    {
        "teams.microsoft.com",
        "teams.live.com",
        "teams.cloud.microsoft",
    }
)
_TEAMS_SUFFIX = ".teams.microsoft.us"
_EVENT_TICKET_RE = re.compile(
    r"(?<![A-Z0-9-])((?:REDMINE|GITLAB|SUPPORT)-\d{1,8})(?![0-9])", re.I
)
_URL_RE = re.compile(r"https://[^\s<>\"']+", re.I)
_TRAILING = ").,;]}>"


def event_ticket_refs(subject: str) -> list[str]:
    """予定の件名から、接頭辞付きの明示番号だけを拾う。"""
    found: list[str] = []
    for match in _EVENT_TICKET_RE.finditer(subject or ""):
        value = match.group(1).upper()
        if value not in found:
            found.append(value)
    return found


def clean_ticket_refs(values: Any, subject: str = "", private: bool = False) -> list[str]:
    """保存済みの番号を検証する。無ければ件名から拾う。非公開は空。"""
    if private:
        return []
    found: list[str] = []
    if isinstance(values, list):
        for raw in values:
            if not isinstance(raw, str):
                continue
            for match in _EVENT_TICKET_RE.finditer(raw):
                value = match.group(1).upper()
                if value not in found:
                    found.append(value)
    return found or event_ticket_refs(subject)


def _allowed_host(host: str) -> bool:
    host = host.lower().rstrip(".")
    return (
        host in TEAMS_HOSTS
        or host == "teams.microsoft.us"
        or host.endswith(_TEAMS_SUFFIX)
    )


def safe_teams_url(value: Any) -> str | None:
    """https で許可ホストの URL だけを返す。"""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parts = urlsplit(text)
        host = (parts.hostname or "").lower()
        port = parts.port
    except ValueError:
        return None
    if parts.scheme.lower() != "https" or not host:
        return None
    if parts.username is not None or parts.password is not None:
        return None
    if port not in (None, 443):
        return None
    if not _allowed_host(host):
        return None
    return urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, parts.fragment))


def extract_teams_url(body: Any) -> str | None:
    """本文から最初の安全な Teams 参加 URL を返す。"""
    text = html.unescape(str(body or ""))
    for match in _URL_RE.finditer(text):
        candidate = match.group(0).rstrip(_TRAILING)
        url = safe_teams_url(candidate)
        if url:
            return url
    return None


def online_meeting_of(raw: Any) -> dict[str, str] | None:
    """保存・受信した online_meeting を検証して返す。"""
    if not isinstance(raw, dict) or raw.get("provider") != "teams":
        return None
    url = safe_teams_url(raw.get("url"))
    return {"provider": "teams", "url": url} if url else None
