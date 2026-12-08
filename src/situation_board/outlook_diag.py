"""Outlook 取得の診断ログ。

メールの本文、件名、送受信者、添付名は残さない。
残すのは、ハッシュ、長さ、件数、引用形式のフラグ、時刻だけ。
salt はインストールごとに作り、同じ値でも別のインストールでは別のハッシュになる。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import app_data_dir
from .logging_util import logs_dir
from .models import days_between, parse_dt

SALT_NAME = "outlook-diagnostics.salt"
FILE_NAME = "outlook-diagnostics.jsonl"
MAX_BYTES = 2 * 1024 * 1024

_ORIGINAL = re.compile(
    r"(-----Original Message-----|-----元のメッセージ-----|Begin forwarded message|"
    r"Forwarded by|転送されたメッセージ|転送元メッセージ)",
    re.IGNORECASE,
)
_FROM = re.compile(r"^\s*(From|差出人|送信者)\s*[:：]", re.IGNORECASE | re.MULTILINE)
_SENT = re.compile(r"^\s*(Sent|送信日時|日付)\s*[:：]", re.IGNORECASE | re.MULTILINE)
_JAPANESE = re.compile(r"^\s*(差出人|送信日時|送信者|宛先|件名|日付)\s*[:：]", re.MULTILINE)
_ON_WROTE = re.compile(r"(On .+wrote:|.+のメッセージ:)", re.IGNORECASE)
_GT = re.compile(r"^\s*>", re.MULTILINE)
_SIGNATURE = re.compile(r"(^--\s*$|^_{4,}\s*$|^Sent from my |^送信元\s*[:：])", re.IGNORECASE | re.MULTILINE)


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def salt_path(config: dict[str, Any]) -> Path:
    return app_data_dir(config) / SALT_NAME


def get_salt(config: dict[str, Any]) -> str:
    path = salt_path(config)
    try:
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    except OSError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    value = secrets.token_hex(16)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        handle.write(value + "\n")
    os.replace(tmp, path)
    return value


def diag_hash(salt: str, value: Any) -> str:
    text = "" if value is None else str(value)
    return hashlib.sha256(f"{salt}\0{text}".encode("utf-8")).hexdigest()[:12]


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def body_features(body: Any, *, body_len: int | None = None, body_format: Any = None) -> dict[str, Any]:
    text = _text(body)
    return {
        "body_len": int(body_len if body_len is not None else len(text)),
        "line_count": text.count("\n") + (1 if text else 0),
        "has_original_message": bool(_ORIGINAL.search(text)),
        "has_from_header": bool(_FROM.search(text)),
        "has_sent_header": bool(_SENT.search(text)),
        "has_japanese_header": bool(_JAPANESE.search(text)),
        "has_on_wrote": bool(_ON_WROTE.search(text)),
        "has_gt_quote": bool(_GT.search(text)),
        "has_signature": bool(_SIGNATURE.search(text)),
        "has_forwarded": bool(re.search(r"(Forwarded|転送)", text, re.IGNORECASE)),
        "body_format": body_format if isinstance(body_format, (int, str)) else None,
    }


def message_diag(raw: dict[str, Any], salt: str) -> dict[str, Any]:
    """1通分の診断。raw の内容キーは戻り値に含めない。"""
    body = raw.get("body")
    subject = _text(raw.get("subject"))
    sender = _text(raw.get("sender_email")) or _text(raw.get("sender_name"))
    to = raw.get("to") if isinstance(raw.get("to"), list) else []
    cc = raw.get("cc") if isinstance(raw.get("cc"), list) else []
    return {
        "id": diag_hash(salt, raw.get("entry_id") or raw.get("id")),
        "thread_id": diag_hash(salt, raw.get("conversation_id") or raw.get("conversation_topic")),
        "subject_hash": diag_hash(salt, subject) if subject else None,
        "subject_len": len(subject),
        "sender_hash": diag_hash(salt, sender) if sender else None,
        "sender_len": len(sender),
        "to_count": len(to),
        "cc_count": len(cc),
        "to_hashes": [diag_hash(salt, value) for value in to[:10]],
        "cc_hashes": [diag_hash(salt, value) for value in cc[:10]],
        "body_hash": diag_hash(salt, body) if body else None,
        **body_features(body, body_len=raw.get("body_len"), body_format=raw.get("body_format")),
        "attachment_count": int(raw.get("attachment_count") or 0),
        "has_entry_id": bool(raw.get("entry_id")),
        "has_store_id": bool(raw.get("store_id")),
        "has_conversation_id": bool(raw.get("conversation_id")),
        "has_internet_message_id": bool(raw.get("internet_message_id")),
        "folder": raw.get("folder"),
        "from_me": bool(raw.get("is_from_me")),
        "received_at": raw.get("received_at"),
        "sent_at": raw.get("sent_at"),
    }


def thread_diag(thread: Any, units: list[dict[str, Any]], salt: str) -> dict[str, Any]:
    messages = getattr(thread, "messages", []) or []
    latest = getattr(thread, "last_message", None)
    sources: dict[str, int] = {}
    for unit in units:
        source = str(unit.get("source") or "unknown")
        sources[source] = sources.get(source, 0) + 1
    latest_unit = units[0] if units else {}
    return {
        "thread_id": diag_hash(salt, getattr(thread, "id", "")),
        "subject_hash": diag_hash(salt, getattr(thread, "subject", "")),
        "message_count": max(len(messages), int(getattr(thread, "message_count", 0) or 0)),
        "unit_count": len(units),
        "source_counts": sources,
        "has_quote": any(str(unit.get("source")) == "quote" for unit in units),
        "latest_unit": diag_hash(salt, latest_unit.get("id")) if latest_unit else None,
        "latest_message_index": latest_unit.get("message_index"),
        "latest_is_from_me": bool(latest_unit.get("from_me")),
        "action_count": sum(1 for unit in units if unit.get("action_needed")),
        "latest_at": getattr(latest, "when", None) if latest else None,
    }


def _folder_role(value: Any) -> str:
    text = str(value or "").strip().lower()
    if not text:
        return "other"
    if "inbox" in text or "受信" in text:
        return "inbox"
    if "sent" in text or "送信済" in text:
        return "sent"
    if "draft" in text or "下書き" in text:
        return "draft"
    if "outbox" in text or "送信待ち" in text:
        return "outbox"
    if "deleted" in text or "削除" in text:
        return "deleted"
    return "other"


def _identity_counts(config: dict[str, Any]) -> tuple[int, int]:
    identity = config.get("identity", {}) if isinstance(config.get("identity"), dict) else {}
    emails = identity.get("me_emails", [])
    names = identity.get("me_names", [])
    return (
        len(emails) if isinstance(emails, list) else 0,
        len(names) if isinstance(names, list) else 0,
    )


def _latest_by_direction(messages: list[Any]) -> tuple[Any | None, int | None, Any | None, int | None]:
    inbound: list[tuple[int, Any]] = []
    outbound: list[tuple[int, Any]] = []
    for index, message in enumerate(messages):
        if bool(getattr(message, "is_from_me", False)):
            outbound.append((index, message))
        else:
            inbound.append((index, message))
    latest_in = inbound[-1] if inbound else (None, None)
    latest_out = outbound[-1] if outbound else (None, None)
    return latest_in[1], latest_in[0], latest_out[1], latest_out[0]


def thread_decision_diag(
    thread: Any,
    config: dict[str, Any],
    salt: str,
    *,
    as_of: str | None = None,
    ai_enabled: bool = False,
    ai_applied: bool = False,
    ai_skip_reason: str | None = None,
    cache_hit: bool = False,
    window_days: int | None = None,
    source_status: str | None = None,
    source_error_code: str | None = None,
    prompt_version: str | None = None,
) -> dict[str, Any]:
    """スレッド分類の判断材料。内容、生 ID、宛先、自由文の理由は含めない。"""
    from .classify import reply_text

    raw_messages = getattr(thread, "messages", []) or []
    messages = sorted(raw_messages, key=lambda m: parse_dt(getattr(m, "when", None)) or datetime.min)
    last = messages[-1] if messages else None
    first = messages[0] if messages else None
    last_at = getattr(thread, "last_at", None) or (getattr(last, "when", None) if last else None)
    first_at = getattr(first, "when", None) if first else None

    inbound_count = sum(1 for m in messages if not bool(getattr(m, "is_from_me", False)))
    outbound_count = sum(1 for m in messages if bool(getattr(m, "is_from_me", False)))
    unread_count = sum(1 for m in messages if bool(getattr(m, "unread", False)))

    latest_in, latest_in_index, latest_out, latest_out_index = _latest_by_direction(messages)

    folders: dict[str, int] = {}
    for message in messages:
        role = _folder_role(getattr(message, "folder", ""))
        folders[role] = folders.get(role, 0) + 1

    conversation_ids = [str(m.conversation_id) for m in messages if getattr(m, "conversation_id", None)]
    if not messages or not conversation_ids:
        conversation_presence = "none"
    elif len(conversation_ids) == len(messages):
        conversation_presence = "all"
    else:
        conversation_presence = "some"

    reply = reply_text(last, thread) if last is not None else ""
    raw_len = len(str(getattr(last, "body", "") or "")) if last is not None else 0
    me_email_count, me_name_count = _identity_counts(config)
    rules_closed = bool(getattr(thread, "rule_closed", False))
    rules_answered = bool(getattr(thread, "rule_answered", False))
    completion_direction = str(getattr(thread, "completion_direction", "none") or "none")
    rule_category = getattr(thread, "rule_category", None) or getattr(thread, "category", "unknown")
    last_from_me = (
        bool(getattr(last, "is_from_me", False))
        if last is not None
        else str(getattr(thread, "last_from", "") or "") == "自分"
    )
    completion_candidate = bool(
        getattr(thread, "closed_by_reply", False) and not last_from_me
    )
    answered_candidate = bool(
        not completion_candidate
        and getattr(thread, "answered_by_reply", False)
        and not last_from_me
    )
    last_direction = "none"
    if last is not None:
        last_direction = "out" if bool(getattr(last, "is_from_me", False)) else "in"
    last_time_source = "none"
    if last is not None:
        if bool(getattr(last, "is_from_me", False)):
            last_time_source = "sent_at" if getattr(last, "sent_at", None) else (
                "received_at" if getattr(last, "received_at", None) else "none"
            )
        else:
            last_time_source = "received_at" if getattr(last, "received_at", None) else (
                "sent_at" if getattr(last, "sent_at", None) else "none"
            )

    thread_signal = (
        getattr(thread, "thread_key_kind", None)
        or getattr(thread, "conversation_key_kind", None)
    )
    if thread_signal == "subject":
        thread_signal = "subject_reply"
    has_in_reply_to = any(bool(getattr(m, "in_reply_to_hash", None)) for m in messages)
    has_references = any(bool(getattr(m, "references_hashes", None)) for m in messages)
    has_conversation_index = any(
        bool(getattr(m, "conversation_index_hash", None)) for m in messages
    )
    list_id_present = any(bool(getattr(m, "list_id_hash", None)) for m in messages)
    auto_submitted = any(bool(getattr(m, "auto_submitted", False)) for m in messages)
    headers_used_count = sum(
        (
            has_in_reply_to,
            has_references,
            has_conversation_index,
            list_id_present,
            auto_submitted,
            any(bool(getattr(m, "precedence_bulk", False)) for m in messages),
            any(bool(getattr(m, "forwarded", False)) for m in messages),
        )
    )
    ticket_sets = [
        {str(value).upper() for value in (getattr(m, "ticket_refs", None) or []) if str(value)}
        for m in messages
    ]
    ticket_sets = [values for values in ticket_sets if values]
    ticket_conflict = bool(
        len(ticket_sets) > 1 and not set.intersection(*ticket_sets)
    )

    by_hash = {
        str(getattr(m, "internet_message_id_hash", "") or ""): m
        for m in messages
        if getattr(m, "internet_message_id_hash", None)
    }
    reference_depth = 0
    for message in messages:
        seen: set[str] = set()
        current = message
        depth = 0
        while depth < 20:
            parent_hash = getattr(current, "in_reply_to_hash", None)
            if not parent_hash:
                refs = getattr(current, "references_hashes", None) or []
                parent_hash = refs[0] if refs else None
            parent = by_hash.get(str(parent_hash or ""))
            if parent is None or id(parent) in seen:
                break
            seen.add(id(parent))
            current = parent
            depth += 1
        reference_depth = max(reference_depth, depth)

    diag: dict[str, Any] = {
        "thread_id": diag_hash(salt, getattr(thread, "id", "")),
        "first_at": first_at,
        "last_at": last_at,
        "first_age_days": days_between(first_at, as_of) if first_at else None,
        "last_age_days": days_between(last_at, as_of) if last_at else None,
        "message_count": max(len(messages), int(getattr(thread, "message_count", 0) or 0)),
        "inbound_count": inbound_count,
        "outbound_count": outbound_count,
        "unread_count": unread_count,
        "last_direction": last_direction,
        "last_time_source": last_time_source,
        "latest_inbound_age_days": days_between(getattr(latest_in, "when", None), as_of)
        if latest_in is not None
        else None,
        "latest_inbound_present": latest_in is not None,
        "latest_inbound_index": latest_in_index,
        "latest_outbound_age_days": days_between(getattr(latest_out, "when", None), as_of)
        if latest_out is not None
        else None,
        "latest_outbound_present": latest_out is not None,
        "latest_outbound_index": latest_out_index,
        "conversation_key_kind": (
            getattr(thread, "thread_key_kind", None)
            or getattr(thread, "conversation_key_kind", None)
        ),
        "thread_signal": thread_signal,
        "reference_depth": reference_depth,
        "has_in_reply_to": has_in_reply_to,
        "has_references": has_references,
        "has_conversation_index": has_conversation_index,
        "headers_used_count": headers_used_count,
        "list_id_present": list_id_present,
        "auto_submitted": auto_submitted,
        "ticket_conflict": ticket_conflict,
        "manual_override": thread_signal == "manual",
        "conversation_topic_present": bool(getattr(thread, "conversation_topic", None)),
        "merged_by_topic": (
            getattr(thread, "thread_key_kind", None)
            or getattr(thread, "conversation_key_kind", None)
        )
        == "merged_conversation_topic",
        "merge_guard": getattr(thread, "merge_guard", None),
        "conversation_id_presence": conversation_presence,
        "conversation_id_distinct_count": len(set(conversation_ids)),
        "folders_present": sorted(folders),
        "folder_message_counts": {key: folders[key] for key in sorted(folders)},
        "window_days": window_days,
        "addressed": getattr(thread, "addressed", None),
        "me_email_count": me_email_count,
        "me_name_count": me_name_count,
        "reply_raw_len": raw_len,
        "reply_stripped_len": len(reply),
        "reply_empty": bool(getattr(thread, "reply_empty", False)) or not bool(reply.strip()),
        "rule_category": rule_category,
        "rule_reason_code": getattr(thread, "rule_reason_code", None),
        "rule_closed": rules_closed,
        "rule_answered": rules_answered,
        "request_body": bool(getattr(thread, "request_body", False)),
        "request_subject": bool(getattr(thread, "request_subject", False)),
        "sent_last_intent": getattr(thread, "sent_last_intent", None),
        "open_inbound_requests": int(getattr(thread, "open_inbound_requests", 0) or 0),
        "open_outbound_promises": int(getattr(thread, "open_outbound_promises", 0) or 0),
        "open_outbound_requests": int(getattr(thread, "open_outbound_requests", 0) or 0),
        "unresolved_owner": getattr(thread, "unresolved_owner", "none") or "none",
        "direction_guard_applied": bool(getattr(thread, "direction_guard_applied", False)),
        "completion_direction": completion_direction,
        "latest_inbound_closed": bool(getattr(thread, "latest_inbound_closed", False)),
        "latest_outbound_closed": bool(getattr(thread, "latest_outbound_closed", False)),
        "excerpt_source": "last" if str(getattr(thread, "excerpt", "") or "").strip() else "none",
        "excerpt_from_me": bool(getattr(thread, "excerpt_from_me", False)),
        "excerpt_len": len(str(getattr(thread, "excerpt", "") or "")),
        "ai_enabled": bool(ai_enabled),
        "ai_applied": bool(ai_applied),
        "ai_skip_reason": ai_skip_reason,
        "prompt_version": prompt_version,
        "cache_hit": bool(cache_hit),
        "final_category": getattr(thread, "category", "unknown"),
        "final_source": getattr(thread, "decided_by", "rule"),
        "ui_completion_candidate": bool(completion_candidate or answered_candidate),
    }
    if source_status is not None:
        diag["source_status"] = source_status
    if source_error_code is not None:
        diag["source_error_code"] = source_error_code
    return diag


def thread_decisions_summary(
    threads: list[Any],
    *,
    ai_enabled: bool,
    cache_hits: int,
    ai_applied: int,
    emitted: int,
    window_days: int | None = None,
    source_status: str | None = None,
    source_error_code: str | None = None,
    prompt_version: str | None = None,
) -> dict[str, Any]:
    """thread_decision の件数だけをまとめる。内容は含めない。"""
    categories: dict[str, int] = {}
    reason_codes: dict[str, int] = {}
    for thread in threads:
        category = str(getattr(thread, "category", "unknown") or "unknown")
        categories[category] = categories.get(category, 0) + 1
        code = getattr(thread, "reason_code", None)
        if code:
            reason_codes[str(code)] = reason_codes.get(str(code), 0) + 1
    summary: dict[str, Any] = {
        "visible": len(threads),
        "emitted": emitted,
        "categories": {key: categories[key] for key in sorted(categories)},
        "reason_codes": {key: reason_codes[key] for key in sorted(reason_codes)},
        "cache_hits": int(cache_hits),
        "ai_applied": int(ai_applied),
        "ai_enabled": bool(ai_enabled),
        "window_days": window_days,
    }
    if prompt_version is not None:
        summary["prompt_version"] = prompt_version
    if source_status is not None:
        summary["source_status"] = source_status
    if source_error_code is not None:
        summary["source_error_code"] = source_error_code
    return summary


def append(config: dict[str, Any], event: str, payload: dict[str, Any]) -> Path | None:
    path = logs_dir(config) / FILE_NAME
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > MAX_BYTES:
            path.replace(path.with_name(path.name + ".1"))
        record = {"ts": _now(), "event": event, **payload}
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
        return path
    except OSError:
        return None
