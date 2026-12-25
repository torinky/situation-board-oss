"""個人メール1通の期限・完了を管理する。COM は Outlook ワーカーだけが扱う。"""
from __future__ import annotations

from contextlib import closing
from datetime import date, datetime, timezone
import json
import re
import secrets
import sqlite3

from . import activity, mail_cache, sources
from .config import source_config
from .ticket_source import digest

PENDING = {"unknown", "conflict", "failed"}
REASONS = {"outlook_not_running", "access_denied", "item_not_found", "com_timeout", "com_error",
           "unsupported_platform", "unreachable", "reminder", "invalid", "bad_response", "cache"}
NONE = {"flag": "none", "due": None}


def can_read(config):
    cfg = source_config(config, "outlook")
    return cfg.get("enabled", True) is True and cfg.get("mode") != "dummy"


def enabled(config):
    return can_read(config) and source_config(config, "outlook").get("flag_sync") == "explicit"


def todo_view():
    """件名はこの応答だけに含める。メール取得・保存・検索の経路には載せない。"""
    try:
        code, output, _ = sources._run_worker({"mode": "todo_view"}, timeout=20)
        result = json.loads(output)
        if code or not isinstance(result, dict):
            raise ValueError()
        if result.get("status") == "failed":
            reason = result.get("reason")
            return {"status": "failed", "reason": reason if reason in REASONS else "com_error"}
        rows = result["items"]
        if (result["status"] != "ok" or not isinstance(rows, list) or type(result["count"]) is not int
                or len(rows) != result["count"]):
            raise ValueError()
        seen = set()
        for row in rows:
            if (not isinstance(row, dict) or set(row) != {"key", "kind", "title"}
                    or not re.fullmatch("[0-9a-f]{64}", row["key"]) or row["key"] in seen
                    or row["kind"] not in ("mail", "task", "other")
                    or row["title"] is not None and not isinstance(row["title"], str)):
                raise ValueError()
            seen.add(row["key"])
        return {"status": "ok", "items": rows, "count": len(rows)}
    except sources.SourceError as exc:
        return {"status": "failed", "reason": exc.code if exc.code in REASONS else "com_error"}
    except (TypeError, ValueError, OSError, KeyError):
        return {"status": "failed", "reason": "bad_response"}


def _day(value):
    return isinstance(value, str) and len(value) == 10 and date.fromisoformat(value).isoformat() == value and (
        1900 <= int(value[:4]) < 4500)


def valid(value):
    if not isinstance(value, dict) or set(value) != {"flag", "due"}:
        return False
    try:
        return value["flag"] in ("none", "flagged", "completed") and (
            value["due"] is None or value["flag"] == "flagged" and _day(value["due"]))
    except ValueError:
        return False


def run(payload):
    mode = payload["mode"]
    if mode not in ("probe", "read_task_flag", "set_task_flag"):
        raise ValueError("mode")
    try:
        rc, output, _ = sources._run_worker(payload, timeout=15)
        result = json.loads(output)
        if rc or not isinstance(result, dict):
            raise ValueError()
        if mode == "probe":
            if result.get("ok") is True:
                return {"status": "ok"}
            result = {"status": "failed", "reason": result.get("error")}
        status = result.get("status")
        if status not in ("ok", "unknown", "conflict", "failed"):
            raise ValueError()
        safe = {"status": status}
        if valid(result.get("actual")):
            safe["actual"] = result["actual"]
        elif status in {"ok", "conflict"}:
            raise ValueError()
        if status in ("failed", "unknown"):
            reason = result.get("reason")
            safe["reason"] = reason if reason in REASONS else "com_error"
        return safe
    except sources.SourceError as exc:
        reason = exc.code if exc.code in REASONS else "com_error"
    except (ValueError, TypeError, OSError):
        reason = "bad_response"
    status = "unknown" if mode == "set_task_flag" and reason != "unreachable" else "failed"
    return {"status": status, "reason": reason}


def load(db):
    return {k: json.loads(value) for k, value in db.execute("SELECT source_id,state FROM work_flag")}


def _write(db, key, record):
    record["rev"] = secrets.token_hex(12)
    db.execute("INSERT OR REPLACE INTO work_flag VALUES (?,?)", (key, json.dumps(record, separators=(",", ":"))))


def project(src, sources_in_thread, row):
    latest = [s["key"] for s in sources_in_thread if s["latest"]]
    actual = {"flag": src["flag"], "due": src.get("due") if src["flag"] == "flagged" else None}
    pending = row.get("status") in PENDING
    local_done = bool(row.get("done"))
    # 読み直すまでは応答消失前の確認値を残す。完了後の変更は取り消し時に比較する。
    confirmed = row.get("confirmed", actual) if pending or local_done else actual
    return {"status": row.get("status", "ok"), "reason": row.get("reason"), "confirmed": confirmed,
            "before": row.get("before") if local_done else None,
            "desired": row.get("desired") if pending else None, "done": local_done,
            "as_of": row.get("as_of") if pending else None, "external": actual,
            "version": digest(src["key"], latest, actual, row.get("rev")),
            "time": src.get("at"), "available": src.get("available", True) and len(latest) == 1}


