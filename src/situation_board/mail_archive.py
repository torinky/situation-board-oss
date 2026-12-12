"""検索用のメール保管庫。

表示用の窓とは別に、アーカイブへ移していないメールを少しずつ保存する。
保存先はローカルの SQLite だけにする。本文は検索と詳細表示に使い、
ログには件数と理由コードだけを残す。
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Iterable

from .config import app_data_dir

ARCHIVE_VERSION = 1
DEFAULT_BATCH_SIZE = 50
DEFAULT_BUDGET_SECONDS = 80
ARCHIVE_NAME_TOKENS = ("archive", "アーカイブ")
_RUNTIME_LOCK = threading.Lock()
_RUNTIME: dict[str, Any] = {"running": False, "last": None, "started_at": None}


def archive_path(config: dict[str, Any]) -> Path:
    return app_data_dir(config) / "mail-archive.sqlite3"


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=30)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=NORMAL")
    except sqlite3.DatabaseError:
        pass
    return db


def _ensure_schema(db: sqlite3.Connection) -> None:
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS archive_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS archive_message (
            id TEXT PRIMARY KEY,
            thread_id TEXT,
            subject TEXT NOT NULL DEFAULT '',
            sender TEXT NOT NULL DEFAULT '',
            sender_email TEXT NOT NULL DEFAULT '',
            to_text TEXT NOT NULL DEFAULT '',
            cc_text TEXT NOT NULL DEFAULT '',
            received_at TEXT,
            sent_at TEXT,
            folder TEXT NOT NULL DEFAULT '',
            folder_path TEXT NOT NULL DEFAULT '',
            body TEXT NOT NULL DEFAULT '',
            entry_id TEXT NOT NULL DEFAULT '',
            store_id TEXT NOT NULL DEFAULT '',
            internet_message_id_hash TEXT,
            in_reply_to_hash TEXT,
            is_from_me INTEGER NOT NULL DEFAULT 0,
            unread INTEGER NOT NULL DEFAULT 0,
            importance INTEGER NOT NULL DEFAULT 1,
            stored_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS archive_message_at
            ON archive_message(received_at, sent_at);
        CREATE TABLE IF NOT EXISTS archive_cursor (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            folder_index INTEGER NOT NULL DEFAULT 0,
            item_offset INTEGER NOT NULL DEFAULT 0,
            total_folders INTEGER NOT NULL DEFAULT 0,
            cycle INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT
        );
        INSERT OR IGNORE INTO archive_cursor(id) VALUES (1);
        """
    )
    try:
        db.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS archive_fts USING fts5(
                id UNINDEXED,
                subject,
                body,
                sender,
                to_text,
                cc_text,
                folder,
                tokenize='trigram'
            )
            """
        )
        db.execute(
            "INSERT OR REPLACE INTO archive_meta(key, value) VALUES('fts', 'trigram')"
        )
    except sqlite3.OperationalError:
        db.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS archive_fts USING fts5(
                id UNINDEXED,
                subject,
                body,
                sender,
                to_text,
                cc_text,
                folder,
                tokenize='unicode61'
            )
            """
        )
        db.execute(
            "INSERT OR REPLACE INTO archive_meta(key, value) VALUES('fts', 'unicode61')"
        )
    db.commit()


def ensure(config: dict[str, Any]) -> None:
    db = _connect(archive_path(config))
    try:
        _ensure_schema(db)
    finally:
        db.close()


def _state_get(db: sqlite3.Connection, key: str) -> str | None:
    row = db.execute("SELECT value FROM archive_meta WHERE key = ?", (key,)).fetchone()
    return str(row["value"]) if row else None


