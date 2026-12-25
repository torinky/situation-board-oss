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

from . import search as query_rules
from .config import app_data_dir

ARCHIVE_VERSION = 1
DEFAULT_BATCH_SIZE = 50
DEFAULT_BUDGET_SECONDS = 80
ARCHIVE_NAME_TOKENS = ("archive", "アーカイブ")
_RUNTIME_LOCK = threading.Lock()
_RUNTIME: dict[str, Any] = {"running": False, "last": None, "started_at": None}
_SHORT_BUILD_LOCK = threading.Lock()
_SHORT_BUILDING = False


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
    # 進捗の定期確認や検索のたびにメタデータを書き直さない。
    required = (
        "archive_meta",
        "archive_message",
        "archive_cursor",
        "archive_fts",
        "archive_fts_short",
    )
    names = {
        str(row[0])
        for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            f"AND name IN ({','.join('?' for _ in required)})",
            required,
        )
    }
    if len(names) == len(required):
        return
    if not {"archive_meta", "archive_message", "archive_cursor"}.issubset(names):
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
        names.update({"archive_meta", "archive_message", "archive_cursor"})
    if "archive_fts" not in names:
        try:
            db.execute(
                """
                CREATE VIRTUAL TABLE archive_fts USING fts5(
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
            _state_set(db, "fts", "trigram")
        except sqlite3.OperationalError:
            db.execute(
                """
                CREATE VIRTUAL TABLE archive_fts USING fts5(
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
            _state_set(db, "fts", "unicode61")
    if "archive_fts_short" not in names:
        try:
            db.execute(
                """
                CREATE VIRTUAL TABLE archive_fts_short USING fts5(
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
            _state_set(db, "short_fts", "unicode61")
        except sqlite3.OperationalError:
            _state_set(db, "short_fts", "none")
        count = int(db.execute("SELECT COUNT(*) FROM archive_message").fetchone()[0])
        _state_set(db, "short_index", "pending" if count else "ready")
    elif _state_get(db, "short_fts") is None:
        _state_set(db, "short_fts", "unicode61")
        count = int(db.execute("SELECT COUNT(*) FROM archive_message").fetchone()[0])
        _state_set(db, "short_index", "pending" if count else "ready")
    if _state_get(db, "short_index") is None:
        count = int(db.execute("SELECT COUNT(*) FROM archive_message").fetchone()[0])
        _state_set(db, "short_index", "pending" if count else "ready")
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


def revision(config: dict[str, Any]) -> str:
    """検索できる内容が変わった時だけ版を変える。走査位置の更新は除く。"""
    path = archive_path(config)
    if not path.is_file():
        return "none"
    try:
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.1)
        try:
            row = db.execute("SELECT value FROM archive_meta WHERE key='search_revision'").fetchone()
            return str(row[0]) if row else "initial"
        finally:
            db.close()
    except (OSError, sqlite3.Error):
        return "unknown"


def _touch_search(db: sqlite3.Connection) -> None:
    db.execute("INSERT OR REPLACE INTO archive_meta(key,value) VALUES('search_revision',hex(randomblob(16)))")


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


def _deferred(db: sqlite3.Connection) -> list[list[int]]:
    return json.loads(_state_get(db, "deferred") or "[]")


def deferred_positions(db_path: Path) -> list[list[int]]:
    db = _connect(db_path)
    try:
        return _deferred(db)
    finally:
        db.close()


def _remember_timeout(path: Path, progress: dict[str, Any] | None) -> None:
    """保存中や列挙前の停止を、特定メールの停止と取り違えない。"""
    last = (progress or {}).get("last") or {}
    if last.get("stage") != "archive" or last.get("phase") != "item":
        return
    pos = [last.get("folder_index"), last.get("item_offset")]
    if not all(type(v) is int and v >= 0 for v in pos):
        return
    db = _connect(path)
    try:
        row = db.execute("SELECT * FROM archive_cursor WHERE id=1").fetchone()
        if (not row or row["cycle"] != last.get("cycle")
                or not pos[0] < row["total_folders"] == last.get("total_folders")):
            return
        pending = _deferred(db)
        if pos in pending:
            # 保留の先頭が再び止まっても、別の保留を試せるようにする。
            pending.remove(pos)
            pending.append(pos)
        elif row["folder_index"] == pos[0] and row["item_offset"] <= pos[1]:
            if _state_get(db, "timeout_position") != json.dumps(pos):
                _state_set(db, "timeout_position", json.dumps(pos))
                db.commit()
                return
            pending.append(pos)
        else:
            return
        _state_set(db, "deferred", json.dumps(pending))
        _state_set(db, "timeout_position", "")
        db.commit()
    finally:
        db.close()


def save_cursor(db_path: Path, *, pending: list[list[int]] | None = None, **values: int) -> None:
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
        if pending is not None:
            _state_set(db, "deferred", json.dumps(pending))
            if not values.get("folder_index") and not values.get("item_offset"):
                _state_set(db, "timeout_position", "")
        db.commit()
    finally:
        db.close()


def _fts_insert(db: sqlite3.Connection, row: dict[str, Any]) -> None:
    db.execute(
        "INSERT INTO archive_fts(id, subject, body, sender, to_text, cc_text, folder) "
        "VALUES(?, ?, ?, ?, ?, ?, ?)",
        (
            str(row.get("id") or ""),
            str(row.get("subject") or ""),
            str(row.get("body") or ""),
            str(row.get("sender_name") or row.get("sender") or ""),
            str(row.get("to_text") or ""),
            str(row.get("cc_text") or ""),
            str(row.get("folder") or ""),
        ),
    )
    if _state_get(db, "short_fts") == "unicode61":
        _short_fts_insert(db, row)


def _short_fts_insert(db: sqlite3.Connection, row: dict[str, Any]) -> None:
    db.execute(
        "INSERT INTO archive_fts_short(id, subject, body, sender, to_text, cc_text, folder) "
        "VALUES(?, ?, ?, ?, ?, ?, ?)",
        (
            str(row.get("id") or ""),
            query_rules.short_tokens(row.get("subject") or ""),
            query_rules.short_tokens(row.get("body") or ""),
            query_rules.short_tokens(row.get("sender_name") or row.get("sender") or ""),
            query_rules.short_tokens(row.get("to_text") or ""),
            query_rules.short_tokens(row.get("cc_text") or ""),
            query_rules.short_tokens(row.get("folder") or ""),
        ),
    )


def _build_short_index(db: sqlite3.Connection, batch_size: int = 100) -> None:
    """短い語の補助索引を小さなバッチで作る。保管の書き込みを長く待たせない。"""
    db.execute("DELETE FROM archive_fts_short")
    db.commit()
    last_rowid = 0
    while True:
        rows = db.execute(
            "SELECT rowid AS _rowid, id, subject, body, sender, to_text, cc_text, folder "
            "FROM archive_message WHERE rowid > ? ORDER BY rowid LIMIT ?",
            (last_rowid, batch_size),
        ).fetchall()
        if not rows:
            break
        for row in rows:
            _short_fts_insert(db, dict(row))
        last_rowid = int(rows[-1]["_rowid"])
        db.commit()
    _state_set(db, "short_index", "ready")
    db.commit()


def _ensure_short_ready(db: sqlite3.Connection) -> bool:
    """移行前からあるメールを、初回の短い語の検索までに補助索引へ入れる。

    起動後のウォームアップが作っている間は待たずに False を返し、
    呼び出し側を LIKE に落とす。ウォームアップが済めば次回から FTS5 を使う。
    """
    if _state_get(db, "short_fts") != "unicode61":
        return False
    if _state_get(db, "short_index") == "ready":
        return True
    if _SHORT_BUILDING or not _SHORT_BUILD_LOCK.acquire(blocking=False):
        return False
    try:
        if _state_get(db, "short_index") == "ready":
            return True
        try:
            _build_short_index(db)
            return True
        except sqlite3.Error:
            db.rollback()
            return False
    finally:
        _SHORT_BUILD_LOCK.release()


def warm_short_index(config: dict[str, Any]) -> bool:
    """起動後に、短い語の補助索引をバックグラウンドで1回だけ作る。"""
    global _SHORT_BUILDING
    path = archive_path(config)
    if not path.exists():
        return False
    if not _SHORT_BUILD_LOCK.acquire(blocking=False):
        return False
    _SHORT_BUILDING = True
    db = None
    try:
        db = _connect(path)
        _ensure_schema(db)
        if (
            _state_get(db, "short_fts") != "unicode61"
            or _state_get(db, "short_index") == "ready"
        ):
            return False
        try:
            _build_short_index(db)
            return True
        except sqlite3.Error:
            db.rollback()
            return False
    except sqlite3.Error:
        return False
    finally:
        _SHORT_BUILDING = False
        if db is not None:
            db.close()
        _SHORT_BUILD_LOCK.release()


def upsert_messages(db_path: Path, rows: Iterable[dict[str, Any]]) -> int:
    """ワーカーが読んだメールを、ID で上書き保存する。"""
    values = [row for row in rows if isinstance(row, dict) and row.get("id")]
    if not values:
        return 0
    db = _connect(db_path)
    try:
        _ensure_schema(db)
        stored_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        db.execute("BEGIN IMMEDIATE")
        changed: dict[str, dict[str, Any]] = {}
        # FTS5 の id は UNINDEXED。主キーのある保管表で新規と既存を分ける。
        ids = [str(row["id"]) for row in values]
        existing: set[str] = set()
        for start in range(0, len(ids), 500):
            chunk = ids[start : start + 500]
            marks = ",".join("?" for _ in chunk)
            existing.update(r[0] for r in db.execute(
                f"SELECT id FROM archive_message WHERE id IN ({marks})", chunk
            ))
        for row in values:
            message_id = str(row.get("id"))
            cursor = db.execute(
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
                WHERE (thread_id,subject,sender,sender_email,to_text,cc_text,received_at,sent_at,folder,folder_path,
                       body,entry_id,store_id,internet_message_id_hash,in_reply_to_hash,is_from_me,unread,importance)
                   IS NOT (excluded.thread_id,excluded.subject,excluded.sender,excluded.sender_email,excluded.to_text,
                           excluded.cc_text,excluded.received_at,excluded.sent_at,excluded.folder,excluded.folder_path,
                           excluded.body,excluded.entry_id,excluded.store_id,excluded.internet_message_id_hash,
                           excluded.in_reply_to_hash,excluded.is_from_me,excluded.unread,excluded.importance)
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
            if cursor.rowcount:
                changed[message_id] = row
        if changed:
            # 既存メールの変更だけをまとめて消し、同じ ID の最後の内容を1件だけ索引する。
            replaced = list(existing.intersection(changed))
            short = _state_get(db, "short_fts") == "unicode61"
            for start in range(0, len(replaced), 500):
                chunk = replaced[start : start + 500]
                marks = ",".join("?" for _ in chunk)
                db.execute(f"DELETE FROM archive_fts WHERE id IN ({marks})", chunk)
                if short:
                    db.execute(
                        f"DELETE FROM archive_fts_short WHERE id IN ({marks})", chunk
                    )
            for row in changed.values():
                _fts_insert(db, row)
            _touch_search(db)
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
            "pending": len(_deferred(db)),
        }
    finally:
        db.close()


# 検索項目から保管庫の列への対応。任意の入力を SQL の列名に使わない。
_ARCHIVE_FIELDS = {"subject": "subject", "excerpt": "body", "sender": "sender", "folder": "folder"}


def search(
    config: dict[str, Any],
    query: str,
    *,
    limit: int = 20,
    offset: int = 0,
    sort: str = "relevance",
    exclude_ids: Iterable[str] | None = None,
    fields: Iterable[str] | None = None,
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
        parsed = query_rules.parse_query(query)
        selected = set(fields) if fields is not None else set(_ARCHIVE_FIELDS)
        columns = tuple(col for key, col in _ARCHIVE_FIELDS.items() if key in selected)
        if not columns or parsed.is_empty:
            return {"hits": [], "total": 0, "mode": "none"}
        if fields is None:
            columns += ("to_text", "cc_text")
        all_long = bool(parsed.positive_terms) and all(
            len(term.text) >= 3 for term in parsed.positive_terms
        )
        trigram_match = query_rules.fts_match_query(parsed)
        use_trigram = (
            bool(trigram_match)
            and _state_get(db, "fts") == "trigram"
            and all_long
        )
        use_short = False
        if not use_trigram and _state_get(db, "short_fts") == "unicode61":
            use_short = _ensure_short_ready(db)
        short_ready = (
            _state_get(db, "short_fts") == "unicode61"
            and _state_get(db, "short_index") == "ready"
        )
        short_exclusions = short_ready and bool(parsed.excluded)
        column_filter = "{" + " ".join(columns) + "} : ("
        order = "COALESCE(m.received_at, m.sent_at) DESC, m.id"
        short_match = query_rules.short_match_query(parsed) if use_short else None
        if use_trigram:
            source = "archive_fts JOIN archive_message m ON m.id=archive_fts.id"
            where = "archive_fts MATCH ?"
            params = [column_filter + str(trigram_match) + ")"]
            if sort == "relevance":
                order = "bm25(archive_fts), m.id"
        elif use_short and short_match:
            source = "archive_fts_short JOIN archive_message m ON m.id=archive_fts_short.id"
            where = "archive_fts_short MATCH ?"
            params = [column_filter + str(short_match) + ")"]
            if sort == "relevance":
                order = "bm25(archive_fts_short), m.id"
        elif use_short:
            source = "archive_message m"
            where = "1 = 1"
            params = []
        else:
            source = "archive_message m"
            parts, params = query_rules.like_terms(parsed, columns)
            where = " AND ".join(parts)
        if parsed.excluded:
            if short_exclusions:
                for term in parsed.excluded:
                    match = column_filter + query_rules.short_term_query(term.text) + ")"
                    where += (
                        " AND m.id NOT IN (SELECT id FROM archive_fts_short "
                        "WHERE archive_fts_short MATCH ?)"
                    )
                    params.append(match)
            else:
                negative = query_rules.exclusion_terms(parsed, columns, "m")
                where += " AND " + negative[0]
                params.extend(negative[1])
        if excluded:
            where += " AND m.id NOT IN (SELECT id FROM archive_excluded)"
        simple_page = use_trigram or (use_short and bool(short_match))
        rows = []
        total = None
        if limit > 0:
            page = [*params, min(50, limit), max(0, offset)]
            columns_sql = ("m.id, m.thread_id, m.subject, substr(m.body,1,240) AS body, m.sender, m.folder, "
                           "m.received_at, m.sent_at, m.entry_id, m.store_id")
            if simple_page:
                sql = (f"SELECT {columns_sql} FROM {source} WHERE {where} "
                       f"ORDER BY {order} LIMIT ? OFFSET ?")
            else:
                sql = (f"WITH page AS (SELECT m.rowid AS rid, COUNT(*) OVER() AS n FROM {source} "
                       f"WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?) "
                       f"SELECT {columns_sql}, page.n FROM page JOIN archive_message m ON m.rowid=page.rid "
                       f"ORDER BY {order}")
            rows = db.execute(sql, page).fetchall()
            if not simple_page and (rows or not offset):
                total = int(rows[0]["n"]) if rows else 0
        if total is None:
            total = int(db.execute(f"SELECT COUNT(*) FROM {source} WHERE {where}", params).fetchone()[0])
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
            "total": total,
            "mode": "fts5" if use_trigram or use_short else "like",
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
        short = _state_get(db, "short_fts") == "unicode61"
        for start in range(0, len(ids), 500):
            chunk = ids[start : start + 500]
            marks = ",".join("?" for _ in chunk)
            db.execute(f"DELETE FROM archive_fts WHERE id IN ({marks})", chunk)
            if short:
                db.execute(f"DELETE FROM archive_fts_short WHERE id IN ({marks})", chunk)
            db.execute(f"DELETE FROM archive_message WHERE id IN ({marks})", chunk)
        if ids:
            _touch_search(db)
        if _state_get(db, "folder_scope") is not None:
            db.execute("UPDATE archive_cursor SET folder_index=0, item_offset=0, total_folders=0 WHERE id=1")
            _state_set(db, "deferred", "[]")
            _state_set(db, "timeout_position", "")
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
    timeout_progress = None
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
    except sources.SourceError as exc:
        timeout_progress = exc.progress
        result = {"ok": False, "error": exc.code}
    except Exception as exc:  # noqa: BLE001 - 取得の失敗でアプリを止めない
        result = {"ok": False, "error": "archive_failed", "detail": type(exc).__name__}
    pending = None
    try:
        if result.get("error") == "com_timeout":
            _remember_timeout(archive_path(config), timeout_progress)
        cursor = load_cursor(archive_path(config))
        if archive_path(config).exists():
            pending = len(deferred_positions(archive_path(config)))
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
                "pending": pending,
                "duration_ms": int((time.monotonic() - started) * 1000),
                **sources.worker_cpu_fields(result),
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
    failures = 0
    if stop_event.wait(60):
        return
    while not stop_event.is_set():
        if not _folder_setup_done(config):
            # 初回のフォルダ設定より先に、全フォルダを読み始めない。
            if not setup_pending_noted:
                _note_folder_setup_wait(config)
                setup_pending_noted = True
            stop_event.wait(5)
            continue
        setup_pending_noted = False
        started = time.monotonic()
        result = backfill_once(config)
        # 処理が長い端末ほど長く休む。表示用の取得とフラグ操作に時間を空ける。
        delay = min(300, max(30, (time.monotonic() - started) * 2))
        if result.get("ok"):
            failures = 0
            if result.get("done"):
                delay = 1800
        elif result.get("error") == "busy":
            # 表示用の読み取りを優先しただけなので連続失敗に数えない。
            delay = 30
        else:
            delay = max(delay, min(900, 60 * 2**failures))
            failures = min(4, failures + 1)
        if stop_event.wait(delay):
            return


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
