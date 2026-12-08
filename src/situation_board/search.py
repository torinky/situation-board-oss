"""表示用の view から、全パネルのメタデータを SQLite FTS5 で検索する索引。

索引に入れるのは件名、抜粋、送信者、分類、フォルダ、チケット、期限などの
メタデータだけ。メール本文の全文は保存しない。
対象はメール（完了・非表示を含む）、BRIEF、WEEK、分割候補、予定。
FTS5 が使えない環境では `LIKE` に落とし、2文字以下の語も `LIKE` で補う。
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .config import app_data_dir

SCHEMA_VERSION = 3
DEFAULT_LIMIT = 20
MAX_LIMIT = 50
# 画面側の絞り込みに渡す一致キーの上限。超えたら keys_truncated を立てる。
MAX_KEYS = 5000

# パネルの種類。`hidden` は種類ではなく、完了・非表示を含めるかの指定に使う。
SEARCH_KINDS = ("mail", "brief", "weekly", "split", "schedule")

# API と UI が使う項目名。列名も同じにして、matched をそのまま返す。
SEARCH_FIELDS = ("subject", "excerpt", "sender", "folder", "category", "ticket", "due")
# 検索結果の並び順。UI と API で同じ値を使う。
SEARCH_SORTS = ("relevance", "newest", "due")
DEFAULT_SORT = "relevance"

# 索引に入れる項目。本文全体や messages はここに含めない。
_INDEXED_FIELDS = (
    "search_key",
    "kind",
    "subject",
    "excerpt",
    "sender",
    "folder",
    "category",
    "ticket",
    "due",
    "at",
    "hidden",
    "unread",
    "message_count",
)

_DOCUMENT_COLUMNS = (
    "id",
    "search_key",
    "kind",
    "subject",
    "excerpt",
    "sender",
    "folder",
    "category",
    "ticket",
    "due",
    "at",
    "hidden",
    "unread",
    "message_count",
    "content_hash",
    "updated_at",
)

_FTS_COLUMNS = (
    "id",
    "subject",
    "excerpt",
    "sender",
    "folder",
    "category",
    "ticket",
    "due",
)


def search_db_path(config: dict[str, Any]) -> Path:
    """検索索引の保存先。表示用の view.json とは別の DB にする。"""
    return app_data_dir(config) / "search.sqlite3"


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _joined(values: Any) -> str:
    if not isinstance(values, (list, tuple, set)):
        return _text(values)
    return " ".join(str(value) for value in values if str(value))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(
    kind: str,
    search_key: str,
    *,
    subject: str = "",
    excerpt: str = "",
    sender: str = "",
    folder: str = "",
    category: str = "",
    ticket: str = "",
    due: str = "",
    at: str = "",
    hidden: bool = False,
    unread: bool = False,
    message_count: int = 0,
) -> dict[str, Any]:
    return {
        "id": search_key,
        "search_key": search_key,
        "kind": kind,
        "subject": _text(subject),
        "excerpt": _text(excerpt),
        "sender": _text(sender),
        "folder": _text(folder),
        "category": _text(category),
        "ticket": _text(ticket),
        "due": _text(due),
        "at": _text(at),
        "hidden": 1 if hidden else 0,
        "unread": 1 if unread else 0,
        "message_count": _int(message_count),
    }


def _mail_row(thread: dict[str, Any]) -> dict[str, Any] | None:
    thread_id = _text(thread.get("id"))
    if not thread_id:
        return None
    sender = " ".join(
        value
        for value in (_text(thread.get("sender_email")), _text(thread.get("last_from")))
        if value
    )
    return _row(
        "mail",
        "mail:" + thread_id,
        subject=_text(thread.get("subject")),
        excerpt=_text(thread.get("excerpt")),
        sender=sender,
        folder=_text(thread.get("folder_path")),
        category=_text(thread.get("category")),
        ticket=_joined(thread.get("ticket_refs")),
        due=_text(thread.get("due")),
        at=_text(thread.get("last_at") or thread.get("latest_received_at")),
        hidden=bool(thread.get("hidden")),
        unread=bool(thread.get("unread")),
        message_count=_int(thread.get("message_count")),
    )


def _hidden_thread_row(thread: dict[str, Any]) -> dict[str, Any] | None:
    """`hidden.threads` の要約だけを、まだ索引に無いメールとして足す。"""
    thread_id = _text(thread.get("thread_id") or thread.get("id"))
    if not thread_id:
        return None
    title = _text(thread.get("title") or thread.get("name") or thread.get("subject"))
    reason = _text(thread.get("reason"))
    return _row(
        "mail",
        "mail:" + thread_id,
        subject=title,
        excerpt=reason,
        category=_text(thread.get("status")),
        at=_text(thread.get("last_at") or thread.get("latest_received_at")),
        hidden=True,
    )


def _bullet_rows(kind: str, section: Any) -> list[dict[str, Any]]:
    if not isinstance(section, dict):
        return []
    bullets = section.get("bullets")
    if not isinstance(bullets, list):
        return []
    rows: list[dict[str, Any]] = []
    for index, bullet in enumerate(bullets):
        if not isinstance(bullet, dict):
            continue
        text = _text(bullet.get("text"))
        rows.append(
            _row(
                kind,
                f"{kind}:{index}",
                subject=text,
                category=_text(bullet.get("kind")),
            )
        )
    return rows


def _split_rows(splits: Any) -> list[dict[str, Any]]:
    if not isinstance(splits, list):
        return []
    rows: list[dict[str, Any]] = []
    for split in splits:
        if not isinstance(split, dict):
            continue
        thread_id = _text(split.get("thread_id"))
        topics = split.get("topics")
        if not thread_id or not isinstance(topics, list):
            continue
        for index, topic in enumerate(topics):
            if not isinstance(topic, dict):
                continue
            rows.append(
                _row(
                    "split",
                    f"split:{thread_id}:{index}",
                    subject=_text(topic.get("title")),
                    excerpt=_text(topic.get("excerpt")),
                    sender=_text(topic.get("sender")),
                    category=_text(topic.get("kind")),
                    ticket=_joined(topic.get("ticket_candidates")),
                    due=_text(topic.get("due_hint")),
                    at=_text(topic.get("received_at")),
                )
            )
    return rows


def _event_key(event: dict[str, Any]) -> str:
    """UI の searchEventKey と同じ規則で予定のキーを作る。"""
    return _text(event.get("id")) or (
        _text(event.get("start_at")) + "|" + _text(event.get("subject"))
    )


def _schedule_rows(schedule: Any) -> list[dict[str, Any]]:
    if not isinstance(schedule, dict) or schedule.get("enabled") is False:
        return []
    events: list[dict[str, Any]] = []

    def collect(event_list: Any) -> None:
        if not isinstance(event_list, list):
            return
        for event in event_list:
            if isinstance(event, dict):
                events.append(event)

    today = schedule.get("today")
    if isinstance(today, dict):
        collect(today.get("events"))
    week = schedule.get("week")
    if isinstance(week, list):
        for day in week:
            if isinstance(day, dict):
                collect(day.get("events"))

    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for event in events:
        key = _event_key(event)
        if not key or key in seen:
            continue
        seen.add(key)
        rows.append(
            _row(
                "schedule",
                "schedule:" + key,
                subject=_text(event.get("subject")),
                excerpt=_text(event.get("location")),
                ticket=_joined(event.get("ticket_refs")),
                due=_text(event.get("start_at")),
                at=_text(event.get("start_at")),
            )
        )
    return rows


def _document_rows(view: Any) -> dict[str, dict[str, Any]]:
    """view から検索対象の行を作る。同じ検索キーは最初の行を優先する。"""
    rows: dict[str, dict[str, Any]] = {}
    if not isinstance(view, dict):
        return rows

    def add(row: dict[str, Any] | None) -> None:
        if row is None:
            return
        key = row["search_key"]
        if key and key not in rows:
            rows[key] = row

    threads = view.get("threads")
    if isinstance(threads, list):
        for thread in threads:
            if isinstance(thread, dict):
                add(_mail_row(thread))

    hidden = view.get("hidden")
    if isinstance(hidden, dict):
        hidden_threads = hidden.get("threads")
        if isinstance(hidden_threads, list):
            for thread in hidden_threads:
                if isinstance(thread, dict):
                    add(_hidden_thread_row(thread))

    for kind in ("brief", "weekly"):
        for row in _bullet_rows(kind, view.get(kind)):
            add(row)
    for row in _split_rows(view.get("splits")):
        add(row)
    for row in _schedule_rows(view.get("schedule")):
        add(row)
    return rows


def _content_hash(row: dict[str, Any]) -> str:
    payload = {field: row[field] for field in _INDEXED_FIELDS}
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def _fts_sql(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'search_fts'"
    ).fetchone()
    if row is None:
        return None
    return _text(row["sql"])


def _fts_usable(conn: sqlite3.Connection) -> bool:
    """既存の search_fts がこの SQLite で実際に検索できるかを確かめる。"""
    try:
        conn.execute(
            "SELECT count(*) FROM search_fts WHERE search_fts MATCH ?",
            ('"x"',),
        ).fetchone()
        return True
    except sqlite3.Error:
        return False


def _create_fts(conn: sqlite3.Connection) -> str | None:
    """FTS5 の仮想テーブルを用意し、使えたトークナイザを返す。"""
    sql = _fts_sql(conn)
    if sql is not None:
        lowered = sql.lower()
        if "trigram" in lowered:
            tokenizer = "trigram"
        elif "unicode61" in lowered:
            tokenizer = "unicode61"
        else:
            tokenizer = "fts5"
        if _fts_usable(conn):
            return tokenizer
        # 別の SQLite で作った索引など、トークナイザが使えない場合は作り直す。
        try:
            conn.execute("DROP TABLE search_fts")
        except sqlite3.Error:
            return None
    for tokenizer in ("trigram", "unicode61"):
        try:
            conn.execute(
                "CREATE VIRTUAL TABLE search_fts USING fts5("
                "id UNINDEXED, subject, excerpt, sender, folder, category, ticket, due, "
                f"tokenize='{tokenizer}')"
            )
            return tokenizer
        except sqlite3.Error:
            continue
    return None


def _ensure_schema(conn: sqlite3.Connection) -> str | None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS search_meta ("
        "key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '')"
    )
    row = conn.execute(
        "SELECT value FROM search_meta WHERE key = 'schema_version'"
    ).fetchone()
    version = _text(row["value"]) if row is not None else ""
    if version != str(SCHEMA_VERSION):
        # 列構成が変わった索引は作り直す。本文は持っていないので失うものは索引だけ。
        conn.execute("DROP TABLE IF EXISTS search_fts")
        conn.execute("DROP TABLE IF EXISTS search_document")
        conn.execute(
            "INSERT INTO search_meta (key, value) VALUES ('schema_version', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (str(SCHEMA_VERSION),),
        )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS search_document (
            id TEXT PRIMARY KEY,
            search_key TEXT NOT NULL DEFAULT '',
            kind TEXT NOT NULL DEFAULT 'mail',
            subject TEXT NOT NULL DEFAULT '',
            excerpt TEXT NOT NULL DEFAULT '',
            sender TEXT NOT NULL DEFAULT '',
            folder TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT '',
            ticket TEXT NOT NULL DEFAULT '',
            due TEXT NOT NULL DEFAULT '',
            at TEXT NOT NULL DEFAULT '',
            hidden INTEGER NOT NULL DEFAULT 0,
            unread INTEGER NOT NULL DEFAULT 0,
            message_count INTEGER NOT NULL DEFAULT 0,
            content_hash TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT ''
        )
        """
    )
    return _create_fts(conn)


