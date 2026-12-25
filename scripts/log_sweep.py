"""持ち帰りログを読み、issue の要処置を洗い出す。

実データを表示せず、件数、真偽値、理由コード、版数だけを抜き出す。
入力は持ち帰り zip か、展開したログのディレクトリ。
出力は標準出力、または `--out` で指定したファイルに書く。

使い方:
  python3 scripts/log_sweep.py <zip-or-dir> [--format json|markdown] [--out PATH]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

SCHEMA = 1
MAX_BYTES = 32 * 1024 * 1024
MAX_LINES = 200_000
CODE_RE = re.compile(r"^[a-z0-9_]{1,40}$")
VERSION_RE = re.compile(r"^\d+(?:\.\d+){0,3}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KNOWN_FILES = (
    "manifest.json",
    "events.jsonl",
    "airgap-history.jsonl",
    "lifecycle-history.jsonl",
    "airgap-latest.json",
    "airgap-setup.json",
    "outlook-diagnostics.jsonl",
    "last-run.json",
    "run-history.jsonl",
    "doctor-latest.json",
)


def _code(value: Any) -> str | None:
    text = str(value or "").strip()
    return text if CODE_RE.fullmatch(text) else None


def _version(value: Any) -> str | None:
    text = str(value or "").strip()
    return text if VERSION_RE.fullmatch(text) else None


def _date(value: Any) -> str | None:
    text = str(value or "").strip()[:10]
    return text if DATE_RE.fullmatch(text) else None


def _count(value: Any) -> int | None:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return None


def _flag(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _codes(value: Any) -> dict[str, int]:
    if not isinstance(value, dict):
        return {}
    out: dict[str, int] = {}
    for key, count in value.items():
        name = _code(key)
        number = _count(count)
        if name is not None and number is not None:
            out[name] = number
    return out


class _Reader:
    """zip かディレクトリから、決めたファイルだけを読む。"""

    def __init__(self, source: Path):
        self.source = source
        self.kind = "zip" if source.is_file() and source.suffix.lower() == ".zip" else "dir"
        self.notes: list[str] = []
        self._zip: zipfile.ZipFile | None = None
        self._names: dict[str, str] = {}
        if self.kind == "zip":
            try:
                self._zip = zipfile.ZipFile(source)
                for info in self._zip.infolist():
                    if info.is_dir():
                        continue
                    name = Path(info.filename).name
                    if name in KNOWN_FILES:
                        self._names.setdefault(name, info.filename)
            except (OSError, zipfile.BadZipFile) as exc:
                self.notes.append(f"zip_open_failed:{type(exc).__name__}")
        else:
            for name in KNOWN_FILES:
                if (source / name).is_file():
                    self._names[name] = name

    def close(self) -> None:
        if self._zip is not None:
            self._zip.close()

    def files(self) -> list[str]:
        return [name for name in KNOWN_FILES if name in self._names]

    def _bytes(self, name: str) -> bytes | None:
        member = self._names.get(name)
        if member is None:
            return None
        try:
            if self._zip is not None:
                info = self._zip.getinfo(member)
                if info.file_size > MAX_BYTES:
                    self.notes.append(f"too_large:{name}")
                    return None
                return self._zip.read(member)
            path = self.source / member
            if path.stat().st_size > MAX_BYTES:
                self.notes.append(f"too_large:{name}")
                return None
            return path.read_bytes()
        except (OSError, KeyError, zipfile.BadZipFile) as exc:
            self.notes.append(f"read_failed:{name}:{type(exc).__name__}")
            return None

    def jsonl(self, name: str) -> list[dict[str, Any]]:
        data = self._bytes(name)
        if data is None:
            return []
        rows: list[dict[str, Any]] = []
        bad = 0
        for line in data.decode("utf-8", errors="replace").splitlines():
            if len(rows) >= MAX_LINES:
                self.notes.append(f"truncated:{name}")
                break
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                bad += 1
                continue
            if isinstance(value, dict):
                rows.append(value)
        if bad:
            self.notes.append(f"bad_lines:{name}:{bad}")
        return rows

    def json(self, name: str) -> dict[str, Any]:
        data = self._bytes(name)
        if data is None:
            return {}
        try:
            value = json.loads(data.decode("utf-8", errors="replace"))
        except json.JSONDecodeError:
            self.notes.append(f"bad_json:{name}")
            return {}
        return value if isinstance(value, dict) else {}


def _last(rows: Iterable[dict[str, Any]], name: str) -> dict[str, Any]:
    found: dict[str, Any] | None = None
    for row in rows:
        if row.get("event") == name:
            found = row
    return found or {}


def _lifecycle_signals(rows: list[dict[str, Any]]) -> dict[str, Any]:
    exits = [row for row in rows if row.get("event") == "launcher_exit"]
    last = exits[-1] if exits else {}
    return {
        "exits": len(exits),
        "clean_runs": sum(1 for row in exits if row.get("cleanup_ok") is True),
        "leftover_runs": sum(
            1 for row in exits
            if row.get("cleanup_ok") is False or _code(row.get("result")) == "leftover"
        ),
        "orphan_replaced_runs": sum(
            1 for row in exits if row.get("orphan_replaced") is True
        ),
        "stale_instance_runs": sum(
            1 for row in rows if _code(row.get("reason")) == "stale_instance"
        ),
        "stop_failed_runs": sum(
            1 for row in rows if _code(row.get("reason")) == "stop_failed"
        ),
        "last": {
            "result": _code(last.get("result")),
            "reason": _code(last.get("reason")),
            "cleanup_ok": _flag(last.get("cleanup_ok")),
            "child_exited": _flag(last.get("child_exited")),
            "orphan_replaced": _flag(last.get("orphan_replaced")),
            "instance_present": _flag(last.get("instance_present")),
            "instance_lock_present": _flag(last.get("instance_lock_present")),
            "shutdown_request_present": _flag(last.get("shutdown_request_present")),
            "launcher_lock_present": _flag(last.get("launcher_lock_present")),
        }
        if last
        else None,
    }


def _restart_status(install: dict, version: str | None, lifecycle: list[dict]) -> str:
    """更新完了直前の起動記録を照合する。後日の手動起動では成功としない。"""
    if not version or install.get("reason") not in {"installed", "restart_failed", "restart_timeout"}:
        return "unknown"
    for row in reversed(lifecycle):
        if row.get("event") != "start":
            continue
        try:
            elapsed = datetime.fromisoformat(install["ts"]) - datetime.fromisoformat(row["ts"])
        except (KeyError, ValueError, TypeError):
            return "unknown"
        if elapsed.total_seconds() < 0:
            continue
        if elapsed.total_seconds() > 300 or row.get("to_version") not in (None, version):
            return "unknown"
        if row.get("result") == "fail":
            return "failed"
        if row.get("result") == "started":
            return "responding" if row.get("to_version") == version else "launch_only"
        return "unknown"
    return "unknown"


def _update_signals(events: list[dict], airgap: list[dict], lifecycle: list[dict]) -> dict[str, Any]:
    checks = [row for row in events if row.get("event") == "update_check"]
    applies = [row for row in events if row.get("event") == "update_apply"]
    notices = [row for row in events if row.get("event") == "update_notice"]
    check = checks[-1] if checks else {}
    apply = applies[-1] if applies else {}
    actions: dict[str, int] = {}
    for row in notices:
        action = _code(row.get("action"))
        if action:
            actions[action] = actions.get(action, 0) + 1
    install = _last(airgap, "airgap.update")
    details = install.get("details") if isinstance(install.get("details"), dict) else {}
    return {
        "restart": _restart_status(install, _version(details.get("to_version")), lifecycle),
        "check": {
            "runs": len(checks),
            "force": _flag(check.get("force")),
            "ok": _flag(check.get("ok")),
            "available": _flag(check.get("available")),
            "configured": _flag(check.get("configured")),
            "current": _version(check.get("current")),
            "latest": _version(check.get("latest")),
            "reason": _code(check.get("reason")),
            "duration_ms": _count(check.get("duration_ms")),
        }
        if check
        else None,
        "apply": {
            "attempts": len(applies),
            "ok": sum(1 for row in applies if row.get("ok") is True),
            "last_ok": _flag(apply.get("ok")),
            "last_error": _code(apply.get("error")),
            "last_version": _version(apply.get("version")),
            "trigger": _code(apply.get("trigger")),
        }
        if applies
        else None,
        "notice": actions or None,
        "installer": {
            "result": _code(install.get("result")),
            "reason": _code(install.get("reason")),
            "from_version": _version(details.get("from_version")),
            "to_version": _version(details.get("to_version")),
            "profile": _code(details.get("profile_selected") or install.get("profile")),
            "rollback_available": _flag(details.get("rollback_available")),
            "backup_created": _flag(details.get("backup_created")),
            "current_after": _version(details.get("current_after")),
        }
        if install
        else None,
    }


def _settings_signals(events: list[dict[str, Any]]) -> dict[str, Any]:
    opens = [row for row in events if row.get("event") == "settings_open"]
    saves = [row for row in events if row.get("event") == "settings"]
    about = [row for row in events if row.get("event") == "about"]
    sources: dict[str, int] = {}
    tabs: dict[str, int] = {}
    for row in opens:
        source = _code(row.get("source"))
        tab = _code(row.get("tab"))
        if source:
            sources[source] = sources.get(source, 0) + 1
        if tab:
            tabs[tab] = tabs.get(tab, 0) + 1
    links: dict[str, int] = {}
    for row in about:
        link = _code(row.get("link"))
        if link:
            links[link] = links.get(link, 0) + 1
    save = saves[-1] if saves else {}
    return {
        "open_sources": sources or None,
        "open_tabs": tabs or None,
        "first_run_opened": sources.get("first_run", 0) > 0,
        "about_links": links or None,
        "last_save": {
            "folder_mode": _code(save.get("folder_mode")),
            "folder_path_count": _count(save.get("folder_path_count")),
            "folder_setup_done": _flag(save.get("folder_setup_done")),
        }
        if save
        else None,
    }


def _archive_signals(diag: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [row for row in diag if row.get("event") == "archive_collect"]
    normal = [row for row in rows if not row.get("waiting")]
    waiting = [row for row in rows if row.get("waiting")]
    last = normal[-1] if normal else {}
    return {
        "runs": len(normal),
        "done_runs": sum(1 for row in normal if row.get("done") is True),
        "waiting_runs": len(waiting),
        "waiting_reason": _code(waiting[-1].get("reason")) if waiting else None,
        "last": {
            "ok": _flag(last.get("ok")),
            "done": _flag(last.get("done")),
            "stored": _count(last.get("stored")),
            "scanned": _count(last.get("scanned")),
            "folders": _count(last.get("folders")),
            "partial": _flag(last.get("partial")),
            "folder_index": _count(last.get("folder_index")),
            "item_offset": _count(last.get("item_offset")),
            "pending": _count(last.get("pending")),
            "total_folders": _count(last.get("total_folders")),
            "cycle": _count(last.get("cycle")),
            "duration_ms": _count(last.get("duration_ms")),
            "error": _code(last.get("error")),
        }
        if last
        else None,
    }


def _mail_signals(airgap: list[dict[str, Any]]) -> dict[str, Any]:
    row = _last(airgap, "airgap.mail")
    details = row.get("details") if isinstance(row.get("details"), dict) else {}
    audit = details.get("audit") if isinstance(details.get("audit"), dict) else {}
    collect = audit.get("collect") if isinstance(audit.get("collect"), dict) else {}
    totals = audit.get("totals") if isinstance(audit.get("totals"), dict) else {}
    flags = audit.get("folder_flags") if isinstance(audit.get("folder_flags"), dict) else {}
    if not row:
        return {}
    return {
        "result": _code(row.get("result")),
        "reason": _code(row.get("reason")),
        "source": _code(details.get("source")),
        "status": _code(details.get("status")),
        "item_count": _count(details.get("item_count")),
        "thread_count": _count(details.get("thread_count")),
        "folder_count": _count(details.get("folder_count")),
        "folder_mode": _code(audit.get("folder_mode")),
        "folder_selected_count": _count(audit.get("folder_selected_count")),
        "folder_setup_done": _flag(audit.get("folder_setup_done")),
        "collect": {
            key: _count(collect.get(key))
            for key in ("offset", "next_offset", "total_folders", "processed", "deferred")
            if key in collect
        }
        | {"partial": _flag(collect.get("partial"))},
        "totals": {
            key: _count(totals.get(key))
            for key in (
                "total",
                "kept",
                "scanned",
                "cap_hit",
                "missing_entry_id",
                "missing_conversation_id",
                "missing_body",
                "duplicates",
            )
            if key in totals
        },
        "time_capped": _count(flags.get("time_capped")),
        "cap_reasons": _codes(flags.get("cap_reasons")),
    }


def _thread_signals(diag: list[dict[str, Any]]) -> dict[str, Any]:
    hidden = _last(diag, "thread_hidden_summary")
    reply = _last(diag, "reply_link_summary")
    collect_error = _last(diag, "collect_error")
    progress = collect_error.get("progress") if isinstance(collect_error.get("progress"), dict) else {}
    last = progress.get("last") if isinstance(progress.get("last"), dict) else {}
    return {
        "hidden": {
            "count": _count(hidden.get("hidden")),
            "reason_codes": _codes(hidden.get("hidden_reason_codes")),
        }
        if hidden
        else None,
        "reply_links": {
            "links": _count(reply.get("links")),
            "conversation_id_match": _count(reply.get("conversation_id_match")),
            "parent_missing": _count(reply.get("parent_missing")),
            "parent_other_thread": _count(reply.get("parent_other_thread")),
        }
        if reply
        else None,
        "last_collect_error": {
            "code": _code(collect_error.get("code")),
            "timeout_seconds": _count(collect_error.get("timeout_seconds")),
            "stage": _code(last.get("stage")),
            "scanned": _count(last.get("scanned")),
            "elapsed_ms": _count(last.get("elapsed_ms")),
        }
        if collect_error
        else None,
    }


def _cpu_signals(events, diag, last_run):
    """最終セッションの観測区間と取得ごとの CPU 時間を分ける。欠測はゼロにしない。"""
    # run_finished は処理ごとの別セッション。最後のサーバーの記録だけを基準にする。
    session = next((row.get("session") for row in reversed(events)
                    if row.get("event") in {"cpu_sample", "refresh_start", "browser"}
                    and row.get("session")), None)
    samples = [row for row in events if row.get("event") == "cpu_sample"
               and row.get("session") == session and session
               and type(row.get("elapsed_ms")) is int and row["elapsed_ms"] > 0
               and type(row.get("server_cpu_ms")) is int and row["server_cpu_ms"] >= 0]
    stages = last_run.get("stages")
    return {
        "samples": len(samples),
        "elapsed_ms": sum(row["elapsed_ms"] for row in samples) if samples else None,
        "server_cpu_ms": sum(row["server_cpu_ms"] for row in samples) if samples else None,
        "last_thread_cpu_ms": _count(stages.get("thread_cpu_ms")) if isinstance(stages, dict) else None,
        "last_worker_cpu_ms": {
            mode: _count(_last(diag, mode).get("worker_cpu_ms"))
            for mode in ("collect", "calendar", "archive_collect")
        },
    }


def _runtime_signals(
    events: list[dict[str, Any]],
    airgap: list[dict[str, Any]],
    latest: dict[str, Any],
    doctor: dict[str, Any],
    last_run: dict[str, Any],
) -> dict[str, Any]:
    startup = _last(airgap, "airgap.startup")
    window = _last(airgap, "airgap.window")
    ai = _last(airgap, "airgap.ai")
    browser = _last(events, "browser")
    client_errors = [row for row in events if row.get("event") == "client_error"]
    checks: dict[str, Any] = {}
    raw_checks = doctor.get("checks") if isinstance(doctor.get("checks"), dict) else {}
    for name, value in raw_checks.items():
        if not isinstance(value, dict):
            continue
        status = _code(value.get("status"))
        reason = _code(value.get("reason"))
        if status:
            checks[_code(name) or "unknown"] = {"status": status, "reason": reason}
    errors: list[dict[str, Any]] = []
    raw_errors = last_run.get("errors") if isinstance(last_run.get("errors"), list) else []
    for item in raw_errors:
        if isinstance(item, dict):
            errors.append({"stage": _code(item.get("stage")), "code": _code(item.get("code"))})
    counts = last_run.get("counts") if isinstance(last_run.get("counts"), dict) else {}
    ai_raw = last_run.get("ai") if isinstance(last_run.get("ai"), dict) else {}
    return {
        "motion": {key: _flag(browser.get(key)) for key in ("reduced_motion", "animations_enabled")},
        "app_version": _version(latest.get("app_version") or startup.get("app_version")),
        "startup": {
            "result": _code(startup.get("result")),
            "reason": _code(startup.get("reason")),
            "second_instance": _flag((startup.get("details") or {}).get("second_instance")),
            "item_count": _count((startup.get("details") or {}).get("item_count")),
        }
        if startup
        else None,
        "window": {
            "mode": _code((window.get("details") or {}).get("mode")),
            "browser": _code((window.get("details") or {}).get("browser")),
            "reused_process": _flag((window.get("details") or {}).get("reused_process")),
        }
        if window
        else None,
        "ai": {
            "enabled": _flag((ai.get("details") or {}).get("enabled")),
            "status": _code((ai.get("details") or {}).get("status")),
            "fallback_reason": _code((ai.get("details") or {}).get("fallback_reason")),
        }
        if ai
        else None,
        "client_error_count": len(client_errors),
        "doctor": {
            "summary": _code(doctor.get("summary")),
            "checks": checks or None,
        }
        if doctor
        else None,
        "last_run": {
            "status": _code(last_run.get("status")),
            "as_of": _date(last_run.get("as_of")),
            "counts": {key: _count(value) for key, value in counts.items() if _count(value) is not None},
            "errors": errors,
            "ai_fallback_reasons": _codes(ai_raw.get("fallback_reasons")),
        }
        if last_run
        else None,
    }


def _candidates(signals: dict[str, Any]) -> list[dict[str, Any]]:
    """issue の候補を、証拠の型だけで作る。断定はしない。"""
    out: list[dict[str, Any]] = []

    def add(issue: str, action: str, why: str, evidence: Any) -> None:
        out.append({"issue": issue, "action": action, "why": why, "evidence": evidence})

    update = signals.get("update") or {}
    install = update.get("installer") or {}
    apply = update.get("apply") or {}
    if install:
        restart = update.get("restart")
        if install.get("result") == "ok" and restart != "responding":
            add("120", "verify", "版の切り替え後に新版の応答を確認できない", {
                "restart": restart, "installer": install,
            })
        elif (install.get("result") == "ok" and apply.get("last_ok") is True
              and apply.get("last_version") == install.get("to_version")):
            add("120", "close-candidate", "画面から更新を開始し、インストーラが成功した", {
                "apply": apply,
                "installer": install,
            })
        elif install.get("result") == "fail":
            add("120", "verify", "画面からの更新は開始したが、インストーラが失敗した", {
                "apply": apply,
                "installer": install,
            })
            add("new", "new-issue-candidate", "更新の失敗理由を再現手順つきで起票する", install)
        if install.get("rollback_available") is True and install.get("result") == "fail":
            add("124", "verify", "失敗時に戻せる版が残っている", install)
    if update.get("notice"):
        add("123", "verify", "更新の知らせの操作が記録された", update.get("notice"))
    lifecycle = signals.get("lifecycle") or {}
    if lifecycle.get("exits"):
        last_exit = lifecycle.get("last") or {}
        if lifecycle.get("leftover_runs") or last_exit.get("cleanup_ok") is False:
            add("153", "verify", "終了時の後始末に残った子プロセスまたはファイルがある", {
                "last": last_exit,
                "leftover_runs": lifecycle.get("leftover_runs"),
            })
        elif lifecycle.get("stale_instance_runs"):
            add("153", "verify", "古いインスタンスの記録があり、終了時の後始末の確認が必要", {
                "stale_instance_runs": lifecycle.get("stale_instance_runs"),
                "last": last_exit,
            })
        elif lifecycle.get("clean_runs") and last_exit.get("cleanup_ok") is True:
            add("153", "close-candidate", "ランチャー終了時に残った子プロセスとファイルがない", last_exit)
    settings = signals.get("settings") or {}
    if settings.get("first_run_opened"):
        add("111", "verify", "初回起動でフォルダ設定が開いた", {
            "sources": settings.get("open_sources"),
            "last_save": settings.get("last_save"),
        })
        if (settings.get("last_save") or {}).get("folder_setup_done") is True:
            add("111", "close-candidate", "初回案内の後にフォルダ設定を保存した", settings.get("last_save"))
    if settings.get("about_links"):
        add("126", "verify", "公開情報のリンクを開いた", settings.get("about_links"))
    archive = signals.get("archive") or {}
    if archive.get("done_runs", 0) > 0:
        add("110", "close-candidate", "検索用の保管が1周完了した", archive.get("last"))
    elif archive.get("waiting_runs", 0) > 0:
        add("110", "verify", "フォルダ設定待ちで保管が止まっていた", archive)
    mail = signals.get("mail") or {}
    if mail.get("result") == "fail" or mail.get("reason"):
        add("109", "verify", "メール取得の理由コードが記録された", {
            "reason": mail.get("reason"),
            "collect": mail.get("collect"),
            "time_capped": mail.get("time_capped"),
        })
    if mail.get("time_capped", 0):
        add("109", "verify", "取得中に時間切れのフォルダがあった", {
            "time_capped": mail.get("time_capped"),
            "cap_reasons": mail.get("cap_reasons"),
        })
    threads = signals.get("threads") or {}
    if (threads.get("hidden") or {}).get("reason_codes"):
        add("103", "verify", "非表示の理由コードが記録された", threads.get("hidden"))
    if (threads.get("reply_links") or {}).get("links"):
        add("75", "verify", "返信ヘッダの突合結果が記録された", threads.get("reply_links"))
    if threads.get("last_collect_error"):
        add("new", "new-issue-candidate", "取得エラーの再発を起票または追記する", {
            "error": threads.get("last_collect_error")
        })
    runtime = signals.get("runtime") or {}
    if runtime.get("client_error_count"):
        add("new", "new-issue-candidate", "画面の未捕捉例外を起票する", {
            "count": runtime.get("client_error_count")
        })
    doctor = runtime.get("doctor") or {}
    for name, value in (doctor.get("checks") or {}).items():
        if value.get("status") in {"nogo", "warn"}:
            add("new", "new-issue-candidate", f"環境確認 {name} が {value.get('status')}", value)
    return out


def build_digest(source: Path) -> dict[str, Any]:
    reader = _Reader(source)
    try:
        events = reader.jsonl("events.jsonl")
        airgap = reader.jsonl("airgap-history.jsonl")
        diag = reader.jsonl("outlook-diagnostics.jsonl")
        latest = reader.json("airgap-latest.json")
        doctor = reader.json("doctor-latest.json")
        last_run = reader.json("last-run.json")
        install_state = reader.json("airgap-setup.json")
        manifest = reader.json("manifest.json")
        lifecycle = reader.jsonl("lifecycle-history.jsonl")
        if not latest and install_state:
            latest = install_state
        signals = {
            "update": _update_signals(events, airgap, lifecycle),
            "lifecycle": _lifecycle_signals(lifecycle),
            "settings": _settings_signals(events),
            "archive": _archive_signals(diag),
            "cpu": _cpu_signals(events, diag, last_run),
            "mail": _mail_signals(airgap),
            "threads": _thread_signals(diag),
            "runtime": _runtime_signals(events, airgap, latest, doctor, last_run),
        }
        return {
            "schema": SCHEMA,
            "source": {
                "kind": reader.kind,
                "name": source.name,
                "files": reader.files(),
                "manifest_version": _version(manifest.get("version")),
                "created_at": _date(manifest.get("created_at")),
            },
            "signals": signals,
            "candidates": _candidates(signals),
            "notes": reader.notes,
        }
    finally:
        reader.close()


def _markdown(digest: dict[str, Any]) -> str:
    source = digest["source"]
    lines = [
        "# 持ち帰りログのスイープ",
        "",
        f"- 入力: `{source['name']}` ({source['kind']})",
        f"- アプリ版: {source.get('manifest_version') or '-'}",
        f"- 読んだファイル: {', '.join(source['files']) or 'なし'}",
        "",
        "## 信号",
        "",
        "| 領域 | 観測 |",
        "|---|---|",
    ]
    for name, value in digest["signals"].items():
        if not value:
            lines.append(f"| {name} | なし |")
            continue
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        if len(text) > 500:
            text = text[:497] + "…"
        lines.append(f"| {name} | `{text}` |")
    lines.extend(["", "## issue の候補", "", "| issue | 判断 | 根拠 |", "|---|---|---|"])
    if not digest["candidates"]:
        lines.append("| - | 候補なし | ログに判断材料が足りない |")
    for item in digest["candidates"]:
        evidence = json.dumps(item["evidence"], ensure_ascii=False, separators=(",", ":"))
        label = f"#{item['issue']}" if str(item["issue"]).isdigit() else "新規"
        lines.append(f"| {label} | {item['action']} | {item['why']}: `{evidence[:300]}` |")
    if digest["notes"]:
        lines.extend(["", "## 読み飛ばし", ""])
        lines.extend(f"- {note}" for note in digest["notes"])
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="持ち帰りログから issue の要処置を洗い出す")
    parser.add_argument("source", help="持ち帰り zip か、展開したログのディレクトリ")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--out", help="出力ファイル。省略時は標準出力")
    args = parser.parse_args(argv)
    path = Path(args.source).expanduser()
    if not path.exists():
        print(f"見つかりません: {path}", file=sys.stderr)
        return 2
    digest = build_digest(path)
    if args.format == "json":
        text = json.dumps(digest, ensure_ascii=False, indent=2) + "\n"
    else:
        text = _markdown(digest)
    if args.out:
        out = Path(args.out).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"書きました: {out}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
