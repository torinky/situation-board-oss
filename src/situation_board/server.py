"""ローカル画面のサーバ。

127.0.0.1 だけで待ち受ける。外部への送信はしない。
更新は POST /api/refresh、環境確認は GET /api/doctor、
持ち帰りログは POST /api/logs/bundle。
"""

from __future__ import annotations

import atexit
import hmac
import json
import secrets
import signal
import subprocess
import sys
import threading
import time
import webbrowser
from contextlib import contextmanager
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from . import __version__, ai_tune, calendar_cache, change_baseline, doctor, schedule, settings, triage
from .build import build_view, load_view, write_view
from .config import app_data_dir, is_windows, load_config
from .llm_tasks import load_classification_cache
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
) -> int:
    """次の自動整理までの秒数。

    整理が進まないときは間隔を倍にする。失敗した分類で回数を重ねない。
    """
    if backlog:
        base = max(0, int(settings.get("interval") or 0))
        if stagnant <= 0:
            return base
        return min(1800, base * (2 ** min(stagnant, 6)))
    summary = max(0, int(settings.get("summary") or 0))
    summary_wait = max(0, summary - int(summary_age))
    return max(0, min(max(0, int(settings.get("diff") or 0)), summary_wait))


def _display_days(config: dict[str, Any]) -> int:
    app = config.get("app")
    cfg = app if isinstance(app, dict) else {}
    try:
        return max(1, min(90, int(cfg.get("display_days") or 7)))
    except (TypeError, ValueError):
        return 7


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
        self.lock = threading.RLock()
        # ビルドは数分かかる。画面の状態更新を待たせないため、別のロックで直列化する。
        self.build_lock = threading.Lock()
        # 累積は障害調査用に残し、画面には今回の実行ぶんだけを出す。
        self.lock_stats: dict[str, int] = _lock_stats()
        self.run_lock_stats: dict[str, int] = _lock_stats()
        self.view: dict[str, Any] = {}
        self.error: str | None = None
        self.last_run: dict[str, Any] | None = None
        self.events = EventLogger(config)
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
        self.ai_cache = load_classification_cache(cached_view)
        self.organize_stop = threading.Event()
        self.organize_thread: threading.Thread | None = None
        self.organizer_progress: Callable[[str, str, str], None] | None = None
        self.last_summary_at = 0.0
        self.organize_wake = threading.Event()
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
    ) -> dict[str, Any]:
        # ビルド中も、完了・スパムの操作と画面表示は止めない。
        # ビルド同士だけを直列化し、view の差し替えは最後に短くロックする。
        self.run_lock_stats = _lock_stats()
        with self._build_guard():
            recorder = RunRecorder(self.config, "build", source="dummy" if self.force_dummy else "outlook")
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
                    )
                # ビルド中に利用者が完了・スパム・工数を変えている可能性がある。
                # 最新の triage.json を反映してから画面の view を差し替える。
                latest_state = triage.load(self.config)
                triage.apply_state(view, latest_state, reset_summaries=False)
                triage.apply_effort(view, latest_state, self.config)
                with self._state_lock("refresh"):
                    self.view = view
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
                # 次の起動では、今回の最後の表示を基準にする。
                # この起動中の self.change_baseline は変えない。
                if self.changes_seen:
                    self._save_changes_baseline(view)
            except Exception as exc:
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
        return filter_view(view, days or self.display_days) if view else view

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

    def save_settings(self, payload: dict[str, Any], days: int | None = None) -> dict[str, Any]:
        before = settings.settings_view(self.config)
        old_port = int((before.get("connection") or {}).get("port") or 0)
        result = settings.save_settings(self.config, payload)
        meta = self.config.get("_meta") if isinstance(self.config.get("_meta"), dict) else {}
        explicit = bool(meta.get("explicit_config"))
        path = str(meta.get("config_path") or "") if explicit else None
        root = Path(str(meta.get("root") or "."))
        self.config = load_config(path, root=root)
        self.events = EventLogger(self.config)
        # 勤務時間・分類・工数の変更は、Outlook の再取得を待たずに画面へ反映する。
        # 手元のカレンダーキャッシュから作り直すので、外部には接続しない。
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
        organize = result.get("organize") if isinstance(result.get("organize"), dict) else {}
        workday = result.get("workday") if isinstance(result.get("workday"), dict) else {}
        connection = result.get("connection") if isinstance(result.get("connection"), dict) else {}
        restart_required = int(connection.get("port") or old_port) != old_port
        self.events.event(
            "settings",
            categories=len(result.get("categories") or []),
            workday=True,
            workday_start=workday.get("start"),
            workday_end=workday.get("end"),
            connection_port=connection.get("port"),
            restart_required=restart_required,
            effort_models=len(result.get("effort_models") or []),
            organize_enabled=bool(organize.get("enabled", True)),
            organize_days=organize.get("days"),
            organize_interval=organize.get("interval"),
            organize_batch=organize.get("batch"),
            organize_display=organize.get("display"),
        )
        increment_usage(self.config, "settings")
        # 画面を数分待たせない。再整理は裏で始め、始められなければ自動整理に任せる。
        started = self.start_refresh("settings") is not None
        # 間隔や表示方法の変更を、次の待ちに入れずに反映する。
        self.organize_wake.set()
        self.start_organizer(self.organizer_progress)
        return {
            "ok": True,
            "settings": settings.settings_view(self.config),
            "refresh_started": started,
            "restart_required": restart_required,
            "view": self.view_for(days),
        }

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
                self.refresh(reason, progress=report)
                with self.refresh_lock:
                    self.refresh_job["status"] = "done" if self.error is None else "error"
                    self.refresh_job["error"] = self.error
                    self.refresh_job["finished_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
            except Exception as exc:  # noqa: BLE001 - 画面に理由だけ返す
                with self.refresh_lock:
                    self.refresh_job["status"] = "error"
                    self.refresh_job["error"] = type(exc).__name__
                    self.refresh_job["finished_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

        threading.Thread(target=run, daemon=True, name="sb-refresh").start()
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
            "summary": number("organize_summary_seconds", 600, low=0),
            "diff": number("organize_diff_seconds", 300, low=0),
            "batch": number("organize_batch_threads", 10, low=1, high=50),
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
        stagnant = 0
        while not self.organize_stop.is_set():
            # 設定画面で変えた間隔と表示方法を、再起動なしで使う。
            settings = self._organize_settings()
            if not settings["enabled"] or settings["interval"] <= 0:
                if self.organize_wake.wait(60):
                    self.organize_wake.clear()
                continue
            meta = self.view.get("meta") if isinstance(self.view.get("meta"), dict) else {}
            digest_days = meta.get("digest_days")
            ai_cfg = self.config.get("ai") if isinstance(self.config.get("ai"), dict) else {}
            digest_backlog = bool(ai_cfg.get("enabled")) and isinstance(digest_days, int) and digest_days < settings["days"]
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
            self.refresh(
                "organize",
                progress=report,
                classify_limit=settings["batch"],
                summaries=summaries,
                previous_view=self.view,
                organize_days=settings["days"],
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
        # 死活確認だけは、Cookie を配る前でも読めるようにする。
        if path != "/healthz" and not self._token_ok():
            self._reject_unauthenticated()
            return
        if path in {"/", "/index.html"}:
            self._asset("index.html", "text/html; charset=utf-8")
            return
        if path == "/sb.css":
            self._asset("sb.css", "text/css; charset=utf-8")
            return
        if path == "/sb.js":
            self._asset("sb.js", "application/javascript; charset=utf-8")
            return
        if path == "/app.js":
            self._asset("app.js", "application/javascript; charset=utf-8")
            return
        if path == "/data.js":
            view = self.state.view_for()
            # 画面が実際に読んだ時点を、次の「前回」にする。
            self.state.mark_changes_seen()
            meta = {
                "version": __version__,
                "mode": "dummy" if view.get("meta", {}).get("source") == "dummy" else "live",
                "generated_at": view.get("generated_at"),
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
        if path == "/api/first-run":
            self._json(HTTPStatus.OK, first_run_info(self.state.config) or {})
            return
        if path == "/healthz":
            self._send(HTTPStatus.OK, b"ok", "text/plain; charset=utf-8")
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
            self.state.events.event(
                "browser",
                user_agent=str(payload.get("user_agent") or "")[:240],
                fetch=bool(payload.get("fetch")),
                promise=bool(payload.get("promise")),
                url_search_params=bool(payload.get("url_search_params")),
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
        if path == "/api/logs/bundle":
            try:
                result = bundle_logs(self.state.config)
                self._json(HTTPStatus.OK, result)
            except Exception as exc:  # noqa: BLE001
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": type(exc).__name__})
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
        if not is_windows():
            self._json(HTTPStatus.NOT_IMPLEMENTED, {"ok": False, "error": "unsupported_platform"})
            return
        if self.state.force_dummy:
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "dummy_data"})
            return
        try:
            length = int(self.headers.get("Content-Length") or "0")
            payload = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
            return
        if not isinstance(payload, dict) or not payload.get("entry_id"):
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad_request"})
            return
        payload = {**payload, "mode": "open_mail"}
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "situation_board.outlook_worker"],
                input=json.dumps(payload, ensure_ascii=False),
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            result = json.loads(proc.stdout or "{}")
        except Exception as exc:  # noqa: BLE001
            result = {"ok": False, "error": type(exc).__name__}
        increment_usage(self.state.config, "open_mail")
        EventLogger(self.state.config).event("open_mail", ok=bool(result.get("ok")), error=result.get("error"))
        self._json(HTTPStatus.OK if result.get("ok") else HTTPStatus.BAD_GATEWAY, result)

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
    data_dir = app_data_dir(config)
    lock = InstanceLock(data_dir / "instance.lock")
    endpoint = data_dir / "instance.json"
    if not lock.acquire():
        existing = wait_endpoint(endpoint)
        if existing:
            print("既に起動しています。画面を開きます。", flush=True)
            if open_browser:
                webbrowser.open(existing)
            else:
                print(f"  {existing}", flush=True)
        else:
            print("既に起動しています。画面の URL を読めませんでした。", flush=True)
        return
    atexit.register(lock.release)
    atexit.register(clear_endpoint, endpoint)

    explicit_port = port is not None
    chosen_port = int(port) if explicit_port else int(app_cfg.get("port") or 8765)
    web_dir = Path(__file__).resolve().parent / "web"
    ensure_logs(config)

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

    handler = type(
        "BoundHandler",
        (Handler,),
        {"state": state, "web_dir": web_dir, "auth_token": secrets.token_urlsafe(32)},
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
        print(
            f"ポート {app_cfg.get('port') or 8765} は使用中です。"
            f"空きポート {chosen_port} を使います。",
            flush=True,
        )
    httpd.daemon_threads = True
    base_url = f"http://{bind}:{chosen_port}/"
    token_url = f"{base_url}?token={handler.auth_token}"
    write_endpoint(endpoint, token_url)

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
        threading.Timer(0.6, lambda: webbrowser.open(token_url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        clear_endpoint(endpoint)
        lock.release()