def _upsert_document(conn: sqlite3.Connection, row: dict[str, Any]) -> None:
    columns = ", ".join(_DOCUMENT_COLUMNS)
    placeholders = ", ".join("?" for _ in _DOCUMENT_COLUMNS)
    updates = ", ".join(
        f"{column} = excluded.{column}" for column in _DOCUMENT_COLUMNS if column != "id"
    )
    values = tuple(row[column] for column in _DOCUMENT_COLUMNS)
    conn.execute(
        f"INSERT INTO search_document ({columns}) VALUES ({placeholders}) "
        f"ON CONFLICT(id) DO UPDATE SET {updates}",
        values,
    )


def _upsert_fts(conn: sqlite3.Connection, row: dict[str, Any]) -> None:
    conn.execute("DELETE FROM search_fts WHERE id = ?", (row["id"],))
    conn.execute(
        "INSERT INTO search_fts (id, subject, excerpt, sender, folder, category, ticket, due) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        tuple(row[column] for column in _FTS_COLUMNS),
    )


def _delete_id(conn: sqlite3.Connection, document_id: str, *, fts: bool) -> None:
    conn.execute("DELETE FROM search_document WHERE id = ?", (document_id,))
    if fts:
        conn.execute("DELETE FROM search_fts WHERE id = ?", (document_id,))


