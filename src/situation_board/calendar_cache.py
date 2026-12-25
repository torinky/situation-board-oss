"""予定のローカルキャッシュ。

保存するのは、時刻、件名、終日・仮・非公開の別、場所、Teams の参加 URL、
件名の明示番号だけ。本文、参加者、主催者、添付は保存しない。
非公開の予定は、ワーカーの時点で件名を「予定あり」にし、場所、URL、番号を落とす。
取得に失敗したときは、前回の予定を消さずに `as of` を添えて返す。
"""

from __future__ import annotations

import json
import os
from datetime import timedelta
from pathlib import Path
from typing import Any

from . import calendar_links, sources
from .config import app_data_dir, source_config
from .models import (
    CalendarEvent,
    CalendarLoadResult,
    calendar_categories,
    calendar_show_as,
    now_local,
    parse_dt,
    to_iso,
)

CACHE_NAME = "calendar-cache.json"
CACHE_VERSION = 3


def cache_path(config: dict[str, Any]) -> Path:
    return app_data_dir(config) / CACHE_NAME


def _event_dict(event: CalendarEvent) -> dict[str, Any]:
    meeting = None if event.private else calendar_links.online_meeting_of(event.online_meeting)
    return {
        "id": event.id,
        "start_at": event.start_at,
        "end_at": event.end_at,
        "subject": event.subject,
        "all_day": bool(event.all_day),
        "private": bool(event.private),
        "tentative": bool(event.tentative),
        "show_as": event.show_as,
        "categories": [] if event.private else list(event.categories),
        "location": event.location,
        "ticket_refs": [] if event.private else list(event.ticket_refs),
        "online_meeting_provider": meeting["provider"] if meeting else None,
        "online_meeting_url": meeting["url"] if meeting else None,
        "entry_id": event.entry_id,
        "store_id": event.store_id,
    }


def _event_from(raw: dict[str, Any]) -> CalendarEvent | None:
    if not isinstance(raw, dict):
        return None
    start = raw.get("start_at")
    if not isinstance(start, str) or parse_dt(start) is None:
        return None
    end = raw.get("end_at")
    subject = str(raw.get("subject") or "")
    private = bool(raw.get("private"))
    meeting = None
    if not private:
        meeting = calendar_links.online_meeting_of(
            {
                "provider": raw.get("online_meeting_provider"),
                "url": raw.get("online_meeting_url"),
            }
        )
    return CalendarEvent(
        id=str(raw.get("id") or ""),
        start_at=start,
        end_at=end if isinstance(end, str) and parse_dt(end) else None,
        subject=subject,
        all_day=bool(raw.get("all_day")),
        private=private,
        tentative=bool(raw.get("tentative")),
        show_as=calendar_show_as(raw.get("show_as"), bool(raw.get("tentative"))),
        categories=[] if private else calendar_categories(raw.get("categories")),
        location=raw.get("location") if isinstance(raw.get("location"), str) else None,
        ticket_refs=calendar_links.clean_ticket_refs(raw.get("ticket_refs"), subject, private),
        online_meeting=meeting,
        entry_id=raw.get("entry_id") if isinstance(raw.get("entry_id"), str) else None,
        store_id=raw.get("store_id") if isinstance(raw.get("store_id"), str) else None,
    )


def _read(config: dict[str, Any]) -> dict[str, Any]:
    try:
        value = json.loads(cache_path(config).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _write(config: dict[str, Any], data: dict[str, Any]) -> None:
    path = cache_path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def _cfg(config: dict[str, Any]) -> dict[str, Any]:
    value = source_config(config, "outlook_calendar")
    return value if isinstance(value, dict) else {}


def _events(data: dict[str, Any]) -> list[CalendarEvent]:
    events = []
    for raw in data.get("events") or []:
        event = _event_from(raw)
        if event is not None:
            events.append(event)
    return events


def _prune(config: dict[str, Any], events: list[CalendarEvent], as_of: str) -> list[CalendarEvent]:
    days = max(1, min(365, int(_cfg(config).get("retention_days") or 30)))
    anchor = parse_dt(as_of)
    if anchor is None:
        return events
    floor = anchor - timedelta(days=days)
    unique: dict[str, CalendarEvent] = {}
    for index, event in enumerate(events):
        if (parse_dt(event.start_at) or anchor) < floor:
            continue
        key = event.id or f"{event.start_at}|{event.subject}|{index}"
        unique[key] = event
    kept = list(unique.values())
    kept.sort(key=lambda event: event.start_at or "")
    return kept


def save(config: dict[str, Any], result: CalendarLoadResult) -> dict[str, Any]:
    """成功した取得だけを保存する。失敗では前回を消さない。"""
    events = _prune(config, result.events, result.as_of)
    data = {
        "version": CACHE_VERSION,
        "as_of": result.as_of,
        "status": "empty" if not events else "ok",
        "error": None,
        "saved_at": to_iso(now_local()),
        "events": [_event_dict(event) for event in events],
    }
    try:
        _write(config, data)
    except OSError:
        # 書けなかった予定を保存済みとして扱わない。
        return _read(config)
    return data


def load(config: dict[str, Any]) -> dict[str, Any]:
    """保存済みの予定を返す。無いときは status=na。"""
    return _snapshot(_read(config))


def _snapshot(data: dict[str, Any]) -> dict[str, Any]:
    if data and data.get("version") != CACHE_VERSION:
        # 古い版の項目は、利用者に見せない。次の取得で作り直す。
        data = {}
    events = _events(data)
    return {
        "status": str(data.get("status") or ("na" if not events else "ok")),
        "as_of": data.get("as_of"),
        "error": data.get("error"),
        "saved_at": data.get("saved_at"),
        "events": events,
        "stale": False,
    }


def refresh(
    config: dict[str, Any],
    *,
    force_dummy: bool = False,
) -> dict[str, Any]:
    """予定を読み直す。失敗しても前回の予定を返す。"""
    if not bool(_cfg(config).get("enabled")):
        return _snapshot({"version": CACHE_VERSION, "status": "disabled"})
    try:
        result = sources.load_calendar(config, force_dummy=force_dummy)
    except sources.SourceError as exc:
        previous = load(config)
        return {
            **previous,
            "status": "failed",
            "error": exc.code,
            "stale": bool(previous["events"]),
        }
    except Exception as exc:  # noqa: BLE001 - 取得の失敗で本体を止めない
        previous = load(config)
        return {
            **previous,
            "status": "failed",
            "error": type(exc).__name__,
            "stale": bool(previous["events"]),
        }
    if result.status == "disabled":
        return _snapshot({"version": CACHE_VERSION, "status": "disabled"})
    return _snapshot(save(config, result))