def _state_set(db: sqlite3.Connection, key: str, value: str) -> None:
    db.execute(
        "INSERT INTO archive_meta(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def load_cursor(db_path: Path) -> dict[str, int]:
    db = _connect(db_path)
    try:
        _ensure_schema(db)
        row = db.execute(
            "SELECT folder_index, item_offset, total_folders, cycle FROM archive_cursor WHERE id = 1"
        ).fetchone()
        if row is None:
            return {"folder_index": 0, "item_offset": 0, "total_folders": 0, "cycle": 0}
        return {
            "folder_index": int(row["folder_index"] or 0),
            "item_offset": int(row["item_offset"] or 0),
            "total_folders": int(row["total_folders"] or 0),
            "cycle": int(row["cycle"] or 0),
        }
    finally:
        db.close()


def save_cursor(db_path: Path, **values: int) -> None:
    db = _connect(db_path)
    try:
        _ensure_schema(db)
        db.execute(
            "UPDATE archive_cursor SET folder_index = ?, item_offset = ?, "
            "total_folders = ?, cycle = ?, updated_at = datetime('now') WHERE id = 1",
            (
                max(0, int(values.get("folder_index") or 0)),
                max(0, int(values.get("item_offset") or 0)),
                max(0, int(values.get("total_folders") or 0)),
                max(0, int(values.get("cycle") or 0)),
            ),
        )
        db.commit()
    finally:
        db.close()


def _fts_delete(db: sqlite3.Connection, message_id: str) -> None:
    db.execute("DELETE FROM archive_fts WHERE id = ?", (message_id,))


def _fts_insert(db: sqlite3.Connection, row: dict[str, Any]) -> None:
    db.execute(
        "INSERT INTO archive_fts(id, subject, body, sender, to_text, cc_text, folder) "
        "VALUES(?, ?, ?, ?, ?, ?, ?)",
        (
            str(row.get("id") or ""),
            str(row.get("subject") or ""),
            str(row.get("body") or ""),
            str(row.get("sender") or ""),
            str(row.get("to_text") or ""),
            str(row.get("cc_text") or ""),
            str(row.get("folder") or ""),
        ),
    )


def upsert_messages(db_path: Path, rows: Iterable[dict[str, Any]]) -> int:
    """ワーカーが読んだメールを、ID で上書き保存する。"""
    values = [row for row in rows if isinstance(row, dict) and row.get("id")]
    if not values:
        return 0
    db = _connect(db_path)
    try:
        _ensure_schema(db)
        stored_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        for row in values:
            message_id = str(row.get("id"))
            db.execute(
                """
                INSERT INTO archive_message(
                    id, thread_id, subject, sender, sender_email, to_text, cc_text,
                    received_at, sent_at, folder, folder_path, body, entry_id, store_id,
                    internet_message_id_hash, in_reply_to_hash, is_from_me, unread,
                    importance, stored_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    thread_id=excluded.thread_id,
                    subject=excluded.subject,
                    sender=excluded.sender,
                    sender_email=excluded.sender_email,
                    to_text=excluded.to_text,
                    cc_text=excluded.cc_text,
                    received_at=excluded.received_at,
                    sent_at=excluded.sent_at,
                    folder=excluded.folder,
                    folder_path=excluded.folder_path,
                    body=excluded.body,
                    entry_id=excluded.entry_id,
                    store_id=excluded.store_id,
                    internet_message_id_hash=excluded.internet_message_id_hash,
                    in_reply_to_hash=excluded.in_reply_to_hash,
                    is_from_me=excluded.is_from_me,
                    unread=excluded.unread,
                    importance=excluded.importance,
                    stored_at=excluded.stored_at
                """,
                (
                    message_id,
                    str(row.get("thread_id") or ""),
                    str(row.get("subject") or ""),
                    str(row.get("sender_name") or row.get("sender") or ""),
                    str(row.get("sender_email") or ""),
                    str(row.get("to_text") or ""),
                    str(row.get("cc_text") or ""),
                    row.get("received_at"),
                    row.get("sent_at"),
                    str(row.get("folder") or ""),
                    str(row.get("folder_path") or ""),
                    str(row.get("body") or ""),
                    str(row.get("entry_id") or ""),
                    str(row.get("store_id") or ""),
                    row.get("internet_message_id_hash"),
                    row.get("in_reply_to_hash"),
                    1 if row.get("is_from_me") else 0,
                    1 if row.get("unread") else 0,
                    int(row.get("importance") or 1),
                    stored_at,
                ),
            )
            _fts_delete(db, message_id)
            _fts_insert(db, row)
        db.commit()
        return len(values)
    finally:
        db.close()


def runtime_status() -> dict[str, Any]:
    with _RUNTIME_LOCK:
        return {
            "running": bool(_RUNTIME.get("running")),
            "last": _RUNTIME.get("last"),
            "started_at": _RUNTIME.get("started_at"),
        }


def status(config: dict[str, Any]) -> dict[str, Any]:
    path = archive_path(config)
    if not path.exists():
        return {"state": "empty", "messages": 0, "scanned_at": None}
    db = _connect(path)
    try:
        _ensure_schema(db)
        row = db.execute("SELECT COUNT(*) AS n FROM archive_message").fetchone()
        cursor = db.execute(
            "SELECT folder_index, item_offset, total_folders, cycle, updated_at "
            "FROM archive_cursor WHERE id = 1"
        ).fetchone()
        return {
            "state": "ready",
            "messages": int(row["n"] if row else 0),
            "cursor": dict(cursor) if cursor else None,
        }
    finally:
        db.close()


def _like_terms(query: str) -> tuple[list[str], list[str]]:
    include: list[str] = []
    exclude: list[str] = []
    for token in str(query or "").split():
        if token.startswith("-") and len(token) > 1:
            exclude.append(token[1:])
            continue
        if token.upper() == "OR":
            continue
        include.append(token.strip('"'))
    return include, exclude


def _fts_query(query: str) -> str:
    include, exclude = _like_terms(query)
    parts: list[str] = []
    for term in include:
        if len(term) < 3:
            continue
        parts.append('"' + term.replace('"', '""') + '"')
    for term in exclude:
        if len(term) < 3:
            continue
        parts.append('NOT "' + term.replace('"', '""') + '"')
    return " AND ".join(parts)


def search(
    config: dict[str, Any],
    query: str,
    *,
    limit: int = 20,
    offset: int = 0,
    sort: str = "relevance",
    exclude_ids: Iterable[str] | None = None,
) -> dict[str, Any]:
    path = archive_path(config)
    if not path.exists():
        return {"hits": [], "total": 0, "mode": "none"}
    db = _connect(path)
    try:
        _ensure_schema(db)
        excluded = {
            str(value).strip()
            for value in (exclude_ids or ())
            if str(value).strip()
        }
        if excluded:
            # 変数の個数上限を避けるため、除外する ID は一時表に置く。
            db.execute(
                "CREATE TEMP TABLE IF NOT EXISTS archive_excluded "
                "(id TEXT PRIMARY KEY)"
            )
            db.execute("DELETE FROM archive_excluded")
            db.executemany(
                "INSERT OR IGNORE INTO archive_excluded(id) VALUES(?)",
                ((value,) for value in excluded),
            )
        terms, excludes = _like_terms(query)
        fts = _fts_query(query)
        use_fts = bool(fts) and len(terms) == len([t for t in terms if len(t) >= 3])
        if use_fts:
            where = "archive_fts MATCH ?"
            params: list[Any] = [fts]
            if excludes:
                where += " AND " + " AND ".join("archive_fts.body NOT LIKE ?" for _ in excludes)
                params.extend(f"%{term}%" for term in excludes)
            if excluded:
                where += (
                    " AND archive_fts.id NOT IN "
                    "(SELECT id FROM archive_excluded)"
                )
            order = (
                "bm25(archive_fts)"
                if sort == "relevance"
                else "COALESCE(m.received_at, m.sent_at) DESC"
            )
            sql = (
                "SELECT m.* FROM archive_fts "
                "JOIN archive_message m ON m.id = archive_fts.id "
                f"WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?"
            )
            params.extend([max(1, min(50, limit)), max(0, offset)])
            total_sql = f"SELECT COUNT(*) AS n FROM archive_fts WHERE {where}"
            total_params = params[:-2]
        else:
            where_parts: list[str] = []
            params = []
            for term in terms:
                where_parts.append(
                    "(m.subject LIKE ? OR m.body LIKE ? OR m.sender LIKE ? "
                    "OR m.to_text LIKE ? OR m.folder LIKE ?)"
                )
                params.extend([f"%{term}%"] * 5)
            for term in excludes:
                where_parts.append("m.body NOT LIKE ?")
                params.append(f"%{term}%")
            if excluded:
                where_parts.append(
                    "m.id NOT IN (SELECT id FROM archive_excluded)"
                )
            where = " AND ".join(where_parts) if where_parts else "1=1"
            order = (
                "COALESCE(m.received_at, m.sent_at) DESC"
                if sort == "newest"
                else "COALESCE(m.received_at, m.sent_at) DESC"
            )
            sql = (
                f"SELECT m.* FROM archive_message m WHERE {where} "
                f"ORDER BY {order} LIMIT ? OFFSET ?"
            )
            params.extend([max(1, min(50, limit)), max(0, offset)])
            total_sql = f"SELECT COUNT(*) AS n FROM archive_message m WHERE {where}"
            total_params = params[:-2]
        rows = db.execute(sql, params).fetchall()
        total_row = db.execute(total_sql, total_params).fetchone()
        hits = []
        for row in rows:
            body = str(row["body"] or "")
            at = str(row["received_at"] or row["sent_at"] or "")
            hits.append(
                {
                    "id": "archive:" + str(row["id"]),
                    "key": "archive:" + str(row["id"]),
                    "kind": "mail_archive",
                    "title": str(row["subject"] or ""),
                    "subject": str(row["subject"] or ""),
                    "excerpt": body[:240],
                    "sender": str(row["sender"] or ""),
                    "folder": str(row["folder"] or ""),
                    "at": at,
                    "thread_id": str(row["thread_id"] or ""),
                    "entry_id": str(row["entry_id"] or ""),
                    "store_id": str(row["store_id"] or ""),
                    "matched": [],
                }
            )
        return {
            "hits": hits,
            "total": int(total_row["n"] if total_row else 0),
            "mode": "fts5" if use_fts else "like",
        }
    finally:
        db.close()


def _archive_folder(folder: Any) -> bool:
    text = " ".join(
        str(getattr(folder, attr, "") or "")
        for attr in ("Name", "FolderPath")
    ).lower()
    return any(token in text for token in ARCHIVE_NAME_TOKENS)


def prune_folders(config: dict[str, Any]) -> int:
    """取得範囲から外したフォルダを、検索用の保管から消す。"""
    sources = config.get("sources") if isinstance(config.get("sources"), dict) else {}
    outlook = sources.get("outlook") if isinstance(sources, dict) else {}
    if not isinstance(outlook, dict):
        return 0
    paths = outlook.get("folder_paths")
    if not isinstance(paths, list):
        return 0
    selected = {str(path).strip() for path in paths if str(path).strip()}
    if not selected:
        return 0
    path = archive_path(config)
    if not path.exists():
        return 0
    placeholders = ",".join("?" for _ in selected)
    scope = hashlib.sha1(
        json.dumps(sorted(selected), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    db = _connect(path)
    try:
        _ensure_schema(db)
        if _state_get(db, "folder_scope") == scope:
            return 0
        stale = db.execute(
            f"SELECT id FROM archive_message WHERE folder_path NOT IN ({placeholders})",
            tuple(sorted(selected)),
        ).fetchall()
        ids = [str(row["id"]) for row in stale]
        for start in range(0, len(ids), 500):
            chunk = ids[start : start + 500]
            marks = ",".join("?" for _ in chunk)
            db.execute(f"DELETE FROM archive_fts WHERE id IN ({marks})", chunk)
            db.execute(f"DELETE FROM archive_message WHERE id IN ({marks})", chunk)
        _state_set(db, "folder_scope", scope)
        db.commit()
        return len(ids)
    finally:
        db.close()


def _archive_payload(config: dict[str, Any]) -> dict[str, Any]:
    from . import sources

    payload = sources._worker_payload(config, overlap_days=7)
    payload.update(
        {
            "mode": "archive",
            "archive_db": str(archive_path(config)),
            "folders": ["all"],
            "archive_batch_size": DEFAULT_BATCH_SIZE,
            "collect_budget_seconds": int(
                (config.get("sources", {}).get("outlook", {}) or {}).get(
                    "archive_budget_seconds", DEFAULT_BUDGET_SECONDS
                )
            ),
            "folder_time_budget_seconds": 30,
            "body_excerpt_chars": 50000,
            "skip_system_folders": True,
        }
    )
    return payload


def backfill_once(config: dict[str, Any]) -> dict[str, Any]:
    """アーカイブの続きを1回だけ読む。失敗しても表示は止めない。"""
    from . import outlook_diag, sources

    started = time.monotonic()
    with _RUNTIME_LOCK:
        _RUNTIME["running"] = True
        _RUNTIME["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    try:
        prune_folders(config)
        payload = _archive_payload(config)
        returncode, stdout, stderr = sources._run_worker(
            payload, timeout=sources._worker_timeout(config)
        )
        if returncode != 0 or not stdout.strip():
            result = {
                "ok": False,
                "error": "worker_failed",
                "detail": (stderr or "")[-200:],
            }
        else:
            result = json.loads(stdout)
    except Exception as exc:  # noqa: BLE001 - 取得の失敗でアプリを止めない
        result = {"ok": False, "error": "archive_failed", "detail": type(exc).__name__}
    try:
        cursor = load_cursor(archive_path(config))
    except Exception:  # noqa: BLE001 - 記録のために読み直せなくても止めない
        cursor = {}
    try:
        outlook_diag.append(
            config,
            "archive_collect",
            {
                "ok": bool(result.get("ok")),
                "done": bool(result.get("done")),
                "stored": result.get("stored"),
                "scanned": result.get("scanned"),
                "folders": result.get("folders"),
                "partial": result.get("partial"),
                "folder_index": cursor.get("folder_index"),
                "item_offset": cursor.get("item_offset"),
                "total_folders": cursor.get("total_folders"),
                "cycle": cursor.get("cycle"),
                "duration_ms": int((time.monotonic() - started) * 1000),
                "error": result.get("error"),
            },
        )
    except Exception:  # noqa: BLE001
        pass
    with _RUNTIME_LOCK:
        _RUNTIME["running"] = False
        _RUNTIME["last"] = result
        _RUNTIME["started_at"] = None
    return result


def _note_folder_setup_wait(config: dict[str, Any]) -> None:
    """フォルダ設定が終わるまで保管を始めないことを、1回だけ記録する。"""
    from . import outlook_diag

    try:
        outlook_diag.append(
            config,
            "archive_collect",
            {
                "ok": True,
                "done": False,
                "waiting": True,
                "reason": "folder_setup_pending",
            },
        )
    except Exception:  # noqa: BLE001
        pass


def _folder_setup_done(config: dict[str, Any]) -> bool:
    sources = config.get("sources") if isinstance(config.get("sources"), dict) else {}
    outlook = sources.get("outlook") if isinstance(sources, dict) else {}
    if not isinstance(outlook, dict):
        return True
    return bool(outlook.get("folder_setup_done", True))


def backfill_loop(config: dict[str, Any], stop_event: threading.Event) -> None:
    """検索用の保管を、時間を空けて少しずつ進める。"""
    setup_pending_noted = False
    while not stop_event.is_set():
        if not _folder_setup_done(config):
            # 初回のフォルダ設定より先に、全フォルダを読み始めない。
            if not setup_pending_noted:
                _note_folder_setup_wait(config)
                setup_pending_noted = True
            stop_event.wait(5)
            continue
        setup_pending_noted = False
        result = backfill_once(config)
        if result.get("done"):
            stop_event.wait(60)
        else:
            stop_event.wait(5)


__all__ = [
    "archive_path",
    "backfill_loop",
    "backfill_once",
    "ensure",
    "load_cursor",
    "save_cursor",
    "search",
    "status",
    "upsert_messages",
]