def _error_sync(error: Exception) -> dict[str, Any]:
    return {
        "state": "error",
        "mode": "like",
        "tokenizer": None,
        "indexed": 0,
        "updated": 0,
        "unchanged": 0,
        "deleted": 0,
        "error": type(error).__name__,
    }


def sync_index(config: dict[str, Any], view: dict[str, Any]) -> dict[str, Any]:
    """view から索引を作り直す。変わった行だけ書き換える。"""
    rows = _document_rows(view)
    for row in rows.values():
        row["content_hash"] = _content_hash(row)

    try:
        conn = _connect(search_db_path(config))
    except (OSError, sqlite3.Error) as exc:
        return _error_sync(exc)

    try:
        tokenizer = _ensure_schema(conn)
        fts = tokenizer is not None
        existing = {
            _text(row["id"]): _text(row["content_hash"])
            for row in conn.execute("SELECT id, content_hash FROM search_document")
        }
        fts_ids = (
            {_text(row["id"]) for row in conn.execute("SELECT id FROM search_fts")}
            if fts
            else set()
        )
        updated = 0
        unchanged = 0
        now = _now()
        with conn:
            for document_id, row in rows.items():
                if existing.get(document_id) == row["content_hash"]:
                    unchanged += 1
                    # FTS を後から使えるようになった環境では、既存行を補う。
                    if fts and document_id not in fts_ids:
                        _upsert_fts(conn, row)
                    continue
                row["updated_at"] = now
                _upsert_document(conn, row)
                if fts:
                    _upsert_fts(conn, row)
                updated += 1
            deleted_ids = [
                document_id for document_id in existing if document_id not in rows
            ]
            for document_id in deleted_ids:
                _delete_id(conn, document_id, fts=fts)
            if fts:
                for document_id in fts_ids - set(rows):
                    conn.execute("DELETE FROM search_fts WHERE id = ?", (document_id,))
        indexed = _int(conn.execute("SELECT COUNT(*) FROM search_document").fetchone()[0])
        return {
            "state": "ready" if indexed else "empty",
            "mode": "fts5" if fts else "like",
            "tokenizer": tokenizer,
            "indexed": indexed,
            "updated": updated,
            "unchanged": unchanged,
            "deleted": len(deleted_ids),
        }
    except sqlite3.Error as exc:
        return _error_sync(exc)
    finally:
        conn.close()


