"""メールの更新と独立した、プロジェクト単位の読み取りと確定。"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone

from .config import app_data_dir, source_config
from .ticket_source import TicketError, TicketSource, digest, settings_view

HIDDEN = {"forbidden", "missing", "auth", "tls", "redirect", "identity", "project", "credential"}


def cache(config, service):
    if service not in ("redmine", "gitlab"):
        raise ValueError("ticket_service")
    directory = app_data_dir(config)
    directory.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(directory / (service + ".sqlite3"), timeout=3)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS ticket_snapshot(
            connection TEXT NOT NULL, project_id INTEGER NOT NULL,
            scope TEXT NOT NULL, last_success TEXT NOT NULL, last_full TEXT NOT NULL,
            project TEXT NOT NULL, PRIMARY KEY(connection,project_id));
        CREATE TABLE IF NOT EXISTS external_issue(
            connection TEXT NOT NULL, project_id INTEGER NOT NULL, external_id INTEGER NOT NULL,
            display_no INTEGER NOT NULL, item TEXT NOT NULL,
            PRIMARY KEY(connection,external_id), UNIQUE(connection,project_id,display_no));
    """)
    return db


def read(db, connection, pid, scope):
    row = db.execute("""SELECT last_success,last_full,project FROM ticket_snapshot
                        WHERE connection=? AND project_id=? AND scope=?""",
                     (connection, pid, scope)).fetchone()
    if not row:
        return {}
    items = [json.loads(record[0]) for record in db.execute(
        "SELECT item FROM external_issue WHERE connection=? AND project_id=?", (connection, pid))]
    return {"as_of": row[0], "full": row[1], "project": json.loads(row[2]), "items": items}


def remove(db, connection, pid):
    for table in ("external_issue", "ticket_snapshot"):
        db.execute(f"DELETE FROM {table} WHERE connection=? AND project_id=?", (connection, pid))


def replace(db, connection, pid, scope, snap):
    with db:
        remove(db, connection, pid)
        db.execute("INSERT INTO ticket_snapshot VALUES (?,?,?,?,?,?)",
                   (connection, pid, scope, snap["as_of"], snap["full"], json.dumps(snap["project"])))
        db.executemany("""INSERT INTO external_issue VALUES (?,?,?,?,?)
                          ON CONFLICT(connection,external_id) DO UPDATE SET
                          project_id=excluded.project_id, display_no=excluded.display_no, item=excluded.item""",
                       ((connection, pid, i["id"], i["number"], json.dumps(i)) for i in snap["items"]))


def failed(pid, code, old=None):
    previous = old if old and code not in HIDDEN else {}
    return {**previous, "status": "stale" if previous.get("as_of") else "unknown",
            "error": code, "project": previous.get("project") or {"id": pid, "name": str(pid)}}


def read_projects(config, source, now, publish, *, guard=lambda: None):
    if not source.connection:
        source.identify()
    guard()
    source.statuses()
    guard()
    ids = source.options["project_ids"]
    connection, scope = source.connection, source.options["scope"]
    with closing(cache(config, source.service)) as db:
        with db:
            for key, pid, saved_scope in db.execute("SELECT connection, project_id, scope FROM ticket_snapshot").fetchall():
                if key != connection or pid not in ids or saved_scope != scope:
                    remove(db, key, pid)
        for pid in ids:
            guard()
            old = read(db, connection, pid, scope)
            since = ""
            if old and now - datetime.fromisoformat(old["full"]) < timedelta(days=1):
                since = (datetime.fromisoformat(old["as_of"]) - timedelta(days=1)).isoformat()
            try:
                project, items = source.fetch(pid, old, since)
                snap = {"status": "ok", "as_of": now.isoformat(), "project": project, "items": items,
                        "full": old["full"] if since else now.isoformat()}
                guard()
                replace(db, connection, pid, scope, snap)
            except (TicketError, ValueError, KeyError, TypeError, OSError, AttributeError, sqlite3.Error) as exc:
                code = exc.code if isinstance(exc, TicketError) else "response"
                if code in {"auth", "cancelled"}:
                    raise
                if code in HIDDEN:
                    with db:
                        remove(db, connection, pid)
                snap = failed(pid, code, old)
            publish(connection, pid, snap)


