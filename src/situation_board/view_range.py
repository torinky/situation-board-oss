"""表示期間で view を絞る。

スレッド、案件、件数、分割候補、要約を同じ期間にそろえる。
非表示のスレッドは、表示用の threads から外す。非表示トレイの情報は残す。
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any

from . import triage
from .models import calendar_start, parse_dt, thread_time, to_iso

RANGE_OPTIONS = (1, 3, 7, 14, 30)


def _scope_label(days: int) -> str:
    return "今日" if days == 1 else f"{days}日"


def _summary_for(view: dict[str, Any], days: int, key: str) -> dict[str, Any] | None:
    """AI の日次・週次要約を、表示期間の変更で捨てない。

    AI が成功していれば、その結果を正本にする。
    期間ごとの AI を使わずに作った要約は、AI がないときの代替に使う。
    """
    original = view.get(key)
    if isinstance(original, dict) and original.get("status") in {"ok", "stale"}:
        return deepcopy(original)
    summaries = view.get("range_summaries")
    if isinstance(summaries, dict):
        item = summaries.get(str(days))
        if isinstance(item, dict) and isinstance(item.get(key), dict):
            return deepcopy(item[key])
    return deepcopy(original) if isinstance(original, dict) else None


def filter_view(view: dict[str, Any], days: int) -> dict[str, Any]:
    """days 日分の表示用 view を返す。元の dict は変更しない。"""
    if not isinstance(view, dict):
        return view
    days = max(1, min(90, int(days)))
    out = deepcopy(view)
    all_threads = [t for t in out.get("threads") or [] if isinstance(t, dict)]
    end = parse_dt(view.get("as_of")) or parse_dt(view.get("generated_at"))
    if end is None:
        end = datetime.now().astimezone()

    start = calendar_start(end, days)
    kept: list[dict[str, Any]] = []
    oldest = None
    for thread in all_threads:
        if thread.get("hidden"):
            continue
        when = thread_time(thread.get("last_at"), thread.get("elapsed_days"), end)
        if when is not None and when <= end and (oldest is None or when < oldest):
            oldest = when
        if when is None or start <= when <= end:
            kept.append(thread)
    ids = {str(t.get("id")) for t in kept if t.get("id")}
    out["threads"] = kept
    out["splits"] = [
        s for s in out.get("splits") or []
        if isinstance(s, dict) and str(s.get("thread_id")) in ids
    ]
    out["counts"] = triage.thread_counts(kept, view.get("categories"))
    out["period"] = {"start": to_iso(start), "end": to_iso(end)}
    out["scope"] = {
        "days": days,
        "label": _scope_label(days),
        "start": to_iso(start),
        "end": to_iso(end),
        "options": list(RANGE_OPTIONS),
        "summaries_days": days,
    }
    out["hidden"] = deepcopy(
        view.get("hidden") or {"count": 0, "cases": [], "threads": [], "updated_at": None}
    )
    brief = _summary_for(view, days, "brief")
    weekly = _summary_for(view, days, "weekly")
    if brief is not None:
        out["brief"] = brief
    if weekly is not None:
        out["weekly"] = weekly
    if weekly and weekly.get("status") in {"ok", "stale"}:
        out["scope"]["summaries_days"] = 7
    triage.enrich_filtered(out, view)

    meta = deepcopy(view.get("meta") if isinstance(view.get("meta"), dict) else {})
    old_display = meta.get("display") if isinstance(meta.get("display"), dict) else {}
    available = 0
    if oldest is not None:
        available = max(0, (end.date() - oldest.date()).days + 1)
    meta["display"] = {
        **old_display,
        "days": days,
        "available_days": available,
        "oldest": to_iso(oldest),
        "range_options": list(RANGE_OPTIONS),
        "summaries_days": out["scope"]["summaries_days"],
    }
    out["meta"] = meta
    return out


__all__ = ["RANGE_OPTIONS", "filter_view"]