def _clamp_limit(limit: Any) -> int:
    try:
        value = int(limit)
    except (TypeError, ValueError):
        return DEFAULT_LIMIT
    return max(1, min(MAX_LIMIT, value))


def _clamp_offset(offset: Any) -> int:
    try:
        value = int(offset)
    except (TypeError, ValueError):
        return 0
    return max(0, value)


def _normalize_scopes(scopes: Iterable[str] | None) -> tuple[set[str], bool]:
    """scopes を種類の集合と、完了・非表示を含めるかに分ける。"""
    if scopes is None:
        return set(SEARCH_KINDS), True
    tokens = {_text(value).strip().lower() for value in scopes if _text(value).strip()}
    if not tokens:
        return set(SEARCH_KINDS), True
    kinds = tokens.intersection(SEARCH_KINDS)
    include_hidden = "hidden" in tokens
    if not kinds and include_hidden:
        # hidden だけを指定したときは、完了・非表示のメールを見に行く。
        kinds = {"mail"}
    return kinds, include_hidden


def _normalize_fields(fields: Iterable[str] | None) -> tuple[str, ...]:
    if fields is None:
        return SEARCH_FIELDS
    tokens = {_text(value).strip().lower() for value in fields if _text(value).strip()}
    chosen = tuple(field for field in SEARCH_FIELDS if field in tokens)
    return chosen or SEARCH_FIELDS


