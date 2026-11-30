"""メールの分類の定義。

既定の4分類は消せない。利用者が足した分類は、名前と役割を持ち、
設定ファイル `workflow.categories` に保存する。
分類の id は AI の出力と画面の列に使う。表示名は変えてよい。
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

MAX_CATEGORIES = 12
ROLES = ("act", "wait", "read", "unknown")
ROLE_LABEL = {"act": "動く", "wait": "待つ", "read": "読む", "unknown": "不明"}
ID_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")

DEFAULT_CATEGORIES: list[dict[str, Any]] = [
    {"id": "act", "label": "動く", "role": "act", "builtin": True},
    {"id": "wait", "label": "待つ", "role": "wait", "builtin": True},
    {"id": "read", "label": "読む", "role": "read", "builtin": True},
    {"id": "unknown", "label": "不明", "role": "unknown", "builtin": True},
]
BUILTIN_IDS = tuple(item["id"] for item in DEFAULT_CATEGORIES)


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def normalize_categories(value: Any) -> list[dict[str, Any]]:
    """設定の分類を、画面と AI が使える形に整える。

    既定の4分類は必ず先頭に置く。不正な項目は捨てる。
    追加分類の id が既定と衝突する場合は、その項目を捨てる。
    """
    raw = value if isinstance(value, list) else []
    builtins = {item["id"]: dict(item) for item in DEFAULT_CATEGORIES}
    custom: list[dict[str, Any]] = []
    seen = set(builtins)
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        category_id = _text(entry.get("id")).lower()
        label = _text(entry.get("label"))
        role = _text(entry.get("role")).lower()
        if category_id in builtins:
            # 既定の名前と役割は変えない。
            continue
        if not category_id or not ID_RE.match(category_id) or category_id in seen:
            continue
        if not label or len(label) > 24 or role not in ROLES:
            continue
        seen.add(category_id)
        custom.append(
            {
                "id": category_id,
                "label": label,
                "role": role,
                "builtin": False,
            }
        )
        if len(custom) >= MAX_CATEGORIES - len(builtins):
            break
    return [dict(item) for item in DEFAULT_CATEGORIES] + custom


def category_defs(config: dict[str, Any] | None) -> list[dict[str, Any]]:
    data = config or {}
    workflow = data.get("workflow")
    raw = workflow.get("categories") if isinstance(workflow, dict) else None
    if raw is None:
        raw = data.get("categories")
    return normalize_categories(raw)


def category_ids(config: dict[str, Any] | None) -> list[str]:
    return [str(item["id"]) for item in category_defs(config)]


def category_by_id(config: dict[str, Any] | None, category_id: Any) -> dict[str, Any] | None:
    key = str(category_id or "")
    for item in category_defs(config):
        if item["id"] == key:
            return item
    return None


def normalize_category_id(config: dict[str, Any] | None, category_id: Any) -> str:
    item = category_by_id(config, category_id)
    return str(item["id"]) if item else "unknown"


def category_role(config: dict[str, Any] | None, category_id: Any) -> str:
    item = category_by_id(config, category_id)
    return str(item["role"]) if item else "unknown"


def category_label(config: dict[str, Any] | None, category_id: Any) -> str:
    item = category_by_id(config, category_id)
    return str(item["label"]) if item else "不明"


def category_order(config: dict[str, Any] | None) -> dict[str, int]:
    return {str(item["id"]): index for index, item in enumerate(category_defs(config))}


def counts_template(config: dict[str, Any] | None) -> dict[str, int]:
    out = {"threads": 0, "new": 0, "updated": 0}
    for item in category_defs(config):
        out[str(item["id"])] = 0
    return out


def category_id_for_label(config: dict[str, Any] | None, label: str) -> str:
    """新しい分類の id を作る。表示名から作り、衝突しなければそのまま。"""
    base = "custom-" + hashlib.sha1(str(label).encode("utf-8")).hexdigest()[:8]
    existing = set(category_ids(config))
    candidate = base
    index = 2
    while candidate in existing:
        candidate = f"{base}-{index}"
        index += 1
    return candidate


__all__ = [
    "BUILTIN_IDS",
    "DEFAULT_CATEGORIES",
    "MAX_CATEGORIES",
    "ROLE_LABEL",
    "ROLES",
    "category_by_id",
    "category_defs",
    "category_id_for_label",
    "category_ids",
    "category_label",
    "category_order",
    "category_role",
    "counts_template",
    "normalize_categories",
    "normalize_category_id",
]
