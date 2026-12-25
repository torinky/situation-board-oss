"""予定と空き時間の組み立て。

契約は docs/reference/view-schema.md 8章。
予定は読むだけで、作成、変更、削除、招待、承諾、辞退をしない。
空きは勤務時間から終日以外の予定を引いて計算する。終日は空きから引かない。
未回答の予定は、設定 `count_tentative` が true のときだけふさがっているとして数える。
順位には使わない。3手の工数モデルを付けるだけである。
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from . import calendar_links
from .config import (
    DEFAULT_COUNT_TENTATIVE,
    DEFAULT_DEFAULT_EFFORT_MODEL,
    source_config,
)
from .models import CalendarEvent, now_local, parse_dt, to_iso

DEFAULT_WORKDAY_START = "09:00"
DEFAULT_WORKDAY_END = "18:00"
DEFAULT_MIN_BLOCK_MINUTES = 10
DEFAULT_EFFORT_MINUTES = 30


def _clock_text(value: Any, fallback: str) -> str:
    minutes = _clock_minutes(value, -1)
    return str(value).strip() if minutes >= 0 else fallback


def _clock_minutes(value: Any, fallback: int) -> int:
    text = str(value or "").strip()
    parts = text.split(":")
    if len(parts) != 2:
        return fallback
    try:
        hour, minute = int(parts[0]), int(parts[1])
    except ValueError:
        return fallback
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return fallback
    return hour * 60 + minute


def settings(config: dict[str, Any]) -> dict[str, Any]:
    """勤務時間、空きの最短区間、未回答の扱いを設定から読む。"""
    cfg = source_config(config, "outlook_calendar")
    workday = cfg.get("workday") if isinstance(cfg.get("workday"), dict) else {}
    start = _clock_text(workday.get("start"), DEFAULT_WORKDAY_START)
    end = _clock_text(workday.get("end"), DEFAULT_WORKDAY_END)
    start_minutes = _clock_minutes(start, 9 * 60)
    end_minutes = _clock_minutes(end, 18 * 60)
    if end_minutes <= start_minutes:
        start, end = DEFAULT_WORKDAY_START, DEFAULT_WORKDAY_END
        start_minutes, end_minutes = 9 * 60, 18 * 60
    try:
        min_block = int(cfg.get("min_block_minutes") or DEFAULT_MIN_BLOCK_MINUTES)
    except (TypeError, ValueError):
        min_block = DEFAULT_MIN_BLOCK_MINUTES
    min_block = max(1, min(24 * 60, min_block))
    return {
        "start": start,
        "end": end,
        "start_minutes": start_minutes,
        "end_minutes": end_minutes,
        "min_block_minutes": min_block,
        "count_tentative": bool(cfg.get("count_tentative", DEFAULT_COUNT_TENTATIVE)),
    }


def default_effort_minutes(config: dict[str, Any]) -> int | None:
    """1手の見積り工数。未設定または不正なら None（画面は `—`）。"""
    workflow = config.get("workflow") if isinstance(config.get("workflow"), dict) else {}
    value = workflow.get("default_effort_minutes")
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        return None
    return value


def effort_model_options(config: dict[str, Any]) -> list[dict[str, Any]]:
    """設定にある工数モデルの一覧。不正な要素は落とす。"""
    workflow = config.get("workflow") if isinstance(config.get("workflow"), dict) else {}
    raw = workflow.get("effort_models")
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        model_id = item.get("id")
        label = item.get("label")
        minutes = item.get("minutes")
        if not isinstance(model_id, str) or not model_id.strip() or model_id in seen:
            continue
        if not isinstance(label, str) or not label.strip():
            continue
        if isinstance(minutes, bool) or not isinstance(minutes, int) or minutes <= 0:
            continue
        seen.add(model_id)
        out.append({"id": model_id, "label": label.strip(), "minutes": minutes})
    return out


def effort_model_map(config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in effort_model_options(config)}


def default_effort_model_id(config: dict[str, Any]) -> str | None:
    """既定の工数モデルの id。設定の一覧にあるときだけ返す。"""
    workflow = config.get("workflow") if isinstance(config.get("workflow"), dict) else {}
    models = effort_model_map(config)
    if not models:
        return None
    value = workflow.get("default_effort_model")
    if isinstance(value, str) and value in models:
        return value
    if DEFAULT_DEFAULT_EFFORT_MODEL in models:
        return DEFAULT_DEFAULT_EFFORT_MODEL
    return None


def valid_effort_model(config: dict[str, Any], value: Any) -> str | None:
    """AI が返した id のうち、設定にあるものだけを採用する。"""
    if isinstance(value, str) and value in effort_model_map(config):
        return value
    return None


def resolve_effort(config: dict[str, Any], model_id: Any) -> dict[str, Any]:
    """モデル id から、工数と型の名前を決める。無効・未設定は既定モデルへ。"""
    models = effort_model_map(config)
    if not models:
        fallback = default_effort_minutes(config)
        return {
            "effort_minutes": fallback,
            "effort_model": None,
            "effort_model_label": None,
            "effort_source": "default" if fallback is not None else "none",
        }
    chosen = valid_effort_model(config, model_id) or default_effort_model_id(config)
    if chosen is None:
        fallback = default_effort_minutes(config)
        return {
            "effort_minutes": fallback,
            "effort_model": None,
            "effort_model_label": None,
            "effort_source": "default" if fallback is not None else "none",
        }
    model = models[chosen]
    return {
        "effort_minutes": int(model["minutes"]),
        "effort_model": chosen,
        "effort_model_label": str(model["label"]),
        "effort_source": "model" if valid_effort_model(config, model_id) else "default",
    }


def _calendar_enabled(config: dict[str, Any]) -> bool:
    return bool(source_config(config, "outlook_calendar").get("enabled"))


def _events(calendar: dict[str, Any] | None) -> list[CalendarEvent]:
    raw = (calendar or {}).get("events")
    if not isinstance(raw, list):
        return []
    return [event for event in raw if isinstance(event, CalendarEvent)]


def _day_of(calendar: dict[str, Any] | None) -> date:
    """表示する日。取得時刻をその日の基準にする。無ければ今日。"""
    anchor = parse_dt((calendar or {}).get("as_of"))
    return anchor.date() if anchor is not None else now_local().date()


def _minutes_of_day(value: Any) -> int | None:
    when = parse_dt(value)
    if when is None:
        return None
    return when.hour * 60 + when.minute


def _events_on(events: list[CalendarEvent], day: date) -> list[CalendarEvent]:
    out = []
    for event in events:
        when = parse_dt(event.start_at)
        if when is not None and when.date() == day:
            out.append(event)
    out.sort(key=lambda event: event.start_at or "")
    return out


def _counted(event: CalendarEvent, count_tentative: bool) -> bool:
    return count_tentative or not event.tentative


def _is_place(event: CalendarEvent) -> bool:
    """作業場所だけを示す予定。会議として数えず、次の予定にもしない。"""
    return event.show_as == "working_elsewhere"


def _not_a_meeting(event: dict[str, Any]) -> bool:
    """画面の予定辞書で、会議として数えないもの。"""
    return event.get("show_as") in {"working_elsewhere", "free"}


def _busy(
    events: list[CalendarEvent],
    start_minutes: int,
    end_minutes: int,
    count_tentative: bool,
) -> list[tuple[int, int]]:
    """勤務時間に重なる終日以外の区間。非公開は数え、未回答は設定に従う。"""
    intervals: list[tuple[int, int]] = []
    for event in events:
        if event.all_day or not _counted(event, count_tentative):
            continue
        begin = _minutes_of_day(event.start_at)
        finish = _minutes_of_day(event.end_at)
        if begin is None or finish is None:
            continue
        begin = max(start_minutes, begin)
        finish = min(end_minutes, finish)
        if finish > begin:
            intervals.append((begin, finish))
    intervals.sort()
    merged: list[tuple[int, int]] = []
    for begin, finish in intervals:
        if merged and begin <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], finish))
        else:
            merged.append((begin, finish))
    return merged


def _free_minutes(
    events: list[CalendarEvent],
    start_minutes: int,
    end_minutes: int,
    min_block: int,
    count_tentative: bool,
) -> tuple[int, int]:
    """空きの合計と最長の連続した空き。min_block 未満の区間は数えない。"""
    gaps: list[int] = []
    cursor = start_minutes
    for begin, finish in _busy(events, start_minutes, end_minutes, count_tentative):
        if begin > cursor:
            gaps.append(begin - cursor)
        cursor = max(cursor, finish)
    if cursor < end_minutes:
        gaps.append(end_minutes - cursor)
    counted = [gap for gap in gaps if gap >= min_block]
    if not counted:
        return 0, 0
    return sum(counted), max(counted)


def _tzinfo(events: list[CalendarEvent]) -> Any:
    for event in events:
        value = parse_dt(event.start_at)
        if value is not None and value.tzinfo is not None:
            return value.tzinfo
    return now_local().tzinfo


def _iso_at(day: date, minutes: int, tz: Any) -> str:
    return datetime.combine(
        day, time(hour=minutes // 60, minute=minutes % 60), tzinfo=tz
    ).isoformat()


def _free_blocks(
    events: list[CalendarEvent],
    start_minutes: int,
    end_minutes: int,
    min_block: int,
    count_tentative: bool,
    day: date,
    tz: Any,
) -> list[dict[str, Any]]:
    """勤務時間のうち、予定が入っていない連続した区間。"""
    gaps: list[tuple[int, int]] = []
    cursor = start_minutes
    for begin, finish in _busy(events, start_minutes, end_minutes, count_tentative):
        if begin > cursor:
            gaps.append((cursor, begin))
        cursor = max(cursor, finish)
    if cursor < end_minutes:
        gaps.append((cursor, end_minutes))
    return [
        {
            "start_at": _iso_at(day, begin, tz),
            "end_at": _iso_at(day, finish, tz),
            "minutes": finish - begin,
        }
        for begin, finish in gaps
        if finish - begin >= min_block
    ]


def _duration_text(minutes: int | None) -> str:
    if minutes is None:
        return "—"
    if minutes <= 0:
        return "0分"
    hours, rest = divmod(int(minutes), 60)
    if hours and rest:
        return f"{hours}時間{rest}分"
    if hours:
        return f"{hours}時間"
    return f"{rest}分"


def _summary_line(
    status: str,
    today: dict[str, Any],
    week: list[dict[str, Any]],
    threads: list[dict[str, Any]] | None,
) -> str | None:
    """予定パネルの1文。予定が無い/取れないときは作らない。"""
    if status not in {"ok", "empty"}:
        return None
    events = [
        event
        for event in today.get("events") or []
        if isinstance(event, dict) and not _not_a_meeting(event)
    ]
    timed = [event for event in events if not event.get("all_day")]
    names = [str(event.get("subject") or "") for event in timed if event.get("subject")]
    overlap: list[str] = []
    for index, left in enumerate(timed):
        left_start = parse_dt(left.get("start_at"))
        left_end = parse_dt(left.get("end_at"))
        if left_start is None or left_end is None:
            continue
        for right in timed[index + 1 :]:
            right_start = parse_dt(right.get("start_at"))
            right_end = parse_dt(right.get("end_at"))
            if right_start is None or right_end is None:
                continue
            if left_start < right_end and right_start < left_end:
                name = str(left.get("subject") or "")
                if name and name not in overlap:
                    overlap.append(name)
                name = str(right.get("subject") or "")
                if name and name not in overlap:
                    overlap.append(name)
    due_thread = None
    today_date = str(today.get("date") or "")
    for thread in threads or []:
        if not isinstance(thread, dict) or thread.get("hidden"):
            continue
        due = thread.get("due")
        if isinstance(due, str) and due[:10] == today_date and thread.get("subject"):
            due_thread = thread
            break
    important = next(
        (event for event in timed if event.get("ticket_refs")),
        timed[0] if timed else None,
    )
    important_name = str((important or {}).get("subject") or "")
    if overlap:
        first = "・".join(dict.fromkeys(overlap[:3]))
        text = f"今日は{first}が重なる。"
        if important_name:
            text += f"{important_name}を優先する。"
    elif important_name:
        text = f"今日は{important_name}が中心。"
    else:
        text = "今日の予定はない。"
    if due_thread is not None:
        text += f"期限が今日の{str(due_thread.get('subject'))[:40]}も確認する。"
    free = today.get("free_minutes")
    if isinstance(free, int) and free > 0:
        text += f"空きは{_duration_text(free)}。"
    return text


def _event_view(event: CalendarEvent) -> dict[str, Any]:
    private = bool(event.private)
    return {
        "start_at": event.start_at,
        "end_at": event.end_at,
        "subject": "予定あり" if private else str(event.subject or ""),
        "all_day": bool(event.all_day),
        "private": private,
        "tentative": bool(event.tentative),
        "show_as": "busy" if private else event.show_as,
        "categories": [] if private else list(event.categories),
        "location": None if private else event.location,
        "ticket_refs": []
        if private
        else calendar_links.clean_ticket_refs(
            event.ticket_refs, str(event.subject or ""), private
        ),
        "online_meeting": None
        if private
        else calendar_links.online_meeting_of(event.online_meeting),
        **(
            {
                "local_action": {
                    "kind": "open_event",
                    "entry_id": event.entry_id,
                    "store_id": event.store_id,
                }
            }
            if event.entry_id
            else {}
        ),
    }


def _next_start(today_events: list[CalendarEvent], count_tentative: bool) -> str | None:
    """今日の終日以外で最初に始まる予定。未回答は設定に従う。"""
    starts = [
        parse_dt(event.start_at)
        for event in today_events
        if not event.all_day
        and not _is_place(event)
        and _counted(event, count_tentative)
        and parse_dt(event.start_at) is not None
    ]
    if not starts:
        return None
    return to_iso(min(starts))


def _week(
    cfg: dict[str, Any],
    events: list[CalendarEvent],
    day: date,
    threads: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """明日から7日。期限は表示中のスレッドだけを数える。"""
    due_by_date: dict[str, int] = {}
    for thread in threads or []:
        if not isinstance(thread, dict) or thread.get("hidden"):
            continue
        due = thread.get("due")
        if isinstance(due, str) and len(due) >= 10:
            key = due[:10]
            due_by_date[key] = due_by_date.get(key, 0) + 1
    tz = _tzinfo(events)
    out: list[dict[str, Any]] = []
    for offset in range(1, 8):
        target = day + timedelta(days=offset)
        day_events = _events_on(events, target)
        meetings = sum(
            1
            for event in day_events
            if not event.all_day
            and not _is_place(event)
            and _counted(event, cfg["count_tentative"])
        )
        free_minutes, largest_gap = _free_minutes(
            day_events,
            cfg["start_minutes"],
            cfg["end_minutes"],
            cfg["min_block_minutes"],
            cfg["count_tentative"],
        )
        date_text = target.isoformat()
        out.append(
            {
                "date": date_text,
                "meetings": meetings,
                "due": due_by_date.get(date_text, 0),
                "free_minutes": free_minutes,
                "largest_gap_minutes": largest_gap,
                "events": [_event_view(event) for event in day_events],
                "free_blocks": _free_blocks(
                    day_events,
                    cfg["start_minutes"],
                    cfg["end_minutes"],
                    cfg["min_block_minutes"],
                    cfg["count_tentative"],
                    target,
                    tz,
                ),
                "status": "ok" if day_events else "empty",
            }
        )
    return out


def build(
    config: dict[str, Any],
    calendar: dict[str, Any] | None = None,
    threads: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """calendar_cache.refresh の戻り値から、view の schedule を作る。"""
    cfg = settings(config)
    enabled = _calendar_enabled(config)
    raw_status = str((calendar or {}).get("status") or "")
    error_code = (calendar or {}).get("error")
    events = _events(calendar)
    as_of = (calendar or {}).get("as_of")
    as_of = as_of if isinstance(as_of, str) and as_of else None

    if not enabled or raw_status == "disabled":
        status = "disabled"
        error = None
    elif raw_status == "failed":
        status = "failed"
        error = str(error_code) if error_code else "unknown"
    elif raw_status == "na":
        # 一度も取得できていない。0件と混同しない。
        status = "failed"
        error = str(error_code) if error_code else "not_fetched"
    elif raw_status == "empty":
        status = "empty"
        error = None
    elif raw_status == "ok":
        status = "ok"
        error = None
    else:
        # 取得結果が無いまま来た場合も、0件として扱わない。
        status = "failed"
        error = str(error_code) if error_code else "unavailable"

    day = _day_of(calendar)
    today_events = _events_on(events, day)
    fetched = status in {"ok", "empty"} or (status == "failed" and bool(today_events))
    tz = _tzinfo(events)
    if fetched:
        free_minutes, largest_gap = _free_minutes(
            today_events,
            cfg["start_minutes"],
            cfg["end_minutes"],
            cfg["min_block_minutes"],
            cfg["count_tentative"],
        )
        next_start = _next_start(today_events, cfg["count_tentative"])
        free_blocks = _free_blocks(
            today_events,
            cfg["start_minutes"],
            cfg["end_minutes"],
            cfg["min_block_minutes"],
            cfg["count_tentative"],
            day,
            tz,
        )
    else:
        free_minutes, largest_gap, next_start = None, None, None
        free_blocks = []

    week = (
        []
        if status in {"failed", "disabled"}
        else _week(cfg, events, day, threads)
    )
    today_view = {
        "date": day.isoformat(),
        "free_minutes": free_minutes,
        "largest_gap_minutes": largest_gap,
        "next_start": next_start,
        "events": [_event_view(event) for event in today_events],
        "free_blocks": free_blocks,
    }
    return {
        "status": status,
        "enabled": enabled,
        "as_of": as_of,
        "workday": {"start": cfg["start"], "end": cfg["end"]},
        "min_block_minutes": cfg["min_block_minutes"],
        "count_tentative": cfg["count_tentative"],
        "today": today_view,
        "week": week,
        "ai_summary": _summary_line(status, today_view, week, threads),
        "error": error if status == "failed" else None,
    }


def decorate(
    view: dict[str, Any], current: dict[str, Any], config: dict[str, Any]
) -> dict[str, Any]:
    """view に schedule と threads の工数モデルを付ける。順位には使わない。"""
    view["schedule"] = current
    for thread in view.get("threads") or []:
        if not isinstance(thread, dict):
            continue
        resolved = resolve_effort(config, thread.get("effort_model"))
        thread["effort_minutes"] = resolved["effort_minutes"]
        thread["effort_model"] = resolved["effort_model"]
        thread["effort_model_label"] = resolved["effort_model_label"]
        thread["effort_source"] = resolved["effort_source"]
    return view


def ai_input(current: dict[str, Any]) -> dict[str, Any]:
    """日次要約へ渡す予定。件名、件数、空きの分だけ。場所と主催者は渡さない。"""
    if str(current.get("status")) not in {"ok", "empty"}:
        return {"status": "unavailable"}
    today = current.get("today") if isinstance(current.get("today"), dict) else {}
    events = [
        event
        for event in today.get("events") or []
        if isinstance(event, dict) and not _not_a_meeting(event)
    ]
    return {
        "status": current.get("status"),
        "date": today.get("date"),
        "count": len(events),
        "free_minutes": today.get("free_minutes"),
        "largest_gap_minutes": today.get("largest_gap_minutes"),
        "events": [
            {
                "subject": event.get("subject"),
                "all_day": bool(event.get("all_day")),
                "tentative": bool(event.get("tentative")),
            }
            for event in events
        ],
    }


def ai_week_input(current: dict[str, Any]) -> dict[str, Any]:
    """週次要約へ渡す予定。件数、空き、期限の件数だけ。場所と主催者は渡さない。"""
    if str(current.get("status")) not in {"ok", "empty"}:
        return {"status": "unavailable"}
    today = current.get("today") if isinstance(current.get("today"), dict) else {}
    events = [
        event
        for event in today.get("events") or []
        if isinstance(event, dict) and not _not_a_meeting(event)
    ]
    as_of = parse_dt(current.get("as_of"))

    def event_input(event: dict[str, Any]) -> dict[str, Any]:
        end = parse_dt(event.get("end_at"))
        completed = bool(as_of is not None and end is not None and end <= as_of)
        return {
            "subject": event.get("subject"),
            "start_at": event.get("start_at"),
            "end_at": event.get("end_at"),
            "all_day": bool(event.get("all_day")),
            "tentative": bool(event.get("tentative")),
            "completed": completed,
        }

    week = []
    for day in current.get("week") or []:
        if not isinstance(day, dict):
            continue
        week.append(
            {
                "date": day.get("date"),
                "meetings": day.get("meetings"),
                "due": day.get("due"),
                "free_minutes": day.get("free_minutes"),
                "largest_gap_minutes": day.get("largest_gap_minutes"),
                "events": [
                    event_input(event)
                    for event in day.get("events") or []
                    if isinstance(event, dict) and not _not_a_meeting(event)
                ],
            }
        )
    return {
        "status": current.get("status"),
        "as_of": current.get("as_of"),
        "workday": current.get("workday"),
        "today": {
            "date": today.get("date"),
            "count": len(events),
            "free_minutes": today.get("free_minutes"),
            "largest_gap_minutes": today.get("largest_gap_minutes"),
            "events": [event_input(event) for event in events],
        },
        "week": week,
    }
