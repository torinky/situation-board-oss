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
