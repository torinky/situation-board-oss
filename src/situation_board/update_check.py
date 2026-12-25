"""更新の状態を読むだけの処理。書き込みと更新の実行はしない。

`site\\config.json` の `update.manifest` が指す `latest.json` を読み、
現在の版と比べて、新しい版があるかを返す。

返す値に、共有パス、UNC、ホスト名、共有名を含めない。
画面とログには、版、profile、SHA-256 の先頭12文字、理由コードだけを出す。
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 4
PACKAGE_NAME = "situation-board"
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
MAX_NOTES = 5
MAX_NOTE_CHARS = 200
CACHE_SECONDS = 60
DEFAULT_TIMEOUT = 5.0

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
_VERSION_RE = re.compile(r"^\d+(?:\.\d+)*$")

_cache_lock = threading.Lock()
_cache: dict[str, Any] = {"key": None, "at": 0.0, "status": None}
_inflight = threading.Lock()


class UpdateCheckError(RuntimeError):
    """更新の状態を読めない理由を持つ。理由コードだけを外へ出す。"""

    def __init__(self, reason: str, message: str = "") -> None:
        super().__init__(message or reason)
        self.reason = reason


def home_dir(config: dict[str, Any]) -> Path:
    """導入先を返す。`site/config.json` の親の親を第一候補にする。"""
    meta = config.get("_meta") if isinstance(config.get("_meta"), dict) else {}
    raw = str(meta.get("user_config_path") or "").strip()
    if raw:
        path = Path(raw)
        if path.name == "config.json" and path.parent.name.lower() == "site":
            return path.parent.parent
    local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local) / "SituationBoard"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _version_key(value: str) -> tuple[int, ...] | None:
    text = str(value or "").strip()
    if not _VERSION_RE.match(text):
        return None
    return tuple(int(part) for part in text.split("."))


def _read_current(home: Path) -> str | None:
    path = home / "current.txt"
    if not path.is_file():
        return None
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return value or None


def _installed_profile(home: Path, current: str | None) -> str | None:
    runtime_path = home / "runtime.json"
    if runtime_path.is_file():
        try:
            record = json.loads(runtime_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            record = {}
        if isinstance(record, dict):
            profile = str(record.get("profile") or "")
            if not profile and record.get("source") == "bundled":
                profile = "standalone"
            if profile:
                return profile
    if current:
        profile_path = home / "releases" / current / "profile.json"
        if profile_path.is_file():
            try:
                record = json.loads(profile_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                record = {}
            if isinstance(record, dict):
                profile = str(record.get("profile") or "")
                if profile:
                    return profile
    return None


def _manifest_path(config: dict[str, Any], home: Path) -> Path:
    update = config.get("update") if isinstance(config.get("update"), dict) else {}
    raw = str(update.get("manifest") or "").strip()
    if not raw:
        raise UpdateCheckError("manifest_missing", "更新先が設定されていません。")
    expanded = os.path.expandvars(os.path.expanduser(raw))
    path = Path(expanded)
    if not path.is_absolute():
        path = home / "site" / path
    if path.is_dir():
        path = path / "latest.json"
    return path


def _read_bytes(path: Path, timeout: float) -> bytes:
    """UNC などで止まらないよう、別スレッドで読み、時間で打ち切る。"""
    result: dict[str, Any] = {}

    def work() -> None:
        try:
            result["data"] = path.read_bytes()
        except BaseException as exc:  # noqa: BLE001 - 例外は理由コードに変換する
            result["error"] = exc

    worker = threading.Thread(target=work, name="sb-update-read", daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        raise UpdateCheckError("manifest_unreachable", "更新先の応答がありません。")
    error = result.get("error")
    if isinstance(error, FileNotFoundError):
        raise UpdateCheckError("manifest_missing", "更新先のファイルがありません。")
    if isinstance(error, OSError):
        raise UpdateCheckError("manifest_unreachable", "更新先を読めません。")
    if error is not None:
        raise UpdateCheckError("manifest_invalid", "更新先を読めません。")
    data = result.get("data")
    if not isinstance(data, (bytes, bytearray)):
        raise UpdateCheckError("manifest_invalid", "更新先を読めません。")
    return bytes(data)


def _parse_latest(raw: bytes) -> dict[str, Any]:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UpdateCheckError("manifest_invalid", "更新先の形式が不正です。") from exc
    if not isinstance(data, dict):
        raise UpdateCheckError("manifest_invalid", "更新先の形式が不正です。")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise UpdateCheckError("manifest_invalid", "更新先の形式が対応していません。")
    if str(data.get("package") or "") != PACKAGE_NAME:
        raise UpdateCheckError("manifest_invalid", "更新先の配布物が違います。")
    return data


def _clean_notes(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    notes: list[str] = []
    for item in value:
        if not isinstance(item, str):
            continue
        text = _CONTROL_RE.sub(" ", item).strip()
        text = " ".join(text.split())
        if not text:
            continue
        notes.append(text[:MAX_NOTE_CHARS])
        if len(notes) >= MAX_NOTES:
            break
    return notes


def _base_status(config: dict[str, Any], home: Path) -> dict[str, Any]:
    update = config.get("update") if isinstance(config.get("update"), dict) else {}
    current = _read_current(home)
    return {
        "ok": True,
        "enabled": bool(update.get("enabled", False)),
        "configured": False,
        "current": current,
        "latest": None,
        "available": False,
        "profile": _installed_profile(home, current),
        "sha256": None,
        "notes": [],
        "critical": False,
        "checked_at": None,
        "reason": None,
        "signature": "unsigned",
    }


def _resolve(config: dict[str, Any], home: Path, timeout: float) -> dict[str, Any]:
    status = _base_status(config, home)
    manifest_path = _manifest_path(config, home)
    status["configured"] = True
    data = _parse_latest(_read_bytes(manifest_path, timeout))

    latest = str(data.get("version") or "").strip()
    latest_key = _version_key(latest)
    if latest_key is None:
        raise UpdateCheckError("version_invalid", "更新先のバージョンが不正です。")

    status["latest"] = latest
    status["notes"] = _clean_notes(data.get("notes"))
    status["critical"] = bool(data.get("critical"))
    status["checked_at"] = _utc_now()

    current = status.get("current")
    current_key = _version_key(str(current or ""))
    if current_key is None:
        raise UpdateCheckError("version_invalid", "現在のバージョンを読めません。")
    if latest_key == current_key:
        status["reason"] = "same_version"
        return status
    if latest_key < current_key:
        status["reason"] = "version_older"
        return status

    profile = status.get("profile")
    profiles = data.get("profiles")
    if not profile or not isinstance(profiles, dict):
        status["reason"] = "profile_missing"
        return status
    entry = profiles.get(profile)
    if not isinstance(entry, dict):
        status["reason"] = "profile_missing"
        return status
    sha256 = str(entry.get("sha256") or "")
    if not SHA256_RE.match(sha256):
        raise UpdateCheckError("manifest_invalid", "更新先の SHA-256 が不正です。")
    status["sha256"] = sha256[:12]
    status["available"] = True
    return status


def status(config: dict[str, Any], *, force: bool = False, timeout: float = DEFAULT_TIMEOUT) -> dict[str, Any]:
    """更新の状態を返す。読めないときも例外にせず、理由コードを返す。"""
    home = home_dir(config)
    key = str(home)
    now = time.time()
    if not force:
        with _cache_lock:
            cached = _cache.get("status")
            if (
                isinstance(cached, dict)
                and _cache.get("key") == key
                and now - float(_cache.get("at") or 0) < CACHE_SECONDS
            ):
                return dict(cached)

    # 同時に何本も走らせない。先行が終わるまで待ち、結果を使う。
    acquired = _inflight.acquire(timeout=max(0.1, timeout))
    if not acquired:
        return _failure_status(config, home, "busy")
    try:
        if not force:
            with _cache_lock:
                cached = _cache.get("status")
                if (
                    isinstance(cached, dict)
                    and _cache.get("key") == key
                    and time.time() - float(_cache.get("at") or 0) < CACHE_SECONDS
                ):
                    return dict(cached)
        try:
            result = _resolve(config, home, timeout)
        except UpdateCheckError as exc:
            result = _failure_status(config, home, exc.reason)
    finally:
        _inflight.release()

    with _cache_lock:
        _cache["key"] = key
        _cache["at"] = time.time()
        _cache["status"] = dict(result)
    return result


def _failure_status(config: dict[str, Any], home: Path, reason: str) -> dict[str, Any]:
    status = _base_status(config, home)
    status["reason"] = reason
    status["checked_at"] = _utc_now()
    update = config.get("update") if isinstance(config.get("update"), dict) else {}
    status["configured"] = bool(str(update.get("manifest") or "").strip())
    return status


def clear_cache() -> None:
    with _cache_lock:
        _cache["key"] = None
        _cache["at"] = 0.0
        _cache["status"] = None


REASON_TEXT = {
    "manifest_missing": "更新先が設定されていないか、ファイルがありません。配布担当に連絡してください。",
    "manifest_unreachable": "更新先に接続できません。共有フォルダに接続できるか確認してください。",
    "manifest_invalid": "更新先の内容が読めません。配布担当に連絡してください。",
    "profile_missing": "この端末の構成に合う配布物がありません。配布担当に連絡してください。",
    "same_version": "最新のバージョンを使っています。",
    "version_older": "更新先のバージョンが、この端末より古いです。配布担当に連絡してください。",
    "version_invalid": "バージョンを読めません。配布担当に連絡してください。",
    "busy": "更新の確認が混み合っています。少し待ってから確認してください。",
}


def reason_text(reason: str | None) -> str:
    return REASON_TEXT.get(str(reason or ""), "")