class TicketFeed:
    """設定世代が古い応答は破棄する。ネットワーク待ちでは画面のロックを取らない。"""

    def __init__(self):
        self.activity = None
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.stop = threading.Event()
        self.thread = None
        self.config = None
        self.connection = ""
        self.results = {}
        self.parts = {}
        self.catalogs = {}
        self.catalog_revisions = {}
        self.service = "off"
        self.options = {}
        self.generation = 0
        self.revision = 0

    def configure(self, config, *, disabled=False, provider=None):
        data = settings_view(config)
        service = provider or data["service"]
        if disabled or service == "both" or data["service"] not in ("both", service):
            service = "off"
        options = data.get(service, {})
        with self.lock:
            if self.service == service and self.options == options and self.config is not None:
                # フラグや表示だけの保存で、全プロジェクトの取得を中断・再実行しない。
                if service == "off" or (app_data_dir(self.config) == app_data_dir(config)
                        and source_config(self.config, service) == source_config(config, service)):
                    self.config = config
                    return
            self.generation += 1
            self.config = config
            if service == self.service and {**self.options, "web_url": options.get("web_url")} == options:
                if self.options != options:
                    self.revision += 1  # 開いている課題や作成案を更新する。API の取得断面は維持する。
            elif service != self.service or options != self.options:
                self.connection = ""
                self._clear()
            self.service, self.options = service, options
            if service != "off" and options["project_ids"] and self.thread is None:
                self.thread = threading.Thread(target=self._run, name="ticket-feed", daemon=True)
                self.thread.start()
            self.wake.set()

    def _run(self):
        while not self.stop.is_set():
            self.wake.wait()
            self.wake.clear()
            if self.stop.is_set():
                return
            with self.lock:
                options, service, config, generation = self.options, self.service, self.config, self.generation
            if not options.get("project_ids"):
                continue
            started = time.monotonic()
            self.sync(config, service, options, generation)
            if self.activity is not None:
                with self.lock:
                    projects = list(self.results.values()) if generation == self.generation else []
                self.activity.record("ticket_fetch", service=service, projects=len(projects),
                                     available=sum(p["status"] == "ok" for p in projects),
                                     failed=sum(p["status"] == "unknown" for p in projects),
                                     stale=sum(p["status"] == "stale" for p in projects),
                                     items=sum(len(p.get("items", [])) for p in projects),
                                     duration_ms=int((time.monotonic() - started) * 1000))
            try:
                seconds = max(1, min(1440, int(options["interval_minutes"]))) * 60
            except (ValueError, TypeError):
                seconds = 900
            self.wake.wait(seconds)
            self.wake.set()

    def _publish(self, pid, snap):
        # as_of / full は確認時刻。内容が同じなら仕事の再照合も索引再構築もしない。
        old = self.results.get(pid, {})
        self.results[pid] = snap
        if snap["status"] != "ok":
            self.catalogs.pop(pid, None)
            self.catalog_revisions.pop(pid, None)
        if all(old.get(k) == snap.get(k) for k in ("status", "error", "project", "items")):
            return
        self.revision += 1
        fields = ("key", "ref", "title", "excerpt", "notes", "attachments", "owner", "project",
                  "role", "state", "due", "stamp")
        self.parts[pid] = digest(snap["status"], snap["project"],
                                 sorted(tuple(i.get(k) for k in fields) for i in snap.get("items", [])))

    def _clear(self):
        self.results = {}
        self.parts = {}
        self.catalogs = {}
        self.catalog_revisions = {}
        self.revision += 1

    def _catalog(self, source, guard):
        # 担当・確認依頼を全プロジェクト分先に公開する。検索用の行は仕事の版に含めない。
        for pid in source.options["project_ids"]:
            guard()
            snap = self.results.get(pid)
            if not snap or snap["status"] != "ok":
                continue
            try:
                items = source.catalog(snap["project"], guard)
                version = digest(items)
            except Exception as exc:
                if isinstance(exc, TicketError) and exc.code in {"auth", "cancelled"}:
                    raise
                items, version = None, None
            with self.lock:
                guard()
                if items is None:
                    self.catalogs.pop(pid, None)
                    self.catalog_revisions.pop(pid, None)
                elif self.catalog_revisions.get(pid) != version:
                    self.catalogs[pid] = items
                    self.catalog_revisions[pid] = version

    def sync(self, config, service, options, generation):
        def guard():
            if generation != self.generation or self.stop.is_set():
                raise TicketError("cancelled")

        def publish(connection, pid, snap):
            with self.lock:
                guard()
                self._publish(pid, snap)
        try:
            guard()
            source = TicketSource(config, service, options)
            source.identify()
            with self.lock:
                guard()
                if source.connection != self.connection:
                    self.connection = source.connection
                    self._clear()
            read_projects(config, source, datetime.now(timezone.utc), publish, guard=guard)
            self._catalog(source, guard)
        except Exception as exc:
            code = exc.code if isinstance(exc, TicketError) else "response"
            with self.lock:
                if generation != self.generation:
                    return
                if code in HIDDEN:
                    self.connection = ""
                    self._clear()
                for pid in options["project_ids"]:
                    self._publish(pid, failed(pid, code, self.results.get(pid)))
            if code in HIDDEN:
                # 認証失効後は同じ本人で再接続しても、再取得まで古い写しを復活させない。
                try:
                    with closing(cache(config, service)) as db, db:
                        db.execute("DELETE FROM ticket_snapshot")
                        db.execute("DELETE FROM external_issue")
                except (OSError, sqlite3.Error):
                    pass

    def snapshot(self):
        with self.lock:
            if self.service == "off":
                return {}
            return {"service": self.service, "connection": self.connection, "scope": self.options["scope"],
                    "base_url": self.options["base_url"], "web_url": self.options.get("web_url", ""),
                    "revision": self.revision,
                    "issue_revision": digest(self.service, self.connection, self.options["scope"],
                                             sorted(self.options["project_ids"]), self.parts,
                                             self.options.get("web_url"), self.catalog_revisions),
                    "catalogs": self.catalogs.copy(),
                    "catalog_partial": len(self.catalogs) != len(self.options["project_ids"]),
                    "projects": [self.results.get(pid, failed(pid, "loading"))
                                 for pid in self.options["project_ids"]]}

    def refresh(self):
        self.wake.set()

    def close(self, timeout):
        self.stop.set()
        self.wake.set()
        if self.thread:
            self.thread.join(timeout)


