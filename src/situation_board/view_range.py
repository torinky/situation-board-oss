"""表示期間で view を絞る。

スレッド、案件、件数、分割候補、要約を同じ期間にそろえる。
非表示のスレッドは、表示用の threads から外す。非表示トレイの情報は残す。
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta
from typing import Any

from . import triage
from .categories import category_defs
from .models import parse_dt, to_iso

RANGE_OPTIONS = (1, 3, 7, 14, 30)


def _when(thread: dict[str, Any], end: datetime | None) -> datetime | None:
    value = parse_dt(thread.get("last_at"))
    if value is not None:
        return value
    elapsed = thread.get("elapsed_days")
    if end is not None and isinstance(elapsed, int):
        return end - timedelta(days=max(0, elapsed))
    return None


def _counts(
    threads: list[dict[str, Any]], categories: list[dict[str, Any]] | None = None
) -> dict[str, int]:
    out: dict[str, int] = {"threads": len(threads), "new": 0, "updated": 0}
    for item in categories if isinstance(categories, list) and categories else category_defs(None):
        if isinstance(item, dict) and item.get("id"):
            out[str(item["id"])] = 0
    for thread in threads:
        category = thread.get("category")
        key = str(category) if category in out else "unknown"
        if key not in out:
            out["unknown"] = 0
        out[key] += 1
        if thread.get("new") is True:
            out["new"] += 1
        elif thread.get("changed"):
            out["new"] += 1
        if thread.get("updated") is True:
            out["updated"] += 1
    return out


def _scope_label(days: int) -> str:
    return {1: "今日", 3: "3日", 7: "今週", 14: "14日", 30: "30日"}.get(days, f"{days}日")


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
    all_threads = [t for t in view.get("threads") or [] if isinstance(t, dict)]
    end = parse_dt(view.get("as_of")) or parse_dt(view.get("generated_at"))
    if end is None:
        end = datetime.now().astimezone()

    base_threads = [t for t in all_threads if not t.get("hidden")]
    times = [value for value in (_when(t, end) for t in base_threads) if value is not None]
    oldest = min(times) if times else None
    start = end - timedelta(days=days)
    if oldest is not None and start < oldest:
        start = oldest
    kept: list[dict[str, Any]] = []
    for thread in base_threads:
        when = _when(thread, end)
        if when is None or when >= start:
            kept.append(thread)
    ids = {str(t.get("id")) for t in kept if t.get("id")}
    out["threads"] = kept
    out["splits"] = [
        s for s in view.get("splits") or []
        if isinstance(s, dict) and str(s.get("thread_id")) in ids
    ]
    out["counts"] = _counts(kept, view.get("categories"))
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
        "summaries_days": days,
    }
    out["meta"] = meta
    return out


__all__ = ["RANGE_OPTIONS", "filter_view"]
