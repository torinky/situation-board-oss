"""前回の起動時のスレッド状態。

新着と更新は「前回のビルド」ではなく「前回の起動時」と比べる。
自動整理は数分おきにビルドするため、ビルドのたびに基準を進めると
ゲージがすぐ 0 になる。起動中は基準を進めず、次の起動のために保存する。

保存するのはスレッド ID、最終日時、メッセージ数だけ。
件名、本文、宛先は保存しない。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .config import app_data_dir
from .models import now_local, to_iso

BASELINE_VERSION = 1
BASELINE_NAME = "changes-baseline.json"


def path(config: dict[str, Any]) -> Path:
    return app_data_dir(config) / BASELINE_NAME


def load(config: dict[str, Any]) -> dict[str, Any] | None:
    file = path(config)
    if not file.is_file():
        return None
    try:
        with file.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("threads"), list):
        return None
    return data


def from_view(view: dict[str, Any] | None) -> dict[str, Any] | None:
    """表示した view から、次の比較基準を作る。"""
    if not isinstance(view, dict):
        return None
    threads = view.get("threads")
    if not isinstance(threads, list):
        return None
    items: list[dict[str, Any]] = []
    for item in threads:
        if not isinstance(item, dict):
            continue
        thread_id = str(item.get("id") or "")
        if not thread_id:
            continue
        items.append(
            {
                "id": thread_id,
                "last_at": item.get("last_at"),
                "message_count": item.get("message_count"),
            }
        )
    return {
        "version": BASELINE_VERSION,
        "saved_at": to_iso(now_local()),
        "threads": items,
    }


def save(config: dict[str, Any], baseline: dict[str, Any]) -> Path:
    file = path(config)
    file.parent.mkdir(parents=True, exist_ok=True)
    baseline["version"] = BASELINE_VERSION
    tmp = file.with_name(f".{file.name}.{os.getpid()}.tmp")
    try:
        with tmp.open("w", encoding="utf-8") as handle:
            json.dump(baseline, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, file)
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
    return file


def apply_aliases(baseline: dict[str, Any], aliases: dict[str, str]) -> dict[str, Any]:
    """手動統合の別名を、比較基準のスレッド ID に反映する。"""
    if not isinstance(baseline, dict) or not aliases:
        return baseline
    items = baseline.get("threads")
    if not isinstance(items, list):
        return baseline

    def resolve(value: str) -> str:
        seen: set[str] = set()
        while value in aliases and value not in seen:
            seen.add(value)
            value = aliases[value]
        return value

    merged: dict[str, dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        thread_id = str(item.get("id") or "")
        if not thread_id:
            continue
        new_id = resolve(thread_id)
        copy = dict(item)
        copy["id"] = new_id
        current = merged.get(new_id)
        if current is None:
            merged[new_id] = copy
            continue
        # 同じスレッドに寄ったときは、最後の日時とメッセージ数の大きい方を残す。
        current["last_at"] = max(str(current.get("last_at") or ""), str(copy.get("last_at") or "")) or None
        try:
            current["message_count"] = max(
                int(current.get("message_count") or 0), int(copy.get("message_count") or 0)
            )
        except (TypeError, ValueError):
            pass
    baseline["threads"] = list(merged.values())
    return baseline
