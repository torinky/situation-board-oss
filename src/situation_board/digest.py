"""1日要約と1週間要約。

v0.1 は AI を使わずに作った要約だけ。AI の要約は、接続できたときに
同じ形へ差し替える（docs/12 の契約）。
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from .models import Thread


def _short(text: str, limit: int = 40) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


_FALLBACK_NOTICES = {
    "startup": "起動時は AI を使いません。更新すると AI の要約に切り替わります。",
    "disabled": "AI を使わない設定です。",
    "unavailable": "AI を利用できないため、ルールで要約した。",
}


def _fallback_notice(cause: str | None) -> str:
    """要約を作れなかった理由だけを返す。様式はヘッダに出す。"""
    return _FALLBACK_NOTICES.get(str(cause or ""), _FALLBACK_NOTICES["unavailable"])


def note_importance(thread: Thread | None, default: str = "mid") -> str:
    """重要度は AI に決めさせず、期限・分類・経過日数から決める。"""
    if thread is None:
        return default
    if thread.importance == "high":
        return "high"
    if thread.due:
        try:
            days = (date.fromisoformat(thread.due) - date.today()).days
        except ValueError:
            days = 99
        if days <= 2:
            return "high"
    elapsed = thread.elapsed_days or 0
    if thread.category == "act" and elapsed >= 2:
        return "high"
    if thread.category == "wait" and elapsed >= 3:
        return "high"
    if thread.category in {"act", "wait"} or thread.unread:
        return "mid"
    return "low"


def overview_from_notes(
    activity: list[dict[str, Any]],
    report: list[dict[str, Any]],
    insights: list[dict[str, Any]],
    work: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    def first(items: list[dict[str, Any]]) -> str | None:
        if not items:
            return None
        text = str(items[0].get("text") or "").strip()
        return _short(text, 120) if text else None

    return {
        "activity": first(activity),
        "report": first(report),
        "insights": first(insights),
        "work": {key: first(work.get(key) or []) for key in ("done", "received", "doing", "blocked")},
    }


def _bullet(kind: str, text: str, thread: Thread | None = None) -> dict[str, Any]:
    return {
        "kind": kind,
        "text": _short(text, 120),
        "thread_id": thread.id if thread else None,
        "evidence": _evidence(thread),
        "confidence": None,
        "importance": note_importance(thread),
    }


def _evidence(thread: Thread | None) -> str | None:
    if thread is None or not thread.evidence:
        return None
    return thread.evidence if thread.evidence in (thread.excerpt or "") else None


def _note(text: str, thread: Thread | None = None, evidence: str | None = None) -> dict[str, Any]:
    return {
        "text": _short(text, 160),
        "thread_id": thread.id if thread else None,
        "evidence": evidence if evidence is not None else _evidence(thread),
        "confidence": None,
        "importance": note_importance(thread),
    }


def _sent_messages(thread: Thread) -> list[Any]:
    return [m for m in thread.messages if getattr(m, "is_from_me", False)]


def _activity_notes(threads: list[Thread], limit: int) -> list[dict[str, Any]]:
    active = [t for t in threads if _sent_messages(t)]
    active.sort(key=lambda t: t.last_at or "", reverse=True)
    notes: list[dict[str, Any]] = []
    for thread in active[:limit]:
        sent = _sent_messages(thread)
        last = sorted(sent, key=lambda m: str(getattr(m, "when", "") or ""))[-1]
        body = _short(str(getattr(last, "body", "") or ""), 60)
        suffix = f" 直近は「{body}」。" if body else ""
        notes.append(_note(f"{thread.subject} で自分から {len(sent)} 通送っている。{suffix}", thread))
    return notes


def _report_notes(threads: list[Thread], limit: int) -> list[dict[str, Any]]:
    act = [t for t in threads if t.category == "act"]
    wait = [t for t in threads if t.category == "wait"]
    notes: list[dict[str, Any]] = []
    for thread in act[:limit]:
        due = f" 期限は {thread.due}。" if thread.due else ""
        notes.append(_note(f"{thread.subject} は自分が対応中。{due}", thread))
    for thread in wait:
        if len(notes) >= limit:
            break
        notes.append(_note(f"{thread.subject} は相手の返信待ち。", thread))
    return notes


def _work_notes(threads: list[Thread], limit: int) -> dict[str, list[dict[str, Any]]]:
    """決定的なルールだけで、やった・受けた・進行中・詰まりを分ける。"""
    act = [t for t in threads if t.category == "act"]
    wait = [t for t in threads if t.category == "wait"]
    received = [t for t in threads if t.category in {"act", "read"} and t.last_from != "自分"]
    doing = [t for t in act if not t.due]
    blocked = [t for t in wait if (t.elapsed_days or 0) >= 2]
    blocked += [t for t in act if t.due and all(t.id != x.id for x in blocked)]

    def notes(items: list[Thread], text: str) -> list[dict[str, Any]]:
        return [_note(text.format(subject=t.subject), t) for t in items[:limit]]

    return {
        "done": [],
        "received": notes(received, "{subject} を受け取った。"),
        "doing": notes(doing, "{subject} を進めている。"),
        "blocked": notes(blocked, "{subject} が止まっている。"),
    }


def _insight_notes(threads: list[Thread], counts: dict[str, int], limit: int) -> list[dict[str, Any]]:
    act = [t for t in threads if t.category == "act"]
    wait = [t for t in threads if t.category == "wait"]
    due = [t for t in threads if t.due and t.category in {"act", "wait"}]
    high = [t for t in threads if t.importance == "high"]
    notes: list[dict[str, Any]] = []
    if act:
        notes.append(_note(f"自分が動く対象が {len(act)} 件ある。上から順に返信する。", act[0]))
    if wait:
        longest = max(wait, key=lambda t: t.elapsed_days or 0)
        notes.append(_note(f"返信待ちが {len(wait)} 件。最も長いもので {longest.elapsed_days or 0} 日止まっている。", longest))
    if due:
        notes.append(_note(f"期限付きが {len(due)} 件。直近は {due[0].due}。", due[0]))
    if high and len(notes) < limit:
        notes.append(_note(f"重要として拾ったスレッドが {len(high)} 件ある。", high[0]))
    if not notes:
        notes.append(_note(f"対象は {counts['threads']} 件。目立つ偏りはない。"))
    return notes[:limit]


def build_brief(
    threads: list[Thread],
    counts: dict[str, int],
    ai_available: bool = False,
    fallback_cause: str = "unavailable",
) -> dict[str, Any]:
    act = [t for t in threads if t.category == "act"]
    wait = [t for t in threads if t.category == "wait"]
    due = [t for t in threads if t.due and t.category in {"act", "wait"}]
    high = [t for t in threads if t.importance == "high"]

    if act:
        headline = f"{_short(act[0].subject, 32)} への対応が今日の中心。"
    elif wait:
        headline = "相手の返信待ちが中心。"
    else:
        headline = "今日は大きな動きがない。"

    bullets: list[dict[str, Any]] = []
    for thread in act[:3]:
        suffix = f" 期限は {thread.due}。" if thread.due else ""
        bullets.append(_bullet("decision" if thread.due else "change", f"{thread.subject} で返信が必要。{suffix}", thread))
    for thread in wait[:2]:
        bullets.append(_bullet("waiting", f"{thread.subject} の返信を待っている。", thread))
    for thread in due[:2]:
        if all(b["thread_id"] != thread.id for b in bullets):
            bullets.append(_bullet("risk", f"{thread.subject} は期限が近い（{thread.due}）。", thread))
    if high:
        bullets.append(_bullet("risk", f"重要として拾ったスレッドが {len(high)} 件ある。", high[0]))
    if not bullets:
        bullets.append(_bullet("count", f"新着 {counts['new']} 件。動く対象はない。", None))

    activity = _activity_notes(threads, 3)
    report = _report_notes(threads, 2)
    insights = _insight_notes(threads, counts, 3)
    work = _work_notes(threads, 3)
    if not activity:
        activity = [_note("今日、自分から送ったメールはない。")]
    if not report:
        report = [_note("上長にすぐ共有する事項はない。")]

    return {
        "status": "ok" if ai_available else "fallback",
        "headline": headline,
        "overview": overview_from_notes(activity, report, insights, work),
        "activity": activity,
        "report": report,
        "insights": insights,
        "work": work,
        "bullets": bullets[:7],
        "unknowns": [],
        "notice": None if ai_available else _fallback_notice(fallback_cause),
        "notice_cause": None if ai_available else str(fallback_cause or "unavailable"),
    }


def _schedule_summary(schedule: dict[str, Any] | None) -> dict[str, Any] | None:
    """WEEK に添える予定の AI を使わずに作った要約。予定が取れないときは作らない。"""
    if not isinstance(schedule, dict) or schedule.get("status") not in {"ok", "empty"}:
        return None
    week = [day for day in schedule.get("week") or [] if isinstance(day, dict)]
    meetings = sum(int(day.get("meetings") or 0) for day in week)
    due = sum(int(day.get("due") or 0) for day in week)
    tight = sorted(
        (
            (int(day.get("free_minutes") or 0), str(day.get("date") or ""))
            for day in week
            if int(day.get("free_minutes") or 0) < 120
        ),
        key=lambda item: item[0],
    )[:2]
    parts = [f"これから7日は予定{meetings}件、期限{due}件。"]
    if tight:
        parts.append(
            "空きが少ないのは"
            + "、".join(f"{date_text[5:]}（空き{minutes}分）" for minutes, date_text in tight)
            + "。"
        )
    return {
        "status": schedule.get("status"),
        "text": "".join(parts),
        "meetings": meetings,
        "due": due,
    }


def build_weekly(
    threads: list[Thread],
    counts: dict[str, int],
    ai_available: bool = False,
    fallback_cause: str = "unavailable",
    schedule: dict[str, Any] | None = None,
) -> dict[str, Any]:
    act = [t for t in threads if t.category == "act"]
    wait = [t for t in threads if t.category == "wait"]
    read = [t for t in threads if t.category == "read"]
    due = [t for t in threads if t.due]
    high = [t for t in threads if t.importance == "high"]

    bullets: list[dict[str, Any]] = []
    if act:
        bullets.append(_bullet("risk", f"自分が止めているスレッドが {len(act)} 件。", act[0]))
    if wait:
        bullets.append(_bullet("waiting", f"相手待ちが {len(wait)} 件。長いものから確認する。", wait[0]))
    if due:
        bullets.append(_bullet("change", f"期限付きが {len(due)} 件。直近は {due[0].due}。", due[0]))
    if high:
        bullets.append(_bullet("risk", f"重要スレッドが {len(high)} 件。", high[0]))
    if read:
        bullets.append(_bullet("count", f"読むだけでよいスレッドが {len(read)} 件。", read[0]))
    bullets.append(_bullet("done", f"対象期間のスレッドは {counts['threads']} 件、新着は {counts['new']} 件。", None))

    activity = _activity_notes(threads, 5)
    report = _report_notes(threads, 3)
    insights = _insight_notes(threads, counts, 4)
    work = _work_notes(threads, 5)
    if not activity:
        activity = [_note("この1週間で、自分から送ったメールはない。")]
    if not report:
        report = [_note("上長にすぐ共有する事項はない。")]

    return {
        "status": "ok" if ai_available else "fallback",
        "headline": "1週間の偏りと、来週に持ち越すものを確認する。",
        "overview": overview_from_notes(activity, report, insights, work),
        "activity": activity,
        "report": report,
        "insights": insights,
        "work": work,
        "bullets": bullets[:8],
        "schedule": _schedule_summary(schedule),
        "unknowns": [],
        "notice": None if ai_available else _fallback_notice(fallback_cause),
        "notice_cause": None if ai_available else str(fallback_cause or "unavailable"),
    }
