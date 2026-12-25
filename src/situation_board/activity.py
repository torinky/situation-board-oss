"""起動内の操作を結ぶ。入力値や例外文をそのまま出力しない。"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import threading
import time
from collections import Counter
from pathlib import Path

from . import __version__

_LOCK = threading.Lock()
_UI = frozenset(
    """
range range_error today_page today_detail schedule_detail panel_open panel_close
jobs job_detail lookup help help_page drawer_expand drawer_restore
project_list project_selection project_probe
search_reuse search_pending search_first search_conditions search_data search_archive
search_clear search_failure search_visibility flag_pending flag_failure popup_blocked form_open mail_detail
""".split()
)
_EVENTS = (
    frozenset(
        """
start stop snapshot refresh refresh_start summary settings integration_settings settings_apply settings_apply_failed
search search_ime flag probe flag_read todo_view ticket_check ticket_fetch work compare proposal comment
client_error lock_wait export
""".split()
    )
    | _UI
)
_ACTIONS = frozenset(
    """
set_due complete undo discard check retry probe projects self handoff personal link unlink replace
remove open confirm cancel later ignored restore ack follow unfollow draft review send
""".split()
)
_OUTCOMES = frozenset(
    """
ok error failed unknown conflict rejected unavailable denied posted other changed similar duplicate
draft review empty ready warn blocked stale partial disabled fallback skip loading
""".split()
)
_REASONS = frozenset(
    """
outlook_not_running access_denied item_not_found com_timeout com_error unsupported_platform unreachable
reminder invalid bad_response cache storage stale busy read_only identity pending linked changed
target fields read_failed unavailable flag_action auth forbidden timeout network response projects
work_target work_source work_locked work_storage ticket_disabled credentials not_found invalid_payload
""".split()
)
_FLAGS = frozenset("none no_date dated completed unknown".split())
_ENUMS = {
    "action": _ACTIONS,
    "status": _OUTCOMES,
    "reason": _REASONS,
    "brief_status": _OUTCOMES,
    "weekly_status": _OUTCOMES,
    "schedule_status": _OUTCOMES | {"go", "nogo"},
    "wanted": _FLAGS,
    "confirmed": _FLAGS,
    "before": _FLAGS,
    "service": {"off", "gitlab", "redmine", "both"},
    "scope": {"all", "mine", "review", "wait", "watch", "pending", "done", "later", "candidate"},
    "index_mode": {"like", "fts5"},
    "index_state": {"error", "ready", "empty"},
    "index": {"reuse", "unchanged", "full", "issues", "error"},
    "sort": {"relevance", "newest", "due"},
    "kind": {"state", "build"},
    "panel": {"brief", "week", "stats", "schedule", "other"},
}
_COUNTS = frozenset(
    """
duration_ms job_id wait_ms hits archive_total limit offset scope_count field_count updated deleted
unchanged indexed days page projects failed stale empty available items pending today matches duplicates
count changed added removed flagged completed no_date personal linked errors search_deferred permits threads candidates summaries_days
""".split()
)
_BOOL = frozenset(
    """
