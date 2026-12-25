"""ローカル画面のサーバ。

127.0.0.1 だけで待ち受ける。外部への送信はしない。
更新は POST /api/refresh、環境確認は GET /api/doctor、
持ち帰りログは POST /api/logs/bundle。
"""

from __future__ import annotations

from . import activity, flag_sync, ticket_source, ticket_feed, work

import atexit
import hashlib
import hmac
import json
import sqlite3
import os
import random
import re
import secrets
import signal
import subprocess
import threading
import time
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from . import __version__, airgap_log, ai_tune, calendar_cache, change_baseline, config_defaults, digest_store, doctor, llm_gate, mail_archive, maintenance, outlook_diag, schedule, search as search_store, settings, tracker_identity, triage, update_check
from .browser import open_window
from .build import build_view, load_view, write_view
from .config import app_data_dir, is_windows, load_config, outlook_worker_command
from .llm import LLMClient
from .llm_tasks import load_classification_cache
from .models import MailLoadResult
from .instance import InstanceLock, clear_endpoint, wait_endpoint, write_endpoint
from .view_range import filter_view
from .logging_util import (
    EventLogger,
    RunRecorder,
    bundle_logs,
    complete_first_run,
    ensure_logs,
    first_run_info,
    get_logger,
    increment_usage,
    list_logs,
    logs_dir,
    save_doctor,
)


