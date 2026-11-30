"""日次要約の保存と、週次要約に渡す7日分の取り出し。

SQLite の `digest` テーブルを入れるまでの暫定保存である。
`data/digests.json` に日ごとの要約を置き、週次はこの要約だけを材料にする。
メール本文を丸ごと保存しない。要約文、根拠の短い引用、件数だけを保存する。
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from typing import Any

from .config import app_data_dir
from .models import parse_dt, to_iso, now_local

STORE_VERSION = 1
STORE_NAME = "digests.json"
KEEP_DAYS = 14


def _path(config: dict[str, Any]) -> Path:
    return app_data_dir(config) / STORE_NAME


def _empty() -> dict[str, Any]:
    return {"version": STORE_VERSION, "updated_at": None, "days": {}, "weekly": None}


def load(config: dict[str, Any]) -> dict[str, Any]:
    path = _path(config)
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return _empty()
    if not isinstance(data, dict) or not isinstance(data.get("days"), dict):
        return _empty()
    data.setdefault("version", STORE_VERSION)
    data.setdefault("updated_at", None)
    data.setdefault("weekly", None)
    return data


def save(config: dict[str, Any], store: dict[str, Any]) -> Path:
    path = _path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    store["version"] = STORE_VERSION
    store["updated_at"] = to_iso(now_local())
    prune(store, KEEP_DAYS)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(store, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
    return path


def day_key(value: Any) -> str | None:
    dt = parse_dt(value)
    return dt.date().isoformat() if dt else None


def today_key() -> str:
    return date.today().isoformat()


def recent_keys(end: str | None, days: int) -> list[str]:
    """end の日を含む、古い順の日付キー。"""
    dt = parse_dt(end) or now_local()
    count = max(1, min(31, int(days)))
    return [(dt.date()).fromordinal(dt.date().toordinal() - offset).isoformat() for offset in range(count - 1, -1, -1)]


def current_week(
    store: dict[str, Any], end: str | None, days: int, prompt_version: str | None = None
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    by_day = store.get("days") if isinstance(store.get("days"), dict) else {}
    for key in recent_keys(end, days):
        item = by_day.get(key)
        if not isinstance(item, dict) or not item.get("headline"):
            continue
        if prompt_version and item.get("prompt_version") != prompt_version:
            continue
        out.append(item)
    return out


def put_day(store: dict[str, Any], key: str, digest: dict[str, Any]) -> None:
    days = store.setdefault("days", {})
    if not isinstance(days, dict):
        days = {}
        store["days"] = days
    days[key] = digest


def put_weekly(store: dict[str, Any], digest: dict[str, Any]) -> None:
    store["weekly"] = digest


def missing_key(
    store: dict[str, Any], end: str | None, days: int, prompt_version: str | None = None
) -> str | None:
    """直近 days 日のうち、まだ日次要約がない最も古い日。

    prompt_version を渡したときは、識別子が違う日次も未作成として扱う。
    """
    by_day = store.get("days") if isinstance(store.get("days"), dict) else {}
    for key in recent_keys(end, days):
        item = by_day.get(key)
        if not isinstance(item, dict):
            return key
        if prompt_version and item.get("prompt_version") != prompt_version:
            return key
    return None


def prune(store: dict[str, Any], keep_days: int) -> None:
    days = store.get("days")
    if not isinstance(days, dict):
        store["days"] = {}
        return
    try:
        keep = max(1, int(keep_days))
    except (TypeError, ValueError):
        keep = KEEP_DAYS
    keys = sorted(days)
    for key in keys[:-keep]:
        days.pop(key, None)
