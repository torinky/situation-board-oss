"""プロンプトの4層を組み立て、設定画面に出す形にする。

基本プロンプトは同梱の版、ペルソナは標準文か利用者の文、追加指示は
基本とペルソナの後に足す文、補助は継続指示である。
本文はログ、view.json、data.js に出さない。
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PERSONAS: list[dict[str, str]] = [
    {
        "id": "pm",
        "label": "プロジェクトマネージャ",
        "note": "案件横断の判断、承認、対外調整を先に見る",
    },
    {
        "id": "member",
        "label": "担当者",
        "note": "自分の手元の作業、返信、確認を先に見る",
    },
    {
        "id": "lead",
        "label": "チームリーダー",
        "note": "メンバーの詰まり、割り当て、上長報告を先に見る",
    },
]

TASKS: list[dict[str, Any]] = [
    {
        "id": "classify",
        "label": "分類",
        "where": "3分類、重要度、期限",
        "base_default": "classify-v8",
        "in_use": True,
        "persona": True,
    },
    {
        "id": "daily",
        "label": "1日要約",
        "where": "今日の1枚",
        "base_default": "daily-v7",
        "in_use": True,
        "persona": True,
    },
    {
        "id": "weekly",
        "label": "週間要約",
        "where": "週間の報告",
        "base_default": "weekly-v8",
        "in_use": True,
        "persona": True,
    },
    {
        "id": "split",
        "label": "分割候補",
        "where": "分割の候補（現在は未使用）",
        "base_default": "split-v1",
        "in_use": False,
        "persona": True,
    },
    {
        "id": "split_action",
        "label": "要処置判定",
        "where": "分割した各メールの要処置",
        "base_default": "split-action-v2",
        "in_use": True,
        "persona": False,
    },
    {
        "id": "split_chain",
        "label": "チェーン補助",
        "where": "チェーンメールの完了判定",
        "base_default": "split-chain-v1",
        "in_use": True,
        "persona": False,
    },
]

NOT_IMPLEMENTED = [
    {"id": "annotate", "label": "注釈", "where": "未実装"},
    {"id": "draft", "label": "下書き", "where": "未実装"},
]

REQUIRED_KEYS: dict[str, set[str]] = {
    "classify": {"threads"},
    "daily": {"headline", "bullets"},
    "weekly": {"headline", "bullets"},
    "split": {"splits"},
    "split_action": {"results"},
    "split_chain": {"chain_completed", "units"},
}

# 旧版のプロンプトを固定して使っている設定のために、版ごとの契約を残す。
LEGACY_REQUIRED_KEYS: dict[str, dict[str, set[str]]] = {
    "split_action": {
        "split-action-v1": {"action_needed", "who_acts", "kind", "reason"},
    },
}

LIMITS = {
    "base": 12000,
    "persona": 4000,
    "extra": 2000,
    "aux": 1000,
    "total": 16000,
}

DEFAULT_AUX_CONTINUE = (
    "分析は終了した。ここからは thinking を出さず、最終的な JSON だけを返す。"
)

GUARD = "出力の必須キー、禁止事項、制約を変えない。追加の指示は、この契約の後ろに置く。"

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def prompt_dir() -> Path:
    return Path(__file__).resolve().parent / "prompts"


def load_prompt(version: str) -> str:
    path = prompt_dir() / f"{version}.md"
    if not path.is_file():
        raise FileNotFoundError(f"prompt not found: {version}")
    return path.read_text(encoding="utf-8")


def normalize_text(value: str) -> str:
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def has_control(value: str) -> bool:
    return bool(_CONTROL.search(str(value or "")))


def hash8(*parts: str) -> str:
    raw = "\n".join(normalize_text(part) for part in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]


def _ai(config: dict[str, Any]) -> dict[str, Any]:
    value = config.get("ai")
    return value if isinstance(value, dict) else {}


def persona_id(config: dict[str, Any]) -> str:
    value = str(_ai(config).get("persona") or "pm").strip().lower()
    return value if value in {item["id"] for item in PERSONAS} else "pm"


def base_version(config: dict[str, Any], task: str) -> str:
    definition = next((item for item in TASKS if item["id"] == task), None)
    if definition is not None:
        return str(definition["base_default"])
    default = f"{task}-v1"
    return str(_ai(config).get(f"{task}_prompt_version") or default)


def _task_override(config: dict[str, Any], task: str) -> dict[str, Any]:
    overrides = _ai(config).get("prompt_overrides")
    if not isinstance(overrides, dict):
        return {}
    value = overrides.get(task)
    return value if isinstance(value, dict) else {}


def base_override(config: dict[str, Any], task: str) -> dict[str, Any]:
    value = _task_override(config, task).get("base")
    if not isinstance(value, dict):
        return {}
    text = str(value.get("text") or "")
    version = str(value.get("version") or "")
    if not text.strip() or not version:
        return {}
    return {"version": version, "text": text}


def base_state(config: dict[str, Any], task: str) -> dict[str, Any]:
    current = base_version(config, task)
    override = base_override(config, task)
    stale = bool(override and override.get("version") != current)
    applied = bool(override and not stale)
    default_text = load_prompt(current)
    return {
        "version": current,
        "default_text": default_text,
        "override": override,
        "stale": stale,
        "applied": applied,
    }


def persona_text(config: dict[str, Any], task: str, persona: str | None = None) -> str:
    pid = persona or persona_id(config)
    definition = next((item for item in TASKS if item["id"] == task), None)
    if not definition or not definition.get("persona"):
        return ""
    path = prompt_dir() / f"persona-{pid}-{task}.md"
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def task_persona(config: dict[str, Any], task: str) -> dict[str, str]:
    definition = next((item for item in TASKS if item["id"] == task), None)
    if not definition or not definition.get("persona"):
        return {"mode": "preset", "text": ""}
    pid = persona_id(config)
    default_text = persona_text(config, task, pid)
    value = _task_override(config, task).get("persona")
    if isinstance(value, dict):
        mode = str(value.get("mode") or "preset").strip().lower()
        text = str(value.get("text") or "")
        if mode == "custom" and text.strip():
            return {"mode": "custom", "text": text}
    return {"mode": "preset", "text": ""}


def extra_text(config: dict[str, Any], task: str) -> str:
    value = _task_override(config, task).get("extra")
    return str(value or "")


def aux_continue(config: dict[str, Any]) -> str:
    value = _ai(config).get("prompt_aux")
    if isinstance(value, dict):
        text = str(value.get("continue") or "")
        if text.strip():
            return text
    return DEFAULT_AUX_CONTINUE


def required_keys(task: str, version: str | None = None) -> list[str]:
    for prefix, keys in LEGACY_REQUIRED_KEYS.get(task, {}).items():
        if version and str(version).startswith(prefix):
            return sorted(keys)
    return sorted(REQUIRED_KEYS.get(task, set()))


def missing_keys(task: str, text: str, version: str | None = None) -> list[str]:
    return [key for key in required_keys(task, version) if f'"{key}"' not in str(text or "")]


@dataclass
class PromptParts:
    task: str
    system: str
    version: str
    base_version: str
    base_text: str
    base_applied: bool
    base_stale: bool
    persona_id: str
    persona_mode: str
    persona_text: str
    extra: str
    aux: str


def compose(config: dict[str, Any], task: str) -> PromptParts:
    state = base_state(config, task)
    base_text = state["override"]["text"] if state["applied"] else state["default_text"]
    pid = persona_id(config)
    persona = task_persona(config, task)
    preset = persona_text(config, task, pid)
    persona_layer = persona["text"] if persona["mode"] == "custom" else preset
    extra = extra_text(config, task).strip()
    aux = aux_continue(config)

    parts = [base_text]
    version = state["version"]
    if state["applied"]:
        key = hash8(state["version"], base_text)
        version += f"+base:{key}"
    if persona_layer:
        persona_hash = hash8(pid, persona["mode"], persona_layer)
        version += f"+{pid}+{persona['mode']}:{persona_hash}"
        parts.append("## ペルソナ\n\n" + persona_layer.strip())
    if extra:
        version += f"+extra:{hash8(extra)}"
        parts.append("## 追加指示\n\n" + extra)
    if not base_text.strip():
        raise ValueError("prompt_missing")
    parts.append("## 契約\n\n" + GUARD)
    system = "\n\n".join(part for part in parts if part.strip())
    return PromptParts(
        task=task,
        system=system,
        version=version,
        base_version=state["version"],
        base_text=base_text,
        base_applied=bool(state["applied"]),
        base_stale=bool(state["stale"]),
        persona_id=pid,
        persona_mode=persona["mode"],
        persona_text=persona["text"],
        extra=extra,
        aux=aux,
    )


def task_view(config: dict[str, Any], task: str) -> dict[str, Any]:
    definition = next(item for item in TASKS if item["id"] == task)
    state = base_state(config, task)
    persona = task_persona(config, task)
    parts = compose(config, task)
    return {
        "id": task,
        "label": definition["label"],
        "where": definition["where"],
        "base_version": state["version"],
        "default_base": state["default_text"],
        "base_override": state["override"] or None,
        "base_changed": bool(state["applied"]),
        "base_stale": bool(state["stale"]),
        "persona_default": persona_text(config, task, persona_id(config)),
        "persona_presets": {
            item["id"]: persona_text(config, task, item["id"]) for item in PERSONAS
        },
        "persona_supported": bool(definition.get("persona")),
        "persona_mode": persona["mode"],
        "persona_text": persona["text"],
        "extra": extra_text(config, task),
        "aux_default": DEFAULT_AUX_CONTINUE,
        "aux": aux_continue(config),
        "required_keys": required_keys(task, state["version"]),
        "missing_keys": missing_keys(task, parts.base_text, state["version"]),
        "in_use": bool(definition["in_use"]),
        "implemented": True,
        "effective_version": parts.version,
    }


def view(config: dict[str, Any]) -> dict[str, Any]:
    return {
        "persona": persona_id(config),
        "personas": PERSONAS,
        "limits": LIMITS,
        "tasks": [task_view(config, item["id"]) for item in TASKS],
        "not_implemented": NOT_IMPLEMENTED,
        "aux": aux_continue(config),
        "aux_default": DEFAULT_AUX_CONTINUE,
        "guard": GUARD,
    }


__all__ = [
    "DEFAULT_AUX_CONTINUE",
    "LIMITS",
    "NOT_IMPLEMENTED",
    "PERSONAS",
    "REQUIRED_KEYS",
    "TASKS",
    "PromptParts",
    "aux_continue",
    "base_state",
    "base_version",
    "compose",
    "has_control",
    "hash8",
    "load_prompt",
    "missing_keys",
    "normalize_text",
    "persona_id",
    "persona_text",
    "required_keys",
    "task_view",
    "view",
]
