"""案件の束、今日の行動、週次の報告、完了・スパムの非表示。

ここはローカルの仕事層だけを扱う。Outlook へは書き込まない。
案件は、外部チケット番号、件名の案件名、手動の紐づけ、単一スレッドの順で作る。
類似度だけで自動にまとめない。
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .categories import category_defs, category_role
from .models import parse_dt, to_iso, now_local
from . import triage_store

STORE_NAME = triage_store.STORE_NAME
STORE_VERSION = 2
STATUSES = {"active", "done", "spam"}
EFFORT_MIN_MINUTES = 5
EFFORT_MAX_MINUTES = 480
HIDDEN_STATUSES = {"done", "spam"}
STATUS_LABEL = {"done": "完了", "spam": "スパム", "active": "進行中"}
CASE_MARK_RE = re.compile(r"[【\[]([^】\]]{1,40}案件)[】\]]")
CASE_HEAD_RE = re.compile(r"^\s*([^\s【\[\]（）()]{1,24}案件)(?:[\s　]|$)")


def _path(config: dict[str, Any]) -> Path:
    return triage_store.path(config)


def empty() -> dict[str, Any]:
    return {
        "version": STORE_VERSION,
        "updated_at": None,
        "cases": {},
        "threads": {},
        "manual": {},
        "senders": {},
        "effort": {},
        "thread_override": {"messages": {}, "aliases": {}},
    }


def _clean_map(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {
        str(key): str(item)
        for key, item in value.items()
        if str(key) and isinstance(item, str) and item
    }


def load(config: dict[str, Any]) -> dict[str, Any]:
    data = triage_store.load(config)
    out = empty()
    for key in ("cases", "threads", "manual", "senders", "effort"):
        value = data.get(key)
        out[key] = value if isinstance(value, dict) else {}
    override = data.get("thread_override")
    if isinstance(override, dict):
        out["thread_override"] = {
            "messages": _clean_map(override.get("messages")),
            "aliases": _clean_map(override.get("aliases")),
        }
    out["updated_at"] = data.get("updated_at")
    return out


def save(config: dict[str, Any], state: dict[str, Any]) -> Path:
    state["version"] = STORE_VERSION
    state["updated_at"] = to_iso(now_local())
    return triage_store.save(config, state)


def _storage_key(case_id: str) -> str:
    """triage.sqlite3 に置くキー。件名由来の案件名を残さない。"""
    kind, _, value = case_id.partition(":")
    if kind in {"name", "manual"} and value:
        digest = hashlib.sha1(value.encode("utf-8")).hexdigest()[:16]
        return f"{kind}:{digest}"
    return case_id


def _sender_key(email: str) -> str:
    """送信者ルールのキー。メールアドレスをそのまま残さない。"""
    return hashlib.sha1(email.strip().lower().encode("utf-8")).hexdigest()[:20]


def sender_email(thread: dict[str, Any]) -> str:
    value = thread.get("sender_email")
    if isinstance(value, str):
        return value.strip().lower()
    return ""


def sender_rule(state: dict[str, Any], email: str) -> str:
    """送信者に付けたルール。spam / partner / 空。"""
    email = email.strip().lower()
    if not email:
        return ""
    item = (state.get("senders") or {}).get(_sender_key(email))
    kind = item.get("kind") if isinstance(item, dict) else ""
    return kind if kind in {"spam", "partner"} else ""


def set_sender_rule(config: dict[str, Any], email: str, kind: str) -> dict[str, Any]:
    """送信者ルールを保存する。clear で消す。"""
    email = email.strip().lower()
    state = load(config)
    senders = state.setdefault("senders", {})
    key = _sender_key(email)
    if not email or kind == "clear":
        senders.pop(key, None)
    elif kind in {"spam", "partner"}:
        senders[key] = {"kind": kind, "updated_at": to_iso(now_local())}
    save(config, state)
    return state


def _senders_in_case(
    threads: list[dict[str, Any]], state: dict[str, Any], case_id: str
) -> list[str]:
    out: list[str] = []
    for thread in threads:
        if not isinstance(thread, dict):
            continue
        refs = [ref for ref, _ in case_refs(thread, state)]
        if case_id not in refs:
            continue
        if thread.get("counterpart") in {"team", "internal"}:
            continue
        email = sender_email(thread)
        if email and email not in out:
            out.append(email)
    return out


def apply_thread_rules(threads: list[Any], state: dict[str, Any]) -> None:
    """Thread に送信者ルールを反映する。分類の後に呼ぶ。"""
    for thread in threads:
        email = str(getattr(thread, "sender_email", "") or "").strip().lower()
        rule = sender_rule(state, email)
        if rule == "partner":
            if not getattr(thread, "counterpart_base", None):
                thread.counterpart_base = thread.counterpart
            thread.counterpart = "partner"
            thread.counterpart_rule = "partner"
        elif getattr(thread, "counterpart_rule", None) == "partner":
            base = getattr(thread, "counterpart_base", None)
            if base:
                thread.counterpart = base
            thread.counterpart_rule = None
        if rule == "spam":
            thread.rule_status = "spam"
            thread.rule_reason = "送信者をスパムに指定"
        else:
            thread.rule_status = None
            thread.rule_reason = None


def apply_view_rules(view: dict[str, Any], state: dict[str, Any]) -> None:
    """画面用の dict に送信者ルールを反映する。"""
    for thread in view.get("threads") or []:
        if not isinstance(thread, dict):
            continue
        email = sender_email(thread)
        rule = sender_rule(state, email)
        if rule == "partner":
            if not thread.get("counterpart_base"):
                thread["counterpart_base"] = thread.get("counterpart")
            thread["counterpart"] = "partner"
            thread["counterpart_rule"] = "partner"
        elif thread.get("counterpart_rule") == "partner":
            base = thread.get("counterpart_base")
            if isinstance(base, str) and base:
                thread["counterpart"] = base
            thread["counterpart_rule"] = None
        if rule == "spam":
            thread["rule_status"] = "spam"
            thread["rule_reason"] = "送信者をスパムに指定"
        else:
            thread["rule_status"] = None
            thread["rule_reason"] = None


def set_status(
    config: dict[str, Any],
    case_id: str,
    status: str,
    *,
    reason: str = "",
    threads: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """案件の状態を保存する。active に戻すときは記録を消す。

    spam にしたときは、その案件に含まれる送信者を学習する。
    active に戻したときは、その案件の spam ルールだけを消す。
    """
    status = status if status in STATUSES else "active"
    state = load(config)
    cases = state.setdefault("cases", {})
    key = _storage_key(case_id)
    senders = state.setdefault("senders", {})
    if threads:
        for email in _senders_in_case(threads, state, case_id):
            sender_key = _sender_key(email)
            if status == "spam":
                senders[sender_key] = {"kind": "spam", "updated_at": to_iso(now_local())}
            elif status == "active":
                item = senders.get(sender_key)
                if isinstance(item, dict) and item.get("kind") == "spam":
                    senders.pop(sender_key, None)
    if status == "active":
        cases.pop(key, None)
        if key != case_id:
            cases.pop(case_id, None)
    else:
        cases[key] = {
            "status": status,
            "reason": str(reason or "")[:80],
            "updated_at": to_iso(now_local()),
        }
    save(config, state)
    return state


def clear_statuses(config: dict[str, Any]) -> dict[str, Any]:
    """非表示をすべて戻す。案件 ID、状態、理由、日時だけを消す。

    学習した spam の送信者ルールも消す。パートナーの指定は残す。
    """
    state = load(config)
    state["cases"] = {}
    state["threads"] = {}
    senders = state.get("senders") or {}
    state["senders"] = {
        key: value for key, value in senders.items()
        if not (isinstance(value, dict) and value.get("kind") == "spam")
    }
    save(config, state)
    return state


def status_of(state: dict[str, Any], case_id: str) -> str:
    cases = state.get("cases") or {}
    item = cases.get(_storage_key(case_id)) or cases.get(case_id)
    value = item.get("status") if isinstance(item, dict) else ""
    return value if value in STATUSES else "active"


def thread_override(state: dict[str, Any]) -> dict[str, dict[str, str]]:
    value = state.get("thread_override") if isinstance(state, dict) else None
    if not isinstance(value, dict):
        return {"messages": {}, "aliases": {}}
    return {
        "messages": _clean_map(value.get("messages")),
        "aliases": _clean_map(value.get("aliases")),
    }


def message_thread_map(state: dict[str, Any]) -> dict[str, str]:
    return dict(thread_override(state)["messages"])


def thread_aliases(state: dict[str, Any]) -> dict[str, str]:
    return dict(thread_override(state)["aliases"])


def resolve_thread_id(state: dict[str, Any], thread_id: str) -> str:
    """別名をたどり、現在のスレッド ID を返す。"""
    current = str(thread_id or "")
    aliases = thread_override(state)["aliases"]
    seen: set[str] = set()
    while current in aliases and current not in seen:
        seen.add(current)
        current = aliases[current]
    return current


def thread_status_of(state: dict[str, Any], thread_id: str) -> str:
    item = (state.get("threads") or {}).get(resolve_thread_id(state, thread_id))
    value = item.get("status") if isinstance(item, dict) else ""
    return value if value in STATUSES else "active"


def set_thread_status(
    config: dict[str, Any], thread_id: str, status: str, reason: str = ""
) -> dict[str, Any]:
    """スレッド単体の完了・スパムを保存する。active で記録を消す。"""
    thread_id = str(thread_id or "")
    if not thread_id:
        raise ValueError("thread_id")
    status = status if status in STATUSES else "active"
    state = load(config)
    thread_id = resolve_thread_id(state, thread_id)
    threads = state.setdefault("threads", {})
    if status == "active":
        threads.pop(thread_id, None)
    else:
        threads[thread_id] = {
            "status": status,
            "reason": str(reason or "")[:80],
            "updated_at": to_iso(now_local()),
        }
    save(config, state)
    return state


def set_thread_statuses(
    config: dict[str, Any],
    thread_ids: list[str],
    status: str,
    reason: str = "",
) -> dict[str, Any]:
    """複数スレッドの状態を1回の保存で変える。"""
    status = status if status in STATUSES else "active"
    state = load(config)
    threads = state.setdefault("threads", {})
    now = to_iso(now_local())
    for raw in thread_ids:
        thread_id = resolve_thread_id(state, str(raw or ""))
        if not thread_id:
            continue
        if status == "active":
            threads.pop(thread_id, None)
        else:
            threads[thread_id] = {
                "status": status,
                "reason": str(reason or "")[:80],
                "updated_at": now,
            }
    save(config, state)
    return state


def restore_thread_statuses(
    config: dict[str, Any], records: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """取り消し用に、記録しておいた状態へ戻す。"""
    state = load(config)
    threads = state.setdefault("threads", {})
    now = to_iso(now_local())
    for raw, item in records.items():
        thread_id = resolve_thread_id(state, str(raw or ""))
        if not thread_id or not isinstance(item, dict):
            continue
        status = str(item.get("status") or "active")
        if status not in STATUSES:
            status = "active"
        if status == "active":
            threads.pop(thread_id, None)
        else:
            threads[thread_id] = {
                "status": status,
                "reason": str(item.get("reason") or "")[:80],
                "updated_at": now,
            }
    save(config, state)
    return state


def effort_override(state: dict[str, Any], thread_id: str) -> dict[str, Any] | None:
    """そのスレッドに付けた人の工数。無ければ None。"""
    item = (state.get("effort") or {}).get(resolve_thread_id(state, thread_id))
    return item if isinstance(item, dict) else None


def set_thread_effort(
    config: dict[str, Any],
    thread_id: str,
    *,
    model_id: str | None = None,
    minutes: Any = None,
    reset: bool = False,
    base: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """人が入れた工数を保存する。reset で人の修正を消す。

    モデルを選んだときは、設定の分を使う。分を直接入れたときは model_id を null にする。
    """
    from . import schedule  # 循環を避けるため、ここで読む。

    thread_id = str(thread_id or "")
    if not thread_id:
        raise ValueError("thread_id")
    state = load(config)
    thread_id = resolve_thread_id(state, thread_id)
    effort = state.setdefault("effort", {})
    if reset:
        effort.pop(thread_id, None)
        save(config, state)
        return state

    model_id = str(model_id or "").strip()
    if model_id:
        models = schedule.effort_model_map(config)
        model = models.get(model_id)
        if model is None:
            raise ValueError("model_id")
        value = int(model["minutes"])
    else:
        if isinstance(minutes, bool) or not isinstance(minutes, int):
            raise ValueError("minutes")
        value = minutes
        if not (EFFORT_MIN_MINUTES <= value <= EFFORT_MAX_MINUTES):
            raise ValueError("minutes")
    item = {
        "model_id": model_id or None,
        "minutes": value,
        "updated_at": to_iso(now_local()),
    }
    if isinstance(base, dict):
        item["base"] = {
            "minutes": base.get("minutes"),
            "model": base.get("model"),
            "label": base.get("label"),
            "source": base.get("source"),
        }
    elif isinstance(effort.get(thread_id), dict) and isinstance(
        effort[thread_id].get("base"), dict
    ):
        # 2回目以降の修正では、最初の見積りを戻し先として残す。
        item["base"] = effort[thread_id]["base"]
    effort[thread_id] = item
    save(config, state)
    return state


def set_message_threads(
    config: dict[str, Any], assignments: dict[str, str]
) -> dict[str, Any]:
    """分割で選んだメールを、指定したスレッドへ移す。"""
    state = load(config)
    overrides = state.setdefault("thread_override", {"messages": {}, "aliases": {}})
    messages = overrides.setdefault("messages", {})
    for message_id, thread_id in assignments.items():
        message_id = str(message_id or "")
        thread_id = str(thread_id or "")
        if message_id and thread_id:
            messages[message_id] = thread_id
    save(config, state)
    return state


def clear_message_threads(
    config: dict[str, Any], message_ids: list[str]
) -> dict[str, Any]:
    state = load(config)
    messages = state.setdefault("thread_override", {}).setdefault("messages", {})
    for message_id in message_ids:
        messages.pop(str(message_id or ""), None)
    save(config, state)
    return state


def _newer(left: Any, right: Any) -> bool:
    return str((left or {}).get("updated_at") or "") >= str((right or {}).get("updated_at") or "")


def merge_thread_records(
    config: dict[str, Any],
    source_ids: list[str],
    target_id: str,
    message_ids: list[str],
) -> tuple[dict[str, Any], bool]:
    """二つのスレッドの判断・工数・メール割当を統合し、別名を残す。

    戻り値の真偽値は、判断が食い違って未判定に戻したかどうか。
    """
    target_id = str(target_id or "")
    if not target_id:
        raise ValueError("target_id")
    state = load(config)
    override = state.setdefault("thread_override", {"messages": {}, "aliases": {}})
    aliases = override.setdefault("aliases", {})
    messages = override.setdefault("messages", {})
    threads = state.setdefault("threads", {})
    effort = state.setdefault("effort", {})
    conflict = False
    for raw in source_ids:
        source = str(raw or "")
        if not source or source == target_id:
            continue
        aliases[source] = target_id
        source_status = threads.get(source) if isinstance(threads.get(source), dict) else None
        target_status = threads.get(target_id) if isinstance(threads.get(target_id), dict) else None
        if source_status and target_status:
            if source_status.get("status") != target_status.get("status"):
                conflict = True
                threads.pop(target_id, None)
            elif _newer(source_status, target_status):
                threads[target_id] = source_status
        elif source_status:
            threads[target_id] = source_status
        threads.pop(source, None)

        source_effort = effort.get(source) if isinstance(effort.get(source), dict) else None
        target_effort = effort.get(target_id) if isinstance(effort.get(target_id), dict) else None
        if source_effort and target_effort:
            if _newer(source_effort, target_effort):
                effort[target_id] = source_effort
        elif source_effort:
            effort[target_id] = source_effort
        effort.pop(source, None)

    for message_id in message_ids:
        message_id = str(message_id or "")
        if message_id:
            messages[message_id] = target_id
    save(config, state)
    return state, conflict


def apply_effort(
    view: dict[str, Any], state: dict[str, Any], config: dict[str, Any]
) -> dict[str, Any]:
    """人の工数を view の threads に反映する。順位には使わない。"""
    from . import schedule  # 循環を避けるため、ここで読む。

    overrides = state.get("effort") or {}
    models = schedule.effort_model_map(config)
    for thread in view.get("threads") or []:
        if not isinstance(thread, dict):
            continue
        item = overrides.get(str(thread.get("id")))
        if not isinstance(item, dict):
            continue
        value = item.get("minutes")
        if isinstance(value, bool) or not isinstance(value, int):
            continue
        if not (EFFORT_MIN_MINUTES <= value <= EFFORT_MAX_MINUTES):
            continue
        model_id = item.get("model_id")
        model = models.get(str(model_id)) if isinstance(model_id, str) else None
        if model is not None:
            thread["effort_minutes"] = int(model["minutes"])
            thread["effort_model"] = str(model_id)
            thread["effort_model_label"] = str(model["label"])
        else:
            thread["effort_minutes"] = value
            thread["effort_model"] = None
            thread["effort_model_label"] = None
        thread["effort_source"] = "manual"
    return view


def _case_id(kind: str, value: str) -> str:
    return f"{kind}:{value}"


def _unique(values: list[str]) -> list[str]:
    out: list[str] = []
    for value in values:
        if value and value not in out:
            out.append(value)
    return out


def case_refs(thread: dict[str, Any], state: dict[str, Any] | None = None) -> list[tuple[str, str]]:
    """スレッドが属する案件。(case_id, 表示名) の一覧。

    件名に案件名があれば、それを主な束にする。外部チケット番号は
    案件の属性として残す。案件名がなければ、チケット番号で束ねる。
    """
    refs: list[tuple[str, str]] = []
    subject = str(thread.get("subject") or "")
    names = [match.group(1).strip() for match in CASE_MARK_RE.finditer(subject)]
    head = CASE_HEAD_RE.match(subject)
    if head:
        names.append(head.group(1).strip())
    names = _unique(names)
    if names:
        for name in names:
            refs.append((_case_id("name", name), name))
    else:
        for ticket in thread.get("ticket_refs") or []:
            value = str(ticket).strip()
            if value:
                refs.append((_case_id("ticket", value.upper()), subject.strip() or value.upper()))
    manual = (state or {}).get("manual") if isinstance(state, dict) else None
    if isinstance(manual, dict):
        raw = manual.get(str(thread.get("id") or ""))
        if isinstance(raw, str):
            raw = [raw]
        if isinstance(raw, list):
            for name in raw:
                value = str(name).strip()
                if value:
                    refs.append((_case_id("manual", value), value))
    if not refs:
        thread_id = str(thread.get("id") or "")
        subject = subject.strip() or "(件名なし)"
        refs.append((_case_id("thread", thread_id or hashlib.sha1(subject.encode("utf-8")).hexdigest()[:8]), subject))
    return refs


def _counts(
    threads: list[dict[str, Any]], categories: list[dict[str, Any]] | None = None
) -> dict[str, int]:
    defs = categories if isinstance(categories, list) and categories else category_defs(None)
    out = {"threads": len(threads), "new": 0, "updated": 0}
    for item in defs:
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


def _date_value(value: Any) -> date | None:
    dt = parse_dt(value)
    return dt.date() if dt else None


def _as_of_date(view: dict[str, Any]) -> date:
    dt = parse_dt(view.get("as_of")) or parse_dt(view.get("generated_at")) or now_local()
    return dt.date()


def _case_name(case_id: str, fallback: str) -> str:
    if case_id.startswith(("name:", "manual:")):
        return case_id.split(":", 1)[1]
    return fallback or case_id.split(":", 1)[-1]


def _spam_candidate(thread: dict[str, Any]) -> bool:
    reason = str(thread.get("reason") or "")
    return "自動配信" in reason or "広告" in reason or "メールマガジン" in reason


def _build_cases(
    threads: list[dict[str, Any]], state: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    cases: dict[str, dict[str, Any]] = {}
    for thread in threads:
        refs = case_refs(thread, state)
        thread["case_ids"] = [case_id for case_id, _ in refs]
        thread["case_labels"] = [name for _, name in refs]
        for case_id, name in refs:
            item = cases.setdefault(
                case_id,
                {
                    "id": case_id,
                    "name": _case_name(case_id, name),
                    "status": status_of(state, case_id),
                    "thread_ids": [],
                    "thread_count": 0,
                    "counterpart": thread.get("counterpart") or "unknown",
                    "due": thread.get("due"),
                    "ticket_refs": [],
                    "mixed": False,
                    "spam_candidate": False,
                    "next_action": None,
                    "hidden_at": None,
                },
            )
            if thread.get("id") and thread["id"] not in item["thread_ids"]:
                item["thread_ids"].append(thread["id"])
            if _spam_candidate(thread):
                item["spam_candidate"] = True
            item["thread_count"] = len(item["thread_ids"])
            if thread.get("due") and (not item.get("due") or str(thread["due"]) < str(item["due"])):
                item["due"] = thread["due"]
            for ticket in thread.get("ticket_refs") or []:
                if ticket not in item["ticket_refs"]:
                    item["ticket_refs"].append(ticket)
            if item.get("counterpart") in {None, "unknown"}:
                item["counterpart"] = thread.get("counterpart") or "unknown"
    for case_id, item in cases.items():
        record = (state.get("cases") or {}).get(_storage_key(case_id))
        if not isinstance(record, dict):
            record = (state.get("cases") or {}).get(case_id)
        if isinstance(record, dict):
            item["hidden_at"] = record.get("updated_at")
            item["reason"] = record.get("reason")
        else:
            item["reason"] = None
        prefix = case_id.split(":", 1)[0]
        item["title"] = item.get("name")
        item["state"] = item.get("status")
        item["source"] = {
            "ticket": "ticket",
            "name": "subject",
            "manual": "manual",
            "thread": "single",
        }.get(prefix, "single")
        item["confidence"] = "high" if prefix in {"ticket", "name"} else "mid" if prefix == "manual" else "low"
        item["visible_thread_ids"] = []
        item["hidden_thread_ids"] = []
    by_thread_id = {str(t.get("id")): t for t in threads}
    for item in cases.values():
        case_threads = [by_thread_id[str(tid)] for tid in item.get("thread_ids") or [] if str(tid) in by_thread_id]
        if (
            case_threads
            and item.get("status") == "active"
            and all(t.get("rule_status") == "spam" for t in case_threads)
        ):
            item["status"] = "spam"
            item["state"] = "spam"
            item["source"] = "rule"
            item["reason"] = "送信者をスパムに指定"
            item["rule_hidden"] = True
            stamps = [
                str(((state.get("senders") or {}).get(_sender_key(sender_email(t))) or {}).get("updated_at") or "")
                for t in case_threads
            ]
            item["hidden_at"] = max((s for s in stamps if s), default=None)
    order = {"active": 0, "done": 1, "spam": 2}
    result = sorted(
        cases.values(),
        key=lambda c: (order.get(c.get("status"), 9), str(c.get("due") or "9999-99-99"), c.get("name") or ""),
    )
    return result, {item["id"]: item for item in result}


def _mark_threads(
    threads: list[dict[str, Any]],
    by_id: dict[str, dict[str, Any]],
    state: dict[str, Any] | None = None,
) -> None:
    """案件と送信者、スレッド単体の状態から、表示するかを決める。

    案件の完了は、進行中の案件が混ざるスレッドだけ残す。
    スパムとスレッド単体の完了は、混在していても表示しない。
    """
    for thread in threads:
        hidden_names: list[str] = []
        hidden_labels: list[str] = []
        active_names: list[str] = []
        active = False
        spam = False
        for case_id in thread.get("case_ids") or []:
            case = by_id.get(case_id) or {}
            status = case.get("status") or "active"
            if status in HIDDEN_STATUSES:
                hidden_names.append(str(case.get("name") or case_id))
                hidden_labels.append(STATUS_LABEL.get(status, "不明"))
                if status == "spam":
                    spam = True
            else:
                active = True
                active_names.append(str(case.get("name") or case_id))
        rule_spam = thread.get("rule_status") == "spam"
        if rule_spam:
            hidden_names.append("送信者")
            hidden_labels.append("スパム")
            spam = True
        thread_id = str(thread.get("id") or "")
        own_status = thread_status_of(state or {}, thread_id) if thread_id else "active"
        thread_done = own_status == "done"
        if own_status in HIDDEN_STATUSES:
            hidden_names.append("このメール")
            hidden_labels.append(STATUS_LABEL.get(own_status, "不明"))
            if own_status == "spam":
                spam = True
        # スパムとスレッド単体の完了は、進行中の案件が混ざっていても表示しない。
        # 案件の完了は、進行中が混ざるスレッドだけ残す。
        thread["hidden"] = spam or thread_done or (bool(hidden_names) and not active)
        thread["mixed"] = bool(hidden_names) and active and not thread_done
        if hidden_names:
            reason = " / ".join(
                f"{name} は{label}" for name, label in zip(hidden_names, hidden_labels)
            )
            if active and not spam and not thread_done:
                reason += "（進行中の案件が混ざるため表示）"
        else:
            reason = None
        if rule_spam and active:
            reason = (
                "送信者をスパムに指定 / "
                + "・".join(active_names[:2])
                + " は進行中だが、スパムとして非表示"
            )
        if thread_done and active:
            reason = "このメールを完了 / 進行中の案件が混ざるが、このメールは非表示"
        thread["hidden_reason"] = reason
        thread["hidden_reason_code"] = (
            "spam" if spam else "done" if hidden_labels else None
        )
        thread["hidden_by_rule"] = bool(rule_spam)
        thread["thread_done"] = bool(thread_done)
        record = (state or {}).get("threads", {}).get(thread_id) if state else None
        hidden_at = record.get("updated_at") if isinstance(record, dict) else None
        thread["thread_hidden_at"] = hidden_at
        latest_inbound = thread.get("latest_received_at")
        hidden_dt = parse_dt(hidden_at) if hidden_at else None
        inbound_dt = parse_dt(latest_inbound) if latest_inbound else None
        new_inbound = bool(hidden_dt and inbound_dt and inbound_dt > hidden_dt)
        thread["new_inbound_after_hidden"] = new_inbound
        # 完了にしたスレッドに新しい受信が来たら、ACT に戻して人に見せる。
        # スパムは自動で戻さず、HIDDEN の中で新着が分かるだけにする。
        if new_inbound and not spam:
            thread["hidden"] = False
            thread["returned_from_hidden"] = "new_inbound"
        thread["spam_candidate"] = _spam_candidate(thread)


def _counterpart_label(value: str) -> str:
    return {
        "customer": "顧客",
        "team": "チーム員",
        "internal": "社内",
        "partner": "パートナー",
        "external": "他社",
    }.get(value, "不明")


def _action_reason(
    thread: dict[str, Any], today: date, candidate: bool, role: str | None = None
) -> tuple[int, str]:
    due = _date_value(thread.get("due"))
    left = (due - today).days if due else None
    elapsed = thread.get("elapsed_days")
    category = role or thread.get("category")
    due_label = "AI 推定の期限" if thread.get("due_source") == "ai" else "期限"
    if candidate:
        if left is not None and left <= 0:
            return 0, f"{due_label}が今日以前"
        if thread.get("importance") == "high":
            return 1, "重要として拾われた"
        if category == "wait" and isinstance(elapsed, int) and elapsed >= 3:
            return 2, f"{elapsed}日返信待ち"
        if thread.get("unread"):
            return 3, "未読"
        return 6, "分類を見直す候補"
    if category == "act":
        if left is not None and left <= 0:
            return 0, f"{due_label}が今日以前" if left == 0 else f"{due_label}を{abs(left)}日過ぎている"
        if isinstance(elapsed, int) and elapsed >= 2:
            return 1, f"{elapsed}日止めている"
        if left is not None and left <= 2:
            return 2, f"{due_label}まで{left}日"
        if thread.get("counterpart") == "customer" and thread.get("changed"):
            return 4, "顧客からの新しい依頼"
        if thread.get("unread"):
            return 5, "未読の依頼"
        return 6, "返信が必要"
    if category == "wait" and isinstance(elapsed, int) and elapsed >= 3:
        return 3, f"{elapsed}日返信待ち"
    return 7, "確認する"


def build_actions(
    threads: list[dict[str, Any]],
    cases: list[dict[str, Any]],
    view: dict[str, Any],
    *,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """今日の1手を決定的な順位で最大3件返す。ACT 0 のときは候補を出す。"""
    today = _as_of_date(view)
    visible = [t for t in threads if isinstance(t, dict) and not t.get("hidden")]
    act_count = sum(
        1 for t in visible if category_role(view, t.get("category")) == "act"
    )
    candidate = act_count == 0
    rows: list[tuple[int, int, int, str, dict[str, Any], str]] = []
    for thread in visible:
        category = thread.get("category")
        role = category_role(view, category)
        if not candidate and role not in {"act", "wait"}:
            continue
        if role == "wait" and not candidate and (thread.get("elapsed_days") or 0) < 3:
            continue
        rank, reason = _action_reason(thread, today, candidate, role)
        if candidate and rank > 3:
            continue
        if rank >= 7 and not candidate:
            continue
        due = _date_value(thread.get("due"))
        due_key = due.toordinal() if due else 99999999
        elapsed = int(thread.get("elapsed_days") or 0)
        rows.append((rank, due_key, -elapsed, str(thread.get("id") or ""), thread, reason))
    rows.sort(key=lambda row: row[:4])
    by_case = {item.get("id"): item for item in cases}
    out: list[dict[str, Any]] = []
    used_cases: set[str] = set()
    for rank, _due, _elapsed, _thread_id, thread, reason in rows:
        case_id = (thread.get("case_ids") or [None])[0]
        if case_id and case_id in used_cases:
            continue
        if case_id:
            used_cases.add(case_id)
        case = by_case.get(case_id) if case_id else None
        title = str((case or {}).get("name") or thread.get("subject") or "案件")
        out.append(
            {
                "id": f"action:{thread.get('id')}",
                "thread_id": thread.get("id"),
                "case_id": case_id,
                "title": title[:80],
                "text": (f"{title}: {reason}")[:120],
                "subject": str(thread.get("subject") or "")[:120],
                "reason": reason,
                "why": reason[:80],
                "due": thread.get("due"),
                "due_source": thread.get("due_source"),
                "due_basis": thread.get("due_basis"),
                "rank": rank,
                "urgency": "today" if rank == 0 else "soon" if rank <= 2 else "waiting" if rank == 3 else "later",
                "candidate": candidate,
                "category": thread.get("category"),
                "counterpart": thread.get("counterpart"),
                "counterpart_label": _counterpart_label(str(thread.get("counterpart") or "unknown")),
                "evidence": thread.get("evidence") if isinstance(thread.get("evidence"), str) else None,
                "confidence": "high" if rank <= 1 else "mid" if rank <= 3 else "low",
            }
        )
        if len(out) >= limit:
            break
    return out


def build_report_lines(
    threads: list[dict[str, Any]],
    hidden: dict[str, Any],
    actions: list[dict[str, Any]],
    view: dict[str, Any],
) -> list[dict[str, Any]]:
    today = _as_of_date(view)
    done_cases = [c for c in (hidden.get("cases") or []) if c.get("status") == "done"]
    done_threads = [
        t for t in (hidden.get("threads") or [])
        if isinstance(t, dict) and t.get("status") == "done"
    ]
    done_names = [
        str(c.get("name") or c.get("id")) for c in done_cases
    ] + [
        str(t.get("name") or t.get("title") or t.get("id")) for t in done_threads
    ]
    done_text = (
        "完了: " + " / ".join(done_names[:4])
        + (f" ほか{len(done_names) - 4}件" if len(done_names) > 4 else "")
        if done_names
        else "完了にした案件はない。"
    )
    decision = [a for a in actions if a.get("candidate") is False and (a.get("due") or a.get("rank") in {0, 1, 2})]
    if decision:
        first = decision[0]
        decision_text = f"判断: {first.get('title')} — {first.get('reason')}。"
    else:
        decision_text = "判断してほしいことは、いまのメールにはない。"
    risks: list[str] = []
    for thread in threads:
        if thread.get("hidden"):
            continue
        due = _date_value(thread.get("due"))
        left = (due - today).days if due else None
        if left is not None and left < 0:
            risks.append(f"{thread.get('subject')} は期限を{abs(left)}日過ぎている")
        elif category_role(view, thread.get("category")) == "wait" and (thread.get("elapsed_days") or 0) >= 3:
            risks.append(f"{thread.get('subject')} は{thread.get('elapsed_days')}日返信待ち")
        elif category_role(view, thread.get("category")) == "act" and (thread.get("elapsed_days") or 0) >= 2:
            risks.append(f"{thread.get('subject')} を{thread.get('elapsed_days')}日止めている")
    risk_text = "リスク: " + " / ".join(risks[:3]) + "。" if risks else "リスク: 期限超過と長期の返信待ちはない。"
    return [
        {"kind": "done", "text": done_text[:180], "case_ids": [c.get("id") for c in done_cases[:4]]},
        {"kind": "decision", "text": decision_text[:180], "case_ids": [decision[0].get("case_id")] if decision else []},
        {"kind": "risk", "text": risk_text[:180], "case_ids": []},
    ]


def _hidden_summary(cases: list[dict[str, Any]], threads: list[dict[str, Any]]) -> dict[str, Any]:
    hidden_cases = [c for c in cases if c.get("status") in HIDDEN_STATUSES]
    hidden_threads = [t for t in threads if t.get("hidden")]
    new_spam = [
        t for t in hidden_threads
        if t.get("hidden_by_rule") and (t.get("changed") or t.get("unread"))
    ]
    covered_thread_ids: set[str] = set()
    for case in hidden_cases:
        covered_thread_ids.update(str(x) for x in case.get("thread_ids") or [])
    # 案件ごと隠れていないスレッドは、送信者指定から戻せるように個別に出す。
    loose_threads = [
        t for t in hidden_threads
        if str(t.get("id") or "") not in covered_thread_ids
    ]
    return {
        "count": len(hidden_threads),
        "new_spam": len(new_spam),
        "cases": [
            {
                "id": c.get("id"),
                "title": c.get("title") or c.get("name"),
                "name": c.get("name"),
                "state": c.get("state") or c.get("status"),
                "status": c.get("status"),
                "thread_count": c.get("thread_count"),
                "reason": c.get("reason"),
                "hidden_at": c.get("hidden_at"),
                "source": c.get("source"),
                "rule_hidden": bool(c.get("rule_hidden")),
            }
            for c in hidden_cases
        ],
        "threads": [
            {
                "id": t.get("id"),
                "thread_id": t.get("id"),
                "title": t.get("subject") or "(件名なし)",
                "name": t.get("subject") or "(件名なし)",
                "reason": t.get("hidden_reason") or "非表示",
                "status": (
                    "spam"
                    if t.get("rule_status") == "spam"
                    or t.get("hidden_reason_code") == "spam"
                    else "done"
                ),
                "hidden_by_rule": bool(t.get("hidden_by_rule")),
                "thread_done": bool(t.get("thread_done")),
                "source": "thread",
                "hidden_at": t.get("thread_hidden_at"),
                "thread_count": 1,
            }
            for t in loose_threads
        ],
        "updated_at": (
            max(
                [str(c.get("hidden_at") or "") for c in hidden_cases]
                + [str(t.get("thread_hidden_at") or "") for t in loose_threads],
                default="",
            )
            or None
        ),
    }


def decorate(view: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    """view に案件、非表示、3手、報告3行を付ける。view を書き換えて返す。"""
    apply_view_rules(view, state)
    threads = [t for t in view.get("threads") or [] if isinstance(t, dict)]
    cases, by_id = _build_cases(threads, state)
    _mark_threads(threads, by_id, state)
    visible_ids = {str(t.get("id")) for t in threads if not t.get("hidden")}
    hidden_ids = {str(t.get("id")) for t in threads if t.get("hidden")}
    for case in cases:
        ids = {str(x) for x in case.get("thread_ids") or []}
        case["visible_thread_ids"] = sorted(ids & visible_ids)
        case["hidden_thread_ids"] = sorted(ids & hidden_ids)
        case["mixed"] = bool(case["visible_thread_ids"] and case["hidden_thread_ids"])
    hidden = _hidden_summary(cases, threads)
    visible_cases = [
        c for c in cases
        if c.get("status") == "active" and c.get("visible_thread_ids")
    ]
    # 表示中の案件には、非表示スレッドの ID を残さない。
    # 混在の判定に使う hidden_thread_ids だけを別に持つ。
    for case in visible_cases:
        case["hidden_thread_count"] = len(case.get("hidden_thread_ids") or [])
        case["thread_ids"] = list(case.get("visible_thread_ids") or [])
        case["thread_count"] = len(case["thread_ids"])
    actions = build_actions(threads, visible_cases, view)
    report_lines = build_report_lines(threads, hidden, actions, view)
    for case in visible_cases:
        next_action = next((a for a in actions if a.get("case_id") == case.get("id")), None)
        case["next_action"] = next_action
    view["cases"] = visible_cases
    view["actions"] = actions
    view["report_lines"] = report_lines
    view["hidden"] = hidden
    view["counts"] = _counts([t for t in threads if not t.get("hidden")], view.get("categories"))
    visible_ids = {str(t.get("id")) for t in threads if not t.get("hidden")}
    view["splits"] = [
        s for s in (view.get("splits") or [])
        if isinstance(s, dict) and str(s.get("thread_id")) in visible_ids
    ]
    brief = view.get("brief") if isinstance(view.get("brief"), dict) else {}
    weekly = view.get("weekly") if isinstance(view.get("weekly"), dict) else {}
    brief["actions"] = actions
    weekly["report_lines"] = report_lines
    return view


def enrich_filtered(view: dict[str, Any], full: dict[str, Any]) -> dict[str, Any]:
    """期間で絞った view に、その範囲の3手と報告3行を付け直す。"""
    threads = [t for t in view.get("threads") or [] if isinstance(t, dict)]
    all_cases = [c for c in (full.get("cases") or []) if isinstance(c, dict)]
    visible_ids = {str(t.get("id")) for t in threads}
    cases = []
    for case in all_cases:
        item = dict(case)
        item["thread_ids"] = [tid for tid in case.get("thread_ids") or [] if str(tid) in visible_ids]
        if not item["thread_ids"]:
            continue
        item["thread_count"] = len(item["thread_ids"])
        item["visible_thread_ids"] = [tid for tid in item.get("visible_thread_ids") or [] if str(tid) in visible_ids]
        item["hidden_thread_ids"] = list(item.get("hidden_thread_ids") or [])
        item["mixed"] = bool(item["visible_thread_ids"] and item["hidden_thread_ids"])
        cases.append(item)
    hidden = full.get("hidden") if isinstance(full.get("hidden"), dict) else {"count": 0, "cases": [], "threads": []}
    actions = build_actions(threads, cases, view)
    report_lines = build_report_lines(threads, hidden, actions, view)
    for case in cases:
        case["next_action"] = next((a for a in actions if a.get("case_id") == case.get("id")), None)
    view["cases"] = cases
    view["actions"] = actions
    view["report_lines"] = report_lines
    view["hidden"] = hidden
    brief = view.get("brief") if isinstance(view.get("brief"), dict) else {}
    weekly = view.get("weekly") if isinstance(view.get("weekly"), dict) else {}
    brief["actions"] = actions
    weekly["report_lines"] = report_lines
    return view


def apply_state(
    view: dict[str, Any], state: dict[str, Any], *, reset_summaries: bool = True
) -> dict[str, Any]:
    """保存した状態を view に反映し、範囲要約と件数をそろえる。"""
    decorate(view, state)
    summaries = range_summaries(view.get("threads") or [], view, [1, 3, 7, 14, 30])
    view["range_summaries"] = summaries
    hidden = view.get("hidden") or {}
    if reset_summaries and int(hidden.get("count") or 0) > 0:
        view["brief"] = summaries["1"]["brief"]
        view["weekly"] = summaries["7"]["weekly"]
    meta = view.get("meta") if isinstance(view.get("meta"), dict) else {}
    meta["triage"] = {
        "hidden_threads": int(hidden.get("count") or 0),
        "hidden_cases": len(hidden.get("cases") or []),
        "visible_cases": len(view.get("cases") or []),
        "new_spam": int(hidden.get("new_spam") or 0),
    }
    view["meta"] = meta
    return view


def group_threads(
    threads: list[dict[str, Any]], state: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    """AI に渡す案件の束。本文や宛先は入れない。"""
    cases, _by_id = _build_cases(threads, state or empty())
    out: list[dict[str, Any]] = []
    for case in cases:
        out.append(
            {
                "id": case.get("id"),
                "name": case.get("name"),
                "state": case.get("state"),
                "thread_count": case.get("thread_count"),
                "thread_ids": list(case.get("thread_ids") or [])[:12],
                "due": case.get("due"),
                "ticket_refs": list(case.get("ticket_refs") or []),
                "next_action": case.get("next_action"),
            }
        )
    return out


def range_summaries(
    threads: list[dict[str, Any]], view: dict[str, Any], days_options: list[int]
) -> dict[str, Any]:
    """各表示期間の AI を使わずに作った要約。AI を使わない範囲の材料にする。"""
    from .digest import build_brief, build_weekly
    from .models import Thread

    out: dict[str, Any] = {}
    end = parse_dt(view.get("as_of")) or parse_dt(view.get("generated_at")) or now_local()
    visible = [t for t in threads if not t.get("hidden")]
    for days in days_options:
        cutoff = end - timedelta(days=max(1, int(days)))
        picked: list[Thread] = []
        picked_items: list[dict[str, Any]] = []
        for item in visible:
            when = parse_dt(item.get("last_at"))
            if when is None:
                elapsed = item.get("elapsed_days")
                if isinstance(elapsed, int):
                    when = end - timedelta(days=max(0, elapsed))
            if when is None or when >= cutoff:
                picked.append(_as_thread(item))
                picked_items.append(item)
        actions = build_actions(picked_items, view.get("cases") or [], view)
        hidden = view.get("hidden") or {"count": 0, "cases": []}
        reports = build_report_lines(picked_items, hidden, actions, view)
        base_brief = build_brief(picked, _counts(picked_as_dicts(picked), view.get("categories")), ai_available=False)
        base_weekly = build_weekly(picked, _counts(picked_as_dicts(picked), view.get("categories")), ai_available=False)
        label = {1: "今日", 3: "3日", 7: "今週", 14: "14日", 30: "30日"}.get(days, f"{days}日")
        out[str(days)] = {
            "days": days,
            "brief": _content_summary(base_brief, actions, reports, picked_items, hidden, label, False),
            "weekly": _content_summary(base_weekly, actions, reports, picked_items, hidden, label, True),
        }
        report_text = out[str(days)]["weekly"]["overview"].get("report")
        out[str(days)]["weekly"]["headline"] = f"{label}の報告: {report_text or '報告できる材料はまだない。'}"
    return out


def _content_summary(
    base: dict[str, Any],
    actions: list[dict[str, Any]],
    reports: list[dict[str, Any]],
    threads: list[dict[str, Any]],
    hidden: dict[str, Any],
    label: str,
    weekly: bool,
) -> dict[str, Any]:
    """件数ではなく、次の1手と報告の材料で要約を作る。"""
    out = dict(base)
    out["status"] = "fallback"
    # 期間ごとの要約は、AI の有無にかかわらずルールで作る。
    # 様式はヘッダの「AI を使わない要約」で示し、アラートは出さない。
    out["notice"] = None
    top = actions[0] if actions else None
    if top:
        out["headline"] = f"{top.get('title')}: {top.get('reason')}"[:40]
    elif weekly:
        out["headline"] = f"{label}に動かすものはない。"
    else:
        out["headline"] = "今日は動かすものがない。"

    def item(text: str, thread: dict[str, Any] | None = None, importance: str = "mid") -> dict[str, Any]:
        value = thread or {}
        return {
            "text": str(text)[:180],
            "thread_id": value.get("id"),
            "evidence": value.get("evidence") if isinstance(value.get("evidence"), str) else None,
            "confidence": "high" if importance == "high" else "mid",
            "importance": importance,
        }

    by_id = {str(t.get("id")): t for t in threads}
    activity = [
        item(f"{a.get('title')}: {a.get('reason')}", by_id.get(str(a.get("thread_id"))), "high" if i == 0 else "mid")
        for i, a in enumerate(actions[:3])
    ]
    report = [item(r.get("text"), None, "high" if r.get("kind") == "risk" else "mid") for r in reports]
    primary = next((r for r in report if r.get("text") and not str(r.get("text")).startswith("完了にした案件はない")), None)
    if primary is None and report:
        primary = report[0]
    risks = [r for r in reports if r.get("kind") == "risk"]
    insights = [item(r.get("text"), None, "high") for r in risks[:2]]
    if not insights and top:
        insights = [item(f"{top.get('title')} を先に動かす。", by_id.get(str(top.get("thread_id"))), "mid")]

    done = [item(r.get("text"), None, "high") for r in reports if r.get("kind") == "done"]
    doing = [item(f"{a.get('title')}: {a.get('reason')}", by_id.get(str(a.get("thread_id"))), "mid") for a in actions if a.get("category") == "act"]
    blocked = [item(f"{a.get('title')}: {a.get('reason')}", by_id.get(str(a.get("thread_id"))), "mid") for a in actions if a.get("category") == "wait"]

    out["overview"] = {
        "activity": activity[0]["text"] if activity else None,
        "report": primary["text"] if primary else None,
        "insights": insights[0]["text"] if insights else None,
        "work": {
            "done": done[0]["text"] if done else None,
            "received": None,
            "doing": doing[0]["text"] if doing else None,
            "blocked": blocked[0]["text"] if blocked else None,
        },
    }
    out["activity"] = activity
    out["report"] = report
    out["insights"] = insights
    out["work"] = {"done": done, "received": [], "doing": doing, "blocked": blocked}
    bullets: list[dict[str, Any]] = []
    for action in actions:
        kind = "waiting" if action.get("category") == "wait" else "change" if action.get("candidate") else "decision"
        thread = by_id.get(str(action.get("thread_id")))
        bullets.append(item(f"{action.get('title')}: {action.get('reason')}", thread, "high"))
        bullets[-1]["kind"] = kind
    for line in reports:
        bullets.append(item(str(line.get("text")), None, "high" if line.get("kind") == "risk" else "mid"))
        bullets[-1]["kind"] = {"done": "done", "decision": "decision", "risk": "risk"}.get(str(line.get("kind")), "count")
    out["bullets"] = bullets[:8]
    out["unknowns"] = [
        f"{c.get('title') or c.get('name')} は完了として非表示。"
        for c in hidden.get("cases") or []
        if c.get("status") == "done"
    ][:3]
    return out


def picked_as_dicts(threads: list[Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for thread in threads:
        out.append(
            {
                "category": getattr(thread, "category", "unknown"),
                "changed": getattr(thread, "changed", False),
            }
        )
    return out


def _as_thread(item: dict[str, Any]) -> Any:
    """digest の AI を使わずに作った要約に渡す最小の Thread。メッセージ本文は使わない。"""
    from .models import Thread

    return Thread(
        id=str(item.get("id") or ""),
        subject=str(item.get("subject") or ""),
        category=str(item.get("category") or "unknown"),
        counterpart=str(item.get("counterpart") or "unknown"),
        addressed=item.get("addressed"),
        last_from=item.get("last_from"),
        message_count=int(item.get("message_count") or 0),
        unread=bool(item.get("unread")),
        changed=bool(item.get("changed")),
        elapsed_days=item.get("elapsed_days") if isinstance(item.get("elapsed_days"), int) else None,
        due=item.get("due"),
        ticket_refs=list(item.get("ticket_refs") or []),
        decided_by=str(item.get("decided_by") or "rule"),
        confidence=item.get("confidence"),
        reason=item.get("reason"),
        evidence=item.get("evidence"),
        excerpt=str(item.get("excerpt") or ""),
        importance=str(item.get("importance") or "normal"),
        tags=list(item.get("tags") or []),
        local_action=item.get("local_action"),
        last_at=item.get("last_at"),
    )
