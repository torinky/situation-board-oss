"""設定画面から変える値を検証し、ユーザーの設定ファイルへ保存する。

書き換えるのは、分類、勤務時間、工数、プロンプト、相手の見分け方、
Outlook と画面、AI 接続、ログ保持の項目だけである。
API キーは画面へ返さず、利用者が入力したときだけ書く。
"""

from __future__ import annotations

from . import ticket_source

import copy
import json
import os
import re
import shutil
import unicodedata
from pathlib import Path
from typing import Any

from . import config_defaults, prompt_settings, tracker_identity
from .config import LEGACY_IDENTITY_DOMAIN_KEYS
from .categories import (
    BUILTIN_IDS,
    MAX_CATEGORIES,
    ROLES,
    category_defs,
    category_id_for_label,
    normalize_categories,
)
from .logging_util import logs_dir
from .schedule import default_effort_model_id, effort_model_options

HHMM = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
MIN_EFFORT_MINUTES = 5
MAX_EFFORT_MINUTES = 480
DOMAIN_RE = re.compile(r"^[a-z0-9][a-z0-9.-]*$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+$")
ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
PAIR_GROUPS = ("internal", "customer", "partner")
IDENTITY_KEYS = {
    "me": ("me_emails", "me_names"),
    "team": ("team_emails", "team_names"),
    "internal": ("internal_values", "internal_names"),
    "customer": ("customer_values", "customer_names"),
    "partner": ("partner_values", "partner_names"),
}
MATCH_MODE_KEYS = {
    "internal": "internal_match_mode",
    "customer": "customer_match_mode",
    "partner": "partner_match_mode",
}
MATCH_MODES = {"domain", "email"}
MAX_IDENTITY_ITEMS = 100
ORGANIZE_DISPLAYS = {"compact", "panel", "off"}


def settings_view(config: dict[str, Any]) -> dict[str, Any]:
    """設定画面に出す、保存済みの値。"""
    calendar = _source(config, "outlook_calendar")
    outlook = _source(config, "outlook")
    workday = calendar.get("workday") if isinstance(calendar.get("workday"), dict) else {}
    app = _section(config, "app")
    ai = _section(config, "ai")
    logging = _section(config, "logging")
    return {
        "categories": category_defs(config),
        "workday": {
            "start": str(workday.get("start") or "09:00"),
            "end": str(workday.get("end") or "18:00"),
        },
        "effort_models": effort_model_options(config),
        "default_effort_model": default_effort_model_id(config),
        "prompts": prompt_settings.view(config),
        "identity": _identity_view(config),
        "integrations": ticket_source.settings_view(config),
        "connection": {
            "outlook": bool(outlook.get("enabled", True)),
            "port": int(app.get("port") or 8765),
            "calendar": bool(calendar.get("enabled", False)),
            "count_tentative": bool(calendar.get("count_tentative", False)),
            "folder_paths": [
                str(value)
                for value in outlook.get("folder_paths") or []
                if isinstance(value, str) and value.strip()
            ],
            "folder_setup_done": bool(outlook.get("folder_setup_done", False)),
            "flag_sync": "explicit" if outlook.get("flag_sync") == "explicit" else "read",
        },
        "ai": {
            "enabled": bool(ai.get("enabled", False)),
            "base_url": str(ai.get("base_url") or ""),
            "model": str(ai.get("model") or ""),
            "key_source": "file" if str(ai.get("api_key") or "") else (
                "env" if str(ai.get("api_key_env") or "") else "none"
            ),
            "key_env": str(ai.get("api_key_env") or "SITUATIONBOARD_AI_API_KEY"),
            "timeout": int(ai.get("timeout_seconds") or 60),
            "tuned_at": str(ai.get("tuned_at") or ""),
        },
        "logging": {
            "retention_days": int(logging.get("retention_days") or 30),
            "dir": str(logs_dir(config)),
            "env_mode": str(logging.get("env_mode") or "ask"),
        },
        "organize": _organize_view(config),
        "update": _update_view(config),
        "missing_keys": config_defaults.missing_keys_for_config(config),
    }


