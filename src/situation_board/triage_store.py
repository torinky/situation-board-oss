"""案件管理の状態を SQLite に保存する。

triage.json は読み取り時にだけ使い、移行が終わったら
`triage.json.migrated` へ改名する。画面と API はこのモジュールを直接触らない。
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .config import app_data_dir

STORE_NAME = "triage.sqlite3"
LEGACY_NAME = "triage.json"
SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS triage_meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS triage_case (
  case_key TEXT PRIMARY KEY,
  status TEXT NOT NULL,
  reason TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS triage_thread (
  thread_id TEXT PRIMARY KEY,
  status TEXT NOT NULL,
  reason TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS triage_manual (
  thread_id TEXT PRIMARY KEY,
  case_key TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS triage_sender (
  sender_key TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS triage_effort (
  thread_id TEXT PRIMARY KEY,
  model_id TEXT,
  minutes INTEGER NOT NULL,
  base_json TEXT,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS triage_message_thread (
  message_id TEXT PRIMARY KEY,
  thread_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS triage_thread_alias (
  old_id TEXT PRIMARY KEY,
  new_id TEXT NOT NULL
);
"""


def path(config: dict[str, Any]) -> Path:
    return app_data_dir(config) / STORE_NAME


def _connect(config: dict[str, Any]) -> sqlite3.Connection:
    target = path(config)
    target.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(target), timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    row = db.execute(
        "SELECT value FROM triage_meta WHERE key = 'schema_version'"
    ).fetchone()
    if row is None:
        _migrate_legacy(db, config)
        db.execute(
            "INSERT OR REPLACE INTO triage_meta(key, value) VALUES('schema_version', ?)",
            (str(SCHEMA_VERSION),),
        )
        db.commit()
    return db


def load(config: dict[str, Any]) -> dict[str, Any]:
    db = _connect(config)
    try:
        return _read_state(db)
    finally:
        db.close()


def save(config: dict[str, Any], state: dict[str, Any]) -> Path:
    db = _connect(config)
    try:
        _write_state(db, state)
        db.commit()
    finally:
        db.close()
    return path(config)


def _read_state(db: sqlite3.Connection) -> dict[str, Any]:
    out: dict[str, Any] = {
        "version": SCHEMA_VERSION,
        "updated_at": None,
        "cases": {},
        "threads": {},
        "manual": {},
        "senders": {},
        "effort": {},
        "thread_override": {"messages": {}, "aliases": {}},
    }
    meta = db.execute(
        "SELECT value FROM triage_meta WHERE key = 'updated_at'"
    ).fetchone()
    if meta is not None:
        out["updated_at"] = meta["value"]
    for row in db.execute(
        "SELECT case_key, status, reason, updated_at FROM triage_case"
    ):
        out["cases"][row["case_key"]] = {
            "status": row["status"],
            "reason": row["reason"],
            "updated_at": row["updated_at"],
        }
    for row in db.execute(
        "SELECT thread_id, status, reason, updated_at FROM triage_thread"
    ):
        out["threads"][row["thread_id"]] = {
            "status": row["status"],
            "reason": row["reason"],
            "updated_at": row["updated_at"],
        }
    for row in db.execute("SELECT thread_id, case_key FROM triage_manual"):
        out["manual"][row["thread_id"]] = row["case_key"]
    for row in db.execute("SELECT sender_key, kind, updated_at FROM triage_sender"):
        out["senders"][row["sender_key"]] = {
            "kind": row["kind"],
            "updated_at": row["updated_at"],
        }
    for row in db.execute(
        "SELECT thread_id, model_id, minutes, base_json, updated_at FROM triage_effort"
    ):
        item: dict[str, Any] = {
            "model_id": row["model_id"],
            "minutes": row["minutes"],
            "updated_at": row["updated_at"],
        }
        if row["base_json"]:
            try:
                base = json.loads(row["base_json"])
            except (TypeError, ValueError):
                base = None
            if isinstance(base, dict):
                item["base"] = base
        out["effort"][row["thread_id"]] = item
    for row in db.execute(
        "SELECT message_id, thread_id FROM triage_message_thread"
    ):
        out["thread_override"]["messages"][row["message_id"]] = row["thread_id"]
    for row in db.execute("SELECT old_id, new_id FROM triage_thread_alias"):
        out["thread_override"]["aliases"][row["old_id"]] = row["new_id"]
    return out


