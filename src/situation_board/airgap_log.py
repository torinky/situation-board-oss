"""エアギャップ先の確認に使う小さなログ。

通常の run/events ログとは別に、セットアップ、更新、起動、画面、メール、
AI、設定、環境確認、終了の最後の結果を安定した形で残す。
本文、件名、宛先、実パス、URL、API キーは入れない。
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import platform
import shutil
import struct
from datetime import datetime
from pathlib import Path
from typing import Any

from . import __version__
from .logging_util import _append_jsonl, _read_json, _write_json, get_logger

SCHEMA = 1
EVENTS = {
    "airgap.setup",
    "airgap.update",
    "airgap.startup",
    "airgap.window",
    "airgap.mail",
    "airgap.ai",
    "airgap.config",
    "airgap.doctor",
    "airgap.shutdown",
}
RESULTS = {"ok", "warn", "fail", "skip"}
CHECKS = ("setup_ok", "window_ok", "mail_ok", "ai_ok", "update_ok", "rollback_ok")
LAST_KEYS = {
    "airgap.setup": "last_setup",
    "airgap.update": "last_update",
    "airgap.startup": "last_startup",
    "airgap.window": "last_window",
    "airgap.mail": "last_mail",
    "airgap.ai": "last_ai",
    "airgap.config": "last_config",
    "airgap.doctor": "last_doctor",
    "airgap.shutdown": "last_shutdown",
}
FORBIDDEN_DETAIL_KEYS = {
    "path",
    "paths",
    "url",
    "uri",
    "host",
    "hostname",
    "user",
    "username",
    "email",
    "emails",
    "address",
    "addresses",
    "subject",
    "body",
    "draft",
    "token",
    "secret",
    "api_key",
}


def _now() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def _home(config: dict[str, Any]) -> Path | None:
    meta = config.get("_meta") if isinstance(config.get("_meta"), dict) else {}
    raw = str(meta.get("config_path") or "").strip()
    if not raw:
        return None
    path = Path(raw)
    return path.parent.parent if path.parent.name == "site" else path.parent


def _read_json_file(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _profile_runtime(home: Path | None) -> tuple[str, str]:
    if home is None:
        return "unknown", "unknown"
    record = _read_json_file(home / "runtime.json")
    profile = str(record.get("profile") or "").strip()
    source = str(record.get("source") or "").strip()
    if not profile and source == "bundled":
        profile = "standalone"
    if profile not in {"standalone", "client-setup"}:
        profile = "unknown"
    runtime = {"bundled": "embedded", "client-setup": "edgeai", "system": "system"}.get(
        source, "unknown"
    )
    return profile, runtime


def _os_info() -> dict[str, Any]:
    name = platform.system() or "unknown"
    build = None
    if name == "Windows":
        parts = (platform.version() or "").split(".")
        build = parts[-1] if parts and parts[-1].isdigit() else None
    return {
        "name": name,
        "build": build,
        "arch": "64" if struct.calcsize("P") * 8 == 64 else "32",
    }


def _first_file(paths: list[Path]) -> bool:
    return any(path.is_file() for path in paths)


def _edge_paths() -> list[Path]:
    roots = [
        os.environ.get("ProgramFiles(x86)"),
        os.environ.get("ProgramFiles"),
        os.environ.get("LOCALAPPDATA"),
    ]
    return [
        Path(root) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        for root in roots
        if root
    ]


def _chrome_paths() -> list[Path]:
    roots = [
        os.environ.get("ProgramFiles"),
        os.environ.get("ProgramFiles(x86)"),
        os.environ.get("LOCALAPPDATA"),
    ]
    return [
        Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe"
        for root in roots
        if root
    ]


def _registry_value(root: int, key: str, name: str) -> str | None:
    try:
        import winreg  # type: ignore[import-not-found]
    except ImportError:
        return None
    try:
        with winreg.OpenKey(root, key) as handle:
            value, _ = winreg.QueryValueEx(handle, name)
            return str(value)
    except OSError:
        return None


def _webview2_version() -> str | None:
    if platform.system() != "Windows":
        return None
    key = r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F1E7E5AB-1A2A-4A6B-9B2E-0F1B6B1D9B5A}"
    for root in (0x80000002, 0x80000001):  # HKLM, HKCU
        value = _registry_value(root, key, "pv")
        if value:
            return value
    return None


def _features() -> dict[str, Any]:
    outlook = shutil.which("OUTLOOK.EXE")
    outlook_paths = [
        Path(root) / "Microsoft Office" / "root" / "Office16" / "OUTLOOK.EXE"
        for root in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"))
        if root
    ]
    pywin32 = None
    try:
        pywin32 = importlib.metadata.version("pywin32")
    except importlib.metadata.PackageNotFoundError:
        pass
    webview2 = _webview2_version()
    return {
        "edge": {"present": _first_file(_edge_paths()), "version": None},
        "chrome": {"present": _first_file(_chrome_paths()), "version": None},
        "webview2": {"present": webview2 is not None, "version": webview2},
        "outlook": {"present": bool(outlook) or _first_file(outlook_paths), "version": None},
        "python": {"version": platform.python_version(), "pywin32": pywin32},
    }


def _python_mode(home: Path | None) -> str | None:
    """同梱 Python を複写したか、既存を再利用したか。古い記録では None。"""
    if home is None:
        return None
    mode = str(_read_json_file(home / "runtime.json").get("python_mode") or "").strip()
    return mode if mode in {"copied", "reused", "shared"} else None


def environment_for_home(home: Path | None) -> dict[str, Any]:
    profile, runtime = _profile_runtime(home)
    return {
        "app_version": __version__,
        "profile": profile,
        "runtime": runtime,
        "python_mode": _python_mode(home),
        "os": _os_info(),
        "features": _features(),
    }


def environment(config: dict[str, Any]) -> dict[str, Any]:
    return environment_for_home(_home(config))


def _safe_details(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): _safe_details(item)
            for key, item in value.items()
            if str(key).lower() not in FORBIDDEN_DETAIL_KEYS
        }
    if isinstance(value, list):
        return [_safe_details(item) for item in value[:50]]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return type(value).__name__


def _check(event: str, result: str, details: dict[str, Any], checks: dict[str, Any]) -> None:
    if result == "skip":
        return
    value = result != "fail"
    key = {
        "airgap.setup": "setup_ok",
        "airgap.update": "update_ok",
        "airgap.window": "window_ok",
        "airgap.mail": "mail_ok",
        "airgap.ai": "ai_ok",
    }.get(event)
    if key:
        checks[key] = value
    if event == "airgap.update" and isinstance(details.get("rollback_available"), bool):
        checks["rollback_ok"] = bool(details["rollback_available"])


def _latest_at(directory: Path) -> dict[str, Any]:
    path = directory / "airgap-latest.json"
    current = _read_json(path)
    if not isinstance(current, dict) or current.get("schema") != SCHEMA:
        current = {"schema": SCHEMA, "checks": {key: None for key in CHECKS}, "features": {}}
    current.setdefault("checks", {key: None for key in CHECKS})
    for key in CHECKS:
        current["checks"].setdefault(key, None)
    return current


def record_home(
    home: str | Path,
    event: str,
    result: str,
    reason: str | None = None,
    details: dict[str, Any] | None = None,
    duration_ms: int | None = None,
) -> dict[str, Any] | None:
    """home 配下のログに1件を残す。書き込み失敗で呼び出し元を止めない。"""
    if event not in EVENTS or result not in RESULTS:
        return None
    try:
        base = Path(home)
        env = environment_for_home(base)
        entry = {
            "schema": SCHEMA,
            "ts": _now(),
            "event": event,
            "result": result,
            "reason": reason,
            **env,
            "duration_ms": duration_ms,
            "details": _safe_details(details or {}),
        }
        directory = base / "logs"
        _append_jsonl(directory / "airgap-history.jsonl", entry)
        latest = _latest_at(directory)
        latest.update(
            {
                "schema": SCHEMA,
                "generated_at": entry["ts"],
                "app_version": env["app_version"],
                "profile": env["profile"],
                "runtime": env["runtime"],
                "os": env["os"],
                "features": env["features"],
            }
        )
        key = LAST_KEYS[event]
        latest[key] = entry
        _check(event, result, entry["details"], latest["checks"])
        _write_json(directory / "airgap-latest.json", latest)
        return entry
    except Exception as exc:  # noqa: BLE001 - 記録の失敗で本体を止めない
        logger = get_logger()
        if logger.handlers:
            logger.warning("airgap log を更新できません: %s", type(exc).__name__)
        return None


def record(
    config: dict[str, Any],
    event: str,
    result: str,
    reason: str | None = None,
    details: dict[str, Any] | None = None,
    duration_ms: int | None = None,
) -> dict[str, Any] | None:
    """1件を履歴と latest に残す。書き込み失敗で呼び出し元を止めない。"""
    home = _home(config)
    if home is None:
        return None
    return record_home(home, event, result, reason, details, duration_ms)


def write_setup(home: str | Path, payload: dict[str, Any]) -> Path:
    path = Path(home) / "logs" / "airgap-setup.json"
    env = environment_for_home(Path(home))
    value = {
        "schema": SCHEMA,
        "ts": _now(),
        **env,
        **_safe_details(payload),
    }
    _write_json(path, value)
    return path


def read_setup(home: str | Path) -> dict[str, Any] | None:
    path = Path(home) / "logs" / "airgap-setup.json"
    value = _read_json(path)
    return value if isinstance(value, dict) else None