def _normalize_sort(sort: Any) -> str:
    value = _text(sort).strip().lower()
    return value if value in SEARCH_SORTS else DEFAULT_SORT


@dataclass(frozen=True)
class _QueryTerm:
    text: str
    phrase: bool = False


@dataclass(frozen=True)
class _ParsedQuery:
    """画面の検索語を、OR のまとまりと除外語に分けたもの。"""

    groups: tuple[tuple[_QueryTerm, ...], ...]
    excluded: tuple[_QueryTerm, ...]

    @property
    def is_empty(self) -> bool:
        return not self.groups and not self.excluded

    @property
    def positive_terms(self) -> list[_QueryTerm]:
        return [term for group in self.groups for term in group]


def _normalize_query_text(text: str) -> str:
    """全角の空白・記号・英数字を、検索の区切りとして扱える形にそろえる。"""
    chars: list[str] = []
    for char in text:
        code = ord(char)
        if char == "\u3000":
            chars.append(" ")
        elif 0xFF01 <= code <= 0xFF5E:
            # 全角の英数字、空白、引用符、ハイフンなどを半角にする。
            chars.append(chr(code - 0xFEE0))
        elif char in "\u201c\u201d":
            chars.append('"')
        elif char in "\u2010\u2011\u2012\u2013\u2014\u2212":
            chars.append("-")
        else:
            chars.append(char)
    return "".join(chars)


def _scan_query(text: str) -> list[tuple[str, bool, bool]]:
    """空白と引用符で語に分ける。戻り値は (語, 引用句か, 除外語か)。"""
    tokens: list[tuple[str, bool, bool]] = []
    buf: list[str] = []
    in_quote = False
    quote_excluded = False

    def flush(phrase: bool) -> None:
        nonlocal buf, quote_excluded
        value = "".join(buf).strip()
        excluded = False
        if phrase:
            excluded = quote_excluded
        elif value.startswith("-") and len(value) > 1:
            excluded = True
            value = value[1:]
        buf = []
        quote_excluded = False
        if value:
            tokens.append((value, phrase, excluded))

    for char in _normalize_query_text(text):
        if char == '"':
            if in_quote:
                flush(True)
                in_quote = False
            else:
                if buf:
                    if "".join(buf) == "-":
                        buf = []
                        quote_excluded = True
                    else:
                        flush(False)
                else:
                    quote_excluded = False
                in_quote = True
        elif char.isspace() and not in_quote:
            flush(False)
        else:
            buf.append(char)
    if buf:
        flush(in_quote)
    return tokens


def _parse_query(text: str) -> _ParsedQuery:
    """空白を AND、OR をいずれか、-語 を除外として読む。

    除外は OR のまとまり全体に掛ける。たとえば
    `見積 OR 検収 -完了` は `(見積 OR 検収) AND NOT 完了` になる。
    """
    groups: list[list[_QueryTerm]] = [[]]
    excluded: list[_QueryTerm] = []
    for value, phrase, is_excluded in _scan_query(text):
        if not phrase and not is_excluded and value.casefold() == "or":
            if groups[-1]:
                groups.append([])
            continue
        term = _QueryTerm(value, phrase)
        if is_excluded:
            excluded.append(term)
        else:
            groups[-1].append(term)
    return _ParsedQuery(
        tuple(tuple(group) for group in groups if group),
        tuple(excluded),
    )