def combine(snapshots):
    """各サービスのスナップショットを保持し、画面更新と検索用の版だけ集約する。"""
    active = {s["service"]: s for s in snapshots if s}
    if len(active) < 2:
        return next(iter(active.values()), {})
    return {
        "service": "both", "sources": active,
        "projects": [p for feed in active.values() for p in feed["projects"]],
        "revision": digest([(k, v["connection"], v["revision"]) for k, v in active.items()]),
        "issue_revision": digest([v["issue_revision"] for v in active.values()]),
    }


class TicketFeeds:
    """取得間隔・失敗・接続の世代を独立させる。仕事一覧に渡す時点でのみ合流する。"""

    def __init__(self):
        self.readers = {k: TicketFeed() for k in ("redmine", "gitlab")}
        self.activity = None
        self.lock = threading.Lock()

    def configure(self, config, *, disabled=False):
        with self.lock:
            for service, reader in self.readers.items():
                reader.activity = self.activity
                reader.configure(config, provider=service, disabled=disabled)

    def refresh(self):
        for reader in self.readers.values():
            reader.wake.set()

    def snapshot(self):
        with self.lock:
            return combine(reader.snapshot() for reader in self.readers.values())

    def close(self, timeout):
        end = time.monotonic() + timeout
        for reader in self.readers.values():
            reader.stop.set()
            reader.wake.set()
        for reader in self.readers.values():
            reader.close(max(0, end - time.monotonic()))