def _write_state(db: sqlite3.Connection, state: dict[str, Any]) -> None:
    for table in (
        "triage_case",
        "triage_thread",
        "triage_manual",
        "triage_sender",
        "triage_effort",
        "triage_message_thread",
        "triage_thread_alias",
    ):
        db.execute(f"DELETE FROM {table}")
    cases = state.get("cases") if isinstance(state.get("cases"), dict) else {}
    for key, item in cases.items():
        if not isinstance(item, dict):
            continue
        db.execute(
            "INSERT INTO triage_case(case_key, status, reason, updated_at) VALUES(?, ?, ?, ?)",
            (
                str(key),
                str(item.get("status") or ""),
                str(item.get("reason") or ""),
                str(item.get("updated_at") or ""),
            ),
        )
    threads = state.get("threads") if isinstance(state.get("threads"), dict) else {}
    for thread_id, item in threads.items():
        if not isinstance(item, dict):
            continue
        db.execute(
            "INSERT INTO triage_thread(thread_id, status, reason, updated_at) VALUES(?, ?, ?, ?)",
            (
                str(thread_id),
                str(item.get("status") or ""),
                str(item.get("reason") or ""),
                str(item.get("updated_at") or ""),
            ),
        )
    manual = state.get("manual") if isinstance(state.get("manual"), dict) else {}
    for thread_id, case_key in manual.items():
        if isinstance(case_key, str) and case_key:
            db.execute(
                "INSERT INTO triage_manual(thread_id, case_key) VALUES(?, ?)",
                (str(thread_id), case_key),
            )
    senders = state.get("senders") if isinstance(state.get("senders"), dict) else {}
    for sender_key, item in senders.items():
        if not isinstance(item, dict):
            continue
        db.execute(
            "INSERT INTO triage_sender(sender_key, kind, updated_at) VALUES(?, ?, ?)",
            (
                str(sender_key),
                str(item.get("kind") or ""),
                str(item.get("updated_at") or ""),
            ),
        )
    effort = state.get("effort") if isinstance(state.get("effort"), dict) else {}
    for thread_id, item in effort.items():
        if not isinstance(item, dict):
            continue
        base = item.get("base")
        base_json = json.dumps(base, ensure_ascii=False) if isinstance(base, dict) else None
        minutes = item.get("minutes")
        if isinstance(minutes, bool) or not isinstance(minutes, int):
            continue
        db.execute(
            "INSERT INTO triage_effort(thread_id, model_id, minutes, base_json, updated_at)"
            " VALUES(?, ?, ?, ?, ?)",
            (
                str(thread_id),
                item.get("model_id") if isinstance(item.get("model_id"), str) else None,
                minutes,
                base_json,
                str(item.get("updated_at") or ""),
            ),
        )
    override = state.get("thread_override")
    if isinstance(override, dict):
        messages = override.get("messages")
        if isinstance(messages, dict):
            for message_id, thread_id in messages.items():
                if isinstance(thread_id, str) and thread_id:
                    db.execute(
                        "INSERT INTO triage_message_thread(message_id, thread_id) VALUES(?, ?)",
                        (str(message_id), thread_id),
                    )
        aliases = override.get("aliases")
        if isinstance(aliases, dict):
            for old_id, new_id in aliases.items():
                if isinstance(new_id, str) and new_id:
                    db.execute(
                        "INSERT INTO triage_thread_alias(old_id, new_id) VALUES(?, ?)",
                        (str(old_id), new_id),
                    )
    db.execute(
        "INSERT OR REPLACE INTO triage_meta(key, value) VALUES('updated_at', ?)",
        (str(state.get("updated_at") or ""),),
    )


def _migrate_legacy(db: sqlite3.Connection, config: dict[str, Any]) -> None:
    legacy = app_data_dir(config) / LEGACY_NAME
    if not legacy.exists():
        return
    try:
        with legacy.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    _write_state(db, data)
    db.commit()
    target = legacy.with_name(LEGACY_NAME + ".migrated")
    try:
        legacy.replace(target)
    except OSError:
        pass