def _like_pattern(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _fts_quote(term: str) -> str:
    return '"' + term.replace('"', '""') + '"'


def _fts_match_query(parsed: _ParsedQuery) -> str | None:
    """入力をそのまま MATCH に渡さず、語ごとに引用符で囲む。"""
    if not parsed.groups:
        return None
    groups = []
    for group in parsed.groups:
        quoted = " AND ".join(_fts_quote(term.text) for term in group)
        groups.append("(" + quoted + ")")
    return " OR ".join(groups)


def _empty_result(
    query: str,
    *,
    mode: str,
    state: str,
    kinds: set[str] | None = None,
    fields: tuple[str, ...] | None = None,
    include_hidden: bool = True,
    offset: int = 0,
    limit: int = DEFAULT_LIMIT,
    sort: str = DEFAULT_SORT,
) -> dict[str, Any]:
    return {
        "query": query,
        "mode": mode,
        "state": state,
        "sort": sort,
        "count": 0,
        "total": 0,
        "offset": offset,
        "limit": limit,
        "keys": [],
        "keys_truncated": False,
        "schema_version": SCHEMA_VERSION,
        "scopes": sorted(kinds or ()),
        "fields": list(fields or SEARCH_FIELDS),
        "include_hidden": include_hidden,
        "results": [],
    }


def _row_to_result(
    row: sqlite3.Row, terms: list[str], fields: tuple[str, ...]
) -> dict[str, Any]:
    values = {field: _text(row[field]) for field in SEARCH_FIELDS}
    matched = [
        field
        for field in fields
        if any(term.casefold() in values[field].casefold() for term in terms if term)
    ]
    subject = _text(row["subject"])
    return {
        "id": _text(row["id"]),
        "key": _text(row["search_key"]),
        "kind": _text(row["kind"]),
        "title": subject,
        "subject": subject,
        "excerpt": _text(row["excerpt"]),
        "sender": _text(row["sender"]),
        "folder": _text(row["folder"]),
        "category": _text(row["category"]),
        "ticket": _text(row["ticket"]),
        "due": _text(row["due"]),
        "at": _text(row["at"]),
        "hidden": bool(row["hidden"]),
        "unread": bool(row["unread"]),
        "message_count": _int(row["message_count"]),
        "matched": matched,
    }


def _like_term_condition(
    term: _QueryTerm,
    fields: tuple[str, ...],
    alias: str = "",
) -> tuple[str, list[Any]]:
    pattern = _like_pattern(term.text)
    prefix = f"{alias}." if alias else ""
    condition = "(" + " OR ".join(
        f"COALESCE({prefix}{field}, '') LIKE ? ESCAPE '\\'" for field in fields
    ) + ")"
    return condition, [pattern] * len(fields)


def _like_where(
    parsed: _ParsedQuery,
    fields: tuple[str, ...],
    kinds: set[str],
    include_hidden: bool,
) -> tuple[str, list[Any]]:
    conditions: list[str] = []
    params: list[Any] = []
    if parsed.groups:
        group_sql: list[str] = []
        for group in parsed.groups:
            group_conditions: list[str] = []
            group_params: list[Any] = []
            for term in group:
                condition, values = _like_term_condition(term, fields)
                group_conditions.append(condition)
                group_params.extend(values)
            group_sql.append("(" + " AND ".join(group_conditions) + ")")
            params.extend(group_params)
        conditions.append("(" + " OR ".join(group_sql) + ")")
    elif parsed.excluded:
        # 除外語だけの検索は、全件から除外する。
        conditions.append("1 = 1")
    else:
        conditions.append("1 = 0")
    for term in parsed.excluded:
        condition, values = _like_term_condition(term, fields)
        conditions.append("NOT " + condition)
        params.extend(values)
    kind_list = sorted(kinds)
    conditions.append("kind IN (" + ", ".join("?" for _ in kind_list) + ")")
    params.extend(kind_list)
    if not include_hidden:
        conditions.append("hidden = 0")
    return (" AND ".join(conditions) if conditions else "1 = 0"), params


def _like_total(conn: sqlite3.Connection, where: str, params: list[Any]) -> int:
    sql = f"SELECT COUNT(*) FROM search_document WHERE {where}"
    return _int(conn.execute(sql, params).fetchone()[0])


def _sort_order(sort: str, *, prefix: str = "", relevance: str = "") -> str:
    """並び順の SQL。空の日付は最後に置き、同順位は関連度で決める。"""
    tie = relevance or f"{prefix}updated_at DESC"
    if sort == "newest":
        return f"({prefix}at = '') ASC, {prefix}at DESC, {tie}"
    if sort == "due":
        return f"({prefix}due = '') ASC, {prefix}due ASC, {tie}"
    return tie


def _like_keys(
    conn: sqlite3.Connection, where: str, params: list[Any], sort: str
) -> list[str]:
    sql = (
        "SELECT search_key FROM search_document "
        f"WHERE {where} ORDER BY {_sort_order(sort)} LIMIT ?"
    )
    return [_text(row[0]) for row in conn.execute(sql, (*params, MAX_KEYS))]


def _like_rows(
    conn: sqlite3.Connection,
    where: str,
    params: list[Any],
    limit: int,
    offset: int,
    sort: str,
) -> list[sqlite3.Row]:
    sql = (
        "SELECT id, search_key, kind, subject, excerpt, sender, folder, category, "
        "ticket, due, at, hidden, unread, message_count FROM search_document "
        f"WHERE {where} ORDER BY {_sort_order(sort)} LIMIT ? OFFSET ?"
    )
    return list(conn.execute(sql, (*params, limit, offset)))


def _fts_where(
    match: str,
    kinds: set[str],
    include_hidden: bool,
    excluded: tuple[_QueryTerm, ...],
    fields: tuple[str, ...],
) -> tuple[str, list[Any]]:
    kind_list = sorted(kinds)
    conditions = ["search_fts MATCH ?", "d.kind IN (" + ", ".join("?" for _ in kind_list) + ")"]
    params: list[Any] = [match, *kind_list]
    for term in excluded:
        condition, values = _like_term_condition(term, fields, "d")
        conditions.append("NOT " + condition)
        params.extend(values)
    if not include_hidden:
        conditions.append("d.hidden = 0")
    return " AND ".join(conditions), params


def _fts_total(conn: sqlite3.Connection, where: str, params: list[Any]) -> int:
    sql = (
        "SELECT COUNT(*) FROM search_fts "
        "JOIN search_document AS d ON d.id = search_fts.id "
        f"WHERE {where}"
    )
    return _int(conn.execute(sql, params).fetchone()[0])


def _fts_keys(
    conn: sqlite3.Connection, where: str, params: list[Any], sort: str
) -> list[str]:
    order = _sort_order(
        sort, prefix="d.", relevance="bm25(search_fts) ASC, d.updated_at DESC"
    )
    sql = (
        "SELECT d.search_key FROM search_fts "
        "JOIN search_document AS d ON d.id = search_fts.id "
        f"WHERE {where} ORDER BY {order} LIMIT ?"
    )
    return [_text(row[0]) for row in conn.execute(sql, (*params, MAX_KEYS))]


def _fts_rows(
    conn: sqlite3.Connection,
    where: str,
    params: list[Any],
    limit: int,
    offset: int,
    sort: str,
) -> list[sqlite3.Row]:
    order = _sort_order(sort, prefix="d.", relevance="score ASC, d.updated_at DESC")
    sql = (
        "SELECT d.id, d.search_key, d.kind, d.subject, d.excerpt, d.sender, "
        "d.folder, d.category, d.ticket, d.due, d.at, d.hidden, d.unread, "
        "d.message_count, bm25(search_fts) AS score "
        "FROM search_fts JOIN search_document AS d ON d.id = search_fts.id "
        f"WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?"
    )
    return list(conn.execute(sql, (*params, limit, offset)))


def _ready_result(
    query: str,
    mode: str,
    kinds: set[str],
    selected: tuple[str, ...],
    include_hidden: bool,
    total: int,
    offset: int,
    limit: int,
    rows: list[sqlite3.Row],
    terms: list[str],
    keys: list[str],
    sort: str = DEFAULT_SORT,
) -> dict[str, Any]:
    return {
        "query": query,
        "mode": mode,
        "state": "ready",
        "sort": sort,
        "count": total,
        "total": total,
        "offset": offset,
        "limit": limit,
        "keys": keys,
        "keys_truncated": total > len(keys),
        "schema_version": SCHEMA_VERSION,
        "scopes": sorted(kinds),
        "fields": list(selected),
        "include_hidden": include_hidden,
        "results": [_row_to_result(row, terms, selected) for row in rows],
    }


def search(
    config: dict[str, Any],
    query: str,
    limit: int = DEFAULT_LIMIT,
    *,
    offset: int = 0,
    scopes: Iterable[str] | None = None,
    fields: Iterable[str] | None = None,
    sort: str = DEFAULT_SORT,
) -> dict[str, Any]:
    """索引を検索する。0件と索引・DB の失敗を分けて返す。"""
    text = _text(query)
    capped = _clamp_limit(limit)
    start = _clamp_offset(offset)
    kinds, include_hidden = _normalize_scopes(scopes)
    selected = _normalize_fields(fields)
    order = _normalize_sort(sort)
    try:
        conn = _connect(search_db_path(config))
    except (OSError, sqlite3.Error):
        return _empty_result(
            text,
            mode="like",
            state="error",
            kinds=kinds,
            fields=selected,
            include_hidden=include_hidden,
            offset=start,
            limit=capped,
            sort=order,
        )

    try:
        tokenizer = _ensure_schema(conn)
        mode = "fts5" if tokenizer is not None else "like"
        indexed = _int(
            conn.execute("SELECT COUNT(*) FROM search_document").fetchone()[0]
        )
        if indexed == 0:
            return _empty_result(
                text,
                mode=mode,
                state="empty",
                kinds=kinds,
                fields=selected,
                include_hidden=include_hidden,
                offset=start,
                limit=capped,
                sort=order,
            )
        parsed = _parse_query(text)
        positive = [term.text for term in parsed.positive_terms]
        if parsed.is_empty or not kinds:
            return _empty_result(
                text,
                mode="like",
                state="ready",
                kinds=kinds,
                fields=selected,
                include_hidden=include_hidden,
                offset=start,
                limit=capped,
                sort=order,
            )
        # trigram は3文字未満の語を索引できない。短い語が混ざる検索や、
        # 項目を絞った検索、除外語だけの検索は LIKE で補う。
        if (
            not parsed.groups
            or tokenizer != "trigram"
            or any(len(term.text) < 3 for term in parsed.positive_terms)
            or set(selected) != set(SEARCH_FIELDS)
        ):
            where, params = _like_where(parsed, selected, kinds, include_hidden)
            total = _like_total(conn, where, params)
            rows = _like_rows(conn, where, params, capped, start, order)
            keys = _like_keys(conn, where, params, order)
            return _ready_result(
                text,
                "like",
                kinds,
                selected,
                include_hidden,
                total,
                start,
                capped,
                rows,
                positive,
                keys,
                order,
            )
        match = _fts_match_query(parsed)
        if match is None:
            where, params = _like_where(parsed, selected, kinds, include_hidden)
            total = _like_total(conn, where, params)
            rows = _like_rows(conn, where, params, capped, start, order)
            keys = _like_keys(conn, where, params, order)
            return _ready_result(
                text,
                "like",
                kinds,
                selected,
                include_hidden,
                total,
                start,
                capped,
                rows,
                positive,
                keys,
                order,
            )
        where, params = _fts_where(
            match,
            kinds,
            include_hidden,
            parsed.excluded,
            selected,
        )
        total = _fts_total(conn, where, params)
        rows = _fts_rows(conn, where, params, capped, start, order)
        keys = _fts_keys(conn, where, params, order)
        return _ready_result(
            text,
            "fts5",
            kinds,
            selected,
            include_hidden,
            total,
            start,
            capped,
            rows,
            positive,
            keys,
            order,
        )
    except sqlite3.Error:
        return _empty_result(
            text,
            mode="like",
            state="error",
            kinds=kinds,
            fields=selected,
            include_hidden=include_hidden,
            offset=start,
            limit=capped,
            sort=order,
        )
    finally:
        conn.close()
