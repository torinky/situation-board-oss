"""取得したメールを日をまたいで残すローカルキャッシュ。

表示期間を広げるため、取得範囲の外にあるメッセージも保持する。
保存するのは画面とAIに必要な項目だけ。添付と全文は保存しない。
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

from .config import app_data_dir
from .models import MailMessage, parse_dt, to_iso

CACHE_VERSION = 2
MAX_BODY_CHARS = 4000


def cache_path(config: dict[str, Any]) -> Path:
    return app_data_dir(config) / "mail-cache.json"


def _selected_folder_paths(config: dict[str, Any]) -> set[str]:
    sources = config.get("sources") if isinstance(config.get("sources"), dict) else {}
    outlook = sources.get("outlook") if isinstance(sources, dict) else {}
    if not isinstance(outlook, dict):
        return set()
    values = outlook.get("folder_paths")
    if not isinstance(values, list):
        return set()
    return {str(value).strip() for value in values if str(value).strip()}


def _message_dict(message: MailMessage) -> dict[str, Any]:
    return {
        "id": message.id,
        "subject": message.subject,
        "sender_name": message.sender_name,
        "sender_email": message.sender_email,
        "sender_smtp_resolved": bool(message.sender_smtp_resolved),
        "to": list(message.to),
        "cc": list(message.cc),
        "received_at": message.received_at,
        "sent_at": message.sent_at,
        "unread": message.unread,
        "importance": message.importance,
        "conversation_id": message.conversation_id,
        "conversation_topic": message.conversation_topic,
        "body": message.body[:MAX_BODY_CHARS],
        "entry_id": message.entry_id,
        "store_id": message.store_id,
        "folder": message.folder,
        "folder_path": message.folder_path,
        "folder_name": message.folder_name,
        "is_from_me": message.is_from_me,
        "due_hint": message.due_hint,
        "internet_message_id_hash": message.internet_message_id_hash,
        "in_reply_to_hash": message.in_reply_to_hash,
        "references_hashes": list(message.references_hashes),
        "conversation_index_hash": message.conversation_index_hash,
        "list_id_hash": message.list_id_hash,
        "auto_submitted": message.auto_submitted,
        "precedence_bulk": message.precedence_bulk,
        "forwarded": message.forwarded,
        "last_modified_at": message.last_modified_at,
        "ticket_refs": list(message.ticket_refs),
        "tags": list(message.tags),
        "counterpart_hint": message.counterpart_hint,
    }


def _message_from(raw: dict[str, Any]) -> MailMessage | None:
    message_id = str(raw.get("id") or "")
    if not message_id:
        return None
    return MailMessage(
        id=message_id,
        subject=str(raw.get("subject") or ""),
        sender_name=str(raw.get("sender_name") or ""),
        sender_email=str(raw.get("sender_email") or ""),
        sender_smtp_resolved=bool(raw.get("sender_smtp_resolved")),
        to=[str(x) for x in raw.get("to") or []],
        cc=[str(x) for x in raw.get("cc") or []],
        received_at=raw.get("received_at") if isinstance(raw.get("received_at"), str) else None,
        sent_at=raw.get("sent_at") if isinstance(raw.get("sent_at"), str) else None,
        unread=bool(raw.get("unread")),
        importance=int(raw.get("importance") or 1),
        conversation_id=raw.get("conversation_id") if isinstance(raw.get("conversation_id"), str) else None,
        conversation_topic=raw.get("conversation_topic") if isinstance(raw.get("conversation_topic"), str) else None,
        body=str(raw.get("body") or "")[:MAX_BODY_CHARS],
        entry_id=raw.get("entry_id") if isinstance(raw.get("entry_id"), str) else None,
        store_id=raw.get("store_id") if isinstance(raw.get("store_id"), str) else None,
        folder=str(raw.get("folder") or "inbox"),
        folder_path=(
            raw.get("folder_path") if isinstance(raw.get("folder_path"), str) else None
        ),
        folder_name=(
            raw.get("folder_name") if isinstance(raw.get("folder_name"), str) else None
        ),
        is_from_me=bool(raw.get("is_from_me")),
        due_hint=raw.get("due_hint") if isinstance(raw.get("due_hint"), str) else None,
        internet_message_id_hash=(
            raw.get("internet_message_id_hash")
            if isinstance(raw.get("internet_message_id_hash"), str)
            else None
        ),
        in_reply_to_hash=(
            raw.get("in_reply_to_hash")
            if isinstance(raw.get("in_reply_to_hash"), str)
            else None
        ),
        references_hashes=[
            str(value)
            for value in raw.get("references_hashes") or []
            if isinstance(value, str) and value
        ],
        conversation_index_hash=(
            raw.get("conversation_index_hash")
            if isinstance(raw.get("conversation_index_hash"), str)
            else None
        ),
        list_id_hash=(
            raw.get("list_id_hash") if isinstance(raw.get("list_id_hash"), str) else None
        ),
        auto_submitted=bool(raw.get("auto_submitted")),
        precedence_bulk=bool(raw.get("precedence_bulk")),
        forwarded=bool(raw.get("forwarded")),
        last_modified_at=(
            raw.get("last_modified_at") if isinstance(raw.get("last_modified_at"), str) else None
        ),
        ticket_refs=[str(x) for x in raw.get("ticket_refs") or []],
        tags=[str(x) for x in raw.get("tags") or []],
        counterpart_hint=raw.get("counterpart_hint") if isinstance(raw.get("counterpart_hint"), str) else None,
    )


def _read(config: dict[str, Any]) -> dict[str, Any]:
    path = cache_path(config)
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(config: dict[str, Any], data: dict[str, Any]) -> None:
    path = cache_path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}-{uuid.uuid4().hex}.tmp")
    try:
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        for attempt in range(4):
            try:
                os.replace(tmp, path)
                return
            except OSError:
                if attempt == 3:
                    raise
                import time

                time.sleep(0.05 * (attempt + 1))
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def _version(data: dict[str, Any]) -> int:
    try:
        return int(data.get("version") or 0)
    except (TypeError, ValueError):
        return 0


def load_messages(config: dict[str, Any], *, as_of: str | None, days: int) -> list[MailMessage]:
    """保持期間内のキャッシュを読む。壊れていれば空にする。"""
    data = _read(config)
    if _version(data) > CACHE_VERSION:
        return []
    raw = data.get("messages")
    if not isinstance(raw, dict):
        return []
    end = parse_dt(as_of)
    cutoff = end - timedelta(days=max(1, days)) if end else None
    selected = _selected_folder_paths(config)
    out: list[MailMessage] = []
    for item in raw.values():
        if not isinstance(item, dict):
            continue
        message = _message_from(item)
        if message is None:
            continue
        if selected and message.folder_path not in selected:
            continue
        when = parse_dt(message.when)
        if cutoff is not None and when is not None and when < cutoff:
            continue
        out.append(message)
    return out


def _identity_keys(message: MailMessage) -> set[tuple[str, ...]]:
    keys: set[tuple[str, ...]] = set()
    if message.internet_message_id_hash:
        keys.add(("internet", message.internet_message_id_hash))
    if message.store_id and message.entry_id:
        keys.add(("entry", message.store_id, message.entry_id))
    return keys


def _same_cached_message(old: MailMessage, new: MailMessage) -> bool:
    if old.id == new.id:
        return False
    if _identity_keys(old) & _identity_keys(new):
        return True
    if old.internet_message_id_hash or not new.internet_message_id_hash:
        return False
    return bool(
        old.when
        and old.when == new.when
        and old.subject == new.subject
        and old.sender_email == new.sender_email
    )


def update(
    config: dict[str, Any],
    messages: list[MailMessage],
    *,
    as_of: str,
    days: int,
) -> list[MailMessage]:
    """取得結果をキャッシュへ足し、保持期間内の全メッセージを返す。"""
    data = _read(config)
    if _version(data) > CACHE_VERSION:
        # 新しい版で書かれたキャッシュは読まず、上書きもしない。
        return sorted(
            (message for message in messages if message.id),
            key=lambda message: message.when or "",
        )
    raw = data.get("messages")
    merged: dict[str, MailMessage] = {}
    if isinstance(raw, dict):
        for item in raw.values():
            if isinstance(item, dict):
                message = _message_from(item)
                if message is not None:
                    merged[message.id] = message
    for message in messages:
        if not message.id:
            continue
        for key, old in list(merged.items()):
            if _same_cached_message(old, message):
                del merged[key]
        merged[message.id] = message
    end = parse_dt(as_of)
    cutoff = end - timedelta(days=max(1, days)) if end else None
    selected = _selected_folder_paths(config)
    kept: dict[str, MailMessage] = {}
    for message in merged.values():
        if selected and message.folder_path not in selected:
            continue
        when = parse_dt(message.when)
        if cutoff is not None and when is not None and when < cutoff:
            continue
        kept[message.id] = message
    _write(
        config,
        {
            "version": CACHE_VERSION,
            "saved_at": as_of,
            "messages": {key: _message_dict(value) for key, value in kept.items()},
        },
    )
    return sorted(kept.values(), key=lambda m: m.when or "")


def span(messages: list[MailMessage], as_of: str) -> tuple[str | None, str | None]:
    when = [str(m.when) for m in messages if m.when]
    if not when:
        return None, as_of
    return min(when), as_of


def cache_saved_at(config: dict[str, Any]) -> str | None:
    data = _read(config)
    if _version(data) > CACHE_VERSION:
        return None
    value = data.get("saved_at")
    return value if isinstance(value, str) else None


__all__ = [
    "cache_path",
    "cache_saved_at",
    "load_messages",
    "span",
    "update",
]
