"""メールの取得元。

v0.1 は次の2つだけ。
- dummy: リポジトリの fixture を読む。Linux とデモ用。
- outlook: Windows の Outlook Classic を COM で読む。別プロセスで動かす。

Outlook が使えないときは、前回のキャッシュを `as of` 付きで出し、
キャッシュが無ければ空のまま NO-GO を表示する。fixture を実メールとして出さない。
本文は短い抜粋だけを保持する。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from . import calendar_links, outlook_diag
from .config import is_windows, repo_root, source_config
from .models import (
    CalendarEvent,
    CalendarLoadResult,
    MailLoadResult,
    MailMessage,
    iso_or_none,
    now_local,
    to_iso,
)


class SourceError(RuntimeError):
    def __init__(
        self,
        code: str,
        detail: str | None = None,
        *,
        progress: dict[str, Any] | None = None,
    ):
        super().__init__(detail or code)
        self.code = code
        self.detail = detail
        self.progress = progress


def _fixture_path(config: dict[str, Any]) -> Path:
    cfg = source_config(config, "outlook")
    raw = cfg.get("dummy_fixture")
    if raw:
        return Path(str(raw)).expanduser()
    return repo_root() / "fixtures" / "mock" / "normal.json"


def load_dummy_view(config: dict[str, Any]) -> dict[str, Any]:
    path = _fixture_path(config)
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise SourceError("bad_response", f"fixture がオブジェクトではない: {path}")
    return data


def _sender_email(counterpart: str, from_me: bool) -> str:
    if from_me:
        return "me@example.invalid"
    return {
        "customer": "customer@example.invalid",
        "team": "team@example.invalid",
        "internal": "internal@example.invalid",
    }.get(counterpart, "unknown@example.invalid")


def _dummy_messages(data: dict[str, Any]) -> list[MailMessage]:
    as_of = str(data.get("as_of") or to_iso(now_local()))
    messages: list[MailMessage] = []
    for thread in data.get("threads", []):
        if not isinstance(thread, dict):
            continue
        tid = str(thread.get("id") or "mail:thread:000")
        category = str(thread.get("category") or "unknown")
        counterpart = str(thread.get("counterpart") or "unknown")
        addressed = thread.get("addressed")
        last_from = str(thread.get("last_from") or "不明")
        from_me = last_from == "自分"
        elapsed = thread.get("elapsed_days")
        received = as_of
        if isinstance(elapsed, int):
            from .models import minus_days

            received = minus_days(as_of, elapsed) or as_of
        to: list[str] = []
        cc: list[str] = []
        if addressed == "to":
            to = ["me@example.invalid"]
        elif addressed == "cc":
            cc = ["me@example.invalid"]
        if from_me:
            to = [f"{counterpart}@example.invalid"]
        messages.append(
            MailMessage(
                id=f"{tid}:last",
                subject=str(thread.get("subject") or ""),
                sender_name=last_from,
                sender_email=_sender_email(counterpart, from_me),
                to=to,
                cc=cc,
                received_at=None if from_me else received,
                sent_at=received if from_me else None,
                unread=bool(thread.get("unread")),
                importance=2 if category == "act" or thread.get("ticket_refs") else 1,
                conversation_id=tid,
                conversation_topic=str(thread.get("subject") or ""),
                body=str(thread.get("excerpt") or ""),
                folder="sent" if from_me else "inbox",
                is_from_me=from_me,
                due_hint=str(thread.get("due")) if thread.get("due") else None,
                ticket_refs=[str(x) for x in thread.get("ticket_refs") or []],
                tags=[str(x) for x in thread.get("tags") or []],
                counterpart_hint=counterpart,
            )
        )
    return messages


def load_dummy(config: dict[str, Any]) -> MailLoadResult:
    data = load_dummy_view(config)
    messages = _dummy_messages(data)
    as_of = str(data.get("as_of") or to_iso(now_local()))
    period = data.get("period") if isinstance(data.get("period"), dict) else {}
    return MailLoadResult(
        messages=messages,
        as_of=as_of,
        period_start=period.get("start"),
        period_end=period.get("end"),
        source_status="go",
        error_code=None,
        is_dummy=True,
        detail="dummy fixture",
    )


_SUPPORTED_FOLDER_ROLES = ("inbox", "sent")


def _int_setting(value: Any, default: int, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(low, min(high, number))


def _sent_window_days(config: dict[str, Any], inbox_days: int) -> int:
    """送信済みの取得日数を決める。0 の設定は自動とみなす。

    受信の窓、表示期間、AI 整理の期間のうち最も長いものを使い、
    キャッシュ保持（最大30日）を超えないようにする。
    """
    cfg = source_config(config, "outlook")
    cache_days = _int_setting(cfg.get("cache_days", 30), 30, 1, 30)
    app = config.get("app")
    app_cfg = app if isinstance(app, dict) else {}
    display_days = _int_setting(app_cfg.get("display_days", 7), 7, 1, 90)
    ai = config.get("ai")
    ai_cfg = ai if isinstance(ai, dict) else {}
    organize_days = _int_setting(ai_cfg.get("organize_days", 7), 7, 1, 30)
    explicit = _int_setting(cfg.get("sent_overlap_days", 0), 0, 0, 30)
    window = max(inbox_days, display_days, organize_days)
    if explicit > 0:
        window = max(window, explicit)
    return max(0, min(cache_days, window))


def _folder_roles(config: dict[str, Any]) -> list[str]:
    """宣言されたフォルダ役割を、重複を除いてそのまま渡す。

    対応する役割の判定はワーカーが行い、未対応の役割も監査に残す。
    """
    cfg = source_config(config, "outlook")
    raw = cfg.get("folders")
    if raw is None:
        return list(_SUPPORTED_FOLDER_ROLES)
    values = raw if isinstance(raw, (list, tuple)) else [raw]
    roles: list[str] = []
    for value in values:
        role = str(value or "").strip().lower()
        if role and role not in roles:
            roles.append(role)
    return roles


def _worker_payload(config: dict[str, Any], *, overlap_days: int | None = None) -> dict[str, Any]:
    cfg = source_config(config, "outlook")
    days = overlap_days if overlap_days is not None else cfg.get("overlap_days", 7)
    inbox_days = _int_setting(days, 7, 0, 30)
    sent_days = _sent_window_days(config, inbox_days)
    max_items = _int_setting(cfg.get("max_items_per_folder", 500), 500, 1, 500)
    inbox_max = _int_setting(cfg.get("inbox_max_items", max_items), max_items, 1, 500)
    sent_max = _int_setting(cfg.get("sent_max_items", max_items), max_items, 1, 500)
    max_scanned = _int_setting(cfg.get("max_scanned_per_folder", 0), 0, 0, 10000)
    return {
        "mode": "collect",
        # 旧ワーカーとの互換。受信の上限として読む。
        "max_items_per_folder": max_items,
        "inbox_max_items": inbox_max,
        "sent_max_items": sent_max,
        # 0 は自動（フォルダの取得上限の2倍）。
        "max_scanned_per_folder": max_scanned,
        "body_excerpt_chars": int(cfg.get("body_excerpt_chars", 2000)),
        # 旧ワーカーとの互換。受信の日数として読む。
        "overlap_days": inbox_days,
        "inbox_overlap_days": inbox_days,
        "sent_overlap_days": sent_days,
        "folders": _folder_roles(config),
        "exclude_sensitivity": [
            int(value)
            for value in cfg.get("exclude_sensitivity", [2, 3])
            if str(value).lstrip("-").isdigit()
        ],
        "diag_salt": outlook_diag.get_salt(config),
    }


def _worker_env() -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUNBUFFERED": "1",
        }
    )
    return env


def _worker_timeout(config: dict[str, Any]) -> int:
    """Outlook ワーカーの制限時間。遅いメールボックスだけ延ばせるようにする。"""
    cfg = source_config(config, "outlook")
    try:
        value = int(cfg.get("timeout_seconds") or 120)
    except (TypeError, ValueError):
        value = 120
    return max(15, min(600, value))


_PROGRESS_KEYS = {
    "stage",
    "folder",
    "phase",
    "scanned",
    "kept",
    "count",
    "elapsed_ms",
    "error",
}

_AUDIT_TOTAL_LOG_KEYS = (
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
    "sort_skipped",
)
_AUDIT_LOG_KEYS = (
    "window_days",
    "max_items",
    "max_scanned",
    "cap_reason",
    *_AUDIT_TOTAL_LOG_KEYS,
)


def _audit_for_log(audit: dict[str, Any]) -> dict[str, Any]:
    """監査をログ用に絞る。フォルダ名とパスは残さず、役割とハッシュと件数だけにする。"""
    folders: list[dict[str, Any]] = []
    for raw in audit.get("folders") or []:
        if not isinstance(raw, dict):
            continue
        folder: dict[str, Any] = {"role": raw.get("role"), "path_hash": raw.get("path_hash")}
        folder.update({key: raw.get(key) for key in _AUDIT_LOG_KEYS})
        folders.append(folder)
    totals_raw = audit.get("totals") if isinstance(audit.get("totals"), dict) else {}
    totals = {key: totals_raw.get(key) for key in _AUDIT_TOTAL_LOG_KEYS}
    logged: dict[str, Any] = {"folders": folders, "totals": totals}
    scope_raw = audit.get("scope") if isinstance(audit.get("scope"), dict) else None
    if scope_raw is not None:
        logged["scope"] = {
            key: [str(value) for value in scope_raw.get(key) or []]
            for key in ("declared", "read", "unsupported")
        }
    by_role = audit.get("window_days_by_role")
    if isinstance(by_role, dict):
        logged["window_days_by_role"] = {
            str(role): value for role, value in by_role.items()
        }
    for key in ("window_days", "max_items_per_folder"):
        if key in audit:
            logged[key] = audit.get(key)
    return logged


def _read_progress(path: Path) -> dict[str, Any] | None:
    """ワーカーが残した進捗を読む。件数と段階だけを残し、内容は読まない。"""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    records: list[dict[str, Any]] = []
    for line in lines:
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(value, dict):
            continue
        records.append({key: value[key] for key in _PROGRESS_KEYS if key in value})
    if not records:
        return None
    return {"events": len(records), "last": records[-1]}


def _run_worker(
    payload: dict[str, Any],
    *,
    timeout: int = 60,
    command: list[str] | None = None,
) -> tuple[int, str, str]:
    """Outlook ワーカーをファイル経由で実行する。

    Windows のパイプで stdout が欠落する事象を避けるため、
    stdout と stderr はパイプではなく一時ファイルへ書く。
    進捗もファイルへ書かせ、時間切れでも最後の段階と件数を読めるようにする。
    """
    cmd = command or [sys.executable, "-m", "situation_board.outlook_worker"]
    with tempfile.TemporaryDirectory(prefix="situation-board-outlook-") as tmp:
        out_path = Path(tmp) / "stdout.json"
        err_path = Path(tmp) / "stderr.txt"
        progress_path = Path(tmp) / "progress.jsonl"
        payload = {**payload, "progress_path": str(progress_path)}
        try:
            with out_path.open("wb") as out_file, err_path.open("wb") as err_file:
                proc = subprocess.run(
                    cmd,
                    input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    stdout=out_file,
                    stderr=err_file,
                    timeout=timeout,
                    check=False,
                    env=_worker_env(),
                )
        except subprocess.TimeoutExpired as exc:
            raise SourceError(
                "com_timeout",
                f"Outlook の取得が{timeout}秒を超えた",
                progress=_read_progress(progress_path),
            ) from exc
        except OSError as exc:
            raise SourceError("unreachable", type(exc).__name__) from exc
        stdout = out_path.read_text(encoding="utf-8", errors="replace")
        stderr = err_path.read_text(encoding="utf-8", errors="replace")
    return proc.returncode, stdout, stderr


def load_live(config: dict[str, Any], *, overlap_days: int | None = None) -> MailLoadResult:
    if not is_windows():
        raise SourceError("unsupported_platform", "Outlook COM は Windows だけで動く")
    payload = _worker_payload(config, overlap_days=overlap_days)
    returncode, stdout, stderr = _run_worker(payload, timeout=_worker_timeout(config))

    if returncode != 0:
        detail = (stderr or "").strip()[-400:] or f"worker exit={returncode}"
        raise SourceError("bad_response", detail)
    if not stdout.strip():
        detail = (stderr or "").strip()[-400:] or "worker wrote no stdout"
        raise SourceError("bad_response", detail)
    try:
        result = json.loads(stdout)
    except json.JSONDecodeError as exc:
        detail = (stderr or "").strip()[-400:] or f"stdout was not JSON ({len(stdout)} bytes)"
        raise SourceError("bad_response", detail) from exc
    if not isinstance(result, dict) or not result.get("ok"):
        code = str(result.get("error") or "bad_response") if isinstance(result, dict) else "bad_response"
        detail = str(result.get("detail") or "") if isinstance(result, dict) else ""
        if not detail:
            detail = (stderr or "").strip()[-400:]
        raise SourceError(code, detail)

    diagnostics = result.get("diagnostics")
    audit = result.get("audit")
    log_payload: dict[str, Any] = {
        "as_of": result.get("as_of"),
        "message_count": len(result.get("messages") or []),
    }
    if isinstance(diagnostics, list):
        log_payload["messages"] = diagnostics[:100]
    if isinstance(audit, dict):
        log_payload["audit"] = _audit_for_log(audit)
    if isinstance(diagnostics, list) or isinstance(audit, dict):
        outlook_diag.append(config, "collect", log_payload)

    messages: list[MailMessage] = []
    for raw in result.get("messages", []):
        if not isinstance(raw, dict):
            continue
        messages.append(
            MailMessage(
                id=str(raw.get("id") or ""),
                subject=str(raw.get("subject") or ""),
                sender_name=str(raw.get("sender_name") or ""),
                sender_email=str(raw.get("sender_email") or ""),
                sender_smtp_resolved=bool(raw.get("sender_smtp_resolved")),
                to=[str(x) for x in raw.get("to") or []],
                cc=[str(x) for x in raw.get("cc") or []],
                received_at=iso_or_none(raw.get("received_at")),
                sent_at=iso_or_none(raw.get("sent_at")),
                unread=bool(raw.get("unread")),
                importance=int(raw.get("importance") or 1),
                conversation_id=raw.get("conversation_id"),
                conversation_topic=raw.get("conversation_topic"),
                body=str(raw.get("body") or ""),
                entry_id=raw.get("entry_id"),
                store_id=raw.get("store_id"),
                folder=str(raw.get("folder") or "inbox"),
                folder_path=(
                    raw.get("folder_path")
                    if isinstance(raw.get("folder_path"), str) and raw.get("folder_path")
                    else None
                ),
                folder_name=(
                    raw.get("folder_name")
                    if isinstance(raw.get("folder_name"), str) and raw.get("folder_name")
                    else None
                ),
                is_from_me=bool(raw.get("is_from_me")),
                due_hint=raw.get("due_hint") if isinstance(raw.get("due_hint"), str) else None,
                internet_message_id_hash=(
                    raw.get("internet_message_id_hash")
                    if isinstance(raw.get("internet_message_id_hash"), str)
                    else None
                ),
                in_reply_to_hash=(
                    raw.get("in_reply_to_hash")
                    if isinstance(raw.get("in_reply_to_hash"), str)
                    else None
                ),
                references_hashes=[
                    str(value)
                    for value in raw.get("references_hashes") or []
                    if isinstance(value, str) and value
                ],
                conversation_index_hash=(
                    raw.get("conversation_index_hash")
                    if isinstance(raw.get("conversation_index_hash"), str)
                    else None
                ),
                list_id_hash=(
                    raw.get("list_id_hash")
                    if isinstance(raw.get("list_id_hash"), str)
                    else None
                ),
                auto_submitted=bool(raw.get("auto_submitted")),
                precedence_bulk=bool(raw.get("precedence_bulk")),
                forwarded=bool(raw.get("forwarded")),
                last_modified_at=(
                    raw.get("last_modified_at") if isinstance(raw.get("last_modified_at"), str) else None
                ),
            )
        )
    as_of = str(result.get("as_of") or to_iso(now_local()))
    return MailLoadResult(
        messages=messages,
        as_of=as_of,
        period_start=result.get("period_start"),
        period_end=result.get("period_end"),
        source_status="go",
        error_code=None,
        is_dummy=False,
        detail="outlook com",
        audit=audit if isinstance(audit, dict) else None,
    )


def _calendar_payload(config: dict[str, Any]) -> dict[str, Any]:
    cfg = source_config(config, "outlook_calendar")
    days = cfg.get("days_ahead", 7)
    limit = cfg.get("max_items", 200)
    try:
        days = max(1, min(int(days), 31))
    except (TypeError, ValueError):
        days = 7
    try:
        limit = max(1, min(int(limit), 500))
    except (TypeError, ValueError):
        limit = 200
    return {"mode": "calendar", "days_ahead": days, "max_items": limit}


def _calendar_dummy(config: dict[str, Any], as_of: str) -> CalendarLoadResult:
    view = load_dummy_view(config)
    schedule = view.get("schedule") if isinstance(view.get("schedule"), dict) else {}
    today = schedule.get("today") if isinstance(schedule.get("today"), dict) else {}
    raw_events: list[Any] = []
    raw_events.extend(today.get("events") or [])
    for day in schedule.get("week") or []:
        if isinstance(day, dict):
            raw_events.extend(day.get("events") or [])
    events: list[CalendarEvent] = []
    seen: set[tuple[str, str]] = set()
    for raw in raw_events:
        if not isinstance(raw, dict) or not isinstance(raw.get("start_at"), str):
            continue
        key = (str(raw.get("id") or ""), str(raw.get("start_at") or ""))
        if key in seen:
            continue
        seen.add(key)
        subject = str(raw.get("subject") or "")
        private = bool(raw.get("private"))
        events.append(
            CalendarEvent(
                id=str(raw.get("id") or ""),
                start_at=raw.get("start_at"),
                end_at=raw.get("end_at") if isinstance(raw.get("end_at"), str) else None,
                subject=subject,
                all_day=bool(raw.get("all_day")),
                private=private,
                tentative=bool(raw.get("tentative")),
                location=raw.get("location") if isinstance(raw.get("location"), str) else None,
                ticket_refs=calendar_links.clean_ticket_refs(
                    raw.get("ticket_refs"), subject, private
                ),
                online_meeting=None
                if private
                else calendar_links.online_meeting_of(raw.get("online_meeting")),
            )
        )
    return CalendarLoadResult(
        events=events,
        as_of=str(schedule.get("as_of") or as_of or to_iso(now_local())),
        status="empty" if not events else "ok",
        is_dummy=True,
        detail="dummy fixture",
    )


def load_calendar(
    config: dict[str, Any], *, force_dummy: bool = False
) -> CalendarLoadResult:
    """予定を読む。読み取りだけで、作成も変更もしない。"""
    cfg = source_config(config, "outlook_calendar")
    if not bool(cfg.get("enabled")):
        return CalendarLoadResult(
            events=[], as_of=to_iso(now_local()), status="disabled", detail="disabled"
        )
    mode = str(cfg.get("mode") or source_config(config, "outlook").get("mode") or "auto")
    if force_dummy or mode == "dummy" or (mode == "auto" and not is_windows()):
        return _calendar_dummy(config, "")

    if not is_windows():
        raise SourceError("unsupported_platform", "Outlook COM は Windows だけで動く")
    returncode, stdout, stderr = _run_worker(_calendar_payload(config))
    if returncode != 0:
        detail = (stderr or "").strip()[-400:] or f"worker exit={returncode}"
        raise SourceError("bad_response", detail)
    try:
        result = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise SourceError("bad_response", "worker wrote no JSON") from exc
    if not isinstance(result, dict) or not result.get("ok"):
        code = str(result.get("error") or "bad_response") if isinstance(result, dict) else "bad_response"
        detail = str(result.get("detail") or "") if isinstance(result, dict) else ""
        raise SourceError(code, detail or None)

    outlook_diag.append(
        config,
        "calendar",
        {
            "as_of": result.get("as_of"),
            "event_count": len(result.get("events") or []),
            "private_count": int(result.get("private_count") or 0),
            "all_day_count": int(result.get("all_day_count") or 0),
            "tentative_count": int(result.get("tentative_count") or 0),
            "with_location_count": int(result.get("with_location_count") or 0),
            "teams_url_count": int(result.get("teams_url_count") or 0),
        },
    )
    events = []
    for raw in result.get("events") or []:
        if not isinstance(raw, dict) or not isinstance(raw.get("start_at"), str):
            continue
        subject = str(raw.get("subject") or "")
        private = bool(raw.get("private"))
        events.append(
            CalendarEvent(
                id=str(raw.get("id") or ""),
                start_at=raw.get("start_at"),
                end_at=raw.get("end_at") if isinstance(raw.get("end_at"), str) else None,
                subject=subject,
                all_day=bool(raw.get("all_day")),
                private=private,
                tentative=bool(raw.get("tentative")),
                location=raw.get("location") if isinstance(raw.get("location"), str) else None,
                ticket_refs=calendar_links.clean_ticket_refs(
                    raw.get("ticket_refs"), subject, private
                ),
                online_meeting=None
                if private
                else calendar_links.online_meeting_of(raw.get("online_meeting")),
                entry_id=str(raw.get("entry_id") or "") or None,
                store_id=str(raw.get("store_id") or "") or None,
            )
        )
    events.sort(key=lambda event: event.start_at or "")
    return CalendarLoadResult(
        events=events,
        as_of=str(result.get("as_of") or to_iso(now_local())),
        status="empty" if not events else "ok",
        detail="outlook com",
    )


def load_mail(
    config: dict[str, Any], *, force_dummy: bool = False, overlap_days: int | None = None
) -> MailLoadResult:
    """設定に従ってメールを読む。失敗してもアプリは止めない。"""
    cfg = source_config(config, "outlook")
    mode = str(cfg.get("mode") or "auto")
    if force_dummy or mode == "dummy" or not cfg.get("enabled", True):
        return load_dummy(config)

    if not is_windows():
        if mode == "live":
            return MailLoadResult(
                messages=[],
                as_of=to_iso(now_local()),
                period_start=None,
                period_end=None,
                source_status="nogo",
                error_code="unsupported_platform",
                is_dummy=False,
                detail="Windows ではないため Outlook COM を使えない",
            )
        return load_dummy(config)

    try:
        return load_live(config, overlap_days=overlap_days)
    except SourceError as exc:
        try:
            salt = outlook_diag.get_salt(config)
            payload: dict[str, Any] = {
                "code": exc.code,
                "detail_hash": outlook_diag.diag_hash(salt, exc.detail or ""),
                "detail_len": len(exc.detail or ""),
                "timeout_seconds": _worker_timeout(config),
            }
            if exc.progress:
                payload["progress"] = exc.progress
            outlook_diag.append(config, "collect_error", payload)
        except Exception:  # noqa: BLE001 - 診断で取得を止めない
            pass
        # fixture を実メールとして出さない。build 側で前回のキャッシュを使う。
        return MailLoadResult(
            messages=[],
            as_of=to_iso(now_local()),
            period_start=None,
            period_end=None,
            source_status="nogo",
            error_code=exc.code,
            is_dummy=False,
            detail=exc.detail,
        )
