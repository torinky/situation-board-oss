"""アプリに組み込む環境確認。

別スクリプトにせず、`situation-board doctor` と画面の ENV から同じ関数を呼ぶ。
失敗してもアプリは止めず、状態だけを返す。
"""

from __future__ import annotations

import ctypes
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

from . import ai
from .config import app_data_dir, environment, is_windows, source_config
from .mcp_client import probe_configured
from .models import now_local, to_iso


def _check(check_id: str, label: str, fn: Callable[[], tuple[str, str | None]]) -> dict[str, Any]:
    started = time.monotonic()
    try:
        status, detail = fn()
    except Exception as exc:  # 環境確認でアプリを落とさない
        status, detail = "nogo", f"{type(exc).__name__}: {exc}"
    return {
        "id": check_id,
        "label": label,
        "status": status,
        "detail": detail,
        "duration_ms": int((time.monotonic() - started) * 1000),
    }


def _platform_check() -> tuple[str, str | None]:
    bits = 64 if sys.maxsize > 2**32 else 32
    detail = f"{platform.system()} {platform.release()} / Python {platform.python_version()} ({bits}bit)"
    return "go", detail


def _app_data_check(config: dict[str, Any]) -> tuple[str, str | None]:
    path = app_data_dir(config)
    path.mkdir(parents=True, exist_ok=True)
    probe = path / ".write_probe"
    probe.write_text("ok", encoding="utf-8")
    probe.unlink(missing_ok=True)
    return "go", str(path)


def runtime_source(config: dict[str, Any]) -> str:
    """Return client-setup / standalone / unknown without changing env."""
    raw = os.environ.get("SB_RUNTIME_SOURCE", "").strip()
    if raw in {"client-setup", "standalone"}:
        return raw
    record = app_data_dir(config).parent / "runtime.json"
    try:
        data = json.loads(record.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "unknown"
    value = str(data.get("source") or "") if isinstance(data, dict) else ""
    if value == "bundled":
        return "standalone"
    return value if value in {"client-setup", "standalone"} else "unknown"


def _edgeai_check(config: dict[str, Any]) -> tuple[str, str | None]:
    source = runtime_source(config)
    env = environment(config)
    home = Path(str(env.get("edgeai_home") or ""))
    python = Path(str(env.get("python") or ""))
    if not str(env.get("edgeai_home") or ""):
        return "skip", "environment.edgeai_home が未設定"
    if not is_windows() and not home.exists():
        return "skip", "Windows ではない（共有 runtime の確認は実機で行う）"
    if not home.exists():
        return "nogo", f"EDGEAI_HOME がない: {home}"
    if not python.exists():
        return "nogo", f"Python がない: {python}"
    suffix = "（client-setup と共有）" if source == "standalone" else ""
    return "go", f"{home} / {python}{suffix}"


def _outlook_check(config: dict[str, Any]) -> tuple[str, str | None]:
    if not is_windows():
        return "skip", "Windows ではない"
    env = environment(config)
    raw = str(env.get("outlook_exe") or "")
    exe = Path(raw) if raw else Path("")
    if not raw or not exe.exists():
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\OUTLOOK.EXE",
            ) as key:
                exe = Path(winreg.QueryValue(key, None))
        except OSError:
            return "nogo", "Outlook Classic の場所が分からない"
    running = False
    try:
        proc = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq OUTLOOK.EXE", "/NH"],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
        running = "OUTLOOK.EXE" in (proc.stdout or "").upper()
    except OSError:
        pass
    if not running:
        return "warn", f"Outlook は未起動: {exe}"
    return "go", str(exe)


def _calendar_check(config: dict[str, Any]) -> tuple[str, str | None]:
    cfg = source_config(config, "outlook_calendar")
    if not bool(cfg.get("enabled")):
        return "skip", "無効（sources.outlook_calendar.enabled）"
    if not is_windows():
        return "skip", "Windows ではない"
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "situation_board.outlook_worker"],
            input=json.dumps({"mode": "calendar", "days_ahead": 2, "max_items": 1}),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return "nogo", "予定表の確認が30秒を超えた"
    if proc.returncode != 0:
        return "nogo", (proc.stderr or "")[-200:]
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return "nogo", "予定表の応答が JSON ではない"
    if not isinstance(result, dict) or not result.get("ok"):
        detail = str(result.get("detail") or "") if isinstance(result, dict) else ""
        return "nogo", detail or "予定表を読めない"
    count = len(result.get("events") or [])
    return "go", f"予定を{count}件読めた（最大1件だけ確認）"


def _com_check(config: dict[str, Any]) -> tuple[str, str | None]:
    if not is_windows():
        return "skip", "Windows ではない"
    if importlib.util.find_spec("win32com") is None:
        return "nogo", "pywin32 がない（共有 runtime か client-setup の Python を使う）"
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "situation_board.outlook_worker"],
            input=json.dumps({"mode": "probe"}),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return "nogo", "COM の確認が15秒を超えた（Outlook の応答待ち）"
    if proc.returncode != 0:
        return "nogo", (proc.stderr or "")[-200:]
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return "nogo", "COM の応答が JSON ではない"
    if result.get("ok"):
        return "go", str(result.get("detail") or "COM 到達")
    return "nogo", str(result.get("error") or "COM 到達不可")


