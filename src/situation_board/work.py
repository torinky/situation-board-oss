"""メールの表示範囲と独立して、選択した範囲の仕事を組み立てる。"""
from __future__ import annotations

import re
import secrets
import sqlite3
import threading
import time
from contextlib import closing
from datetime import datetime

from . import flag_sync, ticket_comment, ticket_share

from .classify import extract_ticket_refs, latest_body_text
from .categories import category_role
from .config import app_data_dir
from .ticket_source import browser_base, digest

URL = re.compile(r"https://[^\s<>\"']+/(?:-/)?issues/\d+(?!\d)", re.I)
NEXT = {"mine": "担当の仕事を進める", "review": "回答を確認する", "wait": "相手の回答を確認する",
        "watch": "経過を確認する", "done": "完了を確認しました"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS work_item(
    id INTEGER PRIMARY KEY, external_system TEXT, connection_id TEXT, external_id INTEGER,
    personal_key TEXT UNIQUE, next_action TEXT, check_at TEXT,
    CHECK ((external_system IS NULL AND connection_id IS NULL AND external_id IS NULL AND personal_key IS NOT NULL)
        OR (external_system IS NOT NULL AND connection_id IS NOT NULL AND external_id IS NOT NULL AND personal_key IS NULL)),
    UNIQUE(external_system,connection_id,external_id));
CREATE TABLE IF NOT EXISTS work_item_link(
    work_item_id INTEGER NOT NULL REFERENCES work_item(id), source_id TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('auto','manual','removed')),
    PRIMARY KEY(work_item_id,source_id));
CREATE TABLE IF NOT EXISTS work_share(
    source_id TEXT PRIMARY KEY, request_id TEXT UNIQUE NOT NULL, connection_id TEXT NOT NULL,
    project_id INTEGER NOT NULL, mode TEXT NOT NULL CHECK(mode IN ('self','handoff')),
    was_personal INTEGER NOT NULL, external_id INTEGER);
CREATE TABLE IF NOT EXISTS work_follow(
    job_key TEXT PRIMARY KEY, tracking TEXT NOT NULL CHECK(tracking IN ('watch','wait')),
    check_at TEXT, acknowledged TEXT);
CREATE TABLE IF NOT EXISTS work_flag(
    source_id TEXT PRIMARY KEY, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS work_comment(
    answer_key TEXT PRIMARY KEY, target_key TEXT NOT NULL, text_hash TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('unknown','posted')), receipt TEXT);
CREATE TABLE IF NOT EXISTS work_triage(
    source_id TEXT PRIMARY KEY, choice TEXT NOT NULL CHECK(choice IN ('later','ignored')));