manual enabled ai_available ai partial semantic complete blocked done matches_wanted restored
due_changed selected_mail selected_issue visible composition_guard external_changed
""".split()
)


def _fields(fields, *, browser=False):
    safe = {}
    for name, value in fields.items():
        if browser and name not in {"page", "days", "count", "scope", "panel"}:
            continue
        if name in _COUNTS and type(value) is int and 0 <= value <= 100_000_000:
            safe[name] = value
        elif name in _BOOL and type(value) is bool:
            safe[name] = value
        elif name in _ENUMS and type(value) is str and value in _ENUMS[name]:
            safe[name] = value
    return safe


def flag_kind(value):
    if not isinstance(value, dict):
        return "unknown"
    if value.get("flag") == "flagged":
        return "dated" if value.get("due") else "no_date"
    return value.get("flag", "unknown")


def flag_fields(row):
    actual = row.get("confirmed")
    desired = row.get("desired")
    fields = dict(
        status=row.get("status"),
        reason=row.get("reason"),
        done=row.get("done"),
        wanted=flag_kind(desired),
        confirmed=flag_kind(actual),
        before=flag_kind(row.get("before")),
    )
    if actual and desired and row.get("status") in {"ok", "conflict"}:
        fields["matches_wanted"] = actual == desired
    return fields


def observe(owner, event, **fields):
    monitor = getattr(owner, "activity", None)
    if monitor is not None:
        monitor.record(event, **fields)


class Activity:
    def __init__(self, directory: Path):
        self.path = directory / "activity.jsonl"
        self.start = time.monotonic()
        self.session = secrets.token_hex(6)
        self.salt = secrets.token_bytes(16)
        self.seq = 0
        self.last = None
        self.record("start")

    def record(self, event, *, ref=None, **fields):
        if event not in _EVENTS:
            return
        try:
            from .logging_util import _append_jsonl

            clean = _fields(fields)
            if event == "flag" and isinstance(ref, str) and ref.startswith("mail-"):
                clean["ref"] = hashlib.sha256(self.salt + ref.encode()).hexdigest()[:16]
            with _LOCK:
                if event == "snapshot" and clean == self.last:
                    return
                self.seq += 1
                _append_jsonl(
                    self.path,
                    {
                        "version": __version__,
                        "session": self.session,
                        "seq": self.seq,
                        "elapsed_ms": int((time.monotonic() - self.start) * 1000),
                        "event": event,
                        **clean,
                    },
                )
                if event == "snapshot":
                    self.last = clean
        except (OSError, ValueError, TypeError, OverflowError):
            # 操作済みの外部更新は再試行しない。欠番は次の記録で分かる。
            return

    def client(self, payload):
        event = payload.get("name")
        if type(event) is not str or event not in _UI:
            return False
        self.record(event, **_fields(payload, browser=True))
        return True

    def read_flags(self, previous, current, *, loaded=True):
        if not loaded:
            self.record("flag_read", status="skip")
            return

        def values(view):
            return {
                s["key"]: (s.get("flag"), s.get("due"))
                for t in view.get("threads", [])
                for s in t.get("task_flags", [])
                if isinstance(s, dict) and s.get("key")
            }

        old, new = values(previous), values(current)
        self.record(
            "flag_read",
            status="failed"
            if any(
                s.get("status") == "nogo"
                for s in current.get("sources") or []
                if isinstance(s, dict) and s.get("name") == "mail"
            )
            else "ok",
            flagged=sum(f == "flagged" for f, _ in new.values()),
            completed=sum(f == "completed" for f, _ in new.values()),
            no_date=sum(f == "flagged" and not due for f, due in new.values()),
            changed=sum(old[k] != new[k] for k in old.keys() & new.keys()),
            added=len(new.keys() - old.keys()),
            removed=len(old.keys() - new.keys()),
        )

    def snapshot(self, view, days):
        work = view.get("work") or {}
        projects = work.get("projects") or []
        self.record(
            "snapshot",
            status="error" if view.get("work_error") else "ok",
            days=(view.get("scope") or {}).get("days", days),
            summaries_days=(view.get("scope") or {}).get("summaries_days"),
            threads=len(view.get("threads") or []),
            candidates=len(work.get("candidates") or []),
            brief_status=(view.get("brief") or {}).get("status"),
            weekly_status=(view.get("weekly") or {}).get("status"),
            schedule_status=(view.get("schedule") or {}).get("status"),
            service=work.get("service") or "off",
            projects=len(projects),
            failed=sum(p.get("status") == "unknown" for p in projects),
            stale=sum(p.get("status") == "stale" for p in projects),
            items=len(work.get("items") or []),
            personal=sum("flag_sync" in i for i in work.get("items") or []),
            linked=sum(bool(i.get("ref") and i.get("threads")) for i in work.get("items") or []),
            today=len(work.get("today") or []),
            pending=work.get("pending_flags"),
            enabled=work.get("flag_enabled"),
        )


def _restore(raw):
    if (
        not isinstance(raw, dict)
        or type(raw.get("event")) is not str
        or raw["event"] not in _EVENTS
    ):
        return None
    if (
        not re.fullmatch("[a-f0-9]{12}", str(raw.get("session", "")))
        or type(raw["session"]) is not str
    ):
        return None
    if not re.fullmatch(r"\d{1,3}\.\d{1,3}\.\d{1,4}", str(raw.get("version", ""))):
        return None
    if not all(type(raw.get(k)) is int and 0 <= raw[k] <= 10**13 for k in ("seq", "elapsed_ms")):
        return None
    row = {k: raw[k] for k in ("version", "session", "seq", "elapsed_ms", "event")}
    row.update(_fields(raw, browser=raw["event"] in _UI))
    if raw["event"] == "flag" and re.fullmatch("[a-f0-9]{16}", str(raw.get("ref", ""))):
        row["ref"] = str(raw["ref"])
    return row


def bundle(directory):
    """現行と1世代前を再検査する。欠落を0件扱いしない。"""
    rows, skipped = [], 0
    with _LOCK:
        parts = []
        for name in ("activity.jsonl.1", "activity.jsonl"):
            try:
                with (directory / name).open("rb") as f:
                    parts.append(f.read(2_000_000))
                    skipped += int(bool(f.read(1)))
            except FileNotFoundError:
                continue
            except OSError:
                skipped += 1
    for part in parts:
        for line in part.splitlines():
            try:
                item = _restore(json.loads(line))
            except (ValueError, RecursionError):
                item = None
            if item is None:
                skipped += 1
            else:
                rows.append(item)
    text = [
        "SituationBoard　起動ごとの動作記録",
        f"読めない記録や範囲外のデータ　{skipped} 件",
        "記録のない操作は未確認です。表示や外部の内容は実機で確認してください。",
    ]
    sessions = {}
    for row in rows:
        sessions.setdefault(row["session"], []).append(row)
    for session, items in reversed(sessions.items()):
        c = Counter(r["event"] for r in items)
        incomplete = items[0]["event"] != "start" or any(
            r["seq"] != i for i, r in enumerate(items, 1)
        )
        text += [
            "",
            f"{items[0]['version']}　起動 {session}　先頭や途中の欠落 {'あり' if incomplete else '検出なし'}",
            f"再取得完了 {c['refresh']}　手動成功 {sum(r['event'] == 'refresh' and r.get('manual') is True and r.get('status') == 'ok' for r in items)}",
            f"検索実行 {c['search']}　結果再利用 {c['search_reuse']}　実行中の共有 {c['search_pending']}　表示期間変更 {c['range']}",
            f"接続確認 {c['probe']}　期限操作 {c['flag']}　課題取得 {c['ticket_fetch']}　回答比較 {c['compare']}　コメント操作 {c['comment']}",
        ]
        for r in items:
            if r["event"] in {
                "flag",
                "flag_read",
                "probe",
                "range",
                "search_reuse",
                "search_data",
                "search_archive",
                "search_conditions",
                "search_pending",
                "search_first",
                "search_failure",
                "search_visibility",
                "search_clear",
                "ticket_check",
                "project_list",
                "project_selection",
                "project_probe",
                "integration_settings",
                "snapshot",
                "proposal",
                "summary",
                "search",
                "refresh",
                "comment",
                "compare",
                "ticket_fetch",
                "work",
            }:
                details = " ".join(
                    f"{k}={v}"
                    for k, v in r.items()
                    if k not in {"event", "seq", "version", "elapsed_ms", "session"}
                )
                text.append(f"  {r['seq']}  +{r['elapsed_ms']}ms  {r['event']}  {details}")
    return [
        (
            "activity.jsonl",
            b"".join((json.dumps(r, separators=(",", ":")) + "\n").encode() for r in rows),
        ),
        ("activity.txt", ("\r\n".join(text) + "\r\n").encode("utf-8-sig")),
    ]