def _script_json(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def _can_apply_update() -> bool:
    """画面からの更新は Windows だけで扱う。"""
    return os.name == "nt"


# 更新処理はランチャーの Job Object の外で動かす。
# 古い版を止めたときにランチャーが Job を閉じても、更新処理と新しい画面が道連れにならない。
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def _classification_signature(config: dict[str, Any]) -> str:
    """スレッドの分類を変える設定だけを、比較用の文字列にする。"""
    workflow = config.get("workflow") if isinstance(config.get("workflow"), dict) else {}
    identity = config.get("identity") if isinstance(config.get("identity"), dict) else {}
    legacy_keys = {
        "internal_domain",
        "internal_domains",
        "customer_domains",
        "partner_domains",
    }
    identity = {key: value for key, value in identity.items() if key not in legacy_keys}
    categories = workflow.get("categories") if isinstance(workflow.get("categories"), list) else []
    return json.dumps(
        {"identity": identity, "categories": categories},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


REFRESH_STEPS: tuple[tuple[str, str], ...] = (
    ("load", "メール取得"),
    ("thread", "スレッド化"),
    ("classify", "AI分類・整理"),
    ("brief", "1日要約"),
    ("weekly", "週間要約"),
    ("split", "分割の要処置"),
    ("fallback", "表示の組み立て"),
)


def _refresh_steps() -> list[dict[str, str]]:
    return [
        {"id": step_id, "label": label, "status": "pending", "detail": ""}
        for step_id, label in REFRESH_STEPS
    ]


OPEN_MAIL_TIMEOUT_SECONDS = 20
AUDIT_TOTAL_KEYS = (
    "total",
    "restricted",
    "window_out",
    "scanned",
    "kept",
    "cap_hit",
    "non_mail",
    "sensitivity",
    "item_error",
    "missing_entry_id",
    "missing_conversation_id",
    "missing_body",
    "duplicates",
)
OPEN_MAIL_REASONS = (
    "unsupported_platform",
    "dummy_data",
    "bad_request",
    "worker_start",
    "worker_timeout",
    "worker_output",
    "outlook_not_running",
    "item_not_found",
    "store_mismatch",
    "display_denied",
    "com_error",
    "unknown",
)
OPEN_MAIL_MESSAGES = {
    "unsupported_platform": "この環境では Outlook を開けません。Windows のデスクトップで開いてください。",
    "dummy_data": "デモデータのメールは Outlook で開けません。実データの画面で開いてください。",
    "bad_request": "メールの指定が足りないため開けません。画面を更新して、もう一度開いてください。",
    "worker_start": "Outlook を開く処理を開始できませんでした。少し待って、もう一度開いてください。",
    "worker_timeout": "Outlook の応答が時間内に返りませんでした。Outlook の状態を確認して、もう一度開いてください。",
    "worker_output": "Outlook の応答を読めませんでした。もう一度開いてください。",
    "outlook_not_running": "Outlook を認識できませんでした。Outlook が起動しているか確認して、もう一度開いてください。",
    "item_not_found": "このメールが見つかりません。削除または移動された可能性があります。一覧を更新して、もう一度開いてください。",
    "store_mismatch": "このメールの保存場所が変わりました。一覧を更新して、もう一度開いてください。",
    "display_denied": "Outlook がこのメールの表示を許可しませんでした。Outlook のセキュリティ設定を確認して、もう一度開いてください。",
    "com_error": "Outlook とのやり取りでエラーが起きました。Outlook の状態を確認して、もう一度開いてください。",
    "unknown": "Outlook で開けませんでした。原因は分かりません。Outlook の状態を確認して、もう一度開いてください。",
}
OPEN_EVENT_MESSAGES = {
    "unsupported_platform": "この環境では Outlook を開けません。Windows のデスクトップで開いてください。",
    "dummy_data": "デモデータの予定は Outlook で開けません。実データの画面で開いてください。",
    "bad_request": "予定の指定が足りないため開けません。画面を更新して、もう一度開いてください。",
    "worker_start": "Outlook を開く処理を開始できませんでした。少し待って、もう一度予定を開いてください。",
    "worker_timeout": "Outlook の応答が時間内に返りませんでした。Outlook の状態を確認して、もう一度予定を開いてください。",
    "worker_output": "Outlook の応答を読めませんでした。もう一度予定を開いてください。",
    "outlook_not_running": "Outlook を認識できませんでした。Outlook が起動しているか確認して、もう一度予定を開いてください。",
    "item_not_found": "この予定が見つかりません。削除または移動された可能性があります。カレンダーを更新して、もう一度開いてください。",
    "store_mismatch": "この予定の保存場所が変わりました。カレンダーを更新して、もう一度開いてください。",
    "display_denied": "Outlook がこの予定の表示を許可しませんでした。Outlook のセキュリティ設定を確認して、もう一度開いてください。",
    "com_error": "Outlook とのやり取りでエラーが起きました。Outlook の状態を確認して、もう一度予定を開いてください。",
    "unknown": "Outlook で予定を開けませんでした。原因は分かりません。Outlook の状態を確認して、もう一度予定を開いてください。",
}
OPEN_EVENT_REASONS = OPEN_MAIL_REASONS
_WORKER_OPEN_MAIL_REASONS = frozenset(
    {"bad_request", "outlook_not_running", "item_not_found", "display_denied", "com_error"}
)
_OPEN_MAIL_STAGES = frozenset({"outlook", "item_resolve", "display"})
_OPEN_MAIL_MESSAGE_CLASSES = frozenset(
    {"note", "appointment", "meeting", "schedule", "report", "ndr", "recall", "task", "post", "other"}
)
_OPEN_MAIL_FOLDERS = frozenset({"inbox", "sent", "drafts", "outbox", "deleted", "other"})
_HRESULT_RE = re.compile(r"0x[0-9A-F]{8}")
_EXCEPTION_RE = re.compile(r"[A-Za-z_][\w.]{0,80}")


def _safe_int(value: Any, *, maximum: int = 600_000) -> int | None:
    try:
        return max(0, min(int(value), maximum))
    except (TypeError, ValueError):
        return None


def _safe_choice(value: Any, allowed: frozenset[str]) -> str | None:
    text = str(value or "")
    return text if text in allowed else None


def _safe_version(value: Any) -> str | None:
    """ログに残す版数を、数字と点だけに絞る。"""
    text = str(value or "").strip()
    parts = text.split(".")
    if not 1 <= len(parts) <= 4 or len(text) > 24:
        return None
    if not all(part.isascii() and part.isdigit() and part for part in parts):
        return None
    return text


SETTINGS_TABS = frozenset(
    {
        "prompt",
        "identity",
        "category",
        "connection",
        "effort",
        "workday",
        "ai",
        "log",
        "about",
        "update",
    }
)
UPDATE_REASONS = frozenset(update_check.REASON_TEXT) | {"check_failed"}
OS_ERROR_NAMES = frozenset(
    {
        "OSError",
        "PermissionError",
        "FileNotFoundError",
        "NotADirectoryError",
        "TimeoutError",
    }
)


def _safe_attempt(value: Any) -> dict[str, Any] | None:
    """ワーカーの試行を、記録してよい項目だけに絞る。"""
    if not isinstance(value, dict):
        return None
    stage = _safe_choice(value.get("stage"), _OPEN_MAIL_STAGES)
    if stage is None:
        return None
    attempt: dict[str, Any] = {
        "stage": stage,
        "has_store_id": bool(value.get("has_store_id")),
        "ok": bool(value.get("ok")),
        "recovered": bool(value.get("recovered")),
        "elapsed_ms": _safe_int(value.get("elapsed_ms")),
    }
    error = _safe_choice(value.get("error"), frozenset(OPEN_MAIL_REASONS))
    if error:
        attempt["error"] = error
    hresult = str(value.get("com_hresult") or "")
    if _HRESULT_RE.fullmatch(hresult):
        attempt["com_hresult"] = hresult
    exception = str(value.get("exception") or "")
    if _EXCEPTION_RE.fullmatch(exception):
        attempt["exception"] = exception
    return attempt


def _run_open_mail_worker(payload: dict[str, Any]) -> tuple[dict[str, Any], int | None, int | None]:
    """open_mail ワーカーを起動し、安全な結果だけを返す。

    返り値は (結果, ワーカーの所要時間, タイムアウト秒)。
    標準出力が JSON でない、起動できない、時間切れ、のどれかを区別する。
    """
    started = time.perf_counter()
    try:
        proc = subprocess.run(
            outlook_worker_command(),
            input=json.dumps(payload, ensure_ascii=False),
            capture_output=True,
            text=True,
            timeout=OPEN_MAIL_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        elapsed = int((time.perf_counter() - started) * 1000)
        return {"ok": False, "error": "worker_timeout"}, elapsed, OPEN_MAIL_TIMEOUT_SECONDS
    except OSError as exc:
        elapsed = int((time.perf_counter() - started) * 1000)
        return {"ok": False, "error": "worker_start", "exception": type(exc).__name__}, elapsed, None
    except Exception as exc:  # noqa: BLE001
        elapsed = int((time.perf_counter() - started) * 1000)
        return {"ok": False, "error": "worker_start", "exception": type(exc).__name__}, elapsed, None
    elapsed = int((time.perf_counter() - started) * 1000)
    try:
        result = json.loads(proc.stdout or "{}")
    except (ValueError, json.JSONDecodeError):
        return {"ok": False, "error": "worker_output"}, elapsed, None
    if not isinstance(result, dict):
        return {"ok": False, "error": "worker_output"}, elapsed, None
    if not bool(result.get("ok")):
        code = _safe_choice(result.get("error"), _WORKER_OPEN_MAIL_REASONS) or "unknown"
        safe: dict[str, Any] = {"ok": False, "error": code}
        if code == "item_not_found" and result.get("subreason") == "deleted_or_moved":
            safe["subreason"] = "deleted_or_moved"
        message_class = _safe_choice(result.get("message_class"), _OPEN_MAIL_MESSAGE_CLASSES)
        if message_class:
            safe["message_class"] = message_class
        folder = _safe_choice(result.get("folder"), _OPEN_MAIL_FOLDERS)
        if folder:
            safe["folder"] = folder
        safe["attempts"] = result.get("attempts") if isinstance(result.get("attempts"), list) else []
        return safe, elapsed, None
    return {
        "ok": True,
        "recovered": bool(result.get("recovered")),
        "attempts": result.get("attempts") if isinstance(result.get("attempts"), list) else [],
        "message_class": _safe_choice(result.get("message_class"), _OPEN_MAIL_MESSAGE_CLASSES),
        "folder": _safe_choice(result.get("folder"), _OPEN_MAIL_FOLDERS),
    }, elapsed, None


def _log_open_mail(
    config: dict[str, Any],
    *,
    entry_id: str,
    store_id: str,
    result: dict[str, Any],
    attempts: list[dict[str, Any]],
    worker_elapsed_ms: int | None,
    timeout_seconds: int | None,
    event_name: str = "open_mail",
) -> None:
    """開く操作の結果を1件だけ記録する。ID はハッシュ、例外は種類だけにする。"""
    fields: dict[str, Any] = {
        "ok": bool(result.get("ok")),
        "attempt_count": len(attempts),
        "attempts": attempts,
        "has_entry_id": bool(entry_id),
        "has_store_id": bool(store_id),
        "entry_hash": None,
        "store_hash": None,
        "worker_elapsed_ms": worker_elapsed_ms,
    }
    try:
        salt = outlook_diag.get_salt(config)
        if entry_id:
            fields["entry_hash"] = outlook_diag.diag_hash(salt, entry_id)
        if store_id:
            fields["store_hash"] = outlook_diag.diag_hash(salt, store_id)
    except Exception:  # noqa: BLE001
        # ハッシュを作れなくても、操作は止めない。
        pass
    reason = _safe_choice(result.get("error"), frozenset(OPEN_MAIL_REASONS))
    if reason:
        fields["reason"] = reason
    exception = str(result.get("exception") or "")
    if _EXCEPTION_RE.fullmatch(exception):
        fields["exception"] = exception
    if result.get("recovered"):
        fields["recovered"] = True
    if result.get("subreason") == "deleted_or_moved":
        fields["subreason"] = "deleted_or_moved"
    message_class = _safe_choice(result.get("message_class"), _OPEN_MAIL_MESSAGE_CLASSES)
    if message_class:
        fields["message_class"] = message_class
    folder = _safe_choice(result.get("folder"), _OPEN_MAIL_FOLDERS)
    if folder:
        fields["folder"] = folder
    if timeout_seconds is not None:
        fields["timeout_seconds"] = timeout_seconds
    try:
        EventLogger(config).event(event_name, **fields)
    except OSError:
        pass


def _lock_stats() -> dict[str, int]:
    return {
        "state_waits": 0,
        "state_max_wait_ms": 0,
        "state_slow": 0,
        "build_waits": 0,
        "build_max_wait_ms": 0,
        "build_slow": 0,
    }


def organizer_wait(
    settings: dict[str, Any], *, backlog: bool, stagnant: int, summary_age: float
) -> float:
    """次の自動整理までの秒数。

    整理が進まないときは間隔を倍にする。失敗した分類で回数を重ねない。
    """
    if backlog:
        base = max(0, int(settings.get("interval") or 0))
        if stagnant <= 0:
            return base
        return min(1800, base * (2 ** min(stagnant, 6)))
    summary = max(0, int(settings.get("summary") or 0))
    # 長い取得中に要約の時刻を過ぎても、すぐ次の全取得を始めない。
    summary_wait = max(30, summary - int(summary_age))
    diff = float(settings.get("diff") or 0)
    return min(diff if diff > 0 else 30, summary_wait)


def _wait_with_cpu_samples(stop: threading.Event, events: EventLogger) -> None:
    """既存の終了待ちを使い、子プロセスを除いたサーバーの CPU 時間を測る。"""
    wall, cpu = time.monotonic_ns(), time.process_time_ns()
    while not stop.wait(60):
        now, used = time.monotonic_ns(), time.process_time_ns()
        try:
            events.event("cpu_sample", elapsed_ms=(now - wall) // 1_000_000,
                         server_cpu_ms=(used - cpu) // 1_000_000)
        except OSError:
            pass  # 記録できなくても終了要求を待ち続ける。
        wall, cpu = now, used


def _display_days(config: dict[str, Any]) -> int:
    app = config.get("app")
    cfg = app if isinstance(app, dict) else {}
    try:
        return max(1, min(90, int(cfg.get("display_days") or 7)))
    except (TypeError, ValueError):
        return 7


def _view_message_thread_keys(view: dict[str, Any] | None) -> dict[str, str]:
    """表示用の各メッセージ ID から、検索結果のスレッドキーを引く。"""
    mapping: dict[str, str] = {}
    if not isinstance(view, dict):
        return mapping
    threads = view.get("threads")
    for thread in threads if isinstance(threads, list) else []:
        if not isinstance(thread, dict):
            continue
        thread_id = str(thread.get("id") or "").strip()
        if not thread_id:
            continue
        key = "mail:" + thread_id
        messages = thread.get("messages")
        for message in messages if isinstance(messages, list) else []:
            if not isinstance(message, dict):
                continue
            message_id = str(message.get("id") or "").strip()
            if message_id:
                mapping[message_id] = key
    return mapping


def _record_airgap_view(config: dict[str, Any], view: dict[str, Any] | None) -> None:
    """画面の組み立て結果から、メールと AI の最後の状態を残す。"""
    if not isinstance(view, dict):
        return
    try:
        meta = view.get("meta") if isinstance(view.get("meta"), dict) else {}
        counts = view.get("counts") if isinstance(view.get("counts"), dict) else {}
        threads = view.get("threads") if isinstance(view.get("threads"), list) else []
        sources = view.get("sources") if isinstance(view.get("sources"), list) else []
        mail = next(
            (item for item in sources if isinstance(item, dict) and item.get("name") == "mail"),
            {},
        )
        status = str(mail.get("status") or "skip")
        result = "ok" if status == "go" else "fail" if status == "nogo" else "skip"
        reason = str(mail.get("error_code") or "").strip() or None
        thread_count = len(threads)
        message_counts: list[int] = []
        for thread in threads:
            if not isinstance(thread, dict):
                continue
            try:
                count = int(thread.get("message_count"))
            except (TypeError, ValueError):
                continue
            if count > 0:
                message_counts.append(count)
        item_count = sum(message_counts) if message_counts else thread_count
        details: dict[str, Any] = {
            "source": str(meta.get("source") or "unknown"),
            "status": status,
            "item_count": item_count,
            "message_count": item_count,
            "thread_count": thread_count,
            "folder_count": counts.get("folders"),
            "com_error": reason,
            "as_of": view.get("as_of"),
        }
        audit = mail.get("audit") if isinstance(mail.get("audit"), dict) else None
        if audit is not None:
            folders = audit.get("folders") if isinstance(audit.get("folders"), list) else []
            totals = audit.get("totals") if isinstance(audit.get("totals"), dict) else {}
            details["audit"] = {
                "window_days": audit.get("window_days"),
                "folder_count": len(folders),
                "totals": {
                    key: totals[key]
                    for key in AUDIT_TOTAL_KEYS
                    if key in totals
                },
            }
            collect = audit.get("collect")
            if isinstance(collect, dict):
                details["audit"]["collect"] = {
                    key: collect.get(key)
                    for key in (
                        "offset",
                        "next_offset",
                        "total_folders",
                        "processed",
                        "deferred",
                        "partial",
                    )
                    if key in collect
                }
            scope = audit.get("scope")
            if isinstance(scope, dict):
                details["audit"]["scope"] = {
                    key: scope.get(key)
                    for key in ("declared", "read", "unsupported")
                    if key in scope
                }
            cap_reasons: dict[str, int] = {}
            time_capped = 0
            for folder in folders:
                if not isinstance(folder, dict):
                    continue
                if folder.get("time_capped"):
                    time_capped += 1
                cap = str(folder.get("cap_reason") or "").strip()
                if cap:
                    cap_reasons[cap] = cap_reasons.get(cap, 0) + 1
            details["audit"]["folder_flags"] = {
                "time_capped": time_capped,
                "cap_reasons": cap_reasons,
            }
            sources_config = (
                config.get("sources") if isinstance(config.get("sources"), dict) else {}
            )
            outlook = (
                sources_config.get("outlook")
                if isinstance(sources_config.get("outlook"), dict)
                else {}
            )
            selected = outlook.get("folder_paths")
            selected_count = len(selected) if isinstance(selected, list) else 0
            details["audit"]["folder_mode"] = "selected" if selected_count else "all"
            details["audit"]["folder_selected_count"] = selected_count
            details["audit"]["folder_setup_done"] = bool(
                outlook.get("folder_setup_done", True)
            )
        airgap_log.record(
            config,
            "airgap.mail",
            result,
            reason,
            details,
        )
        metrics = meta.get("metrics") if isinstance(meta.get("metrics"), dict) else {}
        ai = metrics.get("ai") if isinstance(metrics.get("ai"), dict) else {}
        enabled = bool(ai.get("enabled"))
        calls = int(ai.get("calls") or 0)
        success = int(ai.get("success") or 0)
        failure = int(ai.get("failure") or 0)
        fallbacks = ai.get("fallback_reasons") if isinstance(ai.get("fallback_reasons"), list) else []
        fallback = str(fallbacks[0]) if fallbacks else None
        if not enabled:
            ai_result = "skip"
            ai_reason = "ai_disabled"
        elif failure and not success:
            ai_result = "fail"
            ai_reason = fallback or "endpoint_unreachable"
        elif failure or fallback:
            ai_result = "warn"
            ai_reason = fallback or "fallback_rule"
        elif calls or success:
            ai_result = "ok"
            ai_reason = None
        else:
            ai_result = "skip"
            ai_reason = None
        airgap_log.record(
            config,
            "airgap.ai",
            ai_result,
            ai_reason,
            {
                "enabled": enabled,
                "task": "build",
                "status": ai_result,
                "fallback_reason": fallback,
                "latency_ms": ai.get("latency_ms"),
                "calls": calls,
            },
        )
    except Exception:  # noqa: BLE001 - 記録で画面を止めない
        pass


class _SearchSource:
    """索引と重複除外用の対応だけを保持する。検索結果や本文のコピーは持たない。"""

    def __init__(self):
        self.lock = threading.Lock()
        self.version = None
        self.file_stamp = None
        self.issues = None
        self.issue_info = {}
        self.catalog_partial = False
        self.db_id = None
        self.message_threads: dict[str, str] = {}
        self.hidden: set[str] = set()

    def prepare(self, state: Any) -> dict:
        config = state.config
        path = app_data_dir(config) / "view.json"
        db = search_store.search_db_path(config)
        try:
            stat = path.stat()
            stamp = (stat.st_ino, stat.st_size, stat.st_mtime_ns)
        except FileNotFoundError:
            stamp = None
        current_db = (db, db.stat().st_ino) if db.is_file() else None
        feed = state.ticket_feed.snapshot() if hasattr(state, "ticket_feed") else {}
        issues = feed.get("issue_revision")
        reusable = bool(current_db and self.db_id == current_db)
        same_file = bool(stamp and stamp == self.file_stamp and reusable)
        if same_file and issues == self.issues:
            return {"index": "reuse", "updated": 0, "deleted": 0, "index_sync_ms": 0}
        if same_file:
            view, version = {}, self.version
        else:
            view = load_view(config) if stamp else None
            if view is None:
                # 期間で絞った画面を使うと表示外の検索結果まで消えてしまう。
                view = getattr(state, "view", None) or {}
                stamp = None
            version = view.get("search_revision") or search_store.revision(view)
        full = not reusable or self.version != version
        metrics = {"index": "unchanged", "updated": 0, "deleted": 0, "index_sync_ms": 0}
        if full or issues != self.issues:
            target = dict(view) if full else {"_issues_only": True}
            providers = list(feed["sources"].values()) if "sources" in feed else [feed]
            rows = {}
            for provider in providers:
                for catalog in provider.get("catalogs", {}).values():
                    for key, raw in catalog.items():
                        rows[key] = dict(raw, service=provider["service"], url=work.issue_url(provider, raw))
            rows.update(work._external(feed)[1])
            target["_issues"] = rows
            sync_started = time.perf_counter()
            synced = search_store.sync_index(config, target)
            sync_ms = int((time.perf_counter() - sync_started) * 1000)
            if synced.get("state") == "error":
                raise RuntimeError("search index sync failed")
            if full:
                self.message_threads = _view_message_thread_keys(view)
                self.hidden = {"mail:" + str(t["id"]) for t in view.get("threads") or []
                               if isinstance(t, dict) and t.get("id") and t.get("hidden")}
            metrics = {
                "index": "full" if full else "issues",
                "index_sync_ms": sync_ms,
                **{k: synced.get(k) for k in ("updated", "deleted", "unchanged", "indexed")},
            }
            self.issue_info = {"issue:" + key: {field: item.get(field) for field in
                               ("project", "service", "ref", "owner", "state", "closed", "url")}
                               for key, item in rows.items()}
            self.catalog_partial = any(p.get("catalog_partial") for p in providers)
            self.version, self.issues = version, issues
            self.db_id = (db, db.stat().st_ino)
        self.file_stamp = stamp
        return metrics


class ViewState:
    def __init__(
        self,
        config: dict[str, Any],
        *,
        force_dummy: bool = False,
        skip_ai: bool = False,
        progress: Callable[[str, str, str], None] | None = None,
    ):
        self.config = config
        self.force_dummy = force_dummy
        self.console_progress = progress
        self.display_days = _display_days(config)
        self.search_source = _SearchSource()
        self.ticket_feed = ticket_feed.TicketFeeds()
        self.todo_lock = threading.Lock()
        self.work_board = work.WorkBoard()
        self.lock = threading.RLock()
        # ビルドは数分かかる。画面の状態更新を待たせないため、別のロックで直列化する。
        self.build_lock = threading.Lock()
        self.flag_lock = threading.Lock()
        self.mail_lock = threading.RLock()
        self.build_flags = None
        # 累積は障害調査用に残し、画面には今回の実行ぶんだけを出す。
        self.lock_stats: dict[str, int] = _lock_stats()
        self.run_lock_stats: dict[str, int] = _lock_stats()
        self.view: dict[str, Any] = {}
        # 設定保存時に使う、最後に成功したメール断面。
        self.last_mail_result: MailLoadResult | None = None
        self.error: str | None = None
        self.last_run: dict[str, Any] | None = None
        self.events = EventLogger(config)
        self.activity = activity.Activity(self.events.dir)
        self.events.activity = self.activity
        self.events.session_id = self.activity.session
        self.ticket_feed.activity = self.activity
        self.tune_lock = threading.Lock()
        self.tune: dict[str, Any] = {
            "status": "idle",
            "auto": False,
            "steps": ai_tune.plan_steps(),
            "result": None,
            "error": None,
            "started_at": None,
        }
        self.refresh_lock = threading.Lock()
        self.refresh_seq = 0
        # 画面からの更新は、二重に起動しない。実行の受付だけを覚える。
        self.update_apply_lock = threading.Lock()
        self.update_apply_started_at: float | None = None
        self.refresh_job: dict[str, Any] = {
            "status": "idle",
            "job_id": 0,
            "reason": None,
            "manual": False,
            "steps": _refresh_steps(),
            "detail": "",
            "error": None,
            "started_at": None,
            "finished_at": None,
        }
        cached_view = load_view(config)
        # この起動中の比較基準は固定する。ビルドのたびに進めるとゲージが 0 になる。
        self.change_baseline: dict[str, Any] | None = change_baseline.load(config) or cached_view
        self.changes_seen = False
        self._manual_undo: dict[str, Any] | None = None
        self._triage_bulk_undo: dict[str, Any] | None = None
        self.ai_cache = load_classification_cache(cached_view, config)
        self.organize_stop = threading.Event()
        self.organize_thread: threading.Thread | None = None
        self.refresh_thread: threading.Thread | None = None
        self.organizer_progress: Callable[[str, str, str], None] | None = None
        self.last_summary_at = 0.0
        self.organize_wake = threading.Event()
        self.ticket_feed.configure(self.config, disabled=self.force_dummy)
        self.refresh(
            "startup",
            progress=progress,
            skip_ai=skip_ai,
            previous_view=cached_view,
        )

    @contextmanager
    def _state_lock(self, operation: str):
        """状態ロックの待ち時間を測る。遅い待ちは events に残す。"""
        started = time.monotonic()
        self.lock.acquire()
        waited = int((time.monotonic() - started) * 1000)
        for stats in (self.lock_stats, self.run_lock_stats):
            stats["state_waits"] += 1
            if waited > stats["state_max_wait_ms"]:
                stats["state_max_wait_ms"] = waited
        if waited >= 1000:
            for stats in (self.lock_stats, self.run_lock_stats):
                stats["state_slow"] += 1
            self.events.event("lock_wait", kind="state", operation=operation, wait_ms=waited)
        try:
            yield
        finally:
            self.lock.release()

    @contextmanager
    def _build_guard(self):
        """ビルド同士だけを直列化し、待ち時間を残す。"""
        started = time.monotonic()
        self.build_lock.acquire()
        waited = int((time.monotonic() - started) * 1000)
        for stats in (self.lock_stats, self.run_lock_stats):
            stats["build_waits"] += 1
            if waited > stats["build_max_wait_ms"]:
                stats["build_max_wait_ms"] = waited
        if waited >= 1000:
            for stats in (self.lock_stats, self.run_lock_stats):
                stats["build_slow"] += 1
            self.events.event("lock_wait", kind="build", operation="refresh", wait_ms=waited)
        try:
            yield
        finally:
            self.build_lock.release()

    @contextmanager
    def _mail_guard(self, changes):
        with self.mail_lock:
            yield
            self.build_flags = changes

    def lock_status(self) -> dict[str, Any]:
        """画面とログに出すロックの状態。画面向けは今回の実行ぶんだけを返す。"""
        return {
            **self.run_lock_stats,
            "build_running": self.build_lock.locked(),
        }

    def refresh(
        self,
        reason: str = "manual",
        progress: Callable[[str, str, str], None] | None = None,
        *,
        skip_ai: bool = False,
        classify_limit: int | None = None,
        summaries: bool = True,
        previous_view: dict[str, Any] | None = None,
        organize_days: int | None = None,
        preserve_summaries_on_failure: bool = False,
    ) -> dict[str, Any]:
        if reason in ("refresh", "manual"):
            self.ticket_feed.refresh()
        # ビルド中も、完了・スパムの操作と画面表示は止めない。
        # ビルド同士だけを直列化し、view の差し替えは最後に短くロックする。
        self.run_lock_stats = _lock_stats()
        with self._build_guard():
            recorder = RunRecorder(self.config, "build", source="dummy" if self.force_dummy else "outlook")
            mail_result_holder: dict[str, Any] = {}
            changes = {}
            try:
                with recorder.stage("build"):
                    view = build_view(
                        self.config,
                        force_dummy=self.force_dummy,
                        progress=progress,
                        skip_ai=skip_ai,
                        ai_cache=self.ai_cache,
                        classify_limit=classify_limit,
                        summaries=summaries,
                        previous_view=previous_view,
                        change_baseline=self.change_baseline,
                        organize_days=organize_days,
                        mail_result_holder=mail_result_holder,
                        mail_guard=self._mail_guard(changes),
                        preserve_summaries_on_failure=preserve_summaries_on_failure,
                    )
                # ビルド中に利用者が完了・スパム・工数を変えている可能性がある。
                # 最新の triage.sqlite3 を反映してから画面の view を差し替える。
                latest_state = triage.load(self.config)
                triage.apply_state(view, latest_state, reset_summaries=False)
                triage.apply_effort(view, latest_state, self.config)
                with self.mail_lock, self._state_lock("refresh"):
                    used_mail_result = mail_result_holder.get("result")
                    self.build_flags = None
                    if isinstance(used_mail_result, MailLoadResult):
                        flag_sync.reconcile_observed(view, used_mail_result.messages, changes)
                    self.activity.read_flags(self.view, view, loaded=isinstance(used_mail_result, MailLoadResult)
                                             and not used_mail_result.is_dummy)
                    self.view = view
                    if isinstance(used_mail_result, MailLoadResult):
                        self.last_mail_result = used_mail_result
                    self.error = None
                    try:
                        write_view(self.config, view)
                    except OSError as exc:
                        self.error = f"view を保存できない: {type(exc).__name__}"
                        recorder.error("write_view", type(exc).__name__)
                    view.setdefault("meta", {}).setdefault("metrics", {})["locks"] = self.lock_status()
                    mail = next(
                        (
                            item
                            for item in view.get("sources") or []
                            if isinstance(item, dict) and item.get("name") == "mail"
                        ),
                        {},
                    )
                    mail_failed = mail.get("status") == "nogo"
                    if mail_failed:
                        recorder.error("mail", str(mail.get("error_code") or "nogo"))
                    self.last_run = recorder.finish(
                        "warn" if mail_failed else ("ok" if self.error is None else "warn"),
                        view=view,
                    )
                    result = self.view
                _record_airgap_view(self.config, view)
                # 次の起動では、今回の最後の表示を基準にする。
                # この起動中の self.change_baseline は変えない。
                if self.changes_seen:
                    self._save_changes_baseline(view)
                self._log_summary_event(view)
            except Exception as exc:
                with self.mail_lock:
                    self.build_flags = None
                cached = load_view(self.config)
                with self._state_lock("refresh_error"):
                    if cached is not None:
                        self.view = cached
                    self.error = f"{type(exc).__name__}"
                    recorder.error("build", type(exc).__name__)
                    self.last_run = recorder.finish("error", error=type(exc).__name__)
                    result = self.view
            last_run = dict(self.last_run or {})
            run_status = str(last_run.get("status") or "ok")
            with self.refresh_lock:
                job_id = self.refresh_job.get("job_id") or 0
                manual = bool(self.refresh_job.get("manual"))
            app = self.config.get("app") if isinstance(self.config.get("app"), dict) else {}
            display = str(app.get("auto_refresh_display") or "compact").lower()
            if display not in {"compact", "panel", "off"}:
                display = "compact"
            self.events.event(
                "refresh",
                reason=reason,
                job_id=job_id,
                manual=manual,
                display=display,
                status="error" if self.error is not None else ("warn" if run_status == "warn" else "ok"),
                duration_ms=last_run.get("duration_ms"),
                counts=last_run.get("counts"),
                source=last_run.get("source"),
            )
            # 自動整理は利用者の操作ではないため数えない。
            if reason != "organize":
                increment_usage(self.config, reason)
            return result

    def _refresh_progress(self, stage: str, detail: str, status: str = "running") -> None:
        with self.refresh_lock:
            steps = self.refresh_job.get("steps") or []
            found = False
            for step in steps:
                if step.get("id") == stage:
                    step["status"] = status
                    step["detail"] = detail
                    found = True
                elif status == "running" and step.get("status") == "running":
                    # 次の段階に進んだら、前の段階を完了にする。
                    step["status"] = "done"
            if not found and stage != "done":
                return
            self.refresh_job["detail"] = detail
            if stage == "done":
                self.refresh_job["detail"] = detail or "完了"

    def view_for(self, days: int | None = None) -> dict[str, Any]:
        with self._state_lock("view"):
            view = self.view
        if not view:
            return view
        result = filter_view(view, days or self.display_days)
        result["archive_revision"] = mail_archive.revision(self.config)
        try:
            feed = self.ticket_feed.snapshot()
            if feed:
                base = view.get("search_revision") or search_store.revision(view)
                result.update(base_search_revision=base, issue_search_revision=feed["issue_revision"],
                              search_revision=ticket_source.digest(base, feed["issue_revision"]))
            self.work_board.present(self.config, feed, view, result)
            result["work"]["read_todos"] = not self.force_dummy and flag_sync.can_read(self.config)
        except (sqlite3.Error, OSError):
            result["work_error"] = "storage"
        self.activity.snapshot(result, days or self.display_days)
        return result

    def change_flag(self, payload, days):
        batch = payload.get("action") == "complete_batch"
        if self.force_dummy or not self.flag_lock.acquire(blocking=batch):
            raise ValueError("busy")
        try:
            with self.mail_lock:
                statuses = self._apply_flag(payload, batch)
            return self.view_for(days), statuses
        finally:
            self.flag_lock.release()

    def _apply_flag(self, payload, batch):
        # 分類の再構築は数分かかる。直近の表示と対応するメールを同時に参照する。
        with self._state_lock("work"):
            result, view, config = self.last_mail_result, self.view, self.config
            feed = self.ticket_feed.snapshot()
        if not result or result.is_dummy:
            raise ValueError("unavailable")
        if batch:
            if set(payload) - {"action", "items", "days"}:
                raise ValueError("fields")
            started = time.monotonic()
            rows = flag_sync.complete_many(self.work_board, config, feed,
                                           view, result.messages, payload["items"], observed=self.build_flags)
            elapsed = int((time.monotonic() - started) * 1000)
            for item, fields in zip(payload["items"], rows, strict=True):
                self.activity.record("flag", action="complete", ref=item["key"], count=len(rows),
                                     duration_ms=elapsed, **fields)
            return [row["status"] for row in rows]
        result_fields = flag_sync.apply(self.work_board, config, feed, view,
                                        result.messages, payload, observed=self.build_flags)
        self.activity.record("flag", action=payload.get("action"), ref=payload.get("key"), **result_fields)
        return None

    def change_work(self, payload, days):
        with self._state_lock("work"):
            url = self.work_board.change(self.config, self.ticket_feed.snapshot(),
                                         self.view.get("threads", []), payload)
        return self.view_for(days), url

    def inspect_work(self, payload, *, compare):
        if self.force_dummy:
            raise ValueError("demo")
        with self._state_lock("work"):
            feed = self.ticket_feed.snapshot()
            config = self.config
            threads = self.view.get("threads", [])
        request = self.work_board.compare_reply if compare else self.work_board.propose
        result = request(config, feed, threads, payload)
        with self._state_lock("work"):
            current = self.ticket_feed.snapshot()
            if (self.config is not config or current.get("revision") != feed.get("revision")
                    or current.get("connection") != feed.get("connection")):
                raise ValueError("stale")
        return result

    def reply_comment(self, action, payload):
        def current():
            with self._state_lock("work"):
                if self.force_dummy:
                    raise ValueError("demo")
                return self.work_board.comment_target(
                    self.config, self.ticket_feed.snapshot(), self.view.get("threads", []), payload)

        args = {k: v for k, v in payload.items() if k not in ("thread_id", "key")}
        if action == "draft" and args.get("version") != current().version:
            raise ValueError("changed")
        result = self.work_board.comments.run(action, args, current)
        if result["status"] in {"posted", "unknown"}:
            with self.work_board.lock:
                self.work_board.cached = None
            self.ticket_feed.refresh()
        return result

    def mark_changes_seen(self) -> None:
        """画面を開いたことを記録し、次の起動の基準を最新の view にする。

        この起動中の比較基準は変えない。変えると、画面を開いた直後の
        自動整理でゲージが 0 に戻る。
        """
        with self._state_lock("changes_seen"):
            self.changes_seen = True
            view = self.view
        if isinstance(view, dict):
            self._save_changes_baseline(view)

    def _save_changes_baseline(self, view: dict[str, Any]) -> None:
        baseline = change_baseline.from_view(view)
        if baseline is None:
            return
        try:
            change_baseline.save(self.config, baseline)
        except OSError as exc:
            self.events.event("changes_baseline_write_failed", error=type(exc).__name__)

    def _wake_summary(self) -> None:
        """非表示の変更後、AI 要約を作り直す。"""
        self.last_summary_at = 0.0
        self.organize_wake.set()

    def set_case_status(
        self, case_id: str, status: str, reason: str = "", days: int | None = None
    ) -> dict[str, Any]:
        if not case_id:
            raise ValueError("case_id")
        if status not in triage.STATUSES:
            raise ValueError("status")
        state = triage.set_status(
            self.config,
            case_id,
            status,
            reason=reason,
            threads=list(self.view.get("threads") or []),
        )
        with self._state_lock("triage"):
            triage.apply_state(self.view, state)
            write_view(self.config, self.view)
            self.events.event("triage", case_id=case_id, status=status)
            increment_usage(self.config, "triage")
            view = self.view_for(days)
        self._wake_summary()
        return {
            "ok": True,
            "case_id": case_id,
            "status": status,
            "hidden": view.get("hidden"),
            "view": view,
        }

    def set_thread_status(
        self, thread_id: str, status: str, reason: str = "", days: int | None = None
    ) -> dict[str, Any]:
        if not thread_id:
            raise ValueError("thread_id")
        if status not in triage.STATUSES:
            raise ValueError("status")
        state = triage.set_thread_status(self.config, thread_id, status, reason=reason)
        with self._state_lock("triage"):
            triage.apply_state(self.view, state)
            write_view(self.config, self.view)
            self.events.event("thread_triage", thread_id=thread_id, status=status)
            increment_usage(self.config, "triage")
            view = self.view_for(days)
        self._wake_summary()
        return {
            "ok": True,
            "thread_id": thread_id,
            "status": status,
            "hidden": view.get("hidden"),
            "view": view,
        }

    def _visible_case_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for thread in self.view.get("threads") or []:
            if not isinstance(thread, dict) or thread.get("hidden") is True:
                continue
            for case_id in thread.get("case_ids") or []:
                if isinstance(case_id, str) and case_id:
                    counts[case_id] = counts.get(case_id, 0) + 1
        return counts

    def set_threads_status(
        self,
        thread_ids: list[Any],
        status: str = "done",
        reason: str = "",
        days: int | None = None,
    ) -> dict[str, Any]:
        """複数スレッドをまとめて完了にする。1回の保存で終える。"""
        if status != "done":
            raise ValueError("status")
        raw_ids = [str(value or "") for value in thread_ids or [] if str(value or "")]
        if not raw_ids or len(raw_ids) > 200:
            raise ValueError("thread_ids")
        started = time.monotonic()
        state = triage.load(self.config)
        unique: list[str] = []
        seen: set[str] = set()
        for raw in raw_ids:
            resolved = triage.resolve_thread_id(state, raw)
            if resolved and resolved not in seen:
                seen.add(resolved)
                unique.append(resolved)
        all_threads = {
            str(item.get("id")): item
            for item in self.view.get("threads") or []
            if isinstance(item, dict) and item.get("id")
        }
        skipped = {"already_done": 0, "missing": 0, "hidden": 0}
        targets: list[str] = []
        for thread_id in unique:
            thread = all_threads.get(thread_id)
            if thread is None:
                skipped["missing"] += 1
                continue
            current = triage.thread_status_of(state, thread_id)
            if thread.get("hidden") is True and current == "done":
                skipped["already_done"] += 1
                continue
            if current == "done":
                skipped["already_done"] += 1
                continue
            if current == "spam" or thread.get("rule_status") == "spam":
                skipped["hidden"] += 1
                continue
            targets.append(thread_id)
        before = self._visible_case_counts()
        completed_cases = 0
        undo_token = None
        if targets:
            previous: dict[str, dict[str, str]] = {}
            stored = state.get("threads") if isinstance(state.get("threads"), dict) else {}
            for thread_id in targets:
                item = stored.get(thread_id) if isinstance(stored, dict) else None
                previous[thread_id] = {
                    "status": triage.thread_status_of(state, thread_id),
                    "reason": str(item.get("reason") or "") if isinstance(item, dict) else "",
                }
            state = triage.set_thread_statuses(self.config, targets, "done", reason=reason)
            with self._state_lock("triage"):
                triage.apply_state(self.view, state)
                write_view(self.config, self.view)
                increment_usage(self.config, "triage")
                view = self.view_for(days)
            after = self._visible_case_counts()
            touched: set[str] = set()
            for thread_id in targets:
                for case_id in (all_threads.get(thread_id) or {}).get("case_ids") or []:
                    if isinstance(case_id, str) and case_id:
                        touched.add(case_id)
            completed_cases = sum(
                1 for case_id in touched if before.get(case_id, 0) > 0 and after.get(case_id, 0) == 0
            )
            undo_token = secrets.token_urlsafe(16)
            self._triage_bulk_undo = {
                "token": undo_token,
                "records": previous,
                "expires": time.monotonic() + 60,
            }
            self._wake_summary()
        else:
            view = self.view_for(days)
        self.events.event(
            "triage_bulk",
            requested=len(unique),
            applied=len(targets),
            skipped=sum(skipped.values()),
            completed_cases=completed_cases,
            duration_ms=int((time.monotonic() - started) * 1000),
        )
        return {
            "ok": True,
            "applied": len(targets),
            "skipped": skipped,
            "completed_cases": completed_cases,
            "undo_token": undo_token,
            "hidden": view.get("hidden"),
            "view": view,
        }

    def undo_triage_bulk(self, token: str, days: int | None = None) -> dict[str, Any]:
        """直前の一括完了だけを取り消す。"""
        snapshot = self._triage_bulk_undo
        if (
            not isinstance(snapshot, dict)
            or not token
            or snapshot.get("token") != token
            or time.monotonic() > float(snapshot.get("expires") or 0)
        ):
            raise ValueError("undo_unavailable")
        records = snapshot.get("records")
        if not isinstance(records, dict) or not records:
            self._triage_bulk_undo = None
            raise ValueError("undo_unavailable")
        state = triage.restore_thread_statuses(self.config, records)
        self._triage_bulk_undo = None
        with self._state_lock("triage"):
            triage.apply_state(self.view, state)
            write_view(self.config, self.view)
            self.events.event("triage_bulk_undo", restored=len(records))
            increment_usage(self.config, "triage")
            view = self.view_for(days)
        self._wake_summary()
        return {
            "ok": True,
            "restored": len(records),
            "hidden": view.get("hidden"),
            "view": view,
        }

    def _thread_by_id(self, thread_id: str) -> dict[str, Any]:
        thread_id = str(thread_id or "")
        for item in self.view.get("threads") or []:
            if isinstance(item, dict) and str(item.get("id") or "") == thread_id:
                return item
        raise ValueError("thread_id")

    def _manual_rebuild(self, days: int | None) -> dict[str, Any]:
        """手動の分割・統合の後、最後のメール断面から作り直す。"""
        try:
            ai_available = LLMClient(self.config).enabled()
        except Exception:  # noqa: BLE001 - 設定の不備で操作を止めない
            ai_available = False
        try:
            return self._rebuild_from_mail_snapshot(
                days,
                ai_available=ai_available,
                classification_changed=True,
            )
        except ValueError:
            # まだメールを読んでいない画面でも、状態だけは反映する。
            state = triage.load(self.config)
            with self._state_lock("triage"):
                triage.apply_state(self.view, state, reset_summaries=False)
                triage.apply_effort(self.view, state, self.config)
                write_view(self.config, self.view)
                self.error = None
                return self.view_for(days)

    def _remember_manual_undo(self) -> None:
        self._manual_undo = {
            "triage": deepcopy(triage.load(self.config)),
            "baseline": deepcopy(self.change_baseline),
        }

    def split_thread(
        self, thread_id: str, message_ids: list[Any], days: int | None = None
    ) -> dict[str, Any]:
        thread = self._thread_by_id(thread_id)
        known = {
            str(item.get("id") or "")
            for item in thread.get("messages") or []
            if isinstance(item, dict) and item.get("id")
        }
        selected = [str(value) for value in message_ids or [] if str(value)]
        if not selected or any(value not in known for value in selected):
            raise ValueError("message_ids")
        if len(set(selected)) >= len(known):
            raise ValueError("all_messages")
        new_id = "mail:thread:" + hashlib.sha1(
            ("split:" + ",".join(sorted(set(selected)))).encode("utf-8")
        ).hexdigest()[:8]
        self._remember_manual_undo()
        triage.set_message_threads(
            self.config, {message_id: new_id for message_id in set(selected)}
        )
        view = self._manual_rebuild(days)
        self._wake_summary()
        increment_usage(self.config, "triage")
        return {
            "ok": True,
            "view": view,
            "thread_id": new_id,
            "notice": "スレッドを分けました。取り消せます。",
            "undo": True,
        }

    def merge_threads(
        self, source_id: str, target_id: str, days: int | None = None
    ) -> dict[str, Any]:
        if not source_id or not target_id or source_id == target_id:
            raise ValueError("thread_id")
        source = self._thread_by_id(source_id)
        self._thread_by_id(target_id)
        message_ids = [
            str(item.get("id"))
            for item in source.get("messages") or []
            if isinstance(item, dict) and item.get("id")
        ]
        if not message_ids:
            raise ValueError("message_ids")
        self._remember_manual_undo()
        state, conflict = triage.merge_thread_records(
            self.config, [source_id], target_id, message_ids
        )
        if self.change_baseline:
            change_baseline.apply_aliases(
                self.change_baseline, triage.thread_aliases(state)
            )
            try:
                change_baseline.save(self.config, self.change_baseline)
            except OSError:
                pass
        view = self._manual_rebuild(days)
        self._wake_summary()
        increment_usage(self.config, "triage")
        return {
            "ok": True,
            "view": view,
            "thread_id": target_id,
            "conflict": bool(conflict),
            "notice": (
                "判断が競合したため、未判定に戻しました。"
                if conflict
                else "スレッドを統合しました。取り消せます。"
            ),
            "undo": True,
        }

    def undo_manual(self, days: int | None = None) -> dict[str, Any]:
        undo = self._manual_undo
        if not isinstance(undo, dict):
            raise ValueError("no_undo")
        triage.save(self.config, undo.get("triage") or triage.empty())
        self.change_baseline = undo.get("baseline")
        if self.change_baseline:
            try:
                change_baseline.save(self.config, self.change_baseline)
            except OSError:
                pass
        self._manual_undo = None
        view = self._manual_rebuild(days)
        self._wake_summary()
        return {
            "ok": True,
            "view": view,
            "notice": "分割・統合を取り消しました。",
            "undo": False,
        }

    def set_address_alias(
        self, alias: str, canonical: str, days: int | None = None
    ) -> dict[str, Any]:
        alias = str(alias or "").strip().lower()
        canonical = str(canonical or "").strip().lower()
        if not alias or "@" not in alias:
            raise ValueError("alias")
        identity = self.config.get("identity") if isinstance(self.config.get("identity"), dict) else {}
        aliases = dict(identity.get("address_aliases") or {})
        if canonical:
            if "@" not in canonical or canonical == alias:
                raise ValueError("canonical")
            aliases[alias] = canonical
        else:
            aliases.pop(alias, None)
        if len(aliases) > 100:
            raise ValueError("too_many_aliases")
        path = settings.user_config_path(self.config)
        settings.write_user_config(path, {"identity": {"address_aliases": aliases}})
        identity = dict(self.config.get("identity") or {})
        identity["address_aliases"] = aliases
        self.config["identity"] = identity
        view = self._manual_rebuild(days)
        self._wake_summary()
        return {
            "ok": True,
            "view": view,
            "notice": "別アドレスを登録しました。" if canonical else "別アドレスの登録を消しました。",
        }

    def set_thread_effort(
        self,
        thread_id: str,
        *,
        model_id: str = "",
        minutes: Any = None,
        reset: bool = False,
        days: int | None = None,
    ) -> dict[str, Any]:
        if not thread_id:
            raise ValueError("thread_id")
        thread = next(
            (
                item for item in self.view.get("threads") or []
                if isinstance(item, dict) and str(item.get("id")) == thread_id
            ),
            None,
        )
        if thread is None:
            raise ValueError("thread_id")
        before = triage.load(self.config)
        existing = triage.effort_override(before, thread_id)
        base = None
        if existing is None and not reset:
            base = {
                "minutes": thread.get("effort_minutes"),
                "model": thread.get("effort_model"),
                "label": thread.get("effort_model_label"),
                "source": thread.get("effort_source"),
            }
        state = triage.set_thread_effort(
            self.config,
            thread_id,
            model_id=model_id,
            minutes=minutes,
            reset=reset,
            base=base,
        )
        with self._state_lock("triage"):
            if reset and isinstance(existing, dict):
                saved = existing.get("base")
                if isinstance(saved, dict) and saved.get("minutes") is not None:
                    thread["effort_minutes"] = saved.get("minutes")
                    thread["effort_model"] = saved.get("model")
                    thread["effort_model_label"] = saved.get("label")
                    thread["effort_source"] = saved.get("source") or "default"
            triage.apply_effort(self.view, state, self.config)
            write_view(self.config, self.view)
            override = triage.effort_override(state, thread_id)
            self.events.event(
                "thread_effort",
                thread_id=thread_id,
                model_id=(override or {}).get("model_id"),
                minutes=(override or {}).get("minutes"),
                reset=bool(reset),
            )
            increment_usage(self.config, "effort")
            view = self.view_for(days)
        return {
            "ok": True,
            "thread_id": thread_id,
            "effort": override,
            "view": view,
        }

    def _rebuild_from_mail_snapshot(
        self,
        days: int | None,
        *,
        ai_available: bool,
        classification_changed: bool,
    ) -> dict[str, Any]:
        """最後のメール断面から、Outlook を読まずに表示を作り直す。"""
        if self.last_mail_result is None:
            raise ValueError("no_mail_snapshot")
        previous_view = self.view
        # 分類を変えない保存では要約を作り直さない。
        # AI が使えないまま分類が変わるときだけ、AI を使わない要約を出す。
        keep_previous = ai_available or not classification_changed
        view = build_view(
            self.config,
            force_dummy=self.force_dummy,
            skip_ai=keep_previous,
            ai_cache=self.ai_cache,
            previous_view=previous_view,
            change_baseline=self.change_baseline,
            mail_result=self.last_mail_result,
            reuse_calendar=True,
            preserve_summaries=ai_available,
        )
        preserved_summaries = {
            key: deepcopy(view[key])
            for key in ("brief", "weekly", "range_summaries", "report_lines")
            if key in view and view[key] is not None
        }
        latest_state = triage.load(self.config)
        triage.apply_state(view, latest_state, reset_summaries=False)
        triage.apply_effort(view, latest_state, self.config)
        # apply_state は範囲要約と報告3行を作り直すため、保存前の要約へ戻す。
        view.update(preserved_summaries)
        self._log_summary_event(view)
        with self._state_lock("settings-apply"):
            # 書き込みに失敗したときは、古い view を残す。
            write_view(self.config, view)
            self.view = view
            self.error = None
            filtered = self.view_for(days)
            # 期間で絞る処理は報告3行を作り直すため、保存の応答でも前回の要約を残す。
            for key in ("brief", "weekly", "range_summaries", "report_lines"):
                if key in view and view[key] is not None:
                    filtered[key] = deepcopy(view[key])
            return filtered

    def _log_classify_event(self, view: dict[str, Any] | None, identity: dict[str, Any]) -> None:
        """分類の結果を、値を持たない件数だけで記録する。"""
        team = identity.get("team") if isinstance(identity.get("team"), dict) else {}
        addresses = team.get("addresses") if isinstance(team.get("addresses"), list) else []
        names = team.get("names") if isinstance(team.get("names"), list) else []
        threads = view.get("threads") if isinstance(view, dict) else []
        threads = [item for item in threads if isinstance(item, dict)] if isinstance(threads, list) else []
        source_counts: dict[str, int] = {}
        classified_team = 0
        for thread in threads:
            if str(thread.get("counterpart") or "") == "team":
                classified_team += 1
            source = str(thread.get("decided_by") or "rule")
            source_counts[source] = source_counts.get(source, 0) + 1
        messages = self.last_mail_result.messages if self.last_mail_result is not None else []
        resolved = sum(1 for message in messages if getattr(message, "sender_smtp_resolved", False))
        self.events.event(
            "classify",
            team_emails_count=len(addresses),
            team_names_count=len(names),
            classified_team=classified_team,
            classified_total=len(threads),
            source=source_counts,
            sender_smtp_resolved=resolved,
            sender_smtp_total=len(messages),
        )

    def _log_summary_event(self, view: dict[str, Any] | None) -> None:
        """要約の様式と理由を、本文を持たずに記録する。"""
        if not isinstance(view, dict):
            return
        brief = view.get("brief") if isinstance(view.get("brief"), dict) else {}
        weekly = view.get("weekly") if isinstance(view.get("weekly"), dict) else {}
        meta = view.get("meta") if isinstance(view.get("meta"), dict) else {}
        metrics = meta.get("metrics") if isinstance(meta.get("metrics"), dict) else {}
        ai = metrics.get("ai") if isinstance(metrics.get("ai"), dict) else {}
        brief_status = str(brief.get("status") or "unknown")
        weekly_status = str(weekly.get("status") or "unknown")
        if brief_status == "ok" and weekly_status == "ok":
            status = "ok"
        elif brief_status == "ok" or weekly_status == "ok":
            status = "partial"
        elif "fallback" in {brief_status, weekly_status}:
            status = "fallback"
        else:
            status = "stale"
        reasons = ai.get("fallback_reasons") if isinstance(ai.get("fallback_reasons"), list) else []
        self.events.event(
            "summary",
            status=status,
            brief_status=brief_status,
            weekly_status=weekly_status,
            notice_cause=brief.get("notice_cause") or weekly.get("notice_cause"),
            ai_available=bool(brief_status == "ok" or weekly_status == "ok"),
            fallback_reasons=[str(reason) for reason in reasons[:10]],
        )

    def save_settings(self, payload: dict[str, Any], days: int | None = None) -> dict[str, Any]:
        before = settings.settings_view(self.config)
        identity_before = settings.identity_diagnostics(self.config)
        classification_before = _classification_signature(self.config)
        old_port = int((before.get("connection") or {}).get("port") or 0)
        backup_created = settings.user_config_path(self.config).is_file()
        result = settings.save_settings(self.config, payload)
        meta = self.config.get("_meta") if isinstance(self.config.get("_meta"), dict) else {}
        explicit = bool(meta.get("explicit_config"))
        path = str(meta.get("config_path") or "") if explicit else None
        root = Path(str(meta.get("root") or "."))
        self.config = load_config(path, root=root)
        self.ticket_feed.configure(self.config, disabled=self.force_dummy)
        self.events = EventLogger(self.config)
        self.events.activity = self.activity
        self.events.session_id = self.activity.session
        identity_after = settings.identity_diagnostics(self.config)
        missing = result.get("missing_keys") if isinstance(result.get("missing_keys"), list) else []
        unknown = config_defaults.unknown_keys_for_config(self.config)
        sections = sorted({str(key).split(".", 1)[0] for key in missing})
        airgap_log.record(
            self.config,
            "airgap.config",
            "warn" if missing else "ok",
            "missing_keys_present" if missing else ("unknown_keys_present" if unknown else None),
            {
                "missing_keys_count": len(missing),
                "unknown_keys_count": len(unknown),
                "missing_sections": sections,
                "backup_created": backup_created,
                "identity_keys": identity_after["keys_present"],
                "identity_legacy_keys": identity_after["legacy_present"],
            },
        )
        classification_changed = classification_before != _classification_signature(self.config)
        after = settings.settings_view(self.config)
        # 連携先・表示・ログだけの変更ではメールも AI も再実行しない。
        content = ("categories", "workday", "effort_models", "default_effort_model", "prompts", "identity", "ai")
        connection_keys = ("outlook", "calendar", "count_tentative", "folder_paths", "folder_setup_done")
        reuse = (bool(self.view) and self.last_mail_result is not None and not classification_changed
                 and not (payload.get("ai") or {}).get("api_key")
                 and all(before.get(k) == after.get(k) for k in content)
                 and all(before["connection"].get(k) == after["connection"].get(k) for k in connection_keys))
        try:
            ai_available = LLMClient(self.config).enabled()
        except Exception:  # noqa: BLE001 - 設定の不備で保存を止めない
            ai_available = False
        if not classification_changed:
            summary_refresh = "not_needed"
        elif ai_available:
            summary_refresh = "started"
        else:
            summary_refresh = "unavailable"
        # 最後のメール断面があれば、Outlook を読まずに分類し直す。
        # 相手と一致方式は保存の応答に反映し、AI と新着は裏の更新で後から反映する。
        applied_immediately = False
        applied_view: dict[str, Any] | None = None
        apply_reason: str | None = None
        if reuse:
            applied_immediately = True
        elif self.last_mail_result is not None:
            try:
                applied_view = self._rebuild_from_mail_snapshot(
                    days,
                    ai_available=ai_available,
                    classification_changed=classification_changed,
                )
                applied_immediately = True
            except Exception as exc:  # noqa: BLE001 - 失敗時は従来の反映へ戻す
                apply_reason = "rebuild_failed"
                self.events.event(
                    "settings_apply_failed", error=type(exc).__name__
                )
        else:
            apply_reason = "no_mail_snapshot"
        if not applied_immediately:
            # 断面が無い、または作り直せないときは、従来どおり手元の値だけを更新する。
            if self.view:
                state = triage.load(self.config)
                calendar = calendar_cache.load(self.config)
                with self._state_lock("settings"):
                    self.view["categories"] = result.get("categories") or []
                    self.view["effort_models"] = result.get("effort_models") or []
                    self.view["default_effort_model"] = schedule.default_effort_model_id(self.config)
                    triage.apply_state(self.view, state, reset_summaries=False)
                    triage.apply_effort(self.view, state, self.config)
                    self.view["schedule"] = schedule.build(
                        self.config,
                        calendar,
                        threads=self.view.get("threads") or [],
                    )
                    write_view(self.config, self.view)
        identity = after.get("identity") if isinstance(after.get("identity"), dict) else {}
        self._log_classify_event(applied_view if applied_view is not None else self.view, identity)
        match_modes: dict[str, int] = {}
        for group in settings.PAIR_GROUPS:
            entry = identity.get(group) if isinstance(identity.get(group), dict) else {}
            mode = str(entry.get("match_mode") or "domain")
            match_modes[mode] = match_modes.get(mode, 0) + 1
        self.events.event(
            "settings_apply",
            applied=applied_immediately,
            reason=None if applied_immediately else apply_reason,
            classification_changed=classification_changed,
            summary_refresh=summary_refresh,
            match_modes=match_modes,
            identity_keys_before=identity_before["keys_present"],
            identity_legacy_before=identity_before["legacy_present"],
            identity_keys_after=identity_after["keys_present"],
            identity_legacy_after=identity_after["legacy_present"],
            identity_migrated=(
                identity_before["legacy_present"] > 0
                and identity_after["legacy_present"] == 0
            ),
        )
        organize = result.get("organize") if isinstance(result.get("organize"), dict) else {}
        workday = result.get("workday") if isinstance(result.get("workday"), dict) else {}
        connection = result.get("connection") if isinstance(result.get("connection"), dict) else {}
        restart_required = int(connection.get("port") or old_port) != old_port
        folder_paths = connection.get("folder_paths")
        folder_paths = folder_paths if isinstance(folder_paths, list) else []
        self.events.event(
            "settings",
            categories=len(result.get("categories") or []),
            workday=True,
            workday_start=workday.get("start"),
            workday_end=workday.get("end"),
            connection_port=connection.get("port"),
            restart_required=restart_required,
            folder_mode="selected" if folder_paths else "all",
            folder_path_count=len(folder_paths),
            folder_setup_done=bool(connection.get("folder_setup_done", True)),
            effort_models=len(result.get("effort_models") or []),
            organize_enabled=bool(organize.get("enabled", True)),
            organize_days=organize.get("days"),
            organize_interval=organize.get("interval"),
            organize_batch=organize.get("batch"),
            organize_display=organize.get("display"),
        )
        providers = ticket_source.settings_view(self.config)
        service = providers["service"]
        selected = [providers[k] for k in ticket_source.SERVICES if service in (k, "both")]
        self.activity.record("integration_settings", service=service, enabled=flag_sync.enabled(self.config),
                             projects=sum(len(o["project_ids"]) for o in selected),
                             permits=sum(len(o["comment_project_ids"]) for o in selected))
        increment_usage(self.config, "settings")
        # 画面を数分待たせない。再整理は裏で始め、始められなければ自動整理に任せる。
        started = not reuse and self.start_refresh(
            "settings",
            summaries=classification_changed and ai_available,
            previous_view=self.view,
            preserve_summaries_on_failure=ai_available or not classification_changed,
        ) is not None
        # 間隔や表示方法の変更を、次の待ちに入れずに反映する。
        if not reuse or before.get("organize") != after.get("organize"):
            self.organize_wake.set()
            self.start_organizer(self.organizer_progress)
        return {
            "ok": True,
            "settings": after,
            "refresh_started": started,
            "restart_required": restart_required,
            "applied_immediately": applied_immediately,
            "apply_reason": None if applied_immediately else apply_reason,
            "summary_refresh": summary_refresh,
            "view": applied_view if applied_view is not None else self.view_for(days),
        }

    def reset_display(self) -> dict[str, Any]:
        """表示データを退避し、画面を作り直す。削除はしない。"""
        target, moved = maintenance.reset_display_data(app_data_dir(self.config))
        started = False
        if moved:
            with self._state_lock("settings-reset"):
                self.view = {}
            started = self.start_refresh("settings-reset") is not None
        self.events.event(
            "settings_reset",
            moved=len(moved),
            folder=target.name if target else None,
            refresh_started=started,
        )
        increment_usage(self.config, "settings_reset")
        return {
            "ok": True,
            "moved": moved,
            "folder": target.name if target else None,
            "refresh_started": started,
        }

    def start_update(self) -> dict[str, Any]:
        """画面から更新を始める。更新そのものは update.cmd に任せる。

        アプリ自身が入れ替わるため、ここでは検証も入れ替えもしない。
        `update.cmd --yes` を別プロセスで起動し、受付だけを返す。
        """
        started_at = time.monotonic()
        status: dict[str, Any] = {}

        def finish(result: dict[str, Any], error: str | None = None) -> dict[str, Any]:
            self.events.event(
                "update_apply",
                ok=bool(result.get("ok")),
                error=error,
                reason=_safe_choice(status.get("reason"), UPDATE_REASONS),
                version=_safe_version(result.get("version") or status.get("latest")),
                current=_safe_version(status.get("current") or __version__),
                trigger="ui",
                duration_ms=int((time.monotonic() - started_at) * 1000),
            )
            return result

        if not _can_apply_update():
            return finish({"ok": False, "error": "unsupported_platform"}, "unsupported_platform")
        status = update_check.status(self.config)
        if not status.get("available"):
            return finish(
                {"ok": False, "error": "not_available", "reason": status.get("reason")},
                "not_available",
            )
        home = update_check.home_dir(self.config)
        cmd = home / "update.cmd"
        if not cmd.is_file():
            return finish({"ok": False, "error": "update_cmd_missing"}, "update_cmd_missing")
        with self.update_apply_lock:
            if self.update_apply_started_at is not None:
                return finish({"ok": False, "error": "already_started"}, "already_started")
            flags = (
                getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "DETACHED_PROCESS", 0)
                | CREATE_BREAKAWAY_FROM_JOB
            )
            # パスに空白があっても cmd /c が引用符を落とさないよう、1本の文字列で渡す。
            command = f'cmd /c ""{cmd}" --yes"'
            try:
                subprocess.Popen(
                    command,
                    cwd=str(home),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=flags,
                    close_fds=True,
                )
            except OSError as exc:
                error = _safe_choice(type(exc).__name__, OS_ERROR_NAMES) or "os_error"
                return finish({"ok": False, "error": error}, error)
            self.update_apply_started_at = time.time()
        increment_usage(self.config, "update_apply")
        return finish({"ok": True, "started": True, "version": status.get("latest")})

    def detect_outlook_account(self) -> dict[str, Any]:
        """Outlook の自分のアカウントを、読み取り専用の別プロセスで調べる。"""
        if not is_windows():
            return {"ok": False, "error": "unsupported_platform"}
        if self.force_dummy:
            return {"ok": False, "error": "dummy_data"}
        try:
            proc = subprocess.run(
                outlook_worker_command(),
                input=json.dumps({"mode": "account"}, ensure_ascii=False),
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            result = json.loads(proc.stdout or "{}")
        except Exception as exc:  # noqa: BLE001
            result = {"ok": False, "error": type(exc).__name__}
        if not isinstance(result, dict):
            result = {"ok": False, "error": "bad_response"}
        emails = result.get("emails") if isinstance(result.get("emails"), list) else []
        names = result.get("names") if isinstance(result.get("names"), list) else []
        result["emails"] = [str(value) for value in emails if str(value)]
        result["names"] = [str(value) for value in names if str(value)]
        self.events.event(
            "outlook_account",
            ok=bool(result.get("ok")),
            emails=len(result["emails"]),
            error=result.get("error"),
        )
        increment_usage(self.config, "outlook_account")
        return result

    def fetch_tracker_account(self, tool: str) -> dict[str, Any]:
        """チケット通知の照合に使う自分のユーザー名を取得する。

        取得した値は応答にだけ返し、ログには残さない。
        """
        if tool != "redmine":
            return {"ok": False, "error": "unsupported_tool"}
        try:
            login = tracker_identity.fetch_redmine_username(self.config)
        except tracker_identity.TrackerIdentityError as exc:
            self.events.event(
                "tracker_account", tool="redmine", ok=False, error=exc.code
            )
            return {"ok": False, "error": exc.code}
        except Exception as exc:  # noqa: BLE001 - 取得の失敗で画面を止めない
            self.events.event(
                "tracker_account",
                tool="redmine",
                ok=False,
                error=type(exc).__name__,
            )
            return {"ok": False, "error": "unexpected"}
        self.events.event("tracker_account", tool="redmine", ok=True, error=None)
        increment_usage(self.config, "tracker_account")
        return {"ok": True, "login": login}

    def stop_background(self, timeout: float = 5.0) -> None:
        """テストや終了時に、裏の更新と自動整理を止めて待つ。"""
        self.organize_stop.set()
        self.ticket_feed.close(timeout)
        self.organize_wake.set()
        for thread in (self.organize_thread, self.refresh_thread):
            if thread is not None and thread.is_alive():
                thread.join(timeout=timeout)

    def clear_triage(self, days: int | None = None) -> dict[str, Any]:
        state = triage.clear_statuses(self.config)
        with self._state_lock("triage"):
            triage.apply_state(self.view, state)
            write_view(self.config, self.view)
            self.events.event("triage", case_id="*", status="active")
            increment_usage(self.config, "triage")
            view = self.view_for(days)
        self._wake_summary()
        return {"ok": True, "hidden": view.get("hidden"), "view": view}

    def set_sender_rule(
        self, thread_id: str, kind: str, days: int | None = None
    ) -> dict[str, Any]:
        if kind not in {"partner", "spam", "clear"}:
            raise ValueError("kind")
        thread = next(
            (
                item for item in self.view.get("threads") or []
                if isinstance(item, dict) and str(item.get("id")) == thread_id
            ),
            None,
        )
        if thread is None:
            raise ValueError("thread_id")
        email = triage.sender_email(thread)
        if not email:
            raise ValueError("sender_email")
        if kind == "spam" and thread.get("counterpart") in {"team", "internal"}:
            raise ValueError("internal_sender")
        state = triage.set_sender_rule(self.config, email, kind)
        with self._state_lock("triage"):
            triage.apply_state(self.view, state)
            write_view(self.config, self.view)
            self.events.event(
                "sender_rule",
                thread_id=thread_id,
                kind=triage.sender_rule(state, email) or "clear",
            )
            increment_usage(self.config, "sender_rule")
            view = self.view_for(days)
        self._wake_summary()
        return {
            "ok": True,
            "thread_id": thread_id,
            "kind": triage.sender_rule(state, email) or "clear",
            "view": view,
        }

    def refresh_status(self) -> dict[str, Any]:
        with self.refresh_lock:
            job = {
                "status": self.refresh_job.get("status"),
                "job_id": self.refresh_job.get("job_id") or 0,
                "reason": self.refresh_job.get("reason"),
                "manual": bool(self.refresh_job.get("manual")),
                "steps": [dict(step) for step in self.refresh_job.get("steps") or []],
                "detail": self.refresh_job.get("detail"),
                "error": self.refresh_job.get("error"),
                "started_at": self.refresh_job.get("started_at"),
                "finished_at": self.refresh_job.get("finished_at"),
            }
        job["generated_at"] = self.view.get("generated_at")
        job["organized"] = (self.view.get("meta") or {}).get("organized")
        job["locks"] = self.lock_status()
        app = self.config.get("app") if isinstance(self.config.get("app"), dict) else {}
        display = str(app.get("auto_refresh_display") or "compact").lower()
        job["display"] = display if display in settings.ORGANIZE_DISPLAYS else "compact"
        return job

    def start_refresh(
        self,
        reason: str = "refresh",
        progress: Callable[[str, str, str], None] | None = None,
        *,
        summaries: bool = True,
        previous_view: dict[str, Any] | None = None,
        preserve_summaries_on_failure: bool = False,
    ) -> int | None:
        with self.refresh_lock:
            if self.refresh_job.get("status") == "running":
                return None
            self.refresh_seq += 1
            job_id = self.refresh_seq
            manual = reason in {"refresh", "manual"}
            self.refresh_job = {
                "status": "running",
                "job_id": job_id,
                "reason": reason,
                "manual": manual,
                "steps": _refresh_steps(),
                "detail": "開始",
                "error": None,
                "started_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                "finished_at": None,
            }
        self.events.event("refresh_start", job_id=job_id, reason=reason, manual=manual)

        def run() -> None:
            def report(stage: str, detail: str, status: str = "running") -> None:
                self._refresh_progress(stage, detail, status)
                printer = progress or self.console_progress
                if printer:
                    try:
                        printer(stage, detail, status)
                    except Exception:  # noqa: BLE001 - 表示で本体を止めない
                        pass

            try:
                self.refresh(
                    reason,
                    progress=report,
                    summaries=summaries,
                    previous_view=previous_view,
                    preserve_summaries_on_failure=preserve_summaries_on_failure,
                )
                with self.refresh_lock:
                    self.refresh_job["status"] = "done" if self.error is None else "error"
                    self.refresh_job["error"] = self.error
                    self.refresh_job["finished_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
            except Exception as exc:  # noqa: BLE001 - 画面に理由だけ返す
                with self.refresh_lock:
                    self.refresh_job["status"] = "error"
                    self.refresh_job["error"] = type(exc).__name__
                    self.refresh_job["finished_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

        thread = threading.Thread(target=run, daemon=True, name="sb-refresh")
        self.refresh_thread = thread
        thread.start()
        return job_id

    def _organize_settings(self) -> dict[str, Any]:
        ai = self.config.get("ai")
        cfg = ai if isinstance(ai, dict) else {}
        sources = self.config.get("sources")
        source_cfg = sources if isinstance(sources, dict) else {}
        outlook = source_cfg.get("outlook")
        outlook_cfg = outlook if isinstance(outlook, dict) else {}

        def number(key: str, default: int, *, low: int = 1, high: int = 86400) -> int:
            try:
                return max(low, min(high, int(cfg.get(key, default))))
            except (TypeError, ValueError):
                return default

        days = number("organize_days", int(outlook_cfg.get("overlap_days") or 7), low=1, high=30)
        return {
            "enabled": bool(cfg.get("organize_enabled", True)),
            "days": days,
            "interval": number("organize_interval_seconds", 60, low=0),
            "summary": number("organize_summary_seconds", 1800, low=0),
            "diff": number("organize_diff_seconds", 300, low=0),
            "batch": number("organize_batch_threads", 10, low=1, high=50),
            "jitter": number("organize_jitter_seconds", 60, low=0, high=300),
        }

    def start_organizer(self, progress: Callable[[str, str, str], None] | None = None) -> bool:
        """7日分を少しずつ分類し、要約と差分を定期的に更新する。"""
        self.organizer_progress = progress
        settings = self._organize_settings()
        if not settings["enabled"] or settings["interval"] <= 0:
            return False
        if self.organize_thread is not None and self.organize_thread.is_alive():
            return False
        self.organize_stop.clear()
        self.organize_thread = threading.Thread(
            target=self._organizer_loop,
            args=(settings, progress),
            daemon=True,
            name="sb-organizer",
        )
        self.organize_thread.start()
        return True

    def _organizer_loop(
        self, settings: dict[str, Any], progress: Callable[[str, str, str], None] | None
    ) -> None:
        first = True
        jitter_done = False
        stagnant = 0
        while not self.organize_stop.is_set():
            # 設定画面で変えた間隔と表示方法を、再起動なしで使う。
            settings = self._organize_settings()
            if not settings["enabled"] or settings["interval"] <= 0:
                if self.organize_wake.wait(60):
                    self.organize_wake.clear()
                continue
            if not jitter_done:
                # 多数の端末が起動直後に同じ時刻へ集中しないよう、最初だけばらつかせる。
                jitter_done = True
                jitter = float(settings.get("jitter") or 0)
                if jitter > 0:
                    self.organize_wake.wait(random.uniform(0, jitter))
                    self.organize_wake.clear()
                    if self.organize_stop.is_set():
                        break
            remaining = llm_gate.cooldown_remaining()
            if remaining > 0:
                # 429 や 5xx のあとは、接続先が落ち着くまで自動整理を送らない。
                if self.organize_wake.wait(min(remaining, 60.0)):
                    self.organize_wake.clear()
                continue
            meta = self.view.get("meta") if isinstance(self.view.get("meta"), dict) else {}
            digest_days = meta.get("digest_days")
            ai_cfg = self.config.get("ai") if isinstance(self.config.get("ai"), dict) else {}
            digest_target = min(settings["days"], digest_store.KEEP_DAYS)
            digest_backlog = bool(ai_cfg.get("enabled")) and isinstance(digest_days, int) and digest_days < digest_target
            elapsed = time.monotonic() - self.last_summary_at
            summaries = first or digest_backlog or settings["summary"] <= 0 or elapsed >= settings["summary"]
            organized_before = meta.get("organized") if isinstance(meta.get("organized"), dict) else {}
            done_before = int(organized_before.get("threads") or 0)
            started = self._organize_tick(settings, summaries, progress)
            if not started:
                # 別のビルドが動いている。待たずに回すと設定表示の読み取りを圧迫する。
                wait = min(60, max(5, int(settings.get("interval") or 5)))
                if self.organize_wake.wait(wait):
                    self.organize_wake.clear()
                continue
            if summaries:
                self.last_summary_at = time.monotonic()
            meta = self.view.get("meta") if isinstance(self.view.get("meta"), dict) else {}
            organized = meta.get("organized") if isinstance(meta.get("organized"), dict) else {}
            backlog = bool(organized.get("partial", True))
            done_after = int(organized.get("threads") or 0)
            if done_after > done_before:
                stagnant = 0
            elif started and backlog:
                # 進まないまま回数を重ねない。60秒 → 120秒 → … → 30分。
                stagnant = min(stagnant + 1, 5)
            if backlog:
                wait = organizer_wait(
                    settings, backlog=True, stagnant=stagnant, summary_age=0.0
                )
            else:
                stagnant = 0
                wait = organizer_wait(
                    settings,
                    backlog=False,
                    stagnant=0,
                    summary_age=time.monotonic() - self.last_summary_at,
                )
            first = False
            if wait <= 0:
                continue
            if self.organize_wake.wait(wait):
                self.organize_wake.clear()
            # タイムアウトでもループを続ける。以前はここで break していたため、
            # 最初の整理が終わると自動整理が止まっていた。
            continue

    def _organize_tick(
        self,
        settings: dict[str, Any],
        summaries: bool,
        progress: Callable[[str, str, str], None] | None,
    ) -> bool:
        with self.refresh_lock:
            if self.refresh_job.get("status") == "running":
                return False
            self.refresh_seq += 1
            job_id = self.refresh_seq
            self.refresh_job = {
                "status": "running",
                "job_id": job_id,
                "reason": "organize",
                "manual": False,
                "steps": _refresh_steps(),
                "detail": "自動整理を開始",
                "error": None,
                "started_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                "finished_at": None,
            }
        self.events.event("refresh_start", job_id=job_id, reason="organize", manual=False)

        def report(stage: str, detail: str, status: str = "running") -> None:
            self._refresh_progress(stage, detail, status)
            if progress:
                try:
                    progress(stage, detail, status)
                except Exception:  # noqa: BLE001 - 表示で本体を止めない
                    pass

        try:
            try:
                ai_available = LLMClient(self.config).enabled()
            except Exception:  # noqa: BLE001 - 設定の不備で整理を止めない
                ai_available = False
            self.refresh(
                "organize",
                progress=report,
                classify_limit=settings["batch"],
                summaries=summaries,
                previous_view=self.view,
                organize_days=settings["days"],
                preserve_summaries_on_failure=ai_available,
            )
            with self.refresh_lock:
                self.refresh_job["status"] = "done" if self.error is None else "error"
                self.refresh_job["error"] = self.error
                self.refresh_job["finished_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
            return True
        except Exception as exc:  # noqa: BLE001 - 画面に理由だけ返す
            with self.refresh_lock:
                self.refresh_job["status"] = "error"
                self.refresh_job["error"] = type(exc).__name__
                self.refresh_job["finished_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
            return False

    def tune_status(self) -> dict[str, Any]:
        with self.tune_lock:
            job = {
                "status": self.tune.get("status"),
                "auto": bool(self.tune.get("auto")),
                "steps": [dict(step) for step in self.tune.get("steps") or []],
                "result": self.tune.get("result"),
                "error": self.tune.get("error"),
                "started_at": self.tune.get("started_at"),
            }
        job["profile"] = ai_tune.profile_status(self.config)
        job["learned"] = ai_tune.learned_status(self.config)
        return job

    def _tune_progress(self, step: dict[str, Any]) -> None:
        with self.tune_lock:
            for index, current in enumerate(self.tune.get("steps") or []):
                if current.get("id") == step.get("id"):
                    self.tune["steps"][index] = dict(step)
                    return

    def start_tune(self, auto: bool = False) -> bool:
        with self.tune_lock:
            if self.tune.get("status") == "running":
                return False
            self.tune = {
                "status": "running",
                "auto": bool(auto),
                "steps": ai_tune.plan_steps(),
                "result": None,
                "error": None,
                "started_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            }

        def run() -> None:
            try:
                if auto:
                    jitter = float(self._organize_settings().get("jitter") or 0)
                    if jitter > 0:
                        self.organize_stop.wait(random.uniform(0, jitter))
                result = ai_tune.calibrate(self.config, progress=self._tune_progress)
                with self.tune_lock:
                    self.tune.update(status="done", result=result, steps=result.get("steps") or [], error=None)
            except Exception as exc:  # noqa: BLE001 - 画面に理由だけ返す
                with self.tune_lock:
                    self.tune.update(status="error", error=type(exc).__name__)
            # 自動の検査は利用者の操作ではないため数えない。
            if not auto:
                increment_usage(self.config, "ai_tune")

        threading.Thread(target=run, daemon=True, name="sb-ai-tune").start()
        return True

    def apply_tune(self, suggestions: dict[str, Any]) -> dict[str, Any]:
        result = ai_tune.apply_suggestions(self.config, suggestions)
        # 設定はメモリ上の config にも反映済み。次の整理で要約を作り直す。
        self.last_summary_at = 0.0
        self.organize_wake.set()
        return result


class Handler(BaseHTTPRequestHandler):
    server_version = f"SituationBoard/{__version__}"
    state: ViewState
    web_dir: Path
    auth_token: str = ""
    asset_nonce: str = ""
    shutdown_event: threading.Event | None = None
    heartbeat_touch: Callable[[str], None] | None = None
    heartbeat_leave: Callable[[str], None] | None = None
    _status_log_lock = threading.Lock()
    _last_status_log = 0.0
    _security_headers = {
        "Content-Security-Policy": (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; "
            "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'self'"
        ),
        "Referrer-Policy": "no-referrer",
        "X-Frame-Options": "DENY",
    }

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self._status = int(status)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in self._security_headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value: Any) -> None:
        self._send(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _asset(self, name: str, content_type: str) -> None:
        path = self.web_dir / name
        if not path.is_file():
            self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            return
        self._send(HTTPStatus.OK, path.read_bytes(), content_type)

    def _index(self) -> None:
        path = self.web_dir / "index.html"
        if not path.is_file():
            self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            return
        nonce = self.asset_nonce or __version__
        text = path.read_text(encoding="utf-8")
        # 同じ版を再起動しても、ブラウザが古い JS をメモリから使わないようにする。
        text = re.sub(
            r'(src|href)="/([^"?]+)"',
            lambda match: f'{match.group(1)}="/{match.group(2)}?v={nonce}"',
            text,
        )
        self._send(HTTPStatus.OK, text.encode("utf-8"), "text/html; charset=utf-8")

    def _host_ok(self) -> bool:
        return urlparse(f"//{self.headers.get('Host') or ''}").hostname in {
            "127.0.0.1",
            "localhost",
        }

    def _cookie_token(self) -> str:
        raw = self.headers.get("Cookie") or ""
        for part in raw.split(";"):
            name, _, value = part.strip().partition("=")
            if name == "sb_token":
                return value
        return ""

    def _token_ok(self) -> bool:
        expected = self.auth_token or ""
        supplied = self.headers.get("X-SituationBoard-Token") or self._cookie_token()
        if not expected or not supplied:
            return False
        return hmac.compare_digest(supplied, expected)

    def _reject_unauthenticated(self) -> None:
        path = urlparse(self.path).path
        if path == "/data.js" or path.startswith("/api/"):
            self._json(HTTPStatus.UNAUTHORIZED, {"error": "unauthorized"})
        else:
            self._send(
                HTTPStatus.UNAUTHORIZED,
                "unauthorized\n".encode("utf-8"),
                "text/plain; charset=utf-8",
            )

    def _exchange_token(self) -> bool:
        """URL のトークンを HttpOnly Cookie に移し、URL から消す。"""
        query = parse_qs(urlparse(self.path).query)
        supplied = (query.get("token") or [""])[0]
        if not supplied:
            return False
        if not self.auth_token or not hmac.compare_digest(supplied, self.auth_token):
            self._reject_unauthenticated()
            return True
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", "/")
        self.send_header(
            "Set-Cookie",
            f"sb_token={self.auth_token}; Path=/; HttpOnly; SameSite=Strict",
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        return True

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True
        parsed = urlparse(origin)
        if parsed.hostname not in {"127.0.0.1", "localhost"} or parsed.scheme != "http":
            return False
        return parsed.port == self.server.server_address[1]

    def do_GET(self) -> None:  # noqa: N802
        if not self._host_ok():
            self._json(HTTPStatus.FORBIDDEN, {"error": "host"})
            return
        path = urlparse(self.path).path
        if path in {"/", "/index.html"} and self._exchange_token():
            return
        # 死活確認とアイコンだけは、Cookie を配る前でも読めるようにする。
        if path not in {"/healthz", "/versionz", "/favicon.ico"} and not self._token_ok():
            self._reject_unauthenticated()
            return
        if path in {"/", "/index.html"}:
            self._index()
            return
        if path in {"/sb.css", "/motion.css"}:
            self._asset(path[1:], "text/css; charset=utf-8")
            return
        if path == "/help.js":
            self._asset("help.js", "application/javascript; charset=utf-8")
            return
        if path == "/sb.js":
            self._asset("sb.js", "application/javascript; charset=utf-8")
            return
        if path == "/app.js":
            self._asset("app.js", "application/javascript; charset=utf-8")
            return
        if path == "/favicon.ico":
            self._asset("favicon.ico", "image/x-icon")
            return
        if path == "/data.js":
            view = self.state.view_for()
            # 画面が実際に読んだ時点を、次の「前回」にする。
            self.state.mark_changes_seen()
            update_cfg = self.state.config.get("update")
            update_cfg = update_cfg if isinstance(update_cfg, dict) else {}
            try:
                interval_hours = int(update_cfg.get("check_interval_hours", 24))
            except (TypeError, ValueError):
                interval_hours = 24
            meta = {
                "version": __version__,
                "mode": "dummy" if view.get("meta", {}).get("source") == "dummy" else "live",
                "generated_at": view.get("generated_at"),
                "update_enabled": bool(update_cfg.get("enabled", False)),
                "update_interval_hours": max(1, min(720, interval_hours)),
            }
            body = (
                "window.SB_DATA = " + _script_json(view) + ";\n"
                "window.SB_META = " + _script_json(meta) + ";\n"
            )
            self._send(HTTPStatus.OK, body.encode("utf-8"), "application/javascript; charset=utf-8")
            return
        if path == "/api/view":
            query = parse_qs(urlparse(self.path).query)
            raw_days = (query.get("days") or [None])[0]
            try:
                days = int(raw_days) if raw_days is not None else None
            except (TypeError, ValueError):
                days = None
            self._json(HTTPStatus.OK, self.state.view_for(days))
            return
        if path == "/api/outlook/folders":
            try:
                from . import sources as mail_sources

                folders = mail_sources.list_folders(self.state.config)
                self._json(HTTPStatus.OK, {"ok": True, "folders": folders})
            except Exception as exc:  # noqa: BLE001 - 画面には理由だけを返す
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": type(exc).__name__},
                )
            return
        if path == "/api/archive/status":
            try:
                archive_status = mail_archive.status(self.state.config)
                archive_status.update(mail_archive.runtime_status())
            except Exception:  # noqa: BLE001 - 状態が読めなくても検索は止めない
                archive_status = {"state": "error", "running": False}
            self._json(HTTPStatus.OK, archive_status)
            return
        if path == "/api/search":
            params = parse_qs(urlparse(self.path).query, keep_blank_values=True)
            text = (params.get("q") or [""])[0]
            raw_limit = (params.get("limit") or [None])[0]
            try:
                limit = int(raw_limit) if raw_limit is not None else 20
            except (TypeError, ValueError):
                limit = 20
            limit = max(1, min(50, limit))
            raw_offset = (params.get("offset") or [None])[0]
            try:
                offset = int(raw_offset) if raw_offset is not None else 0
            except (TypeError, ValueError):
                offset = 0
            offset = max(0, offset)
            raw_scopes = (params.get("scopes") or [None])[0]
            raw_fields = (params.get("fields") or [None])[0]
            raw_sort = (params.get("sort") or [None])[0]
            sort = (
                raw_sort
                if raw_sort in ("relevance", "newest", "due")
                else "relevance"
            )
            scopes = (
                [item.strip().lower() for item in raw_scopes.split(",") if item.strip()]
                if raw_scopes is not None
                else None
            )
            fields = (
                [item.strip().lower() for item in raw_fields.split(",") if item.strip()]
                if raw_fields is not None
                else None
            )
            if scopes == [] or fields == []:
                self._json(HTTPStatus.BAD_REQUEST, {"error": "empty_selection"})
                return
            started = time.perf_counter()
            metrics: dict[str, Any] = {}
            phases: dict[str, Any] = {
                "lock_wait_ms": 0,
                "prepare_ms": 0,
                "index_search_ms": 0,
                "archive_search_ms": 0,
                "archive_mode": "skipped",
            }
            try:
                source = self.state.search_source
                lock_started = time.perf_counter()
                with source.lock:
                    phases["lock_wait_ms"] = int((time.perf_counter() - lock_started) * 1000)
                    prepare_started = time.perf_counter()
                    try:
                        metrics = source.prepare(self.state) or {}
                    finally:
                        phases["prepare_ms"] = int(
                            (time.perf_counter() - prepare_started) * 1000
                        )
                    issue_revision = source.issues
                    issue_info, catalog_partial = source.issue_info, source.catalog_partial
                    message_threads = source.message_threads
                    hidden_keys = source.hidden
                    index_started = time.perf_counter()
                    try:
                        result = search_store.search(
                            self.state.config, text, limit=limit, offset=offset, scopes=scopes, fields=fields, sort=sort,
                            all_keys=bool(message_threads) and (scopes is None or "mail" in scopes),
                        )
                    finally:
                        phases["index_search_ms"] = int(
                            (time.perf_counter() - index_started) * 1000
                        )
                # 保管庫との重複除外には全件を使い、画面に返すキーだけを制限する。
                keys = result.get("keys") or []
                if len(keys) > search_store.MAX_KEYS:
                    result["keys"] = keys[:search_store.MAX_KEYS]
                    result["keys_truncated"] = True
                # 表示窓の外は、検索用の保管庫から足す。
                # 索引の一致を先に、保管の一致を後に続け、索引の一致に出た
                # メッセージは保管側から除いて、件数とページを合わせる。
                if (
                    text.strip()
                    and result.get("state") != "error"
                    and (scopes is None or "mail" in scopes)
                ):
                    index_total = int(result.get("total") or 0)
                    page = list(result.get("results") or [])
                    archive_offset = max(0, offset - index_total)
                    archive_limit = max(0, limit - len(page))
                    matched_keys = set(keys)
                    if scopes is not None and "hidden" not in scopes:
                        matched_keys.update(hidden_keys)
                    matched_keys.update(
                        str(hit.get("key"))
                        for hit in page
                        if hit.get("kind") == "mail" and hit.get("key")
                    )
                    exclude_ids = [
                        message_id
                        for message_id, key in message_threads.items()
                        if key in matched_keys
                    ]
                    archive_started = time.perf_counter()
                    try:
                        archive = mail_archive.search(
                            self.state.config,
                            text,
                            limit=archive_limit,
                            fields=fields,
                            offset=archive_offset,
                            sort=sort,
                            exclude_ids=exclude_ids,
                        )
                        phases["archive_mode"] = str(archive.get("mode") or "none")
                    except Exception:  # noqa: BLE001 - 保管の失敗で検索を止めない
                        archive = {}
                        result["partial"] = True
                        phases["archive_mode"] = "error"
                    finally:
                        phases["archive_search_ms"] = int(
                            (time.perf_counter() - archive_started) * 1000
                        )
                    archive_total = int(archive.get("total") or 0)
                    archive_hits = list(archive.get("hits") or [])[:archive_limit]
                    for hit in archive_hits:
                        if hit.get("entry_id"):
                            hit["local_action"] = {
                                "kind": "open_mail",
                                "entry_id": str(hit.get("entry_id")),
                                "store_id": str(hit.get("store_id") or ""),
                            }
                        page.append(hit)
                    combined = index_total + archive_total
                    result["results"] = page
                    result["total"] = combined
                    result["count"] = combined
                    result["archive_total"] = archive_total
                    if archive_total and result.get("state") == "empty":
                        result["state"] = "ready"
                if hasattr(self.state, "ticket_feed") and (scopes is None or "issue" in scopes):
                    if issue_revision != self.state.ticket_feed.snapshot().get("issue_revision"):
                        raise RuntimeError("visibility changed")
                    result["issue_search_revision"] = issue_revision
                    if catalog_partial:
                        result["catalog_partial"] = True
                    for hit in result.get("results", []):
                        if hit.get("kind") == "issue":
                            hit["issue"] = issue_info.get(hit["key"])
            except Exception as exc:  # noqa: BLE001 - 画面には JSON だけを返す
                self.state.events.event(
                    "search",
                    **phases,
                    index_sync_ms=int(metrics.get("index_sync_ms") or 0),
                    query_length=len(text),
                    hits=0,
                    limit=limit,
                    offset=offset,
                    index_state="error",
                    index_mode="error",
                    error=type(exc).__name__,
                    sort=sort,
                    duration_ms=int((time.perf_counter() - started) * 1000),
                )
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "search_failed"})
                return
            self.state.events.event(
                "search",
                **metrics,
                **phases,
                partial=bool(result.get("partial")), archive_total=result.get("archive_total", 0),
                selected_mail=scopes is None or "mail" in scopes, selected_issue=scopes is None or "issue" in scopes,
                query_length=len(text),
                hits=int(result.get("total") or 0),
                limit=limit,
                offset=offset,
                index_state=str(result.get("state") or ""),
                index_mode=str(result.get("mode") or ""),
                scope_count=len(scopes) if scopes else 0,
                field_count=len(fields) if fields else 0,
                sort=sort,
                duration_ms=int((time.perf_counter() - started) * 1000),
            )
            if result.get("state") == "error":
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "search_failed"})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/refresh/status":
            self._json(HTTPStatus.OK, self.state.refresh_status())
            return
        if path == "/api/doctor":
            result = doctor.run_checks(self.state.config)
            save_doctor(self.state.config, result)
            increment_usage(self.state.config, "doctor")
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/logs":
            self._json(HTTPStatus.OK, {"dir": str(logs_dir(self.state.config)), "files": list_logs(self.state.config)})
            return
        if path == "/api/ai/calibration":
            self._json(HTTPStatus.OK, self.state.tune_status())
            return
        if path == "/api/settings":
            self._json(HTTPStatus.OK, settings.settings_view(self.state.config))
            return
        if path == "/api/update/status":
            query = parse_qs(urlparse(self.path).query)
            force = (query.get("force") or ["0"])[0] in {"1", "true", "yes"}
            started = time.monotonic()
            try:
                result = update_check.status(self.state.config, force=force)
            except Exception as exc:  # noqa: BLE001 - 画面には理由だけを返す
                result = {
                    "ok": False,
                    "available": False,
                    "reason": "check_failed",
                    "error": type(exc).__name__,
                }
            # 画面からの確認と実行を、持ち帰りの events.jsonl だけで追えるようにする。
            # 版数と理由コードだけを残し、共有パスや URL は残さない。
            self.state.events.event(
                "update_check",
                force=force,
                ok=bool(result.get("ok")),
                available=bool(result.get("available")),
                configured=bool(result.get("configured")),
                current=_safe_version(result.get("current")),
                latest=_safe_version(result.get("latest")),
                reason=_safe_choice(result.get("reason"), UPDATE_REASONS),
                duration_ms=int((time.monotonic() - started) * 1000),
            )
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/first-run":
            self._json(HTTPStatus.OK, first_run_info(self.state.config) or {})
            return
        if path == "/healthz":
            self._send(HTTPStatus.OK, b"ok", "text/plain; charset=utf-8")
            return
        if path == "/versionz":
            # 画面が更新後に版を確かめるためだけに使う。認証は要らないが、
            # 127.0.0.1 の Host だけを受け付け、返すのは版数だけにする。
            self._json(HTTPStatus.OK, {"version": __version__})
            return
        self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def _payload_days(self, payload: dict[str, Any]) -> int | None:
        value = payload.get("days")
        if value is None:
            return None
        try:
            return max(1, min(90, int(value)))
        except (TypeError, ValueError):
            return None

    def do_POST(self) -> None:  # noqa: N802
        if not self._host_ok():
            self._json(HTTPStatus.FORBIDDEN, {"error": "host"})
            return
        path = urlparse(self.path).path
        if not self._token_ok():
            self._reject_unauthenticated()
            return
        if not self._origin_ok():
            self._json(HTTPStatus.FORBIDDEN, {"error": "origin"})
            return
        if path == "/api/heartbeat":
            payload = self._read_json() or {}
            touch = getattr(self, "heartbeat_touch", None)
            if touch is not None:
                touch(str(payload.get("id") or "default")[:80])
            self._json(HTTPStatus.OK, {"ok": True})
            return
        if path == "/api/leave":
            payload = self._read_json() or {}
            leave = getattr(self, "heartbeat_leave", None)
            if leave is not None:
                leave(str(payload.get("id") or "default")[:80])
            self._json(HTTPStatus.OK, {"ok": True})
            return
        if path == "/api/shutdown":
            # 応答を返してから止める。URL と起動トークンは本文に入れない。
            self._json(HTTPStatus.ACCEPTED, {"ok": True})
            event = getattr(self, "shutdown_event", None)
            if event is not None:
                event.set()
            else:
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if path == "/api/refresh":
            view = self.state.refresh("refresh")
            self._json(
                HTTPStatus.OK if self.state.error is None else HTTPStatus.INTERNAL_SERVER_ERROR,
                {"ok": self.state.error is None, "error": self.state.error, "generated_at": view.get("generated_at")},
            )
            return
        if path == "/api/refresh/start":
            job_id = self.state.start_refresh("refresh")
            if job_id is None:
                self._json(HTTPStatus.CONFLICT, {"ok": False, "error": "running"})
                return
            self._json(HTTPStatus.ACCEPTED, {"ok": True, "status": "running", "job_id": job_id})
            return
        if path == "/api/client-info":
            payload = self._read_json() or {}
            animations = payload.get("animations_enabled")
            self.state.events.event(
                "browser",
                user_agent=str(payload.get("user_agent") or "")[:240],
                fetch=bool(payload.get("fetch")),
                promise=bool(payload.get("promise")),
                url_search_params=bool(payload.get("url_search_params")),
                reduced_motion=bool(payload.get("reduced_motion")),
                animations_enabled=animations if isinstance(animations, bool) else None,
            )
            self._json(HTTPStatus.OK, {"ok": True})
            return
        if path == "/api/client-error":
            payload = self._read_json() or {}
            self.state.events.event(
                "client_error",
                message=str(payload.get("message") or "")[:240],
                source=str(payload.get("source") or "")[:120],
                line=int(payload.get("line") or 0),
                column=int(payload.get("column") or 0),
            )
            self._json(HTTPStatus.OK, {"ok": True})
            return
        if path == "/api/client-event":
            payload = self._read_json() or {}
            name = str(payload.get("event") or "")
            # 画面から受け取るのは、件数と真偽値だけ。検索語、件名、本文、宛先は受けない。
            if name == "activity":
                if not self.state.activity.client(payload):
                    self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "unknown_event"})
                    return
            elif name == "search_filter":
                route = payload.get("route")
                if isinstance(route, str) and route in {"search_reuse", "search_first", "search_data",
                                                        "search_archive", "search_conditions"}:
                    activity.observe(self.state, route)
                panels = payload.get("panels")
                counts: dict[str, int] = {}
                if isinstance(panels, dict):
                    for key in ("action", "brief", "weekly", "split", "schedule", "act", "wait", "read", "hidden"):
                        if key in panels:
                            try:
                                counts[key] = max(0, int(panels.get(key) or 0))
                            except (TypeError, ValueError):
                                counts[key] = 0
                self.state.events.event(
                    "search_filter",
                    panels=counts,
                    zero_panels=sum(1 for value in counts.values() if value == 0),
                    total=max(0, int(payload.get("total") or 0)),
                )
            elif name == "search_ime":
                self.state.events.event(
                    "search_ime",
                    composition_guard=bool(payload.get("composition_guard")),
                    search_deferred=max(0, int(payload.get("search_deferred") or 0)),
                )
            elif name == "update_notice":
                action = _safe_choice(
                    payload.get("action"),
                    frozenset({"prompted", "snoozed", "skipped", "opened", "apply_clicked"}),
                )
                if action is None:
                    self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "invalid_action"})
                    return
                self.state.events.event(
                    "update_notice",
                    action=action,
                    version=_safe_version(payload.get("version")),
                    critical=bool(payload.get("critical")),
                    source=_safe_choice(
                        payload.get("source"), frozenset({"card", "settings", "about"})
                    ),
                )
            elif name == "settings_open":
                source = _safe_choice(
                    payload.get("source"), frozenset({"first_run", "user", "update", "about"})
                )
                tab = _safe_choice(payload.get("tab"), SETTINGS_TABS)
                if source is None or tab is None:
                    self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "invalid_payload"})
                    return
                self.state.events.event(
                    "settings_open",
                    source=source,
                    tab=tab,
                    update_available=bool(payload.get("update_available")),
                )
            elif name == "about":
                action = _safe_choice(payload.get("action"), frozenset({"link"}))
                link = _safe_choice(
                    payload.get("link"), frozenset({"home", "releases", "issues", "license"})
                )
                if action is None or link is None:
                    self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "invalid_payload"})
                    return
                self.state.events.event("about", action=action, link=link)
            else:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "unknown_event"})
                return
            self._json(HTTPStatus.OK, {"ok": True})
            return
        if path == "/api/logs/bundle":
            try:
                activity.observe(self.state, "export")
                result = bundle_logs(self.state.config)
                self._json(HTTPStatus.OK, result)
            except Exception as exc:  # noqa: BLE001
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
            return
        if path == "/api/settings/reset-display":
            payload = self._read_json()
            if payload is None or payload.get("confirm") is not True:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "confirm_required"})
                return
            try:
                result = self.state.reset_display()
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/settings/account":
            result = self.state.detect_outlook_account()
            if result.get("ok"):
                status = HTTPStatus.OK
            elif result.get("error") == "unsupported_platform":
                status = HTTPStatus.NOT_IMPLEMENTED
            elif result.get("error") == "dummy_data":
                status = HTTPStatus.BAD_REQUEST
            else:
                status = HTTPStatus.BAD_GATEWAY
            self._json(status, result)
            return
        if path in {"/api/work/comment/draft", "/api/work/comment/review", "/api/work/comment/send"}:
            payload = self._read_json()
            if not payload or self.headers.get_content_type() != "application/json":
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            try:
                result = self.state.reply_comment(path.rsplit("/", 1)[1], payload)
                activity.observe(self.state, "comment", action=path.rsplit("/", 1)[1], status=result.get("status"),
                                 ai=result.get("ai"), matches=len(result.get("matches") or []),
                                 count=len(result["covered"]) if "covered" in result else None)
            except (ticket_source.TicketError, OSError, sqlite3.Error, AttributeError, KeyError, TypeError, ValueError):
                activity.observe(self.state, "comment", action=path.rsplit("/", 1)[1], status="rejected")
                self._json(HTTPStatus.CONFLICT, {"ok": False, "error": "comment_unavailable"})
                return
            self._json(HTTPStatus.OK, {"ok": True, "result": result})
            return
        if path in {"/api/work/proposal", "/api/work/compare"}:
            payload = self._read_json()
            if not isinstance(payload, dict):
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            try:
                result = self.state.inspect_work(payload, compare=path.endswith("/compare"))
                activity.observe(self.state, path.rsplit("/", 1)[1], action=payload.get("mode"), status="ok",
                                 complete=result.get("complete"), semantic=result.get("semantic"), count=result.get("count"),
                                 ai=result.get("ai"), blocked=result.get("blocked"), matches=len(result.get("matches") or []),
                                 duplicates=len(result.get("duplicates") or []))
            except (ticket_source.TicketError, OSError, sqlite3.Error, AttributeError, KeyError, TypeError, ValueError):
                activity.observe(self.state, path.rsplit("/", 1)[1], status="rejected")
                self._json(HTTPStatus.CONFLICT, {"ok": False, "error": "work_unavailable"})
                return
            self._json(HTTPStatus.OK, {"ok": True, "result": result})
            return
        if path == "/api/work/recheck":
            if not isinstance(self._read_json(), dict) or not self.state.ticket_feed.snapshot().get("projects"):
                self._json(HTTPStatus.CONFLICT, {"ok": False, "error": "ticket_disabled"})
                return
            self.state.ticket_feed.refresh()
            self._json(HTTPStatus.ACCEPTED, {"ok": True})
            return
        if path == "/api/work/todos":
            if (self._read_json() != {} or self.headers.get_content_type() != "application/json"
                    or self.state.force_dummy or not flag_sync.can_read(self.state.config)
                    or not self.state.todo_lock.acquire(blocking=False)):
                self._json(HTTPStatus.CONFLICT, {"status": "failed"})
                return
            started = time.monotonic()
            try:
                result = flag_sync.todo_view()
                activity.observe(self.state, "todo_view", status=result["status"], count=result.get("count"),
                                 reason=result.get("reason"), duration_ms=int((time.monotonic() - started) * 1000))
                self._json(HTTPStatus.OK, result)
            finally:
                self.state.todo_lock.release()
            return
        if path in {"/api/work/flag", "/api/settings/flag-probe"}:
            payload = self._read_json()
            if not isinstance(payload, dict) or self.headers.get_content_type() != "application/json" or self.state.force_dummy:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            if path == "/api/settings/flag-probe":
                probe = flag_sync.run({"mode": "probe"})
                activity.observe(self.state, "probe", status=probe.get("status"), reason=probe.get("reason"))
                self._json(HTTPStatus.OK, probe)
                return
            try:
                view, statuses = self.state.change_flag(payload, self._payload_days(payload))
            except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as exc:
                activity.observe(self.state, "flag", action=payload.get("action"), ref=payload.get("key"),
                                 status="rejected", reason=str(exc) if isinstance(exc, ValueError) else "storage")
                self._json(HTTPStatus.CONFLICT, {"ok": False, "error": "flag_unavailable"})
                return
            self._json(HTTPStatus.OK, {"ok": True, "view": view, "statuses": statuses})
            return
        if path == "/api/work":
            payload = self._read_json()
            if not isinstance(payload, dict):
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            try:
                view, url = self.state.change_work(payload, self._payload_days(payload))
                activity.observe(self.state, "work", status="ok", action=payload.get("action"))
            except (TypeError, ValueError):
                activity.observe(self.state, "work", status="rejected", action=payload.get("action"))
                self._json(HTTPStatus.CONFLICT, {"ok": False, "error": "work_target"})
                return
            except (OSError, sqlite3.Error):
                activity.observe(self.state, "work", status="failed", action=payload.get("action"), reason="storage")
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "storage"})
                return
            self._json(HTTPStatus.OK, {"ok": True, "view": view, "url": url})
            return
        if path == "/api/settings/tickets":
            payload = self._read_json()
            if not isinstance(payload, dict) or self.state.force_dummy:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "ticket_disabled"})
                return
            started = time.monotonic()
            result = ticket_source.inspect_connection(self.state.config, payload)
            projects = result.get("projects") or []
            activity.observe(self.state, "ticket_check", action=payload.get("action"), service=payload.get("service"),
                             duration_ms=int((time.monotonic() - started) * 1000),
                             status="ok" if result.get("ok") else "failed", projects=len(projects),
                             failed=sum(p.get("status") not in (None, "ok", "empty") for p in projects),
                             empty=sum(p.get("status") == "empty" for p in projects))
            self._json(HTTPStatus.OK if result["ok"] else HTTPStatus.BAD_REQUEST, result)
            return
        if path == "/api/settings/tracker-account":
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            result = self.state.fetch_tracker_account(
                str(payload.get("tool") or "redmine")
            )
            if result.get("ok"):
                status = HTTPStatus.OK
            elif result.get("error") in {"unsupported_tool", "not_configured"}:
                status = HTTPStatus.BAD_REQUEST
            else:
                status = HTTPStatus.BAD_GATEWAY
            self._json(status, result)
            return
        if path in {"/api/triage", "/api/triage/case"}:
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            case_id = str(payload.get("case_id") or "")
            status = str(payload.get("status") or "")
            reason = str(payload.get("reason") or "")
            try:
                result = self.state.set_case_status(
                    case_id, status, reason, days=self._payload_days(payload)
                )
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/triage/thread":
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            thread_id = str(payload.get("thread_id") or "")
            status = str(payload.get("status") or "")
            reason = str(payload.get("reason") or "")
            try:
                result = self.state.set_thread_status(
                    thread_id, status, reason, days=self._payload_days(payload)
                )
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/triage/threads":
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            raw_ids = payload.get("thread_ids")
            thread_ids = [str(value) for value in raw_ids] if isinstance(raw_ids, list) else []
            status = str(payload.get("status") or "done")
            reason = str(payload.get("reason") or "")
            try:
                result = self.state.set_threads_status(
                    thread_ids, status, reason, days=self._payload_days(payload)
                )
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/triage/threads/undo":
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            token = str(payload.get("token") or "")
            try:
                result = self.state.undo_triage_bulk(
                    token, days=self._payload_days(payload)
                )
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/thread/split":
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            thread_id = str(payload.get("thread_id") or "")
            raw_ids = payload.get("message_ids")
            message_ids = [str(value) for value in raw_ids] if isinstance(raw_ids, list) else []
            try:
                result = self.state.split_thread(
                    thread_id, message_ids, days=self._payload_days(payload)
                )
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/thread/merge":
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            source_id = str(payload.get("source_id") or "")
            target_id = str(payload.get("target_id") or "")
            try:
                result = self.state.merge_threads(
                    source_id, target_id, days=self._payload_days(payload)
                )
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/thread/undo":
            payload = self._read_json() or {}
            try:
                result = self.state.undo_manual(days=self._payload_days(payload))
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/address-alias":
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            alias = str(payload.get("alias") or "")
            canonical = str(payload.get("canonical") or "")
            try:
                result = self.state.set_address_alias(
                    alias, canonical, days=self._payload_days(payload)
                )
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/settings":
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            try:
                result = self.state.save_settings(payload, days=self._payload_days(payload))
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/update/apply":
            payload = self._read_json()
            if payload is None or not payload.get("confirm"):
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "confirm_required"})
                return
            result = self.state.start_update()
            status = HTTPStatus.OK if result.get("ok") else HTTPStatus.CONFLICT
            self._json(status, result)
            return
        if path == "/api/effort":
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            thread_id = str(payload.get("thread_id") or "")
            model_id = str(payload.get("model_id") or "")
            try:
                result = self.state.set_thread_effort(
                    thread_id,
                    model_id=model_id,
                    minutes=payload.get("minutes"),
                    reset=bool(payload.get("reset")),
                    days=self._payload_days(payload),
                )
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/sender-rule":
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            thread_id = str(payload.get("thread_id") or "")
            kind = str(payload.get("kind") or "")
            try:
                result = self.state.set_sender_rule(
                    thread_id, kind, days=self._payload_days(payload)
                )
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/triage/restore-all":
            payload = self._read_json() or {}
            try:
                result = self.state.clear_triage(days=self._payload_days(payload))
            except OSError as exc:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/triage/restore":
            payload = self._read_json() or {}
            case_id = str(payload.get("case_id") or "")
            if not case_id:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "case_id"})
                return
            try:
                result = self.state.set_case_status(
                    case_id, "active", days=self._payload_days(payload)
                )
            except (ValueError, OSError) as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            self._json(HTTPStatus.OK, result)
            return
        if path == "/api/open-mail":
            self._open_mail()
            return
        if path == "/api/open-event":
            self._open_event()
            return
        if path == "/api/ai/calibration/start":
            if not self.state.start_tune():
                self._json(HTTPStatus.CONFLICT, {"ok": False, "error": "running"})
                return
            self._json(HTTPStatus.ACCEPTED, {"ok": True, "status": "running"})
            return
        if path == "/api/ai/calibration/apply":
            payload = self._read_json()
            if payload is None:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
                return
            suggestions = payload.get("suggestions")
            if not isinstance(suggestions, dict) or not suggestions:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "no_suggestions"})
                return
            try:
                result = self.state.apply_tune(suggestions)
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except OSError as exc:
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": type(exc).__name__},
                )
                return
            self._json(HTTPStatus.OK, result)
            return
        self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def _read_json(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            return None
        if length < 0 or length > 1_000_000:
            return None
        try:
            value = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return None
        return value if isinstance(value, dict) else None

    def _open_mail(self) -> None:
        self._open_local_item(event_name="open_mail", messages=OPEN_MAIL_MESSAGES)

    def _open_event(self) -> None:
        self._open_local_item(event_name="open_event", messages=OPEN_EVENT_MESSAGES)

    def _open_local_item(self, *, event_name: str, messages: dict[str, str]) -> None:
        entry_id = ""
        store_id = ""
        attempts: list[dict[str, Any]] = []
        worker_elapsed_ms: int | None = None
        timeout_seconds: int | None = None
        if not is_windows():
            result: dict[str, Any] = {"ok": False, "error": "unsupported_platform"}
            status = HTTPStatus.NOT_IMPLEMENTED
        elif self.state.force_dummy:
            result = {"ok": False, "error": "dummy_data"}
            status = HTTPStatus.BAD_REQUEST
        else:
            payload = self._read_json()
            if payload is None or not payload.get("entry_id"):
                result = {"ok": False, "error": "bad_request"}
                status = HTTPStatus.BAD_REQUEST
            else:
                entry_id = str(payload.get("entry_id") or "")
                store_id = str(payload.get("store_id") or "")
                worker_payload = {
                    **payload,
                    "entry_id": entry_id,
                    "store_id": store_id,
                    "mode": "open_mail",
                }
                raw, worker_elapsed_ms, timeout_seconds = _run_open_mail_worker(worker_payload)
                raw_attempts = raw.get("attempts")
                if isinstance(raw_attempts, list):
                    attempts = [
                        attempt
                        for attempt in (_safe_attempt(value) for value in raw_attempts[:6])
                        if attempt is not None
                    ]
                result = {"ok": bool(raw.get("ok"))}
                for key in ("message_class", "folder", "exception"):
                    if raw.get(key):
                        result[key] = raw[key]
                if result["ok"]:
                    if raw.get("recovered"):
                        result["recovered"] = True
                else:
                    code = _safe_choice(raw.get("error"), frozenset(OPEN_MAIL_REASONS)) or "unknown"
                    result["error"] = code
                    if code == "item_not_found" and raw.get("subreason") == "deleted_or_moved":
                        result["subreason"] = "deleted_or_moved"
                status = HTTPStatus.OK if result["ok"] else HTTPStatus.BAD_GATEWAY
                try:
                    increment_usage(self.state.config, event_name)
                except OSError:
                    pass
        _log_open_mail(
            self.state.config,
            entry_id=entry_id,
            store_id=store_id,
            result=result,
            attempts=attempts,
            worker_elapsed_ms=worker_elapsed_ms,
            timeout_seconds=timeout_seconds,
            event_name=event_name,
        )
        if not result["ok"]:
            code = _safe_choice(result.get("error"), frozenset(OPEN_MAIL_REASONS)) or "unknown"
            result["error"] = code
            result["message"] = messages[code]
            response = {key: value for key, value in result.items() if key != "exception"}
        else:
            response = {"ok": True}
            if result.get("recovered"):
                response["recovered"] = True
        self._json(status, response)

    def log_message(self, fmt: str, *args: Any) -> None:
        path = urlparse(self.path).path
        if path == "/api/refresh/status":
            now = time.monotonic()
            with Handler._status_log_lock:
                if now - Handler._last_status_log < 10:
                    return
                Handler._last_status_log = now
        status = getattr(self, "_status", "-")
        get_logger().info("%s %s %s", self.command, path, status)


def _doctor_airgap_details(result: dict[str, Any]) -> dict[str, Any]:
    """環境確認の結果から、失敗した点検を落とさずに残す。実パスは入れない。"""
    checks: dict[str, Any] = {
        "com": None,
        "mcp": None,
        "ai": None,
        "shared": None,
        "permissions": None,
    }
    failed: list[dict[str, Any]] = []
    for item in result.get("checks") or []:
        if not isinstance(item, dict):
            continue
        check_id = str(item.get("id") or "")
        if check_id == "admin":
            check_id = "permissions"
        status = str(item.get("status") or "")
        reason = item.get("error_code") or None
        if check_id in checks:
            checks[check_id] = {"status": status or None, "reason": reason}
        if status in {"nogo", "warn"}:
            failed.append({"id": check_id, "status": status, "reason": reason})
    return {"checks": checks, "failed": failed}


def warm_search_state(state: Any) -> None:
    """起動後に検索索引と短い語の補助索引を準備する。失敗しても起動を止めない。"""
    try:
        source = state.search_source
        with source.lock:
            source.prepare(state)
    except Exception:  # noqa: BLE001 - ウォームアップの失敗で画面を止めない
        pass
    try:
        mail_archive.warm_short_index(state.config)
    except Exception:  # noqa: BLE001 - 補助索引は検索時のフォールバックがある
        pass


def _handler_type(
    base: type[Handler],
    *,
    state: Any,
    web_dir: Path,
    auth_token: str,
    shutdown_event: threading.Event,
    heartbeat_touch: Callable[[str], None],
    heartbeat_leave: Callable[[str], None],
) -> type[Handler]:
    """リクエストを処理する Handler の派生クラスを作る。

    heartbeat の関数を辞書にそのまま入れると、インスタンスから取り出したときに
    self が付き、client_id と合わせて 2 引数で呼ばれてしまう。staticmethod で包む。
    """
    return type(
        "BoundHandler",
        (base,),
        {
            "state": state,
            "web_dir": web_dir,
            "auth_token": auth_token,
            "asset_nonce": secrets.token_urlsafe(6),
            "shutdown_event": shutdown_event,
            "heartbeat_touch": staticmethod(heartbeat_touch),
            "heartbeat_leave": staticmethod(heartbeat_leave),
        },
    )


def serve(
    config: dict[str, Any],
    *,
    port: int | None = None,
    open_browser: bool = True,
    force_dummy: bool = False,
) -> None:
    app_cfg = config.get("app", {}) if isinstance(config.get("app"), dict) else {}
    bind = str(app_cfg.get("bind") or "127.0.0.1")
    if bind not in {"127.0.0.1", "localhost"}:
        raise SystemExit(
            f"bind は 127.0.0.1 か localhost だけを使えます（指定: {bind}）。"
        )
    started_at = time.monotonic()
    data_dir = app_data_dir(config)
    lock = InstanceLock(data_dir / "instance.lock")
    endpoint = data_dir / "instance.json"
    if not lock.acquire():
        existing = wait_endpoint(endpoint)
        mode = None
        if existing:
            print("既に起動しています。画面を開きます。", flush=True)
            if open_browser:
                mode = open_window(existing)
                if mode == "none":
                    print(
                        "  画面を開けませんでした。launcher.cmd から開き直してください。",
                        flush=True,
                    )
            else:
                print(f"  {existing}", flush=True)
        else:
            print("既に起動しています。画面の URL を読めませんでした。", flush=True)
        airgap_log.record(
            config,
            "airgap.startup",
            "skip",
            "second_instance",
            {
                "port": None,
                "port_available": None,
                "bind": bind,
                "second_instance": True,
                "view_source": None,
                "item_count": None,
            },
            int((time.monotonic() - started_at) * 1000),
        )
        if mode is not None:
            airgap_log.record(
                config,
                "airgap.window",
                "ok" if mode != "none" else "fail",
                "browser_fallback" if mode == "browser" else "app_window_failed" if mode == "none" else None,
                {"mode": mode, "browser": None, "reused_process": None},
            )
        return
    atexit.register(lock.release)
    atexit.register(clear_endpoint, endpoint)

    explicit_port = port is not None
    port_fallback = False
    chosen_port = int(port) if explicit_port else int(app_cfg.get("port") or 8765)
    web_dir = Path(__file__).resolve().parent / "web"
    ensure_logs(config)
    # Redmine の接続設定があれば、通知の役割照合に使う自分のユーザー名を
    # 起動時に一度だけ取得して既定として保存する。失敗しても起動は続ける。
    tracker_identity.ensure_redmine_identity(config)

    print(f"SituationBoard {__version__}", flush=True)
    print("起動準備をしています。画面は準備が終わると開きます。", flush=True)
    print("  中止するときは Ctrl+C。", flush=True)
    print("", flush=True)

    stage_labels = dict(REFRESH_STEPS)
    stage_order = [step_id for step_id, _ in REFRESH_STEPS]

    def build_progress(stage: str, detail: str, status: str) -> None:
        if stage == "done":
            print("  [7/7] 表示の準備ができました", flush=True)
            return
        index = stage_order.index(stage) + 1 if stage in stage_order else 0
        label = stage_labels.get(stage, stage)
        suffix = f" {detail}" if detail else ""
        print(f"  [{index}/7] {label}{suffix}", flush=True)

    def doctor_progress(event: str, label: str, item: dict[str, Any] | None) -> None:
        if event == "start":
            print(f"  [環境] {label} ...", end="", flush=True)
            return
        if item:
            status = str(item.get("status") or "skip").upper()
            detail = str(item.get("detail") or "")
            print(f" {status} {detail}".rstrip(), flush=True)

    state = ViewState(config, force_dummy=force_dummy, skip_ai=True, progress=build_progress)
    print("", flush=True)
    print("環境を確認しています（簡易）。", flush=True)
    doctor_result = doctor.run_checks(config, quick=True, progress=doctor_progress)
    save_doctor(config, doctor_result)
    doctor_details = _doctor_airgap_details(doctor_result)
    doctor_summary = doctor_result.get("summary") if isinstance(doctor_result.get("summary"), dict) else {}
    doctor_result_name = (
        "fail"
        if int(doctor_summary.get("nogo") or 0)
        else "warn"
        if int(doctor_summary.get("warn") or 0)
        else "ok"
    )
    airgap_log.record(
        config,
        "airgap.doctor",
        doctor_result_name,
        "doctor_nogo" if doctor_result_name == "fail" else "doctor_warn" if doctor_result_name == "warn" else None,
        {"summary": doctor_summary, **doctor_details},
    )
    first_run = first_run_info(config)
    if not first_run:
        print("初回の持ち帰りログを作っています ...", flush=True)
        info = bundle_logs(config, first_run=True, doctor_result=doctor_result)
        first_run = complete_first_run(config, info, doctor_result)

    print("", flush=True)
    print("ルールのサマリーを表示し、7日分を少しずつ整理します。", flush=True)
    state.start_organizer(progress=build_progress)
    # モデルの上限や thinking の癖は、利用者に聞かずに裏で調べる。
    # 結果はプロファイルに保存し、設定ファイルは書き換えない。
    ai_cfg = config.get("ai") if isinstance(config.get("ai"), dict) else {}
    if ai_cfg.get("enabled"):
        try:
            if ai_tune.profile_status(config).get("needs_tune"):
                state.start_tune(auto=True)
        except Exception:  # noqa: BLE001 - 検査で起動を止めない
            pass

    shutdown_event = threading.Event()
    heartbeat_clients: dict[str, float] = {}
    heartbeat_lock = threading.Lock()
    heartbeat_seen = False
    heartbeat_started = time.monotonic()
    heartbeat_empty_since: float | None = None
    managed_window = os.environ.get("SB_MANAGED_WINDOW") == "1"

    def _env_seconds(name: str, default: float) -> float:
        try:
            return max(1.0, float(os.environ.get(name, default)))
        except (TypeError, ValueError):
            return default

    heartbeat_timeout = _env_seconds("SB_HEARTBEAT_TIMEOUT", 180.0)
    leave_grace = _env_seconds("SB_HEARTBEAT_LEAVE_GRACE", 3.0)

    def heartbeat_touch(client_id: str) -> None:
        nonlocal heartbeat_seen, heartbeat_empty_since
        with heartbeat_lock:
            heartbeat_clients[client_id] = time.monotonic()
            heartbeat_seen = True
            heartbeat_empty_since = None

    def heartbeat_leave(client_id: str) -> None:
        with heartbeat_lock:
            heartbeat_clients.pop(client_id, None)

    def watch_heartbeat() -> None:
        nonlocal heartbeat_empty_since
        while not shutdown_event.wait(1.0):
            now = time.monotonic()
            with heartbeat_lock:
                stale = [key for key, seen in heartbeat_clients.items() if now - seen > heartbeat_timeout]
                for key in stale:
                    heartbeat_clients.pop(key, None)
                active = bool(heartbeat_clients)
            if active:
                heartbeat_empty_since = None
                continue
            if heartbeat_seen:
                if heartbeat_empty_since is None:
                    heartbeat_empty_since = now
                elif now - heartbeat_empty_since >= leave_grace:
                    shutdown_event.set()
                    return
            elif now - heartbeat_started >= heartbeat_timeout:
                shutdown_event.set()
                return

    handler = _handler_type(
        Handler,
        state=state,
        web_dir=web_dir,
        auth_token=secrets.token_urlsafe(32),
        shutdown_event=shutdown_event,
        heartbeat_touch=heartbeat_touch,
        heartbeat_leave=heartbeat_leave,
    )
    httpd = None
    try:
        httpd = ThreadingHTTPServer((bind, chosen_port), handler)
    except OSError:
        if explicit_port:
            raise SystemExit(
                f"ポート {chosen_port} を使えません。別のポートを指定してください。"
            )
        httpd = ThreadingHTTPServer((bind, 0), handler)
        chosen_port = int(httpd.server_address[1])
        port_fallback = True
        print(
            f"ポート {app_cfg.get('port') or 8765} は使用中です。"
            f"空きポート {chosen_port} を使います。",
            flush=True,
        )
    httpd.daemon_threads = True
    base_url = f"http://{bind}:{chosen_port}/"
    token_url = f"{base_url}?token={handler.auth_token}"
    write_endpoint(endpoint, token_url, __version__)

    def wait_for_shutdown() -> None:
        _wait_with_cpu_samples(shutdown_event, state.events)
        httpd.shutdown()

    threading.Thread(target=wait_for_shutdown, daemon=True).start()
    if managed_window:
        threading.Thread(target=watch_heartbeat, daemon=True).start()
    threading.Thread(target=warm_search_state, args=(state,), daemon=True).start()
    if is_windows() and not state.force_dummy:
        threading.Thread(
            target=mail_archive.backfill_loop,
            args=(config, shutdown_event),
            daemon=True,
        ).start()
    startup_view = state.view if isinstance(state.view, dict) else {}
    startup_meta = startup_view.get("meta") if isinstance(startup_view.get("meta"), dict) else {}
    startup_counts = startup_view.get("counts") if isinstance(startup_view.get("counts"), dict) else {}
    airgap_log.record(
        config,
        "airgap.startup",
        "warn" if port_fallback else "ok",
        "port_in_use" if port_fallback else None,
        {
            "port": chosen_port,
            "port_available": not port_fallback,
            "bind": bind,
            "second_instance": False,
            "view_source": startup_meta.get("source"),
            "item_count": startup_counts.get("threads"),
        },
        int((time.monotonic() - started_at) * 1000),
    )

    def stop_on_signal(signum, frame):  # noqa: ANN001 - signal handler
        raise SystemExit(0)

    for signal_name in ("SIGTERM", "SIGBREAK"):
        sig = getattr(signal, signal_name, None)
        if sig is not None:
            try:
                signal.signal(sig, stop_on_signal)
            except (ValueError, OSError):
                pass
    open_browser_now = bool(open_browser and app_cfg.get("open_browser_on_start", True))
    print("", flush=True)
    print(f"起動しました: {base_url}", flush=True)
    if open_browser_now:
        print("  一度だけトークン付きの URL を開き、Cookie に移します。", flush=True)
    else:
        print(f"  次の URL を開いてください（トークン付き）: {token_url}", flush=True)
    print(f"  config: {config.get('_meta', {}).get('config_path')}")
    print(f"  data:   {state.view.get('meta', {}).get('source')} / {state.view.get('generated_at')}")
    print(f"  logs:   {logs_dir(config)}")
    if first_run:
        print("  初回ログ（持ち帰り）:")
        print(f"    {first_run.get('bundle', {}).get('path') if isinstance(first_run.get('bundle'), dict) else first_run}")
        print("    last-run.json / run-history.jsonl / events.jsonl / doctor-latest.json / usage.json")
    if state.error:
        print(f"  warning: {state.error}")
    print("", flush=True)
    if open_browser_now:
        def open_startup_window() -> None:
            mode = open_window(token_url)
            airgap_log.record(
                config,
                "airgap.window",
                "ok" if mode != "none" else "fail",
                "browser_fallback" if mode == "browser" else "app_window_failed" if mode == "none" else None,
                {"mode": mode, "browser": None, "reused_process": None},
            )
            if mode == "none":
                print(
                    "  画面を開けませんでした。上の URL をブラウザで開いてください。",
                    flush=True,
                )

        threading.Timer(0.6, open_startup_window).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        airgap_log.record(
            config,
            "airgap.shutdown",
            "ok",
            "normal",
            {"uptime_s": int(time.monotonic() - started_at)},
        )
        activity.observe(state, "stop")
        httpd.server_close()
        clear_endpoint(endpoint)
        lock.release()