"""


MARKED_REF = re.compile(r"[\[［]((?:REDMINE|GITLAB)-[1-9][0-9]{0,7})[\]］]", re.I)


def describe(thread):
    """元の1通を識別する。生のキーや照合用 URL は仕事層に保管しない。"""
    sources = []
    latest = thread.last_message
    answer = bool(latest and thread.rule_answered and not (
        latest.is_from_me or latest.auto_submitted or latest.forwarded or latest.notice_source
    ))
    parents = set()
    if answer:
        parents.update(filter(None, [latest.in_reply_to_hash, *latest.references_hashes]))
    for mail in thread.messages:
        key = digest("outlook", mail.store_id, mail.entry_id or mail.id)
        text = mail.subject + "\n" + latest_body_text(mail.body)
        refs = sorted(set(mail.ticket_refs or []) | set(extract_ticket_refs(text)))
        # すでに手動で結んだメールも、後から返信が届いたときに見失わない。
        parent = answer and mail is not latest and (
            mail.internet_message_id_hash in parents if parents else
            bool(mail.conversation_id and mail.conversation_id == latest.conversation_id)
        )
        # 引用を含む明示番号は関連候補に限る。自動照合用の refs には混ぜない。
        marked = MARKED_REF.findall(mail.subject + "\n" + (mail.body or ""))
        sources.append({"key": key, "flag": mail.task_flag, "due": mail.due_hint,
                        "marked": sorted({value.upper() for value in marked}),
                        "refs": refs, "latest": mail is latest, "at": mail.when,
                        "available": bool(mail.store_id and mail.entry_id),
                        "answer": answer and mail is latest, "reply_parent": parent,
                        **({"answer_hash": digest(mail.body)} if answer and mail is latest else {}),
                        "urls": sorted({digest(url) for url in URL.findall(text)}) if refs else []})
    return sources


def issue_url(feed, item):
    base = browser_base(feed)
    if not base:
        return ""
    number = item["number"]
    if feed["service"] == "gitlab":
        path = item["path"]
        if (not re.fullmatch(r"[\w./-]+", path) or set(path.split("/")) & {"", ".", ".."}):
            return ""
        return f"{base}/{path}/-/issues/{number}"
    return f"{base}/issues/{number}"


def resolve(source, by_number):
    """件名だけの GitLab 番号や、番号とリンク先の不一致では自動確定しない。"""
    refs = source["refs"]
    if len(refs) != 1:
        return None
    ref = refs[0]
    if ref.startswith("#"):
        return None
    candidates = by_number.get(ref, [])
    urls = source["urls"]
    if urls:
        candidates = [i for i in candidates if i["url"] and urls == [digest(i["url"])]]
    elif ref.startswith("GITLAB-"):
        return None
    return candidates[0] if len(candidates) == 1 else None


def _connect(config):
    root = app_data_dir(config)
    root.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root / "work.sqlite3", timeout=2)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    return db


def _feeds(feed):
    if not feed:
        return {}
    return feed["sources"] if "sources" in feed else {feed["service"]: feed}


def _provider(feed, service):
    if service is None and "sources" not in feed:
        return feed
    if not isinstance(service, str) or service not in _feeds(feed):
        raise ValueError("work_target")
    return _feeds(feed)[service]


def _link(db, feed, item, key, kind):
    feed = _provider(feed, item.get("service"))
    identity = feed["service"], feed["connection"], item["id"]
    db.execute("""INSERT INTO work_item(external_system,connection_id,external_id)
                  VALUES (?,?,?) ON CONFLICT DO NOTHING""", identity)
    row = db.execute("""SELECT id FROM work_item WHERE external_system=? AND connection_id=?
                        AND external_id=?""", identity).fetchone()
    sql = """INSERT INTO work_item_link(work_item_id,source_id,kind) VALUES (?,?,?)
             ON CONFLICT(work_item_id,source_id) DO """
    db.execute(sql + ("NOTHING" if kind == "auto" else "UPDATE SET kind=excluded.kind"),
               (row[0], key, kind))


def linked_sources(db, feed, item):
    feed = _provider(feed, item.get("service"))
    rows = db.execute("""SELECT l.source_id FROM work_item_link l JOIN work_item w
                         ON l.work_item_id=w.id WHERE w.external_system=? AND w.connection_id=?
                         AND w.external_id=? AND l.kind!='removed'""",
                      (feed["service"], feed["connection"], item["id"]))
    return {row[0] for row in rows}


def _external(feed):
    projects, items = [], {}
    if "sources" in feed:
        for source in feed["sources"].values():
            selected, rows = _external(source)
            projects.extend(selected)
            items.update(rows)
        return projects, items
    for snap in feed.get("projects", []):
        project = snap["project"]
        state = snap["status"]
        projects.append({"id": project["id"], "name": project["name"], "path": project.get("path"),
                         "service": feed["service"], "scope": feed.get("scope"),
                         "status": state, "as_of": snap.get("as_of"), "error": snap.get("error"),
                         "count": len(snap["items"]) if state != "unknown" else None})
        for raw in snap.get("items", []):
            item = {**raw, "service": feed["service"], "threads": [], "url": issue_url(feed, raw), "next": NEXT[raw["role"]],
                    "as_of": snap.get("as_of") if state == "stale" else None}
            if item["role"] == "mine" and item.get("attention") == "review":
                item["next"] = "確認依頼に対応して担当の仕事を進める"
            old = items.get(item["key"])
            if not old or (not item["as_of"], item["stamp"]) > (not old["as_of"], old["stamp"]):
                items[item["key"]] = item
    return projects, items


def _reply_target(sources, links, manual, items):
    """回答の確認先を表示時だけ補う。番号なしのメールに新しい関連を保存しない。"""
    answer = next((s for s in sources if s.get("answer")), None)
    if not answer:
        return None
    targets = set(links.get(answer["key"], []))
    if not targets:
        if answer["refs"] or answer["key"] in manual or answer["flag"] == "flagged":
            return None
        for src in sources:
            if src.get("reply_parent"):
                linked = links.get(src["key"], [])
                if src["refs"] and not linked:
                    return None
                targets.update(linked)
    if len(targets) != 1:
        return None
    key = targets.pop()
    if items[key].get("closed") is False and not items[key].get("as_of"):
        return key
    return None


def _pending(db):
    return {row[0]: {"id": row[1], "connection": row[2], "project_id": row[3], "mode": row[4]}
            for row in db.execute("""SELECT source_id,request_id,connection_id,project_id,mode
                                      FROM work_share WHERE external_id IS NULL""")}


def _matching(keys, pending):
    return next((k for k in keys if k in pending), None)


def _source(thread, db):
    latest = next((s for s in thread.get("task_flags", []) if s["latest"]), None)
    if not latest or latest.get("refs") or thread.get("ticket_refs"):
        raise ValueError("numbered")
    saved = {src["key"] for src in thread["task_flags"] if src.get("flag") == "flagged" or
             db.execute("SELECT 1 FROM work_item WHERE personal_key=?", (src["key"],)).fetchone()}
    if len(saved) > 1:
        raise ValueError("ambiguous")
    return saved.pop() if saved else latest["key"]


def _content_key(thread):
    return digest(thread.get("subject"), thread.get("excerpt"), thread.get("due"),
                  [s["key"] for s in thread["task_flags"] if s.get("latest")])


def _selected(feed, pid):
    for snap in feed.get("projects", []):
        if snap["project"]["id"] == pid and snap["status"] == "ok" and feed.get("connection"):
            return snap["project"]
    raise ValueError("project")


def _signal(item, answer_key=None):
    review = item["stamp"] if item["role"] == "review" else None
    if answer_key or review is not None or item.get("comment_key"):
        return digest("review", item["key"], answer_key, review, item.get("comment_key"))
    return None


def _track(db, item, action, payload):
    if not item or item["as_of"] or item.get("closed") is not False or item["role"] == "mine":
        raise ValueError("work_target")
    at = None
    if action == "follow":
        value = payload.get("check_at")
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d", value):
            raise ValueError("time")
        at = datetime.fromisoformat(value).isoformat(timespec="minutes")
    signal = payload.get("signal") if action == "ack" else _signal(item) if action == "follow" else None
    if action == "ack" and (not isinstance(signal, str) or not re.fullmatch("[0-9a-f]{64}", signal)):
        raise ValueError("signal")
    db.execute("""INSERT INTO work_follow VALUES (?,?,?,?)
                  ON CONFLICT(job_key) DO UPDATE SET tracking=excluded.tracking, check_at=excluded.check_at,
                  acknowledged=coalesce(excluded.acknowledged,work_follow.acknowledged)""",
               (item["key"], "wait" if at else "watch", at, signal))


def _confirm(db, feed, source, pending, item):
    if not item or item["as_of"] or item.get("closed") is not False or (
        pending["connection"] != feed.get("connection") or pending["project_id"] != item["project_id"]
        or item.get("owner_kind") != ("mine" if pending["mode"] == "self" else "other")
    ):
        raise ValueError("owner")
    # 既存の作業があれば統合する。なければ個人タスクの行と注釈をそのまま引き継ぐ。
    identity = feed["service"], feed["connection"], item["id"]
    original = db.execute("SELECT id,next_action,check_at FROM work_item WHERE personal_key=?", (source,)).fetchone()
    if original:
        current = db.execute("""SELECT id FROM work_item WHERE external_system=? AND connection_id=?
                                AND external_id=?""", identity).fetchone()
        if current:
            db.execute("""UPDATE work_item SET next_action=coalesce(next_action,?),check_at=coalesce(check_at,?)
                           WHERE id=?""", (original[1], original[2], current[0]))
            db.execute("DELETE FROM work_item WHERE id=?", (original[0],))
        else:
            db.execute("""UPDATE work_item SET personal_key=NULL,external_system=?,connection_id=?,external_id=?
                           WHERE id=?""", (*identity, original[0]))
    _link(db, feed, item, source, "manual")
    db.execute("UPDATE work_share SET external_id=? WHERE source_id=?", (item["id"], source))
    db.execute("DELETE FROM work_triage WHERE source_id=?", (source,))
    if pending["mode"] == "handoff":
        db.execute("INSERT OR IGNORE INTO work_follow VALUES (?,'watch',NULL,NULL)", (item["key"],))


def _undo_share(db, feed, old, source, replacement):
    original = _provider(feed, old.get("service"))
    row = db.execute("""SELECT was_personal FROM work_share
                       WHERE source_id=? AND connection_id=? AND external_id=?""",
                     (source, original["connection"], old["id"])).fetchone()
    if not row:
        return
    if replacement:
        target = _provider(feed, replacement.get("service"))
        db.execute("UPDATE work_share SET external_id=?, project_id=?, connection_id=? WHERE source_id=?",
                   (replacement["id"], replacement["project_id"], target["connection"], source))
    else:
        if row[0]:
            db.execute("INSERT OR IGNORE INTO work_item(personal_key) VALUES (?)", (source,))
        db.execute("DELETE FROM work_share WHERE source_id=?", (source,))


def _follow_view(job, following, answer_key=None):
    if job.get("closed") is not False or job["role"] == "mine":
        if answer_key and job["role"] == "mine":
            job.update(mail_reply=True, next="メールの回答を確認する")
        return
    tracking, at, acknowledged = following.get(job["key"], (None, None, None))
    signal = _signal(job, answer_key) if answer_key or job["role"] == "review" or tracking == "wait" else None
    if signal and signal != acknowledged:
        job.update(role="review", signal=signal, mail_reply=bool(answer_key),
                   next="メールの回答を確認する" if answer_key else "新しいコメントを確認する" if tracking == "wait" else NEXT["review"])
    elif tracking == "wait" and at:
        job.update(role="wait", check_at=at, next=datetime.fromisoformat(at).strftime("%m/%d %H:%M に進捗を確認する"))
    elif tracking:
        job.update(role="watch", next=NEXT["watch"])


class WorkBoard:
    def __init__(self):
        self.lock = threading.RLock()
        self.version = 0
        self.cached = None
        self.cache_key = None
        self.offers = {}
        self.comments = ticket_comment.CommentFlow(_connect)

    def propose(self, config, feed, threads, payload):
        feed = _provider(feed, payload.get("service"))
        # API と AI が応答するまで端末の DB や表示ロックを占有しない。
        thread = next((t for t in threads if t["id"] == payload.get("thread_id") and not t.get("hidden")), None)
        mode = payload.get("mode")
        if not thread or mode not in ("self", "handoff") or (mode == "handoff" and feed.get("scope") == "assigned"):
            raise ValueError("work_target")
        project = _selected(feed, payload.get("project_id"))
        with self.lock, closing(_connect(config)) as db:
            key = _source(thread, db)
            now = time.monotonic()
            self.offers = {k: v for k, v in self.offers.items() if v["expires"] > now and v["source"] != key}
            if len(self.offers) >= 24:
                self.offers.pop(next(iter(self.offers)))
            token = secrets.token_urlsafe(24)
            offer = {"source": key, "version": self.version, "expires": now + 600,
                     "pid": project["id"], "connection": feed["connection"], "mode": mode,
                     "revision": feed["revision"], "content": _content_key(thread)}
            self.offers[token] = offer
        ctx = ticket_share.project_data(config, feed, project)
        result = ticket_share.build_offer(config, feed, project, thread, mode, ctx)
        result["duplicates"] = [i["key"] for p in feed["projects"] for i in p.get("items", [])
                                if p["status"] == "ok" and i["title"] == thread.get("subject")]
        with self.lock:
            if self.version != offer["version"] or token not in self.offers:
                raise ValueError("stale")
            offer["url"] = result.pop("url")
        return {**result, "token": token}

    def _open(self, db, feed, thread, payload):
        feed = _provider(feed, payload.get("service"))
        offer = self.offers.pop(payload.get("token"), None)
        key = _source(thread, db)
        if not offer or offer["expires"] <= time.monotonic() or offer["version"] != self.version or (
            offer["connection"] != feed.get("connection") or offer["source"] != key
            or offer["revision"] != feed.get("revision") or offer["pid"] != payload.get("project_id")
            or offer["mode"] != payload.get("mode") or offer["content"] != _content_key(thread) or "url" not in offer
        ):
            raise ValueError("stale")
        _selected(feed, offer["pid"])
        for src in thread["task_flags"]:
            if db.execute("""SELECT 1 FROM work_item_link l JOIN work_item w ON w.id=l.work_item_id
                             WHERE l.source_id=? AND l.kind!='removed' AND w.connection_id=?""",
                          (src["key"], feed["connection"])).fetchone():
                raise ValueError("linked")
        db.execute("""INSERT INTO work_share VALUES (?,?,?,?,?,
                      EXISTS(SELECT 1 FROM work_item WHERE personal_key=?),NULL)""",
                   (key, secrets.token_hex(16), feed["connection"], offer["pid"], offer["mode"], key))
        return offer["url"]

    def comment_target(self, config, feed, threads, payload):
        thread = next((t for t in threads if t["id"] == payload.get("thread_id") and not t.get("hidden")), None)
        if not thread:
            raise ValueError("thread")
        with self.lock:
            _, items, manual, links, *_ = self.reconcile(config, feed, [thread])
            sources = thread.get("task_flags", [])
            answer = next((s for s in sources if s.get("answer") and s.get("latest")), None)
            key = _reply_target(sources, links, manual, items)
            if not answer or not key or key != payload.get("key"):
                raise ValueError("target")
            item = items[key]
            feed = _provider(feed, item["service"])
            with closing(_connect(config)) as db:
                for s in sources:
                    if not (s.get("reply_parent") or s is answer):
                        continue
                    if s["refs"] and (set(s["refs"]) != {item["ref"]} or links.get(s["key"]) != [key]):
                        raise ValueError("ambiguous")
                    targets = db.execute("""SELECT w.connection_id,w.external_id FROM work_item_link l
                                            JOIN work_item w ON w.id=l.work_item_id
                                            WHERE l.source_id=? AND l.kind!='removed'""", (s["key"],))
                    if any(pair != (feed["connection"], item["id"]) for pair in targets):
                        raise ValueError("ambiguous")
            return ticket_comment.target(config, feed, item, thread, answer, (self.version, feed["revision"]))

    def compare_reply(self, config, feed, threads, payload):
        thread = next((t for t in threads if t["id"] == payload.get("thread_id") and not t.get("hidden")), None)
        key = payload.get("key")
        if not thread or not key:
            raise ValueError("work_target")
        with self.lock:
            _, items, manual, links, *_ = self.reconcile(config, feed, [thread])
            if _reply_target(thread.get("task_flags", []), links, manual, items) != key:
                raise ValueError("work_target")
        selected = _provider(feed, items[key]["service"])
        result = ticket_share.compare_history(config, selected, items[key], thread)
        if result["complete"] and ticket_comment.allowed(config, selected, items[key]):
            try:
                target = self.comment_target(config, feed, threads, payload)
                result["version"] = target.version
                result["reply"] = target.reply
            except ValueError:
                result["blocked"] = True
        return result

    def change(self, config, feed, threads, payload):
        """紐づけと解除は現在見える仕事とメールに限る。過去の選択を自動復活させない。"""
        action = payload.get("action")
        _, items = _external(feed)
        item = items.get(payload.get("key"))
        if action in ("follow", "unfollow", "ack"):
            with self.lock, closing(_connect(config)) as db, db:
                if action == "ack":
                    dashboard = {"threads": []}
                    self.present(config, feed, {"threads": threads}, dashboard)
                    if not any(job["key"] == payload.get("key") and job.get("signal") == payload.get("signal")
                               and job["role"] == "review" for job in dashboard["work"]["items"]):
                        raise ValueError("stale")
                _track(db, item, action, payload)
                self.version += 1
                self.cached = None
            return
        thread = next((t for t in threads if t["id"] == payload.get("thread_id") and not t.get("hidden")), None)
        if not thread or action not in ("link", "unlink", "replace", "personal", "remove", "open",
                                        "confirm", "cancel", "later", "ignored", "restore"):
            raise ValueError("work_target")
        sources = thread.get("task_flags", [])
        keys = [s["key"] for s in sources if s["latest"] or action in ("unlink", "replace")]
        if action == "remove" and payload.get("key"):
            keys = [s["key"] for s in sources if "mail-" + s["key"] == payload["key"]]
        if not keys:
            raise ValueError("work_source")
        url = None
        with self.lock, closing(_connect(config)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            pending = _pending(db)
            current = _matching([s["key"] for s in sources], pending)
            if action in ("confirm", "cancel"):
                if current:
                    selected = next((s for s in _feeds(feed).values()
                                     if s.get("connection") == pending[current]["connection"]), {})
                    if action == "confirm" and (not item or item["service"] != selected.get("service")):
                        raise ValueError("work_target")
                    feed = selected
                if (not current or pending[current]["id"] != payload.get("pending_id")
                        or (pending[current]["connection"] != feed.get("connection")
                            and not (action == "cancel" and payload.get("local_only") is True))):
                    raise ValueError("work_target")
                if action == "cancel":
                    db.execute("DELETE FROM work_share WHERE source_id=?", (current,))
                else:
                    _confirm(db, feed, current, pending[current], item)
            elif current:
                raise ValueError("pending")
            elif action == "open":
                url = self._open(db, feed, thread, payload)
            elif action in ("later", "ignored"):
                db.execute("INSERT OR REPLACE INTO work_triage VALUES (?,?)", (keys[0], action))
            elif action == "restore":
                db.execute("DELETE FROM work_triage WHERE source_id=?", (keys[0],))
            elif action == "personal":
                db.execute("INSERT OR IGNORE INTO work_item(personal_key) VALUES (?)", (keys[0],))
                db.execute("DELETE FROM work_triage WHERE source_id=?", (keys[0],))
            elif action == "remove":
                db.execute("DELETE FROM work_item WHERE personal_key=?", (keys[0],))
            else:
                if not item or item["as_of"]:
                    raise ValueError("work_issue")
                if action in ("unlink", "replace"):
                    old = items.get(payload.get("previous_key")) if action == "replace" else item
                    if not old or old["as_of"] or (action == "replace" and old == item):
                        raise ValueError("work_target")
                    # 同じ会話のうち変更元に結ばれたメールだけを一括で変更する。
                    affected = linked_sources(db, feed, old).intersection(keys)
                    if not affected or (action == "replace" and linked_sources(db, feed, item).intersection(keys)):
                        raise ValueError("work_target")
                    for key in affected:
                        _link(db, feed, old, key, "removed")
                        _undo_share(db, feed, old, key, item if action == "replace" else None)
                        if action == "replace":
                            _link(db, feed, item, key, "manual")
                else:
                    _link(db, feed, item, keys[0], "manual")
                    db.execute("DELETE FROM work_triage WHERE source_id=?", (keys[0],))
            self.version += 1
            self.cached = None
        return url

    def reconcile(self, config, feed, threads):
        """取得・仕分けが変わったときだけ、確定済みの関連と自動照合を更新する。"""
        projects, items = _external(feed)
        by_number, by_id = {}, {}
        for item in items.values():
            by_id[(item["service"], item["id"])] = item
            if not item["as_of"]:
                by_number.setdefault(item["ref"], []).append(item)
        links, manual, confirmed = {}, set(), set()
        pending, following, choices, comments, flags = {}, {}, {}, {}, {}
        if items or (app_data_dir(config) / "work.sqlite3").exists():
            with closing(_connect(config)) as db, db:
                manual = {r[0] for r in db.execute("SELECT personal_key FROM work_item WHERE personal_key IS NOT NULL")}
                pending = _pending(db)
                following = {row[0]: row[1:] for row in db.execute("SELECT * FROM work_follow")}
                choices = dict(db.execute("SELECT * FROM work_triage"))
                flags = flag_sync.load(db)
                if items:
                    comments = {r[0]: r[1:] for r in db.execute("SELECT answer_key,target_key,status FROM work_comment")}
                    for thread in threads:
                        for src in thread.get("task_flags", []):
                            item = resolve(src, by_number)
                            if item and src["key"] not in pending and not thread.get("hidden"):
                                _link(db, feed, item, src["key"], "auto")
                    for key, gid, shared, service, connection in db.execute("""
                        SELECT l.source_id,w.external_id,s.source_id,w.external_system,w.connection_id FROM work_item_link l
                        JOIN work_item w ON w.id=l.work_item_id
                        LEFT JOIN work_share s ON s.source_id=l.source_id AND s.connection_id=w.connection_id
                                              AND s.external_id=w.external_id
                        WHERE w.connection_id IN (?,?) AND l.kind!='removed'
                    """, tuple(_feeds(feed).get(k, {}).get("connection") for k in ("redmine", "gitlab"))):
                        if (service, gid) in by_id and _feeds(feed)[service]["connection"] == connection:
                            links.setdefault(key, []).append(by_id[service, gid]["key"])
                            if shared:
                                confirmed.add(key)
        return projects, items, manual, links, pending, following, choices, confirmed, comments, flags

    def flag_changed(self, key, record):
        """フラグの版だけを進め、同じ取得断面の照合結果を引き継ぐ。呼び元で lock を保持する。"""
        self.version += 1
        if self.cached is not None:
            *rest, flags = self.cached
            self.cached = (*rest, {**flags, key: dict(record)})
            self.cache_key = (*self.cache_key[:-1], self.version)

    def present(self, config, feed, full, view):
        with self.lock:
            # メールが0件でも、期間切り替えのたびに空のリストを作って再照合しない。
            threads = full.get("threads") or ()
            key = (id(threads), feed.get("revision"), feed.get("connection"), self.version)
            if self.cached is None or key != self.cache_key:
                self.cached = self.reconcile(config, feed, threads)
                self.cache_key = key
                self._threads = threads  # 同じ表示断面のときだけ再利用する。
            projects, external, manual, links, pending, following, choices, confirmed, comments, flags = self.cached
            version = self.version
        items = {k: {**v, "threads": []} for k, v in external.items()}
        by_name = {}
        for p in projects:
            by_name.setdefault(p["name"], set()).add((p["service"], p["id"]))
        for job in items.values():
            if len(by_name.get(job["project"], ())) > 1:
                job["project"] += " (" + (job.get("path") or str(job["project_id"])) + ")"
        services = {s["connection"]: k for k, s in _feeds(feed).items() if s.get("connection")}
        active = {t["id"]: t for t in view.get("threads", [])}
        mapped, answers = {}, {}
        for t in threads:
            if t.get("hidden"):
                continue
            tid = t["id"]
            sources = t.get("task_flags", [])
            current = _matching([s["key"] for s in sources], pending)
            share = pending.get(current)
            state = None
            choice = next((choices.get(s["key"]) for s in sources if s["latest"]), None)
            if share:
                project = next((p for p in projects if p["id"] == share["project_id"] and p["status"] == "ok"
                                and p["service"] == services.get(share["connection"])), None)
                state = {"id": share["id"], "mode": share["mode"], "available": bool(project),
                         "service": services.get(share["connection"]),
                         "project_id": project["id"] if project else None, "project": project["name"] if project else None}
            if tid in active:
                active[tid]["pending_share"] = state
                active[tid]["related_refs"] = sorted({ref for src in sources for ref in
                    [*src.get("marked", []), *src.get("refs", [])] if ref.startswith(("GITLAB-", "REDMINE-"))})
                active[tid]["ref_origins"] = {
                    ref: ("latest" if any(s["latest"] and ref in s["refs"] for s in sources) else
                          "previous" if any(ref in s["refs"] for s in sources) else "quote")
                    for ref in active[tid]["related_refs"]
                }
                active[tid]["work_choice"] = None if state else choice
            target = _reply_target(sources, links, manual, items)
            if target:
                answer = next(s["key"] for s in sources if s.get("answer"))
                answers.setdefault(target, []).append((t.get("last_at") or "", answer))
            for src in sources:
                sk = src["key"]
                associated = [target] if target and src["latest"] else links.get(sk, [])
                deferred = choice == "later" and src["latest"] and not share
                saved = flags.get(sk, {})
                unresolved = saved.get("status") in flag_sync.PENDING
                if associated and (src["flag"] == "flagged" or saved.get("done") or unresolved):
                    # 1通を重複して数えない。複数の親があるものは独立した行に残す。
                    stamp = flag_sync.project(src, sources, saved)
                    parent_key = associated[0] if len(associated) == 1 else None
                    if not parent_key or items[parent_key].get("as_of"):
                        stamp["available"] = False
                    child = {"key": "mail-" + sk, "threads": [tid], "owner": "自分",
                             "parent_key": parent_key, "child": True,
                             "title": t.get("subject") or "—", "due": src.get("due"),
                             "role": "done" if stamp["done"] and not unresolved else "mine",
                             "next": "Outlook への反映を確認する" if unresolved else "フラグ付きメール",
                             "flag_sync": stamp}
                    if len(associated) == 1 and child["role"] != "done" and not unresolved:
                        items[associated[0]].setdefault("todos", []).append(child)
                    else:
                        items[child["key"]] = child
                if not associated and (src["flag"] in ("flagged", "completed") or sk in manual or sk == current
                                       or deferred or saved.get("done") or unresolved):
                    task_key = "mail-" + sk
                    items[task_key] = {
                        "key": task_key, "title": t.get("subject") or "—", "role": "later" if deferred else "mine",
                        "owner": "自分", "due": src.get("due") if src["flag"] == "flagged" else t.get("due"),
                        "due_source": "outlook" if src["flag"] == "flagged" else t.get("due_source"),
                        "next": "登録したチケットを確認する" if sk == current else
                                "内容を確認して仕分ける" if deferred else "内容を確認して対応する",
                        "threads": [], "manual": sk in manual, "pending_share": state if sk == current else None,
                    }
                    task = items[task_key]
                    if not deferred and not share:
                        stamp = flag_sync.project(src, sources, saved)
                        task["flag_sync"] = stamp
                        if stamp["done"] or (not unresolved and src["flag"] == "completed"):
                            task.update(role="done", due=None, next="完了しました")
                        elif unresolved:
                            task.update(due=stamp["desired"]["due"], due_source="manual")
                        if unresolved:
                            task["next"] = "Outlook への反映を確認する"
                    associated = [task_key]
                for k in associated:
                    if tid not in items[k]["threads"]:
                        items[k]["threads"].append(tid)
                    if sk == current or src["latest"] or unresolved or (
                            src["flag"] == "flagged" and src["due"] == t.get("due")):
                        keys = mapped.setdefault(tid, [])
                        if k not in keys:
                            keys.append(k)
            # 共有した個人タスクが会話の途中にあっても、同じ仕事を TODAY にもう一度出さない。
            if tid not in mapped and not share and not choice and any(s["key"] in confirmed for s in sources):
                related = {k for s in sources for k in links.get(s["key"], [])}
                if len(related) == 1 and not any(s["refs"] and not links.get(s["key"]) for s in sources):
                    mapped[tid] = list(related)
            if tid in active:
                active[tid]["work_keys"] = mapped.get(tid, [])
                active[tid]["mail_reply_key"] = target
                record = comments.get(digest("reply", answer)) if target and comments else None
                active[tid]["comment_status"] = (record[1] if record[0] == target else "other") if record else None
                active[tid].pop("comment_version", None)
                if target and not record:
                    item = items[target]
                    source = _provider(feed, item["service"])
                    latest = next((s for s in sources if s["latest"] and s.get("answer")), None)
                    try:
                        active[tid]["comment_version"] = ticket_comment.target(
                            config, source, item, t, latest, (version, source["revision"])).version
                    except ValueError:
                        pass  # 読み取りと履歴の比較は残す。投稿時は全紐づけを再照合する。
        for key in external:
            response = max(answers[key])[1] if key in answers else None
            _follow_view(items[key], following, response)
        # 表示範囲から外れた未解決の操作も、他のメールに振り替えず残す。
        for sk, saved in flags.items():
            if saved.get("status") in flag_sync.PENDING and "mail-" + sk not in items:
                items["mail-" + sk] = {
                    "key": "mail-" + sk, "title": "対象のメールを確認できません", "threads": [], "owner": "自分",
                    "role": "done" if saved.get("done") else "mine", "due": None,
                    "next": "メールの取得範囲と紐づけを確認する", "flag_sync": {**saved, "available": False}}
        candidates = []
        # メールの候補は表示期間内のみ。外部の仕事と明示した個人の仕事は期間に依存しない。
        for tid, t in active.items():
            if tid in mapped or t.get("work_choice") or not t.get("due") or category_role(view, t.get("category")) != "act":
                continue
            candidates.append({"key": "candidate-" + digest(tid), "title": t.get("subject") or "—",
                               "role": "candidate", "due": t["due"], "threads": [tid],
                               "due_source": t.get("due_source"), "due_basis": t.get("due_basis"),
                               "next": "期限を確認する"})
        ordered = sorted(items.values(), key=lambda i: (i.get("due") or "9999", i["title"], i["key"]))
        today = [i for i in ordered if i.get("due") and i["role"] in ("mine", "review")] + candidates
        today.sort(key=lambda i: (i["due"], i["role"] == "candidate", -i.get("priority", 0),
                                  -i.get("stamp", 0), i["title"], i["key"]))
        for item in ordered:
            item.pop("id", None)
            item.pop("stamp", None)
            item.pop("priority", None)
        view["work"] = {
            "service": feed.get("service"), "scope": feed.get("scope"), "projects": projects, "items": ordered,
            "flag_enabled": flag_sync.enabled(config), "pending_flags": sum(
                v.get("status") in flag_sync.PENDING for v in flags.values()),
            "today": [i["key"] for i in today], "candidates": candidates,
            "revision": f"{feed.get('revision', 0)}-{version}",
        }
        if feed:
            successful = [p for p in projects if p["status"] == "ok"]
            stale = [p for p in projects if p["status"] == "stale"]
            status = "go" if successful and len(successful) == len(projects) else "warn" if successful or stale else "nogo"
            for source in view.get("sources") or []:
                if source.get("name") == "ticket":
                    source.update(status=status, as_of=min((p["as_of"] for p in successful + stale), default=None),
                                  error_code=None if status == "go" else "ticket_partial")
