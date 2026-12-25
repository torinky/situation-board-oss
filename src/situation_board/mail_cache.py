"""取得したメールを日をまたいで残すローカルキャッシュ。

表示期間を広げるため、取得範囲の外にあるメッセージも保持する。
保存するのは画面とAIに必要な項目だけ。添付と全文は保存しない。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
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
        "task_flag": message.task_flag,
        "internet_message_id_hash": message.internet_message_id_hash,
        "in_reply_to_hash": message.in_reply_to_hash,
        "references_hashes": list(message.references_hashes),
        "conversation_index_hash": message.conversation_index_hash,
        "list_id_hash": message.list_id_hash,
        "auto_submitted": message.auto_submitted,
        "precedence_bulk": message.precedence_bulk,
        "forwarded": message.forwarded,
        "notice_source": message.notice_source,
        "notice_role": message.notice_role,
        "notice_reason": message.notice_reason,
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
        task_flag=str(raw.get("task_flag") or "unknown"),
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
        notice_source=(
            raw.get("notice_source") if isinstance(raw.get("notice_source"), str) else None
        ),
        notice_role=(
            raw.get("notice_role") if isinstance(raw.get("notice_role"), str) else None
        ),
        notice_reason=(
            raw.get("notice_reason") if isinstance(raw.get("notice_reason"), str) else None
        ),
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
    if not isinstance(data, dict):
        return {}
    if _version(data) == CACHE_VERSION and data.get("generation"):
        _merge_flags(path, data)
    return data


def _write(config: dict[str, Any], data: dict[str, Any]) -> None:
    # 世代を先頭に置き、1通の更新では本文を読まずに照合できるようにする。
    path = cache_path(config)
    snapshot = {"version": CACHE_VERSION, "generation": None, **data}
    snapshot["generation"] = uuid.uuid4().hex
    _atomic_json(path, snapshot)
    try:
        path.with_name("mail-flag-cache.json").unlink(missing_ok=True)
    except OSError:
        pass  # 世代が変わったので古い差分は適用されない。


def _atomic_json(path: Path, data: dict[str, Any]) -> None:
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
    return _messages(config, _read(config), as_of, days)


def load_snapshot(config: dict[str, Any], *, days: int) -> tuple[str | None, list[MailMessage]]:
    """取得失敗時の時刻とメールを同じ読み取りから復元する。"""
    data = _read(config)
    saved = _saved_at(data)
    return saved, _messages(config, data, saved, days) if saved else []


def _messages(
    config: dict[str, Any], data: dict[str, Any], as_of: str | None, days: int
) -> list[MailMessage]:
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


def _merge(merged: dict[str, MailMessage], messages: list[MailMessage]) -> None:
    """既存と今回の取得分を同じ索引で引く。同じ ID の置換では順序を保つ。"""
    if not messages:
        return
    index: dict[tuple[str, ...], set[str]] = {}

    def keys(message: MailMessage, *, lookup: bool) -> set[tuple[str, ...]]:
        result = _identity_keys(message)
        # 旧 ID から InternetMessageID への片方向の移行だけに使う。
        if message.when and bool(message.internet_message_id_hash) == lookup:
            result.add(("legacy", message.when, message.subject, message.sender_email))
        return result

    def register(message: MailMessage) -> None:
        for key in keys(message, lookup=False):
            index.setdefault(key, set()).add(message.id)

    for old in merged.values():
        register(old)
    for message in messages:
        if not message.id:
            continue
        matches = {message.id} if message.id in merged else set()
        for key in keys(message, lookup=True):
            matches.update(index.get(key, ()))
        for old_id in matches:
            for key in keys(merged[old_id], lookup=False):
                index[key].remove(old_id)
                if not index[key]:
                    del index[key]
            if old_id != message.id:
                del merged[old_id]
        merged[message.id] = message
        register(message)


def update(
    config: dict[str, Any],
    messages: list[MailMessage],
    *,
    as_of: str,
    days: int,
    flag_changes: list[dict[str, Any]] | None = None,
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
    if flag_changes:
        changes = {(v["entry_id"], v["store_id"]): v for v in flag_changes if isinstance(v, dict)
                   and all(isinstance(v.get(k), str) and v[k] for k in ("entry_id", "store_id"))
                   and v.get("task_flag") in ("flagged", "completed", "none", "unknown")}
        for cached in merged.values():
            delta = changes.get((cached.entry_id, cached.store_id))
            if delta:
                cached.task_flag = delta["task_flag"]
                cached.due_hint = delta.get("due_hint") if cached.task_flag == "flagged" else None
                cached.last_modified_at = delta.get("last_modified_at") or cached.last_modified_at
    _merge(merged, messages)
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
    return _saved_at(_read(config))


def _saved_at(data: dict[str, Any]) -> str | None:
    if _version(data) > CACHE_VERSION:
        return None
    value = data.get("saved_at")
    return value if isinstance(value, str) else None


__all__ = [
    "cache_path",
    "cache_saved_at",
    "load_messages",
    "load_snapshot",
    "span",
    "update",
]


def _flag_key(store: str, entry: str) -> str:
    return hashlib.sha256(json.dumps([store, entry]).encode()).hexdigest()


def _delta(path: Path, generation: str) -> dict:
    try:
        with path.with_name("mail-flag-cache.json").open(encoding="utf-8") as stream:
            data = json.load(stream)
    except (FileNotFoundError, ValueError):
        return {}
    if isinstance(data, dict) and data.get("generation") == generation and isinstance(data.get("changes"), dict):
        return data["changes"]
    return {}


def _merge_flags(path: Path, data: dict) -> None:
    try:
        changes = _delta(path, data["generation"])
    except OSError:
        return
    rows = data.get("messages")
    if not changes or not isinstance(rows, dict):
        return
    targets = {}
    for item in rows.values():
        if not isinstance(item, dict) or not item.get("entry_id") or not item.get("store_id"):
            continue
        key = _flag_key(item["store_id"], item["entry_id"])
        if key in changes:
            targets[key] = None if key in targets else item
    for key, item in targets.items():
        change = changes[key]
        if item and isinstance(change, dict) and change.get("flag") in ("flagged", "completed", "none"):
            due = change.get("due")
            item.update(task_flag=change["flag"], due_hint=due if isinstance(due, str) else None)


def update_flag(config, message: MailMessage) -> None:
    """確認した1通の差分だけを保存する。メール取得とキャッシュ更新の間だけ、サーバーの mail_lock で直列化する。"""
    if not message.entry_id or not message.store_id:
        return
    path = cache_path(config)
    try:
        with path.open("rb") as stream:
            header = stream.read(100)
    except FileNotFoundError:
        return
    match = re.match(rb'^\{"version":(\d+),"generation":"([0-9a-f]{32})",', header)
    if not match or int(match[1]) != CACHE_VERSION:
        # 旧形式のキャッシュだけ、初回に世代を付ける。未知の版は上書きしない。
        data = _read(config)
        if _version(data) != CACHE_VERSION or not isinstance(data.get("messages"), dict):
            return
        targets = [v for v in data["messages"].values() if isinstance(v, dict) and v.get("entry_id") == message.entry_id
                   and v.get("store_id") == message.store_id]
        if len(targets) == 1:
            targets[0].update(task_flag=message.task_flag, due_hint=message.due_hint)
            _write(config, data)
        return
    generation = match[2].decode()
    changes = _delta(path, generation)
    changes[_flag_key(message.store_id, message.entry_id)] = {"flag": message.task_flag, "due": message.due_hint}
    _atomic_json(path.with_name("mail-flag-cache.json"), {"generation": generation, "changes": changes})