def _intent(row, state, action, due):
    pending = state["status"] in PENDING
    confirmed = state["confirmed"]
    if action == "check":
        return
    if action == "discard":
        if not pending or state["status"] == "unknown" or not valid(confirmed):
            raise ValueError("pending")
        row.update(done=row.get("operation") == "undo" and confirmed == NONE, status="ok", reason=None)
        return
    if action == "retry":
        if state["status"] not in ("conflict", "failed") or not valid(confirmed) or confirmed["flag"] == "completed":
            raise ValueError("pending")
        return
    if pending or not valid(confirmed) or confirmed["flag"] == "completed":
        raise ValueError("unavailable")
    if action == "undo" and state["done"] and valid(row.get("before")):
        row.update(done=False, desired=row["before"])
    elif action == "complete" and not state["done"]:
        row.update(before=confirmed, desired=NONE, done=True)
    elif action == "set_due" and not state["done"] and _day(due):
        row.update(desired={"flag": "flagged", "due": due})
    else:
        raise ValueError("flag_action")
    row.update(operation=action, confirmed=confirmed)


def apply(board, config, feed, full, messages, payload, runner=run, *, observed=None):
    request, finish = _prepare(board, config, feed, full, messages, payload, observed)
    return finish(runner(request) if request else None)


def _complete_requests(requests):
    if len(requests) == 1:
        return [run(requests[0])]
    try:
        rc, output, _ = sources._run_worker({"mode": "complete_flags", "items": requests}, timeout=15+len(requests))
        results = json.loads(output)["results"]
        if rc or not isinstance(results, list) or len(results) != len(requests):
            raise ValueError()
        return [_completion_result(result) for result in results]
    except sources.SourceError as exc:
        reason = exc.code if exc.code in REASONS else "com_error"
    except (KeyError, ValueError, TypeError, OSError):
        reason = "bad_response"
    return [{"status": "failed" if reason == "unreachable" else "unknown", "reason": reason} for _ in requests]


def _completion_result(result):
    if isinstance(result, dict):
        status, actual = result.get("status"), result.get("actual")
        if status in ("ok", "conflict") and valid(actual):
            return {"status": status, "actual": actual}
        if status in ("unknown", "failed"):
            reason = result.get("reason")
            return {"status": status, "reason": reason if reason in REASONS else "com_error",
                    "actual": actual if valid(actual) else None}
    return {"status": "unknown", "reason": "bad_response"}


def complete_many(board, config, feed, full, messages, items, *, observed=None):
    """本人が個別に選んだ完了だけをまとめる。応答は同じ並びで、1通ずつ確定する。"""
    if (not isinstance(items, list) or not 1 <= len(items) <= 20
            or any(not isinstance(p, dict) or set(p) != {"key", "version"}
                   or not isinstance(p["key"], str) or not isinstance(p["version"], str) for p in items)
            or len({p["key"] for p in items}) != len(items)):
        raise ValueError("target")
    results = [{"status": "rejected"} for _ in items]
    pending = []
    for index, item in enumerate(items):
        try:
            request, finish = _prepare(board, config, feed, full, messages, {**item, "action": "complete"}, observed)
            pending.append((index, request, finish))
        except (ValueError, KeyError, TypeError):
            continue
        except (sqlite3.Error, OSError):
            results[index] = {"status": "unknown", "reason": "storage"}
    if pending:
        responses = _complete_requests([request for _, request, _ in pending])
        for (index, _, finish), response in zip(pending, responses, strict=True):
            try:
                results[index] = finish(response)
            except (sqlite3.Error, OSError, ValueError):
                results[index] = {"status": "unknown", "reason": "storage"}
    return results