def save_settings(config: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """検証して保存する。保存した設定の表示用の形を返す。"""
    if not isinstance(payload, dict):
        raise ValueError("settings")
    categories = validate_categories(payload.get("categories"), config)
    workday = validate_workday(payload.get("workday"))
    effort = validate_effort(payload.get("effort_models"), config)
    updates: dict[str, Any] = {
        "workflow": {
            "categories": categories,
            "effort_models": effort,
        },
        "sources": {"outlook_calendar": {"workday": workday}},
    }
    if "default_effort_model" in payload:
        updates["workflow"]["default_effort_model"] = validate_default_effort_model(
            payload.get("default_effort_model"), effort
        )
    if "prompts" in payload:
        updates["ai"] = validate_prompts(payload.get("prompts"), config)
    if "identity" in payload:
        updates["identity"] = validate_identity(payload.get("identity"))
    if "integrations" in payload:
        updates["sources"].update(ticket_source.updates(config, payload["integrations"]))
    if "connection" in payload:
        connection = validate_connection(payload.get("connection"))
        if "flag_sync" in payload["connection"]:
            sync = payload["connection"]["flag_sync"]
            if sync not in ("read", "explicit"):
                raise ValueError("flag_sync")
            connection["sources"]["outlook"]["flag_sync"] = sync
        updates.setdefault("app", {}).update(connection["app"])
        # 同じ outlook_calendar を丸ごと置き換えると workday が消える。
        # 項目ごとに重ねる。
        for name, section in connection["sources"].items():
            updates["sources"].setdefault(name, {}).update(section)
    if "organize" in payload:
        organize = validate_organize(payload.get("organize"))
        updates.setdefault("ai", {}).update(organize["ai"])
        updates.setdefault("app", {}).update(organize["app"])
    if "ai" in payload:
        ai_updates = validate_ai(payload.get("ai"), config)
        updates["ai"] = {**updates.get("ai", {}), **ai_updates}
    if "logging" in payload:
        updates["logging"] = validate_logging(payload.get("logging"))
    path = user_config_path(config)
    write_user_config(path, updates)
    merged = _merged_config(config, updates)
    return {
        "categories": categories,
        "workday": workday,
        "effort_models": effort,
        "default_effort_model": default_effort_model_id(merged),
        "prompts": prompt_settings.view(merged),
        "identity": _identity_view(merged),
        "integrations": ticket_source.settings_view(merged),
        "connection": settings_view(merged)["connection"],
        "ai": settings_view(merged)["ai"],
        "logging": settings_view(merged)["logging"],
        "organize": settings_view(merged)["organize"],
        "update": settings_view(merged)["update"],
        "missing_keys": config_defaults.missing_keys_for_config(merged),
    }


def validate_prompts(value: Any, config: dict[str, Any]) -> dict[str, Any]:
    """プロンプト設定を検証し、設定ファイルへ書く形にする。"""
    if not isinstance(value, dict):
        raise ValueError("prompts")
    persona = str(value.get("persona") or prompt_settings.persona_id(config)).strip()
    if persona not in {item["id"] for item in prompt_settings.PERSONAS}:
        raise ValueError("prompt_persona")
    tasks = value.get("tasks")
    if not isinstance(tasks, list):
        raise ValueError("prompt_tasks")
    allowed = {item["id"] for item in prompt_settings.TASKS}
    overrides: dict[str, Any] = {}
    for raw in tasks:
        if not isinstance(raw, dict):
            raise ValueError("prompt_task")
        task = str(raw.get("id") or "")
        if task not in allowed:
            raise ValueError("prompt_task_id")
        entry: dict[str, Any] = {}
        base = raw.get("base")
        if base is not None:
            if not isinstance(base, dict):
                raise ValueError("prompt_base")
            text = str(base.get("text") or "")
            version = str(base.get("version") or "").strip()
            if not text.strip():
                raise ValueError("prompt_base_text")
            if len(text) > prompt_settings.LIMITS["base"]:
                raise ValueError("prompt_base_length")
            if prompt_settings.has_control(text):
                raise ValueError("prompt_control")
            missing = prompt_settings.missing_keys(task, text, version)
            if missing:
                raise ValueError("prompt_contract:" + ",".join(missing))
            if not version or version != prompt_settings.base_version(config, task):
                raise ValueError("prompt_base_stale")
            entry["base"] = {"version": version, "text": text}
        persona_value = raw.get("persona")
        if persona_value is not None:
            if not isinstance(persona_value, dict):
                raise ValueError("prompt_persona_task")
            supported = any(
                item["id"] == task and item.get("persona")
                for item in prompt_settings.TASKS
            )
            mode = str(persona_value.get("mode") or "preset").strip().lower()
            text = str(persona_value.get("text") or "")
            if mode not in {"preset", "custom"}:
                raise ValueError("prompt_persona_mode")
            if not supported:
                if mode == "custom" and text.strip():
                    raise ValueError("prompt_persona_unsupported")
            elif mode == "custom":
                if not text.strip():
                    raise ValueError("prompt_persona_text")
                if len(text) > prompt_settings.LIMITS["persona"]:
                    raise ValueError("prompt_persona_length")
                if prompt_settings.has_control(text):
                    raise ValueError("prompt_control")
            else:
                text = ""
            if supported:
                entry["persona"] = {"mode": mode, "text": text}
        extra = raw.get("extra")
        if extra is not None:
            text = str(extra)
            if len(text) > prompt_settings.LIMITS["extra"]:
                raise ValueError("prompt_extra_length")
            if prompt_settings.has_control(text):
                raise ValueError("prompt_control")
            if text.strip():
                entry["extra"] = text
        if entry:
            overrides[task] = entry
    aux = value.get("aux")
    if aux is not None:
        text = str(aux)
        if len(text) > prompt_settings.LIMITS["aux"]:
            raise ValueError("prompt_aux_length")
        if prompt_settings.has_control(text):
            raise ValueError("prompt_control")
    aux_text = str(aux) if aux is not None else prompt_settings.aux_continue(config)
    for task in allowed:
        entry = overrides.get(task, {})
        state = prompt_settings.base_state(config, task)
        base_text = entry.get("base", {}).get("text") or state["default_text"]
        persona_value = entry.get("persona", {})
        if persona_value.get("mode") == "custom":
            persona_text = persona_value.get("text") or ""
        elif any(item["id"] == task and item.get("persona") for item in prompt_settings.TASKS):
            persona_text = prompt_settings.persona_text(config, task, persona)
        else:
            persona_text = ""
        total = len(base_text) + len(persona_text) + len(entry.get("extra") or "") + len(aux_text)
        if total > prompt_settings.LIMITS["total"]:
            raise ValueError("prompt_total")
    result: dict[str, Any] = {"persona": persona, "prompt_overrides": overrides}
    if aux is not None:
        result["prompt_aux"] = {"continue": str(aux)}
    return result


def _merged_config(config: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(config)
    workflow = merged.setdefault("workflow", {})
    workflow.update(copy.deepcopy(updates.get("workflow") or {}))
    sources = merged.setdefault("sources", {})
    for name in ("outlook", "outlook_calendar", "redmine", "gitlab"):
        if name not in (updates.get("sources") or {}) and name in ticket_source.SERVICES:
            continue
        section = sources.setdefault(name, {})
        section.update(copy.deepcopy((updates.get("sources") or {}).get(name) or {}))
    for name in ("identity", "app", "logging", "ai"):
        section = merged.setdefault(name, {})
        section.update(copy.deepcopy(updates.get(name) or {}))
    return merged


def _identity_view(config: dict[str, Any]) -> dict[str, Any]:
    identity = config.get("identity") if isinstance(config.get("identity"), dict) else {}
    view: dict[str, Any] = {}
    for group, (address_key, name_key) in IDENTITY_KEYS.items():
        addresses = identity.get(address_key) if isinstance(identity.get(address_key), list) else []
        if not any(str(value) for value in addresses):
            for legacy in LEGACY_IDENTITY_DOMAIN_KEYS.get(group, ()):
                value = identity.get(legacy)
                if isinstance(value, list):
                    addresses = value
                elif isinstance(value, str):
                    addresses = [value]
                else:
                    continue
                if any(str(item) for item in addresses):
                    break
        names = identity.get(name_key) if isinstance(identity.get(name_key), list) else []
        address_list = [str(value) for value in addresses if str(value)]
        name_list = [str(value) for value in names if str(value)]
        if group in PAIR_GROUPS:
            count = max(len(address_list), len(name_list))
            address_list = [
                address_list[index] if index < len(address_list) else ""
                for index in range(count)
            ]
            name_list = [
                name_list[index] if index < len(name_list) else ""
                for index in range(count)
            ]
            while count and not address_list[-1] and not name_list[-1]:
                address_list.pop()
                name_list.pop()
                count -= 1
        view[group] = {
            "addresses": address_list,
            "names": name_list,
        }
        if group in MATCH_MODE_KEYS:
            view[group]["match_mode"] = _match_mode(identity.get(MATCH_MODE_KEYS[group]))
    view["tracker_accounts"] = tracker_identity.tracker_accounts_view(config)
    return view


def _match_mode(value: Any) -> str:
    """保存済みの一致方式。不明・未設定は domain として読む。"""
    text = str(value or "domain").strip().lower()
    return "email" if text == "email" else "domain"


def _clean_match_mode(value: Any) -> str:
    """保存する一致方式。不明な値は受け付けない。"""
    text = str(value or "domain").strip().lower()
    if text not in MATCH_MODES:
        raise ValueError("identity_match_mode")
    return text


def _clean_label(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip()
    if CONTROL_RE.search(text):
        raise ValueError("identity_label_control")
    if len(text) > 80:
        raise ValueError("identity_label_length")
    return text


def _clean_domain(value: Any) -> str:
    text = str(value or "").strip().lower()
    if not text:
        return ""
    if CONTROL_RE.search(text) or not DOMAIN_RE.match(text) or len(text) > 253:
        raise ValueError("identity_domain")
    return text


def _clean_email(value: Any) -> str:
    text = str(value or "").strip().lower()
    if not text:
        return ""
    if CONTROL_RE.search(text) or len(text) > 254 or not EMAIL_RE.match(text):
        raise ValueError("identity_email_mode_invalid")
    return text


def _string_list(value: Any, name: str, *, email: bool = False) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > MAX_IDENTITY_ITEMS:
        raise ValueError(name)
    result: list[str] = []
    seen: set[str] = set()
    for raw in value:
        text = str(raw or "").strip()
        if not text:
            continue
        if CONTROL_RE.search(text) or len(text) > 254:
            raise ValueError(name)
        if email:
            text = text.lower()
            if "@" not in text or any(char.isspace() for char in text):
                raise ValueError("identity_email")
        if text not in seen:
            seen.add(text)
            result.append(text)
    return result


def validate_identity(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("identity")
    result: dict[str, Any] = {}
    for group in ("me", "team"):
        raw = value.get(group)
        if not isinstance(raw, dict):
            raise ValueError("identity")
        addresses = _string_list(raw.get("addresses"), f"identity_{group}", email=True)
        names = _string_list(raw.get("names"), f"identity_{group}_names")
        result[IDENTITY_KEYS[group][0]] = addresses
        result[IDENTITY_KEYS[group][1]] = names

    seen_domains: set[str] = set()
    seen_emails: set[str] = set()
    for group in PAIR_GROUPS:
        raw = value.get(group)
        if not isinstance(raw, dict):
            raise ValueError("identity")
        mode = _clean_match_mode(raw.get("match_mode"))
        addresses_raw = raw.get("addresses")
        names_raw = raw.get("names")
        if not isinstance(addresses_raw, list) or not isinstance(names_raw, list):
            raise ValueError("identity")
        count = max(len(addresses_raw), len(names_raw))
        if count > MAX_IDENTITY_ITEMS:
            raise ValueError("identity_limit")
        if len(names_raw) < len(addresses_raw):
            raise ValueError("identity_label_empty")
        addresses: list[str] = []
        names: list[str] = []
        label_only: list[str] = []
        for index in range(len(addresses_raw)):
            address_raw = addresses_raw[index]
            name_raw = names_raw[index]
            address = _clean_email(address_raw) if mode == "email" else _clean_domain(address_raw)
            label = _clean_label(name_raw)
            if address and not label:
                raise ValueError("identity_label_empty")
            if not address:
                if label:
                    label_only.append(label)
                continue
            if mode == "email":
                if address in seen_emails:
                    raise ValueError("identity_email_mode_duplicate")
                seen_emails.add(address)
            else:
                if address in seen_domains:
                    raise ValueError("identity_domain_duplicate")
                seen_domains.add(address)
            addresses.append(address)
            names.append(label)
        # アドレスより後ろに置かれた表示名は、ラベルだけの行として残す。
        for name_raw in names_raw[len(addresses_raw):]:
            label = _clean_label(name_raw)
            if label:
                label_only.append(label)
        names.extend(label_only)
        result[IDENTITY_KEYS[group][0]] = addresses
        result[IDENTITY_KEYS[group][1]] = names
        result[MATCH_MODE_KEYS[group]] = mode
    if "tracker_accounts" in value:
        result["tracker_accounts"] = _validate_tracker_accounts(
            value.get("tracker_accounts")
        )
    return result


def _validate_tracker_accounts(value: Any) -> dict[str, list[str]]:
    """チケット通知の照合に使うユーザー名。各ツール最大10件。"""
    if not isinstance(value, dict):
        raise ValueError("identity_tracker_accounts")
    result: dict[str, list[str]] = {}
    for source in ("redmine", "gitlab", "github"):
        raw = value.get(source, [])
        if not isinstance(raw, list):
            raise ValueError("identity_tracker_accounts")
        cleaned: list[str] = []
        for item in raw:
            text = str(item or "").strip()
            if not text:
                continue
            if CONTROL_RE.search(text) or len(text) > 254 or re.search(r"\s", text):
                raise ValueError("identity_tracker_value")
            if text not in cleaned:
                cleaned.append(text)
        if len(cleaned) > 10:
            raise ValueError("identity_tracker_limit")
        result[source] = cleaned
    return result


def _update_view(config: dict[str, Any]) -> dict[str, Any]:
    """更新の設定を、画面に出す形にする。値は保存しない。

    `update.manifest` の値と共有パスは返さない。設定済みかどうかだけを返す。
    """
    update = _section(config, "update")

    def number(key: str, default: int, low: int, high: int) -> int:
        try:
            value = int(update.get(key, default))
        except (TypeError, ValueError):
            value = default
        return max(low, min(high, value))

    return {
        "enabled": bool(update.get("enabled", False)),
        "configured": bool(str(update.get("manifest") or "").strip()),
        "channel": str(update.get("channel") or "stable"),
        "interval_hours": number("check_interval_hours", 24, 1, 720),
    }


def _organize_view(config: dict[str, Any]) -> dict[str, Any]:
    """自動整理の設定を、画面に出す形にする。"""
    ai = _section(config, "ai")
    app = _section(config, "app")

    def number(key: str, default: int, low: int, high: int) -> int:
        try:
            value = int(ai.get(key, default))
        except (TypeError, ValueError):
            value = default
        return max(low, min(high, value))

    display = str(app.get("auto_refresh_display") or "compact").strip().lower()
    if display not in ORGANIZE_DISPLAYS:
        display = "compact"
    return {
        "enabled": bool(ai.get("organize_enabled", True)),
        "days": number("organize_days", 7, 1, 30),
        "interval": number("organize_interval_seconds", 60, 0, 3600),
        "summary": number("organize_summary_seconds", 1800, 0, 86400),
        "diff": number("organize_diff_seconds", 300, 0, 86400),
        "batch": number("organize_batch_threads", 10, 1, 50),
        "display": display,
    }


def validate_organize(value: Any) -> dict[str, Any]:
    """自動整理の間隔と表示方法を検証する。"""
    if not isinstance(value, dict):
        raise ValueError("organize")
    enabled = value.get("enabled")
    if not isinstance(enabled, bool):
        raise ValueError("organize_enabled")
    display = str(value.get("display") or "compact").strip().lower()
    if display not in ORGANIZE_DISPLAYS:
        raise ValueError("organize_display")

    def number(name: str, low: int, high: int) -> int:
        raw = value.get(name)
        if isinstance(raw, bool) or not isinstance(raw, int) or not low <= raw <= high:
            raise ValueError("organize_" + name)
        return raw

    days = number("days", 1, 30)
    interval = number("interval", 0, 3600)
    summary = number("summary", 0, 86400)
    diff = number("diff", 0, 86400)
    batch = number("batch", 1, 50)
    return {
        "ai": {
            "organize_enabled": enabled,
            "organize_days": days,
            "organize_interval_seconds": interval,
            "organize_summary_seconds": summary,
            "organize_diff_seconds": diff,
            "organize_batch_threads": batch,
        },
        "app": {"auto_refresh_display": display},
    }


def validate_connection(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("connection")
    outlook = value.get("outlook")
    calendar = value.get("calendar")
    tentative = value.get("count_tentative")
    if not isinstance(outlook, bool) or not isinstance(calendar, bool) or not isinstance(tentative, bool):
        raise ValueError("connection_bool")
    port = value.get("port")
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("connection_port")
    raw_paths = value.get("folder_paths", [])
    if not isinstance(raw_paths, list) or len(raw_paths) > 500:
        raise ValueError("connection_folder_paths")
    folder_paths: list[str] = []
    for item in raw_paths:
        path = str(item or "").strip()
        if not path:
            continue
        if len(path) > 1024 or any(ord(ch) < 32 for ch in path):
            raise ValueError("connection_folder_paths")
        if path not in folder_paths:
            folder_paths.append(path)
    folder_setup_done = value.get("folder_setup_done", True)
    if not isinstance(folder_setup_done, bool):
        raise ValueError("connection_folder_setup")
    return {
        "app": {"port": port},
        "sources": {
            "outlook": {
                "enabled": outlook,
                "folder_paths": folder_paths,
                "folder_setup_done": folder_setup_done,
            },
            "outlook_calendar": {"enabled": calendar, "count_tentative": tentative},
        },
    }


def validate_ai(value: Any, config: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("ai")
    enabled = value.get("enabled")
    if not isinstance(enabled, bool):
        raise ValueError("ai_enabled")
    base_url = str(value.get("base_url") or "").strip()
    model = str(value.get("model") or "").strip()
    timeout = value.get("timeout")
    key_source = str(value.get("key_source") or "none").strip().lower()
    key_env = str(value.get("key_env") or "").strip()
    api_key = str(value.get("api_key") or "").strip()
    if key_source not in {"env", "file", "none"}:
        raise ValueError("ai_key_source")
    if enabled:
        if not re.match(r"^https?://", base_url):
            raise ValueError("ai_base_url")
        if not model or len(model) > 200:
            raise ValueError("ai_model")
    if isinstance(timeout, bool) or not isinstance(timeout, int) or not 10 <= timeout <= 600:
        raise ValueError("ai_timeout")
    if key_source == "env" and not ENV_RE.match(key_env):
        raise ValueError("ai_key_env")
    if api_key and (CONTROL_RE.search(api_key) or len(api_key) > 500):
        raise ValueError("ai_api_key")
    current = _section(config, "ai")
    updates: dict[str, Any] = {
        "enabled": enabled,
        "base_url": base_url,
        "model": model,
        "timeout_seconds": timeout,
        "api_key_env": key_env if key_source == "env" else "",
    }
    if key_source == "file":
        if api_key:
            updates["api_key"] = api_key
    else:
        updates["api_key"] = ""
    if key_source == "file" and not api_key and str(current.get("api_key") or ""):
        updates.pop("api_key", None)
    return updates


def validate_logging(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("logging")
    days = value.get("retention_days")
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 3650:
        raise ValueError("logging_days")
    return {"retention_days": days}


def validate_categories(value: Any, config: dict[str, Any]) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ValueError("categories")
    current = {item["id"]: item for item in category_defs(config)}
    entries: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_labels: set[str] = set()
    for raw in value:
        if not isinstance(raw, dict):
            raise ValueError("category")
        category_id = str(raw.get("id") or "").strip().lower()
        label = str(raw.get("label") or "").strip()
        role = str(raw.get("role") or "").strip().lower()
        if category_id in BUILTIN_IDS:
            fixed = current.get(category_id) or {}
            if label and label != fixed.get("label"):
                raise ValueError("builtin_label")
            if role and role != fixed.get("role"):
                raise ValueError("builtin_role")
            label = str(fixed.get("label") or "")
            role = str(fixed.get("role") or "")
            builtin = True
        else:
            if not label or len(label) > 24:
                raise ValueError("category_label")
            if role not in ROLES:
                raise ValueError("category_role")
            if not category_id:
                category_id = category_id_for_label(
                    {"workflow": {"categories": entries + list(current.values())}}, label
                )
            if not re.match(r"^[a-z][a-z0-9_-]{0,31}$", category_id):
                raise ValueError("category_id")
            builtin = False
        if category_id in seen_ids:
            raise ValueError("category_duplicate")
        folded = label.casefold()
        if folded in seen_labels:
            raise ValueError("category_label_duplicate")
        seen_ids.add(category_id)
        seen_labels.add(folded)
        entries.append(
            {"id": category_id, "label": label, "role": role, "builtin": builtin}
        )
    if not set(BUILTIN_IDS).issubset(seen_ids):
        raise ValueError("category_builtin_missing")
    if len(entries) > MAX_CATEGORIES:
        raise ValueError("category_limit")
    # 既定を先頭にそろえ、不正な値を落とす。
    ordered = [entry for entry in entries if entry["id"] in BUILTIN_IDS]
    ordered += [entry for entry in entries if entry["id"] not in BUILTIN_IDS]
    return normalize_categories(ordered)


def validate_workday(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        raise ValueError("workday")
    start = str(value.get("start") or "").strip()
    end = str(value.get("end") or "").strip()
    if not HHMM.match(start) or not HHMM.match(end):
        raise ValueError("workday_time")
    if start >= end:
        raise ValueError("workday_order")
    return {"start": start, "end": end}


def validate_effort(value: Any, config: dict[str, Any]) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ValueError("effort_models")
    current = {item["id"]: item for item in effort_model_options(config)}
    if not current:
        raise ValueError("effort_models_empty")
    supplied: dict[str, int] = {}
    for raw in value:
        if not isinstance(raw, dict):
            raise ValueError("effort_model")
        model_id = str(raw.get("id") or "")
        if model_id not in current or model_id in supplied:
            raise ValueError("effort_model_id")
        minutes = raw.get("minutes")
        if isinstance(minutes, bool) or not isinstance(minutes, int):
            raise ValueError("effort_minutes")
        if not MIN_EFFORT_MINUTES <= minutes <= MAX_EFFORT_MINUTES:
            raise ValueError("effort_minutes")
        supplied[model_id] = minutes
    if set(supplied) != set(current):
        raise ValueError("effort_models_missing")
    return [
        {
            "id": item["id"],
            "label": item["label"],
            "minutes": supplied[item["id"]],
        }
        for item in current.values()
    ]


def validate_default_effort_model(value: Any, models: list[dict[str, Any]]) -> str:
    """既定の工数モデルが、保存する一覧に含まれることを確かめる。"""
    model_id = str(value or "").strip()
    allowed = {str(item["id"]) for item in models}
    if model_id not in allowed:
        raise ValueError("effort_default")
    return model_id


def user_config_path(config: dict[str, Any]) -> Path:
    meta = config.get("_meta") if isinstance(config.get("_meta"), dict) else {}
    raw = meta.get("user_config_path")
    if raw:
        return Path(str(raw))
    root = Path(str(meta.get("root") or Path.cwd()))
    return root / "site" / "config.json"


def _read_existing(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        with path.open("r", encoding="utf-8") as handle:
            value = json.load(handle)
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def identity_diagnostics(config: dict[str, Any]) -> dict[str, Any]:
    """保存済みの相手分類のキー構成を、値を持たずに返す。"""
    path = user_config_path(config)
    user = _read_existing(path)
    identity = user.get("identity") if isinstance(user.get("identity"), dict) else {}
    new_keys = [key for pair in IDENTITY_KEYS.values() for key in pair]
    legacy_keys = [key for keys in LEGACY_IDENTITY_DOMAIN_KEYS.values() for key in keys]
    modes: dict[str, int] = {}
    for group in PAIR_GROUPS:
        mode = _match_mode(identity.get(MATCH_MODE_KEYS[group]))
        modes[mode] = modes.get(mode, 0) + 1
    return {
        "has_identity": bool(identity),
        "keys_present": sum(1 for key in new_keys if key in identity),
        "legacy_present": sum(1 for key in legacy_keys if key in identity),
        "match_modes": modes,
    }


def _source(config: dict[str, Any], name: str) -> dict[str, Any]:
    sources = config.get("sources") if isinstance(config.get("sources"), dict) else {}
    value = sources.get(name) if isinstance(sources, dict) else {}
    return value if isinstance(value, dict) else {}


def _section(config: dict[str, Any], name: str) -> dict[str, Any]:
    value = config.get(name)
    return value if isinstance(value, dict) else {}


def write_user_config(path: Path, updates: dict[str, Any]) -> None:
    """ユーザー設定だけを、バックアップと原子的な置換で更新する。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8-sig"))
        except ValueError:
            raise ValueError("settings_existing") from None
        if not isinstance(existing, dict):
            raise ValueError("settings_existing")
    else:
        existing = {}
    merged = copy.deepcopy(existing)
    workflow = merged.get("workflow") if isinstance(merged.get("workflow"), dict) else {}
    workflow = copy.deepcopy(workflow)
    workflow.update(copy.deepcopy(updates.get("workflow") or {}))
    merged["workflow"] = workflow
    sources = merged.get("sources") if isinstance(merged.get("sources"), dict) else {}
    sources = copy.deepcopy(sources)
    for name in ("outlook", "outlook_calendar", "redmine", "gitlab"):
        if name not in (updates.get("sources") or {}) and name in ticket_source.SERVICES:
            continue
        section = sources.get(name)
        section = copy.deepcopy(section) if isinstance(section, dict) else {}
        section.update(copy.deepcopy((updates.get("sources") or {}).get(name) or {}))
        sources[name] = section
    merged["sources"] = sources
    identity_updates = updates.get("identity")
    if isinstance(identity_updates, dict):
        identity = merged.get("identity") if isinstance(merged.get("identity"), dict) else {}
        identity = copy.deepcopy(identity)
        allowed = {key for pair in IDENTITY_KEYS.values() for key in pair}
        allowed.update(MATCH_MODE_KEYS.values())
        allowed.add("address_aliases")
        allowed.add("tracker_accounts")
        # 旧形式の値は、新しいキーが空のときだけ一度移す。
        for group, legacy_keys in LEGACY_IDENTITY_DOMAIN_KEYS.items():
            new_key = IDENTITY_KEYS[group][0]
            current = identity.get(new_key)
            if isinstance(current, list) and any(str(value).strip() for value in current):
                continue
            for legacy in legacy_keys:
                value = identity.get(legacy)
                if isinstance(value, str):
                    migrated = [value] if value.strip() else []
                elif isinstance(value, list):
                    migrated = [str(item) for item in value if str(item).strip()]
                else:
                    continue
                if migrated:
                    identity[new_key] = copy.deepcopy(migrated)
                    break
        # 移行後、旧形式のキーは保存時に消す。
        for legacy in (
            "internal_domain",
            "internal_domains",
            "customer_domains",
            "partner_domains",
        ):
            identity.pop(legacy, None)
        for key in allowed:
            if key in identity_updates:
                identity[key] = copy.deepcopy(identity_updates[key])
        merged["identity"] = identity
    app_updates = updates.get("app")
    if isinstance(app_updates, dict):
        app = merged.get("app") if isinstance(merged.get("app"), dict) else {}
        app = copy.deepcopy(app)
        for key in ("port", "auto_refresh_display"):
            if key in app_updates:
                app[key] = copy.deepcopy(app_updates[key])
        merged["app"] = app
    ai_updates = updates.get("ai")
    if isinstance(ai_updates, dict):
        ai = merged.get("ai") if isinstance(merged.get("ai"), dict) else {}
        ai = copy.deepcopy(ai)
        allowed_ai = {
            "persona",
            "prompt_overrides",
            "prompt_aux",
            "enabled",
            "base_url",
            "model",
            "api_key",
            "api_key_env",
            "timeout_seconds",
            "organize_enabled",
            "organize_days",
            "organize_interval_seconds",
            "organize_summary_seconds",
            "organize_diff_seconds",
            "organize_batch_threads",
        }
        for key in allowed_ai:
            if key in ai_updates:
                ai[key] = copy.deepcopy(ai_updates[key])
        merged["ai"] = ai
    logging_updates = updates.get("logging")
    if isinstance(logging_updates, dict) and "retention_days" in logging_updates:
        logging = merged.get("logging") if isinstance(merged.get("logging"), dict) else {}
        logging = copy.deepcopy(logging)
        logging["retention_days"] = logging_updates["retention_days"]
        merged["logging"] = logging
    if path.is_file():
        shutil.copy2(path, path.with_name(path.name + ".bak"))
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(merged, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


__all__ = [
    "identity_diagnostics",
    "save_settings",
    "settings_view",
    "user_config_path",
    "validate_ai",
    "validate_categories",
    "validate_connection",
    "validate_effort",
    "validate_identity",
    "validate_logging",
    "validate_organize",
    "validate_prompts",
    "validate_workday",
    "write_user_config",
]