def _mcp_check(config: dict[str, Any]) -> tuple[str, str | None]:
    cfg = config.get("mcp", {}) if isinstance(config.get("mcp"), dict) else {}
    names = cfg.get("probe_servers")
    if not isinstance(names, list) or not names:
        names = None
    path, results = probe_configured(config, names=names)
    if path is None:
        return "skip", "mcp.json が見つからない"
    if not results:
        return "skip", f"対象サーバがない: {path}"
    go = [r["name"] for r in results if r.get("status") == "go"]
    bad = [f"{r['name']}:{r.get('error')}" for r in results if r.get("status") == "nogo"]
    if go and not bad:
        return "go", f"{path} / " + ", ".join(go)
    if go:
        return "warn", f"{path} / GO: {', '.join(go)} / NO-GO: {', '.join(bad)}"
    return "nogo", f"{path} / " + ", ".join(bad)


def _ai_check(config: dict[str, Any]) -> tuple[str, str | None]:
    status = ai.check(config)
    return status.status, status.detail


def _shared_folder_check(config: dict[str, Any]) -> tuple[str, str | None]:
    cfg = config.get("update", {}) if isinstance(config.get("update"), dict) else {}
    if not cfg.get("enabled"):
        return "skip", "更新は無効"
    raw = str(cfg.get("manifest") or "")
    if not raw:
        return "nogo", "manifest が未設定"
    path = Path(raw)
    if path.exists():
        return "go", str(path)
    return "warn", f"まだ見えない: {path}"


def _powershell_check(config: dict[str, Any]) -> tuple[str, str | None]:
    if not is_windows():
        return "skip", "Windows ではない"
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-ExecutionPolicy -Scope CurrentUser"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "nogo", type(exc).__name__
    value = (proc.stdout or "").strip()
    if not value:
        return "warn", "取得できなかった"
    return ("warn" if value in {"Restricted", "AllSigned"} else "go"), value


def _admin_check(config: dict[str, Any]) -> tuple[str, str | None]:
    if not is_windows():
        return "skip", "Windows ではない"
    try:
        is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return "skip", "判定できない"
    return ("warn" if is_admin else "go"), "管理者" if is_admin else "標準ユーザー"


def run_checks(
    config: dict[str, Any],
    *,
    quick: bool = False,
    progress: Callable[[str, str, dict[str, Any] | None], None] | None = None,
) -> dict[str, Any]:
    checks = [
        ("platform", "OS / Python", _platform_check),
        ("app_data", "ローカルデータ", lambda: _app_data_check(config)),
        ("edgeai", "Python runtime", lambda: _edgeai_check(config)),
        ("outlook", "Outlook Classic", lambda: _outlook_check(config)),
    ]
    if not quick:
        checks.extend(
            [
                ("com", "COM 到達", lambda: _com_check(config)),
                ("calendar", "予定表", lambda: _calendar_check(config)),
        ("mcp", "MCP サーバ", lambda: _mcp_check(config)),
                ("ai", "AI エンドポイント", lambda: _ai_check(config)),
                ("shared", "共有フォルダ", lambda: _shared_folder_check(config)),
                ("powershell", "PowerShell 実行ポリシー", lambda: _powershell_check(config)),
                ("admin", "管理者権限", lambda: _admin_check(config)),
            ]
        )
    results: list[dict[str, Any]] = []
    for check_id, label, fn in checks:
        if progress:
            progress("start", label, None)
        item = _check(check_id, label, fn)
        results.append(item)
        if progress:
            progress("done", label, item)
    summary = {"go": 0, "warn": 0, "nogo": 0, "skip": 0}
    for item in results:
        summary[item["status"]] = summary.get(item["status"], 0) + 1
    return {
        "generated_at": to_iso(now_local()),
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "executable": sys.executable,
        "runtime_source": runtime_source(config),
        "quick": quick,
        "skipped": [] if not quick else ["com", "mcp", "ai", "shared", "powershell", "admin"],
        "summary": summary,
        "checks": results,
    }


def render_text(result: dict[str, Any]) -> str:
    marks = {"go": "GO", "warn": "WARN", "nogo": "NO-GO", "skip": "SKIP"}
    lines = [
        f"SituationBoard environment  {result.get('generated_at')}",
        f"{result.get('platform')} / Python {result.get('python')}",
        "",
    ]
    for item in result.get("checks", []):
        if not isinstance(item, dict):
            continue
        mark = marks.get(str(item.get("status")), "?")
        detail = item.get("detail") or ""
        lines.append(f"[{mark:5}] {item.get('label')}: {detail}")
    summary = result.get("summary", {})
    lines.append("")
    lines.append(
        "summary: "
        + " ".join(f"{k}={summary.get(k, 0)}" for k in ("go", "warn", "nogo", "skip"))
    )
    return "\n".join(lines)