def _prepare(board, config, feed, full, messages, payload, observed):
    """表示した仕事の版と元のメールを突き合わせ、送信前に希望を保存する。"""
    from .work import _connect
    action = payload["action"]
    if action not in ("check", "discard") and not enabled(config):
        raise ValueError("read_only")
    if set(payload) - {"key", "version", "action", "due", "days"}:
        raise ValueError("fields")
    key = payload["key"]
    if not isinstance(key, str) or not key.startswith("mail-"):
        raise ValueError("target")
    sk = key[5:]
    with board.lock:
        view = {"threads": []}
        board.present(config, feed, full, view)
        job = next((item for root in view["work"]["items"] for item in (root, *root.get("todos", []))
                    if item["key"] == key), None)
        state = job.get("flag_sync") if job and not job.get("pending_share") else None
        if not state or not state["available"] or state["version"] != payload.get("version"):
            raise ValueError("stale")
        matching = [m for m in messages if m.entry_id and m.store_id and digest("outlook", m.store_id, m.entry_id) == sk]
        targets = [(t,s) for t in full["threads"] if not t.get("hidden")
                   for s in t.get("task_flags", []) if s["key"] == sk]
        if len(matching) != 1 or len(targets) != 1:
            raise ValueError("identity")
        mail = matching[0]
        thread, src = targets[0]
        if mail.task_flag != src["flag"] or mail.due_hint != src.get("due"):
            raise ValueError("changed")
        with closing(_connect(config)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            targets = db.execute("""SELECT w.connection_id,w.external_id FROM work_item_link l
                                    JOIN work_item w ON l.work_item_id=w.id
                                    WHERE l.source_id=? AND l.kind!='removed'""", (sk,)).fetchall()
            # 単一の親と元の1通を照合できた場合だけ、枝からの明示操作を許す。
            if targets or job.get("child"):
                if len(targets) != 1 or digest(*targets[0]) != job.get("parent_key"):
                    raise ValueError("linked")
            saved = db.execute("SELECT state FROM work_flag WHERE source_id=?", (sk,)).fetchone()
            row = json.loads(saved[0]) if saved else {}
            if project(src, thread["task_flags"], row)["version"] != state["version"]:
                raise ValueError("changed")
            _intent(row, state, action, payload.get("due"))
            if action != "check":
                if action != "discard":
                    row.update(status="unknown", reason=None)
                    row.setdefault("as_of", full.get("as_of"))
                _write(db, sk, row)
        board.flag_changed(sk, row)
    if action == "discard":
        return None, lambda _: activity.flag_fields(row)
    check = action == "check"
    request = {"mode": "read_task_flag" if check else "set_task_flag", "entry_id": mail.entry_id, "store_id": mail.store_id}
    if not check:
        request.update(expected=row["confirmed"], desired=row["desired"])
    previous = row.get("confirmed")
    def finish(result):
        fields = _finish(board, config, sk, row, check, previous, result, mail, thread, src)
        if observed is not None and valid(result.get("actual")):
            observed[sk] = result["actual"]
        return fields
    return request, finish


def reconcile_observed(view, messages, observed):
    """取得後の分類中に Outlook で確認した内容だけを新しい断面にも適用する。"""
    if not observed:
        return
    for message in messages:
        if message.store_id and message.entry_id:
            value = observed.get(digest("outlook", message.store_id, message.entry_id))
            if value:
                message.task_flag, message.due_hint = value["flag"], value["due"]
    for thread in view.get("threads", []):
        for src in thread.get("task_flags", []):
            value = observed.get(src["key"])
            if value:
                src.update(value)
                if src["latest"]:
                    thread.update(due=value["due"], due_source="outlook" if value["due"] else None, due_basis=None)


def _finish(board, config, sk, row, check, previous, result, mail, thread, src):
    from .work import _connect
    actual = result.get("actual")
    pending = row.get("status") in PENDING
    if not valid(actual):
        actual = None
    if check and not pending and not actual:
        raise ValueError("read_failed")
    with board.lock, closing(_connect(config)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("SELECT state FROM work_flag WHERE source_id=?", (sk,)).fetchone()
        if (json.loads(current[0]).get("rev") if current else None) != row.get("rev"):
            raise ValueError("changed")
        if actual:
            mail.task_flag, mail.due_hint = actual["flag"], actual["due"]
            src.update(actual)
            if not row.get("done") or pending:
                row.update(confirmed=actual, as_of=datetime.now(timezone.utc).isoformat())
            if result["status"] in {"ok", "conflict"}:
                row.update(status="ok" if not pending or actual == row["desired"] else "conflict", reason=None)
            else:
                row.update(status="failed", reason=result.get("reason"))
            if src["latest"]:
                thread.update(due=actual["due"], due_source="outlook" if actual["due"] else None, due_basis=None)
            try:
                mail_cache.update_flag(config, mail)
            except OSError:
                # 操作を伴わない再読では、再送用の希望を作らない。
                if not pending:
                    raise
                row.update(status="unknown", reason="cache")
        else:
            row["status"] = "unknown" if check and row.get("status") == "unknown" else result["status"]
            row["reason"] = result.get("reason")
        _write(db, sk, row)
        board.flag_changed(sk, row)
    fields = activity.flag_fields(row)
    if actual and previous:
        fields["external_changed"] = actual != previous
        fields["due_changed"] = actual.get("due") != previous.get("due")
    return fields
