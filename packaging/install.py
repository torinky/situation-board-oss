#!/usr/bin/env python3
"""SituationBoard のエアギャップ導入スクリプト。

管理者権限を使わない。
配布 zip の manifest.json を検証してから、
%LOCALAPPDATA%\\SituationBoard\\releases\\<version>\\app に複写する。
site/config.json と data は上書きしない。

このファイルは配布 zip の直下に入り、setup.cmd から呼ばれる。
導入後は tools/install.py に写り、rollback と verify に使う。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import app_control  # noqa: E402

APP_NAME = "SituationBoard"
MANIFEST_NAME = "manifest.json"
PROFILE_NAME = "profile.json"
TOOL_FILES = ("install.py", "configure.py", "update.py", "app_control.py", "launcher.py", "splash.py")
RUNTIME_DIR = "runtime"
RUNTIME_META = "runtime-meta.json"
UPDATE_MANIFEST_FILE = "update-manifest.txt"
MAX_UPDATE_MANIFEST_CHARS = 1024
VERSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._-]*$")


class InstallError(RuntimeError):
    """導入を続けられない状態。"""


class SiteManifestError(InstallError):
    """配布先設定ファイル (update-manifest.txt) を読めない。"""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


class ManifestError(InstallError):
    """manifest の照合で見つかった問題を、まとめて持つ。

    1件目で止めると、展開が不完全なのか、1ファイルだけ壊れたのかを
    利用者が判断できない。欠落と不一致を集めてから失敗にする。
    """

    def __init__(
        self,
        message: str,
        *,
        total: int,
        found: int,
        missing: list[str],
        mismatch: list[str],
        not_listed: list[str],
    ) -> None:
        super().__init__(message)
        self.total = total
        self.found = found
        self.missing = missing
        self.mismatch = mismatch
        self.not_listed = not_listed


def now_iso() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def redact(value: Any, roots: tuple[str, ...] = ()) -> Any:
    """ログに書く前に、利用者のホームと実パスを伏せる。"""
    if isinstance(value, dict):
        return {str(key): redact(item, roots) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item, roots) for item in value[:50]]
    if isinstance(value, str):
        text = value
        for root in roots:
            if root:
                text = text.replace(root, "%SB_HOME%")
        text = text.replace(str(Path.home()), "%USERPROFILE%")
        for env in ("LOCALAPPDATA", "USERPROFILE", "APPDATA"):
            path = os.environ.get(env)
            if path:
                text = text.replace(path, f"%{env}%")
        text = re.sub(r"(?i)([A-Z]:\\Users\\)[^\\\s]+", r"\1%USERNAME%", text)
        return text[:500]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return redact(str(value), roots)


def default_home() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / APP_NAME
    return Path.home() / "AppData" / "Local" / APP_NAME


def default_edgeai_home() -> Path:
    """client-setup と共有する Python のルート。"""
    raw = os.environ.get("EDGEAI_HOME", "").strip()
    if raw:
        return Path(os.path.expandvars(raw)).expanduser()
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / "EdgeAI"
    return Path.home() / "AppData" / "Local" / "EdgeAI"


def shared_python(edgeai_home: Path) -> Path:
    return edgeai_home / "bin" / "python" / "python" / "python.exe"


# 共通キット 33 以降が、使用中の Python を知らせるファイル。1行目が EDGEAI_HOME からの相対パス。
# 起動用の .cmd は同じ形を findstr で確かめる（POINTER_PATTERN）。
POINTER = "edgeai-common-v1/python-path.txt"
POINTER_RE = re.compile(r"edgeai-common-v1/[0-9a-z/-]+/python\.exe")
POINTER_PATTERN = "edgeai-common-v1/[0-9a-z/-]*/python[.]exe"


def pointed_python(edgeai_home: Path) -> Path | None:
    """共通キットの入口ファイルが指す Python。無い、壊れている、指す先が無いときは None。"""
    try:
        with (edgeai_home / POINTER).open("rb") as handle:
            lines = handle.read(4096).decode("ascii").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    if not lines or not POINTER_RE.fullmatch(lines[0]):
        return None
    exe = edgeai_home.joinpath(*lines[0].split("/"))
    try:
        return exe if exe.is_file() else None
    except OSError:
        return None


def is_pointed(exe: str | Path, edgeai_home: str | Path) -> bool:
    """共通キットが管理する Python か。キャッシュも含めて、中に何も書かない。"""
    try:
        Path(exe).relative_to(Path(edgeai_home) / "edgeai-common-v1")
    except ValueError:
        return False
    return True


def pycache_dir(home: Path) -> Path:
    return home / "pycache"


def normalize_path_arg(value: str) -> str:
    """cmd から渡されたパスの前後の引用符を落とす。

    `--home "C:\\...\\SituationBoard\\"` のように引用符の直前が `\\` だと、
    Windows の引数解析が引用符を値の一部として渡すことがある。
    """
    return value.strip().strip('"')


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_relative(value: str) -> Path:
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise InstallError(f"manifest のパスが不正です: {value}")
    return path


def load_manifest(source: Path) -> dict[str, Any]:
    path = source / MANIFEST_NAME
    if not path.is_file():
        raise InstallError(f"manifest.json がありません: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallError(f"manifest.json を読めません: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("files"), list):
        raise InstallError("manifest.json の形式が不正です")
    version = str(data.get("version") or "")
    if not version:
        raise InstallError("manifest.json に version がありません")
    return data


def load_profile(source: Path) -> dict[str, Any]:
    """配布物の profile を読む。古い配布物は client-setup とみなす。"""
    path = source / PROFILE_NAME
    if not path.is_file():
        return {"schema_version": 1, "profile": "client-setup", "runtime": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallError(f"profile.json を読めません: {exc}") from exc
    if not isinstance(data, dict):
        raise InstallError("profile.json の形式が不正です")
    kind = str(data.get("profile") or "")
    if kind not in {"client-setup", "standalone"}:
        raise InstallError(f"profile.json の profile が不正です: {kind}")
    if kind == "standalone" and not isinstance(data.get("runtime"), dict):
        raise InstallError("standalone の profile に runtime がありません")
    return data


def verify_manifest(source: Path, manifest: dict[str, Any]) -> int:
    """manifest に載っている全ファイルの SHA-256 を照合する。

    欠落と不一致は最後まで集める。展開が不完全なときに、
    どのファイルが足りないかを一度に示すため。
    """
    seen: set[str] = set()
    declared: set[str] = set()
    missing: list[str] = []
    mismatch: list[str] = []
    found = 0
    for item in manifest["files"]:
        if not isinstance(item, dict):
            raise InstallError("manifest の files 要素が不正です")
        rel = safe_relative(str(item.get("path") or ""))
        rel_text = rel.as_posix()
        if rel_text in declared:
            raise InstallError(f"manifest に重複があります: {rel_text}")
        declared.add(rel_text)
        expected = str(item.get("sha256") or "").lower()
        if len(expected) != 64:
            raise InstallError(f"SHA-256 が不正です: {rel_text}")
        path = source / rel
        if not path.is_file():
            missing.append(rel_text)
            continue
        found += 1
        actual = sha256_file(path)
        if actual.lower() != expected:
            mismatch.append(rel_text)
            continue
        seen.add(rel_text)

    required = {
        "profile.json",
        *TOOL_FILES,
        "install.cmd",
        "setup.cmd",
        "configure.cmd",
        "README.md",
        "app/run.py",
        "app/src/situation_board/__main__.py",
    }
    not_listed = sorted(required - declared)
    # 列挙の順はファイルシステムに依存する。表示と記録を再現できるよう並べる。
    missing.sort()
    mismatch.sort()
    if missing or mismatch or not_listed:
        parts: list[str] = []
        if missing:
            parts.append(f"manifest のファイルがありません: {missing[0]}")
        if mismatch:
            parts.append(f"SHA-256 が一致しません: {mismatch[0]}")
        if not_listed:
            parts.append("manifest に必須ファイルがありません: " + ", ".join(not_listed))
        message = "、".join(parts)
        rest = len(missing) + len(mismatch) + len(not_listed) - 1
        if rest > 0:
            message += f"（ほか {rest} 件）"
        raise ManifestError(
            message,
            total=len(manifest["files"]),
            found=found,
            missing=missing,
            mismatch=mismatch,
            not_listed=not_listed,
        )
    return len(seen)


def verify_runtime(source: Path, profile: dict[str, Any]) -> int:
    """standalone の runtime を、runtime-manifest.json で照合する。"""
    if str(profile.get("profile") or "client-setup") == "client-setup":
        return 0
    runtime = profile.get("runtime") if isinstance(profile.get("runtime"), dict) else {}
    root = source / str(runtime.get("path") or RUNTIME_DIR)
    manifest_rel = str(runtime.get("manifest") or f"{RUNTIME_DIR}/runtime-manifest.json")
    manifest_path = source / manifest_rel
    if not manifest_path.is_file():
        raise InstallError(f"runtime manifest がありません: {manifest_path}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallError(f"runtime manifest を読めません: {exc}") from exc
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        raise InstallError("runtime manifest の形式が不正です")
    if str(manifest.get("runtime_id") or "") != str(runtime.get("id") or ""):
        raise InstallError("runtime の識別子が profile.json と一致しません")

    declared: set[str] = set()
    missing: list[str] = []
    mismatch: list[str] = []
    found = 0
    for item in manifest["files"]:
        if not isinstance(item, dict):
            raise InstallError("runtime manifest の files 要素が不正です")
        rel = safe_relative(str(item.get("path") or ""))
        rel_text = rel.as_posix()
        if rel_text in declared:
            raise InstallError(f"runtime manifest に重複があります: {rel_text}")
        declared.add(rel_text)
        expected = str(item.get("sha256") or "").lower()
        if len(expected) != 64:
            raise InstallError(f"runtime の SHA-256 が不正です: {rel_text}")
        path = root / rel
        if not path.is_file():
            missing.append(rel_text)
            continue
        found += 1
        if sha256_file(path).lower() != expected:
            mismatch.append(rel_text)
    python_rel = str(runtime.get("python") or "bin/python/python/python.exe")
    not_listed = [] if python_rel in declared else [python_rel]
    missing.sort()
    mismatch.sort()
    if missing or mismatch or not_listed:
        parts: list[str] = []
        if missing:
            parts.append(f"runtime のファイルがありません: {missing[0]}")
        if mismatch:
            parts.append(f"runtime の SHA-256 が一致しません: {mismatch[0]}")
        if not_listed:
            parts.append("runtime manifest に Python の記載がありません: " + ", ".join(not_listed))
        message = "、".join(parts)
        rest = len(missing) + len(mismatch) + len(not_listed) - 1
        if rest > 0:
            message += f"（ほか {rest} 件）"
        raise ManifestError(
            message,
            total=len(manifest["files"]),
            found=found,
            missing=missing,
            mismatch=mismatch,
            not_listed=not_listed,
        )
    return len(declared)


def describe_verify_failure(exc: ManifestError) -> list[str]:
    """照合に失敗した理由と、利用者が次に行うことを短く返す。"""
    lines: list[str] = []
    if exc.missing:
        lines.append("展開が不完全です。配布 zip の一部が展開されていません。")
    if exc.mismatch:
        lines.append("配布物のファイルが変更されています。zip をコピーし直してください。")
        lines.append("  対処: 前回のフォルダへ重ねて展開すると、古いファイルが残って一致しません。")
        lines.append("        新しいフォルダへ展開し直してください。")
    if exc.not_listed:
        lines.append("manifest に必須ファイルの記載がありません。配布元の zip を確認してください。")
    lines.append(f"  期待 {exc.total} ファイル / 見つかった {exc.found} ファイル")
    for label, paths in (("不足", exc.missing), ("不一致", exc.mismatch)):
        if not paths:
            continue
        preview = ", ".join(sorted(paths)[:5])
        suffix = f"、ほか {len(paths) - 5} 件" if len(paths) > 5 else ""
        lines.append(f"  {label} {len(paths)} 件: {preview}{suffix}")
    if exc.missing:
        lines.append("  対処: 展開したフォルダを削除する。")
        lines.append("        zip を右クリック →「すべて展開」で C:\\Temp のような短いパスへ展開し直す。")
        lines.append("        前回のフォルダへ重ねて展開しない。")
    return lines


def write_failure_log(home: Path, source: Path, version: str, exc: ManifestError, *, stage: str = "verify") -> Path | None:
    """導入前の失敗も logs に残す。件名、本文、site、data は書かない。"""
    record = {
        "failed_at": now_iso(),
        "stage": stage,
        "version": version,
        "reason": str(exc),
        "expected_files": exc.total,
        "found_files": exc.found,
        "missing_count": len(exc.missing),
        "missing": exc.missing[:100],
        "mismatch_count": len(exc.mismatch),
        "mismatch": exc.mismatch[:100],
        "not_listed": exc.not_listed,
        "source": str(source),
    }
    record = redact(record, (str(home), str(source)))
    try:
        logs = home / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        path = logs / f"install-failed-{stamp()}.json"
        write_text(path, json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    except OSError:
        return None
    return path


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_cmd(path: Path, lines: list[str]) -> None:
    """Write a cmd file that is safe under CP932 and UTF-8.

    ASCII-only, CRLF, no BOM. Japanese belongs in README.md, not in .cmd.
    """
    for line in lines:
        if any(ord(ch) > 127 for ch in line):
            raise InstallError(f"non-ASCII character in generated {path.name}: {line!r}")
    text = "@echo off\r\n" + "\r\n".join(lines) + "\r\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("ascii"))


def write_current(home: Path, version: str) -> None:
    (home / "current.txt").write_text(version + "\n", encoding="utf-8", newline="\n")


def python_setup_lines(runtime: dict[str, Any]) -> list[str]:
    """Set process-local Python settings. Never write user or machine env.

    When setup chose the Python of the common kit, read the kit's pointer on
    every start, so a kit update does not break the entry points.  Otherwise
    use the path client-setup uses, as before.
    """
    lines = ['if not defined EDGEAI_HOME set "EDGEAI_HOME=%LOCALAPPDATA%\\EdgeAI"', 'set "PY="']
    if is_pointed(runtime.get("python_abs") or "", runtime.get("edgeai_home") or default_edgeai_home()):
        lines += [
            'set "SB_PTR=%EDGEAI_HOME%\\edgeai-common-v1\\python-path.txt"',
            f'if exist "%SB_PTR%" for /f "usebackq delims=" %%P in (`findstr /r /x /c:"{POINTER_PATTERN}" "%SB_PTR%"`) do '
            'if not defined PY if exist "%EDGEAI_HOME%\\%%P" for %%Q in ("%EDGEAI_HOME%\\%%P") do set "PY=%%~fQ"',
            "rem Never write caches into the Python that the kit manages.",
            'if defined PY set "PYTHONPYCACHEPREFIX=%SB_HOME%\\pycache"',
        ]
    lines += [
        'if not defined PY set "PY=%EDGEAI_HOME%\\bin\\python\\python\\python.exe"',
        'for %%Q in ("%PY%") do set "PYW=%%~dpQpythonw.exe"',
        'set "PYTHONUTF8=1"',
        'set "PYTHONIOENCODING=utf-8"',
        'set "PYTHONUNBUFFERED=1"',
        'set "PYTHONNOUSERSITE=1"',
        'set "PYTHONPATH="',
    ]
    if runtime.get("source") == "bundled":
        lines.append('set "SB_RUNTIME_SOURCE=standalone"')
    else:
        lines.append('set "SB_RUNTIME_SOURCE=client-setup"')
    return lines


def write_launcher(home: Path, runtime: dict[str, Any]) -> None:
    write_cmd(
        home / "launcher.cmd",
        [
            "rem SituationBoard diagnostic launcher. Python is pinned by setup.",
            "rem Progress is shown in this console. Daily use starts SituationBoard.cmd.",
            "setlocal",
            'set "SB_HOME=%~dp0"',
            'if "%SB_HOME:~-1%"=="\\" set "SB_HOME=%SB_HOME:~0,-1%"',
            *python_setup_lines(runtime),
            'set "SB_VERSION="',
            'if exist "%SB_HOME%\\current.txt" set /p SB_VERSION=<"%SB_HOME%\\current.txt"',
            'if not defined SB_VERSION (echo current.txt is missing. Run setup.cmd. & pause & exit /b 1)',
            'set "APP=%SB_HOME%\\releases\\%SB_VERSION%\\app"',
            'if not exist "%APP%\\run.py" (echo release not found: %APP% & pause & exit /b 1)',
            'if not exist "%SB_HOME%\\tools\\app_control.py" (echo app_control.py is missing. Run setup.cmd. & pause & exit /b 1)',
            '"%PY%" "%SB_HOME%\\tools\\app_control.py" --home "%SB_HOME%" --prepare',
            "if errorlevel 1 (echo Could not stop the running version. See logs. & pause & exit /b 1)",
            'pushd "%APP%"',
            '"%PY%" -X utf8 "%APP%\\run.py" serve --config "%SB_HOME%\\site\\config.json" %*',
            'set "RC=%ERRORLEVEL%"',
            "popd",
            "echo.",
            "echo Server stopped. Press any key to close this window.",
            "pause >nul",
            "exit /b %RC%",
        ],
    )


def write_quiet_launcher(home: Path, runtime: dict[str, Any]) -> None:
    """Write the daily entry point that owns the window and server lifetime."""
    write_cmd(
        home / "SituationBoard.cmd",
        [
            "rem SituationBoard launcher. Use launcher.cmd to see startup progress.",
            "setlocal",
            'set "SB_HOME=%~dp0"',
            'if "%SB_HOME:~-1%"=="\\" set "SB_HOME=%SB_HOME:~0,-1%"',
            *python_setup_lines(runtime),
            'if not exist "%PYW%" set "PYW=%PY%"',
            'if not exist "%PYW%" (echo Python is missing. Run setup.cmd. & exit /b 1)',
            'set "SB_VERSION="',
            'if exist "%SB_HOME%\\current.txt" set /p SB_VERSION=<"%SB_HOME%\\current.txt"',
            'if not defined SB_VERSION (echo current.txt is missing. Run setup.cmd. & pause & exit /b 1)',
            'set "APP=%SB_HOME%\\releases\\%SB_VERSION%\\app"',
            'if not exist "%APP%\\run.py" (echo release not found: %APP% & pause & exit /b 1)',
            'if not exist "%SB_HOME%\\tools\\launcher.py" (echo launcher.py is missing. Run setup.cmd. & pause & exit /b 1)',
            'start "" /D "%SB_HOME%" "%PYW%" "%SB_HOME%\\tools\\launcher.py" --home "%SB_HOME%" %*',
            "exit /b %ERRORLEVEL%",
        ],
    )


def write_stop(home: Path, runtime: dict[str, Any]) -> None:
    """Write the entry point that stops a running app without opening a window."""
    write_cmd(
        home / "stop.cmd",
        [
            "rem Stop the running SituationBoard. No URL or token is printed.",
            "setlocal",
            'set "SB_HOME=%~dp0"',
            'if "%SB_HOME:~-1%"=="\\" set "SB_HOME=%SB_HOME:~0,-1%"',
            *python_setup_lines(runtime),
            '"%PY%" "%SB_HOME%\\tools\\app_control.py" --home "%SB_HOME%" --stop',
            "pause",
        ],
    )


def write_rollback(home: Path, runtime: dict[str, Any]) -> None:
    write_cmd(
        home / "rollback.cmd",
        [
            "rem Switch to the previous release. site and data are kept.",
            "setlocal",
            'set "SB_HOME=%~dp0"',
            'if "%SB_HOME:~-1%"=="\\" set "SB_HOME=%SB_HOME:~0,-1%"',
            *python_setup_lines(runtime),
            '"%PY%" "%SB_HOME%\\tools\\install.py" --home "%SB_HOME%" --rollback',
            "pause",
        ],
    )


def write_verify(home: Path, runtime: dict[str, Any]) -> None:
    write_cmd(
        home / "verify.cmd",
        [
            "rem Run doctor, dummy build, and log bundle.",
            "setlocal",
            'set "SB_HOME=%~dp0"',
            *python_setup_lines(runtime),
            'if not exist "%PY%" (echo Python is missing. Run setup.cmd. & pause & exit /b 1)',
            'set "SB_VERSION="',
            'if exist "%SB_HOME%\\current.txt" set /p SB_VERSION=<"%SB_HOME%\\current.txt"',
            'set "APP=%SB_HOME%\\releases\\%SB_VERSION%\\app"',
            'if not exist "%SB_HOME%logs" mkdir "%SB_HOME%logs"',
            '"%PY%" -X utf8 "%APP%\\run.py" doctor --json --config "%SB_HOME%site\\config.json" > "%SB_HOME%logs\\doctor.json" 2>nul',
            '"%PY%" -X utf8 "%APP%\\run.py" build --dummy --no-write --config "%SB_HOME%site\\config.json"',
            '"%PY%" -X utf8 "%APP%\\run.py" logs --bundle --config "%SB_HOME%site\\config.json"',
        ],
    )


def write_configure(home: Path, runtime: dict[str, Any]) -> None:
    write_cmd(
        home / "configure.cmd",
        [
            "rem Interactive settings. Keeps a backup of site\\config.json.",
            "setlocal",
            'set "SB_HOME=%~dp0"',
            'if "%SB_HOME:~-1%"=="\\" set "SB_HOME=%SB_HOME:~0,-1%"',
            *python_setup_lines(runtime),
            '"%PY%" "%SB_HOME%\\tools\\configure.py" --home "%SB_HOME%" %*',
            "pause",
        ],
    )


def write_update(home: Path, runtime: dict[str, Any]) -> None:
    write_cmd(
        home / "update.cmd",
        [
            "rem Manual update. No signature and no automatic apply.",
            "setlocal",
            'set "SB_HOME=%~dp0"',
            'if "%SB_HOME:~-1%"=="\\" set "SB_HOME=%SB_HOME:~0,-1%"',
            *python_setup_lines(runtime),
            '"%PY%" "%SB_HOME%\\tools\\update.py" --home "%SB_HOME%" %*',
            'set "SB_RC=%ERRORLEVEL%"',
            "rem Return the updater result. pause would overwrite it with 0.",
            "if defined SB_NO_PAUSE exit /b %SB_RC%",
            "pause",
            "exit /b %SB_RC%",
        ],
    )


def pythonw_for(runtime: dict[str, Any]) -> Path:
    """runtime の Python と同じ場所にある pythonw.exe を返す。"""
    return Path(str(runtime.get("python_abs") or "python.exe")).with_name("pythonw.exe")


def shortcut_icon(home: Path, pythonw: Path) -> Path:
    """アプリのアイコンを使う。無ければ Edge、Chrome、pythonw の順にする。"""
    app_icon = home / "icon.ico"
    if app_icon.is_file():
        return app_icon
    for command in ("msedge", "chrome"):
        found = shutil.which(command)
        if found and Path(found).is_file():
            return Path(found)
    for name in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        root = os.environ.get(name)
        if not root:
            continue
        for relative in (
            Path("Microsoft") / "Edge" / "Application" / "msedge.exe",
            Path("Google") / "Chrome" / "Application" / "chrome.exe",
        ):
            candidate = Path(root) / relative
            if candidate.is_file():
                return candidate
    return pythonw


def shortcut_arguments(home: Path, launcher: Path, pythonw: Path, edgeai_home: Path) -> str:
    """ショートカットは環境変数を設定できない。共通キットの Python では、キャッシュの場所を引数で渡す。"""
    text = f'"{launcher}" --home "{home}"'
    if is_pointed(pythonw, edgeai_home):
        text = f'-X "pycache_prefix={pycache_dir(home)}" ' + text
    return text


def create_shortcuts(
    home: Path,
    pythonw: Path,
    *,
    edgeai_home: Path | None = None,
    target_dirs: list[Path] | None = None,
    timeout: float = 30.0,
) -> dict[str, Any]:
    """スタートメニューとデスクトップに、管理者権限なしのショートカットを作る。"""
    if os.name != "nt":
        return {"ok": False, "reason": "unsupported_platform", "created": 0}
    launcher = home / "tools" / "launcher.py"
    if not launcher.is_file() or not pythonw.is_file():
        return {"ok": False, "reason": "launcher_missing", "created": 0}
    icon = shortcut_icon(home, pythonw)
    arguments = _ps_quote(shortcut_arguments(home, launcher, pythonw, edgeai_home or default_edgeai_home()))
    if target_dirs is None:
        script = (
            "$ErrorActionPreference='Stop';"
            "$dirs=@([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'));"
            "$ws=New-Object -ComObject WScript.Shell;"
            "$n=0;"
            "foreach($dir in $dirs){"
            "if(-not $dir -or -not (Test-Path -LiteralPath $dir)){continue};"
            "$path=Join-Path $dir 'SituationBoard.lnk';"
            "$s=$ws.CreateShortcut($path);"
            f"$s.TargetPath='{_ps_quote(str(pythonw))}';"
            f"$s.Arguments='{arguments}';"
            f"$s.WorkingDirectory='{_ps_quote(str(home))}';"
            f"$s.IconLocation='{_ps_quote(str(icon))}';"
            "$s.Description='SituationBoard を開く';"
            "$s.Save();$n++"
            "};"
            "Write-Output $n"
        )
        try:
            completed = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-Command",
                    script,
                ],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except (OSError, subprocess.TimeoutExpired):
            return {"ok": False, "reason": "shortcut_failed", "created": 0}
        if completed.returncode != 0:
            return {"ok": False, "reason": "shortcut_failed", "created": 0}
        try:
            created = int((completed.stdout or "0").strip().splitlines()[-1])
        except (ValueError, IndexError):
            created = 0
        return {"ok": created > 0, "reason": "" if created else "shortcut_failed", "created": created}
    created = 0
    for directory in target_dirs:
        if not directory.is_dir():
            continue
        path = directory / "SituationBoard.lnk"
        script = (
            "$ErrorActionPreference='Stop';"
            "$ws=New-Object -ComObject WScript.Shell;"
            f"$s=$ws.CreateShortcut('{_ps_quote(str(path))}');"
            f"$s.TargetPath='{_ps_quote(str(pythonw))}';"
            f"$s.Arguments='{arguments}';"
            f"$s.WorkingDirectory='{_ps_quote(str(home))}';"
            f"$s.IconLocation='{_ps_quote(str(icon))}';"
            "$s.Description='SituationBoard を開く';"
            "$s.Save()"
        )
        try:
            completed = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-Command",
                    script,
                ],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if completed.returncode == 0 and path.is_file():
            created += 1
    return {"ok": created > 0, "reason": "" if created else "shortcut_failed", "created": created}


def _ps_quote(value: str) -> str:
    return value.replace("'", "''")


def installed_app(home: Path) -> Path | None:
    """current.txt が指すアプリのディレクトリを返す。無ければ None。"""
    current_path = home / "current.txt"
    if not current_path.is_file():
        return None
    version = current_path.read_text(encoding="utf-8").strip()
    if not version:
        return None
    app = home / "releases" / version / "app"
    return app if app.is_dir() else None


def _airgap_module(app: Path | None):
    """アプリ同梱の airgap_log を読む。古い版で使えないときは None。"""
    if app is None:
        return None
    source = app / "src"
    if not source.is_dir():
        return None
    text = str(source)
    if text not in sys.path:
        sys.path.insert(0, text)
    try:
        from situation_board import airgap_log

        return airgap_log
    except Exception:  # noqa: BLE001 - 記録できないだけで導入は続ける
        return None


def write_airgap_setup(
    home: Path,
    app: Path | None,
    *,
    mode: str,
    previous: str | None,
    chosen: str,
    configure_reason: str,
    test_result: dict[str, Any] | None,
    runtime: dict[str, Any] | None = None,
) -> None:
    """導入の結果を airgap-setup.json と latest に残す。失敗しても止めない。"""
    module = _airgap_module(app)
    if module is None:
        return
    runtime = runtime or {}
    details = {
        "mode": mode,
        "from_version": previous,
        "to_version": chosen,
        "profile": runtime.get("profile"),
        "runtime_source": runtime.get("python_mode"),
        "python_version": runtime.get("python_version"),
        "pywin32_version": runtime.get("pywin32_version"),
        "runtime_copied_files": runtime.get("copied_files"),
        "configure_required": bool(configure_reason),
        "configure_opened": None,
        "selftest": None if test_result is None else bool(test_result.get("ok")),
        "current_written": True,
        "launcher_written": True,
    }
    try:
        module.record_home(home, "airgap.setup", "ok", None, details)
        module.write_setup(
            home,
            {"event": "airgap.setup", "result": "ok", "reason": None, "details": details},
        )
    except Exception:  # noqa: BLE001 - 記録の失敗で導入を止めない
        return


def write_airgap_update(
    home: Path,
    app: Path | None,
    *,
    from_version: str,
    to_version: str,
    result: str,
    reason: str,
    manifest_schema: Any = None,
    manifest_sha256: str | None = None,
    archive_sha256: str | None = None,
    profile: str | None = None,
    backup_created: bool = False,
    rollback_available: bool | None = None,
    current_before: str | None = None,
    current_after: str | None = None,
) -> None:
    """手動更新の結果を airgap ログに残す。失敗しても更新を止めない。"""
    module = _airgap_module(app)
    if module is None:
        return
    details = {
        "from_version": from_version,
        "to_version": to_version,
        "manifest_schema": manifest_schema,
        "manifest_sha256": (manifest_sha256 or "")[:12] or None,
        "archive_sha256": (archive_sha256 or "")[:12] or None,
        "signature": None,
        "profile_selected": profile,
        "backup_created": backup_created,
        "rollback_available": rollback_available,
        "current_before": current_before,
        "current_after": current_after,
    }
    try:
        module.record_home(home, "airgap.update", result, reason, details)
    except Exception:  # noqa: BLE001 - 記録の失敗で更新を止めない
        return


def _safe_text(value: Any) -> str:
    """None でも落ちない文字列化。中身は保存せず、長さだけ記録する。"""
    try:
        return value if isinstance(value, str) else str(value or "")
    except Exception:
        return ""


def _exception_detail(exc: BaseException, roots: tuple[str, ...] = ()) -> dict[str, Any]:
    """例外の種類と位置だけを残す。本文やスタック全体は残さない。"""
    detail: dict[str, Any] = {
        "type": type(exc).__name__,
        "message": _safe_text(exc)[:200],
    }
    frames = traceback.extract_tb(exc.__traceback__)
    if frames:
        frame = frames[-1]
        detail["file"] = Path(frame.filename).name
        detail["line"] = frame.lineno
        detail["function"] = frame.name
    return redact(detail, roots)


def _selftest_warnings(result: dict[str, Any]) -> list[str]:
    """自己点検の疑わしい状態を、短いコードで返す。"""
    warnings: list[str] = []
    doctor = result.get("doctor")
    if result.get("doctor_error"):
        warnings.append("doctor_error")
    elif not isinstance(doctor, dict):
        warnings.append("doctor_invalid_json" if result.get("doctor_json_error") else "doctor_missing")
    if result.get("doctor_exit") not in (0, None):
        warnings.append("doctor_nonzero")
    if result.get("doctor_stderr"):
        warnings.append("doctor_stderr")
    if isinstance(doctor, dict) and doctor.get("ok") is False:
        warnings.append("doctor_not_ok")
    build = result.get("build")
    if result.get("build_error"):
        warnings.append("build_error")
    elif not isinstance(build, dict):
        warnings.append("build_invalid_json" if result.get("build_json_error") else "build_missing")
    if result.get("build_exit") not in (0, None):
        warnings.append("build_nonzero")
    if result.get("build_stderr"):
        warnings.append("build_stderr")
    if isinstance(build, dict) and build.get("ok") is False:
        warnings.append("build_not_ok")
    if not result.get("ok"):
        warnings.append("selftest_failed")
    return warnings


def run_command(args: list[str], cwd: Path, env: dict[str, str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    # 子プロセスは PYTHONIOENCODING=utf-8 で動く。Windows の既定コードページ
    # (cp932) で読むと、日本語を含む出力で読み取りスレッドが UnicodeDecodeError
    # になり、stdout が None になって自己点検が doctor_missing になる。
    return subprocess.run(
        args,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def selftest(home: Path, version: str, *, python_exe: str | None = None) -> dict[str, Any]:
    app = home / "releases" / version / "app"
    site = home / "site" / "config.json"
    exe = python_exe or sys.executable
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONPYCACHEPREFIX"] = str(pycache_dir(home))
    result: dict[str, Any] = {"doctor": None, "build": None, "ok": False}

    # 自己点検では実メールも AI も呼ばない。設定のコピーを作り、
    # ネットワーク待ちで setup が止まらないようにする。
    # 表示データと実行ログは一時フォルダへ分ける。実データを上書きしない。
    selftest_data = Path(tempfile.mkdtemp(prefix="situation-board-selftest-"))
    safe_site = home / "logs" / "selftest-config.json"
    config_ready = True
    try:
        data = json.loads(site.read_text(encoding="utf-8")) if site.is_file() else {}
        if not isinstance(data, dict):
            data = {}
        ai_cfg = data.setdefault("ai", {})
        if isinstance(ai_cfg, dict):
            ai_cfg["enabled"] = False
        sources = data.setdefault("sources", {})
        if isinstance(sources, dict):
            outlook = sources.setdefault("outlook", {})
            if isinstance(outlook, dict):
                outlook["mode"] = "dummy"
        app_cfg = data.setdefault("app", {})
        if not isinstance(app_cfg, dict):
            app_cfg = {}
            data["app"] = app_cfg
        app_cfg["data_dir"] = str(selftest_data)
        logging_cfg = data.setdefault("logging", {})
        if not isinstance(logging_cfg, dict):
            logging_cfg = {}
            data["logging"] = logging_cfg
        logging_cfg["dir"] = str(selftest_data / "logs")
        safe_site.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError):
        config_ready = False

    if not config_ready:
        # 実データを守るため、設定を作れないときは自己点検を続けない。
        result["build_error"] = "selftest_config_failed"
        result["warnings"] = ["selftest_config_failed"]
        shutil.rmtree(selftest_data, ignore_errors=True)
        print("  自己点検: 一時設定を作れないため中止", flush=True)
        return result

    try:
        print("  自己点検: 環境確認（簡易）", flush=True)
        try:
            doctor = run_command(
                [
                    exe,
                    "-X", "utf8", str(app / "run.py"),
                    "doctor",
                    "--json",
                    "--quick",
                    "--config",
                    str(safe_site),
                ],
                app,
                env,
                timeout=30,
            )
            result["doctor_exit"] = doctor.returncode
            stdout = _safe_text(doctor.stdout)
            stderr = _safe_text(doctor.stderr)
            result["doctor_stdout_len"] = len(stdout)
            result["doctor_stderr_len"] = len(stderr)
            result["doctor_stderr"] = bool(stderr.strip())
            try:
                result["doctor"] = json.loads(stdout) if stdout.strip() else None
            except json.JSONDecodeError:
                result["doctor"] = None
                result["doctor_json_error"] = True
        except subprocess.TimeoutExpired:
            result["doctor_error"] = "timeout"
            print("  自己点検: 環境確認は時間切れのため省略", flush=True)
        except Exception as exc:  # noqa: BLE001
            result["doctor_error"] = type(exc).__name__
            result["doctor_error_detail"] = _exception_detail(exc, (str(home), str(app)))
            print(f"  自己点検: 環境確認を省略（{type(exc).__name__}）", flush=True)

        print("  自己点検: ダミーデータで表示を作成", flush=True)
        try:
            build = run_command(
                [
                    exe,
                    "-X", "utf8", str(app / "run.py"),
                    "build",
                    "--dummy",
                    "--config",
                    str(safe_site),
                ],
                app,
                env,
                timeout=90,
            )
            stdout = _safe_text(build.stdout)
            stderr = _safe_text(build.stderr)
            result["build_exit"] = build.returncode
            result["build_stdout_len"] = len(stdout)
            result["build_stderr_len"] = len(stderr)
            result["build_stderr"] = bool(stderr.strip())
            try:
                result["build"] = json.loads(stdout) if stdout.strip() else None
            except json.JSONDecodeError:
                result["build"] = None
                result["build_json_error"] = True
            result["ok"] = build.returncode == 0
        except subprocess.TimeoutExpired:
            result["build_error"] = "timeout"
            print("  自己点検: 表示作成が時間切れ", flush=True)
            result["ok"] = False
        except Exception as exc:  # noqa: BLE001
            result["build_error"] = type(exc).__name__
            result["build_error_detail"] = _exception_detail(exc, (str(home), str(app)))
            print(f"  自己点検: 表示作成に失敗（{type(exc).__name__}）", flush=True)
            result["ok"] = False
    finally:
        if safe_site != site:
            safe_site.unlink(missing_ok=True)
        shutil.rmtree(selftest_data, ignore_errors=True)
    result["doctor_ok"] = (
        result.get("doctor_exit") == 0
        and isinstance(result.get("doctor"), dict)
        and result["doctor"].get("ok") is not False
        and not result.get("doctor_error")
        and not result.get("doctor_stderr")
    )
    result["build_ok"] = (
        result.get("build_exit") == 0
        and isinstance(result.get("build"), dict)
        and result["build"].get("ok") is not False
        and not result.get("build_error")
        and not result.get("build_stderr")
    )
    result["warnings"] = _selftest_warnings(result)
    return result


def _app_version(app_dir: Path) -> str:
    """複写済みの app の版数を、初期化ファイルから読む。"""
    try:
        text = (app_dir / "src" / "situation_board" / "__init__.py").read_text(encoding="utf-8")
    except OSError:
        return ""
    found = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    return found.group(1) if found else ""


def _version_tuple(value: str) -> tuple[int, ...]:
    """版数を数値の並びにする。比べられないときは空にする。"""
    parts = re.findall(r"\d+", str(value or ""))
    return tuple(int(part) for part in parts) if parts else ()


def copy_app(
    source: Path, target: Path, *, force: bool, reuse: bool, retry: bool = False
) -> bool:
    """app を複写する。reuse が真なら既存の版をそのまま使う。"""
    src = source / "app"
    if not src.is_dir():
        raise InstallError(f"app ディレクトリがありません: {src}")
    if target.exists():
        if force:
            shutil.rmtree(target)
        elif reuse:
            print(f"       {target.name} は導入済みです。複写を飛ばします", flush=True)
            return False
        elif retry and _app_version(target / "app") and _app_version(target / "app") == _app_version(src):
            # 前回の導入が複写の後で失敗した場合。同じ版なら作り直さず続ける。
            # 古い版へ戻すときは使わない（retry は新版のときだけ）。
            print(
                f"       {target.name} は前回の複写が残っています。複写を飛ばして続けます",
                flush=True,
            )
            return False
        else:
            raise InstallError(
                f"{target.name} はすでに導入されています。現在の版ではありません。"
                "この版に切り替えるには --force を付けてください。"
            )
    tmp = target.with_name(target.name + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp.mkdir(parents=True)
    shutil.copytree(src, tmp / "app")
    tmp.rename(target)
    return True


def set_all_mail_folders(data: dict[str, Any]) -> bool:
    """Outlook の取得対象を全フォルダにする。既存の他の設定は残す。"""
    sources = data.get("sources")
    if not isinstance(sources, dict):
        sources = {}
        data["sources"] = sources
    outlook = sources.get("outlook")
    if not isinstance(outlook, dict):
        outlook = {}
        sources["outlook"] = outlook
    changed = outlook.get("folders") != ["all"]
    outlook["folders"] = ["all"]
    return changed


def normalize_update_manifest(value: str) -> str:
    """配布先の1行を検証する。値はログにも画面にも出さない。"""
    text = str(value or "").strip()
    if not text:
        raise SiteManifestError(
            "site_manifest_empty",
            "配布先設定が空です。latest.json の場所を1行で書いてください。",
        )
    if "\x00" in text or "\n" in text or "\r" in text:
        raise SiteManifestError(
            "site_manifest_invalid",
            "配布先設定に改行や NUL を含められません。1行だけにしてください。",
        )
    if len(text) > MAX_UPDATE_MANIFEST_CHARS:
        raise SiteManifestError(
            "site_manifest_too_long",
            "配布先設定が長すぎます。latest.json の場所を短くしてください。",
        )
    if "://" in text:
        raise SiteManifestError(
            "site_manifest_invalid",
            "配布先設定にはフォルダかファイルのパスを書いてください。",
        )
    return text


def read_update_manifest(source: Path) -> str | None:
    """配布パッケージ直下の update-manifest.txt を読む。無ければ None。"""
    path = source / UPDATE_MANIFEST_FILE
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise SiteManifestError(
            "site_manifest_encoding",
            "配布先設定を読めません。UTF-8 で保存してください。",
        ) from exc
    except OSError as exc:
        raise SiteManifestError(
            "site_manifest_unreadable",
            f"配布先設定を読めません（{type(exc).__name__}）。",
        ) from exc
    values = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not values:
        raise SiteManifestError(
            "site_manifest_empty",
            "配布先設定が空です。latest.json の場所を1行で書いてください。",
        )
    if len(values) > 1:
        raise SiteManifestError(
            "site_manifest_multiple",
            "配布先設定に複数の場所が書かれています。1行だけにしてください。",
        )
    return normalize_update_manifest(values[0])


def update_manifest_action(
    previous: str | None,
    chosen: str,
    *,
    site_exists: bool,
    present: bool,
    apply_site: bool = False,
) -> tuple[bool, str]:
    """配布先設定を今回の導入で上書きするか決める。

    初回導入と版の更新では上書きする。同じ版と前の版への切り替えでは、
    古い配布物を再実行して配布先を戻さないよう、明示指定が要る。
    """
    if not present:
        return False, "missing"
    if not site_exists:
        return True, "first_install"
    if apply_site:
        return True, "apply_site"
    if previous is None:
        return False, "no_current"
    try:
        previous_key = _version_tuple(previous)
        chosen_key = _version_tuple(chosen)
    except ValueError:
        return False, "version_invalid"
    if chosen_key > previous_key:
        return True, "new_version"
    if chosen_key == previous_key:
        return False, "same_version"
    return False, "downgrade"


def set_update_manifest(home: Path, value: str) -> dict[str, Any]:
    """site/config.json の update.manifest だけを、退避してから変える。"""
    home = home.resolve()
    manifest = normalize_update_manifest(value)
    site = home / "site" / "config.json"
    if not site.is_file():
        raise InstallError(
            "site/config.json がありません。先に setup.cmd を実行してください。"
        )
    try:
        data = json.loads(site.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallError(
            "site/config.json を読めません。設定を直してから実行してください。"
        ) from exc
    if not isinstance(data, dict):
        raise InstallError("site/config.json の形式が違います。")
    update_cfg = data.get("update")
    if update_cfg is None:
        update_cfg = {}
        data["update"] = update_cfg
    if not isinstance(update_cfg, dict):
        raise InstallError("site/config.json の update が不正です。")
    current = str(update_cfg.get("manifest") or "").strip()
    fingerprint = hashlib.sha256(manifest.encode("utf-8")).hexdigest()[:12]
    if current == manifest:
        return {"changed": False, "reason": "same", "sha256": fingerprint}
    backup_site_config(home)
    update_cfg["manifest"] = manifest
    try:
        site.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        raise InstallError(
            f"site/config.json を書けません（{type(exc).__name__}）。"
        ) from exc
    return {"changed": True, "reason": "changed", "sha256": fingerprint}


def write_site_manifest_failure_log(
    home: Path, source: Path, version: str, exc: SiteManifestError
) -> Path | None:
    """配布先設定の失敗も logs に残す。値、UNC、ホスト名は書かない。"""
    record = {
        "failed_at": now_iso(),
        "stage": "site_manifest",
        "version": version,
        "reason": exc.reason,
        "message": str(exc),
        "source": str(source),
    }
    record = redact(record, (str(home), str(source)))
    try:
        logs = home / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        path = logs / f"install-failed-{stamp()}.json"
        index = 1
        while path.exists():
            path = logs / f"install-failed-{stamp()}-{index}.json"
            index += 1
        write_text(path, json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    except OSError:
        return None
    return path


def ensure_runtime(
    home: Path,
    app: Path,
    *,
    update_manifest: str | None = None,
    overwrite_update_manifest: bool = False,
) -> bool:
    """site と data を作る。site が無ければ example をコピーする。

    セットアップと更新のたびに、Outlook の取得対象を全フォルダへそろえる。
    仕分けルールでサブフォルダへ移した返信も読むためである。
    既存の設定は残し、変更前に site/config.json を退避する。
    update_manifest が渡されたときは、作成時と明示された上書きのときだけ
    update.manifest を変える。値は画面にもログにも出さない。
    """
    (home / "data").mkdir(parents=True, exist_ok=True)
    (home / "logs").mkdir(parents=True, exist_ok=True)
    (home / "site").mkdir(parents=True, exist_ok=True)
    site = home / "site" / "config.json"
    created = False
    if not site.exists():
        example = app / "config" / "site.example.json"
        data: dict[str, Any] = {}
        if example.is_file():
            try:
                data = json.loads(example.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                data = {}
        app_cfg = data.setdefault("app", {})
        if isinstance(app_cfg, dict):
            # 導入先の data を必ずこの home の下に固定する。
            # Windows の %LOCALAPPDATA%\SituationBoard\data と同じ場所になる。
            app_cfg["data_dir"] = str(home / "data")
        logging_cfg = data.setdefault("logging", {})
        if isinstance(logging_cfg, dict):
            logging_cfg["dir"] = str(home / "logs")
        if update_manifest:
            update_cfg = data.setdefault("update", {})
            if not isinstance(update_cfg, dict):
                update_cfg = {}
                data["update"] = update_cfg
            update_cfg["manifest"] = update_manifest
        set_all_mail_folders(data)
        site.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        created = True
    else:
        try:
            data = json.loads(site.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise InstallError(
                "site/config.json を読めません。取得対象を全フォルダにできません。"
            ) from exc
        if not isinstance(data, dict):
            raise InstallError(
                "site/config.json の形式が違います。取得対象を全フォルダにできません。"
            )
        changed = set_all_mail_folders(data)
        if overwrite_update_manifest and update_manifest:
            update_cfg = data.get("update")
            if update_cfg is None:
                update_cfg = {}
                data["update"] = update_cfg
            if not isinstance(update_cfg, dict):
                raise InstallError(
                    "site/config.json の update が不正です。配布先設定を反映できません。"
                )
            if str(update_cfg.get("manifest") or "").strip() != update_manifest:
                update_cfg["manifest"] = update_manifest
                changed = True
        if changed:
            backup_site_config(home)
            site.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return created


def write_config_defaults(home: Path, app: Path) -> bool:
    """リリースの既定設定を、configure が読む場所へ置く。"""
    source = app / "config" / "config.example.json"
    if not source.is_file():
        return False
    shutil.copy2(source, home / "config-defaults.json")
    return True


def backup_site_config(home: Path) -> Path | None:
    """版を切り替える前に、保存済み設定を退避する。失敗したら更新を止める。"""
    site = home / "site" / "config.json"
    if not site.is_file():
        return None
    base = home / "site" / f"config.json.bak-{stamp()}"
    target = base
    index = 1
    while target.exists():
        target = base.with_name(base.name + f"-{index}")
        index += 1
    try:
        shutil.copy2(site, target)
    except OSError as exc:
        raise InstallError(f"設定の退避に失敗しました: {target.name} ({type(exc).__name__})") from exc
    return target


def probe_python(exe: Path) -> dict[str, str]:
    """Read the Python and pywin32 versions from the actual interpreter.

    Windows only.  WSL cannot load Windows pywin32 DLLs, so tests skip it.
    A failure is fatal: the app cannot read Outlook without win32com.
    """
    if os.name != "nt" or os.environ.get("SB_SKIP_PYTHON_PROBE") == "1":
        return {}
    env = os.environ.copy()
    env.update(
        {
            "PYTHONNOUSERSITE": "1",
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONPATH": "",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )
    code = (
        "import json, sys\n"
        "out = {'python': sys.version.split()[0]}\n"
        "try:\n"
        "    import pythoncom, win32com.client\n"
        "    try:\n"
        "        from importlib.metadata import version\n"
        "        out['pywin32'] = version('pywin32')\n"
        "    except Exception:\n"
        "        out['pywin32'] = ''\n"
        "except Exception as exc:\n"
        "    print(json.dumps({'error': type(exc).__name__ + ': ' + str(exc)}))\n"
        "    raise SystemExit(1)\n"
        "print(json.dumps(out))\n"
    )
    try:
        proc = subprocess.run(
            [str(exe), "-c", code],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
            env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InstallError(f"Python の確認に失敗しました: {exe} ({type(exc).__name__})") from exc
    if proc.returncode != 0:
        detail = (proc.stdout or proc.stderr or "").strip()[-300:]
        raise InstallError(
            f"Python で win32com を読み込めません: {exe}。"
            "client-setup を修復するか、standalone を --force で入れ直してください。"
            + (f" ({detail})" if detail else "")
        )
    try:
        value = json.loads((proc.stdout or "").strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        return {}
    return {str(k): str(v) for k, v in value.items() if isinstance(v, (str, int, float))}


MIN_PYTHON = (3, 10)


def python_version_supported(probe: dict[str, str]) -> bool:
    """Return True when the probed Python meets the minimum version."""
    raw = str(probe.get("python") or "")
    match = re.match(r"(\d+)\.(\d+)", raw)
    if not match:
        return True
    return (int(match.group(1)), int(match.group(2))) >= MIN_PYTHON


def require_supported_python(probe: dict[str, str], exe: Path) -> None:
    """Stop before a foreign Python is reused for the app.

    The probe is skipped in tests and on non-Windows, so an empty result
    does not block.  The distribution passes a real interpreter.
    """
    if not probe:
        return
    if python_version_supported(probe):
        return
    found = str(probe.get("python") or "不明")
    need = ".".join(str(part) for part in MIN_PYTHON)
    raise InstallError(
        f"既存の Python {found} は対応していません（{need} 以上が必要です）: {exe}。"
        "standalone を --force で入れ直すと、同梱の Python に置き換わります。"
    )


def pin_site_environment(home: Path, runtime: dict[str, Any]) -> None:
    """Point environment.* at the Python that setup actually pinned."""
    site = home / "site" / "config.json"
    if not site.is_file():
        return
    try:
        data = json.loads(site.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    if not isinstance(data, dict):
        return
    env = data.setdefault("environment", {})
    if not isinstance(env, dict):
        env = {}
        data["environment"] = env
    env["edgeai_home"] = str(runtime.get("edgeai_home") or "")
    env["python"] = str(runtime.get("python_abs") or "")
    write_text(site, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def usable_pointed_python(edgeai_home: Path) -> tuple[Path, dict[str, str]] | None:
    """共通キットが指す Python を実際に動かして確かめる。使えなければ次の候補へ進む。"""
    exe = pointed_python(edgeai_home)
    if exe is None:
        return None
    try:
        probe = probe_python(exe)
        require_supported_python(probe, exe)
        if not exe.with_name("pythonw.exe").is_file():
            raise InstallError("pythonw.exe がありません")
    except InstallError as exc:
        print(f"       Python: 共通キットの Python は使えません。次の候補を確認します（{redact(str(exc))}）", flush=True)
        return None
    return exe, probe


def prepare_runtime(
    source: Path,
    home: Path,
    profile: dict[str, Any],
    *,
    force: bool,
    python_override: str | None = None,
    edgeai_home: Path | None = None,
) -> dict[str, Any]:
    """Choose and place the shared Python runtime.

    The order is: the Python the common kit points to, the existing
    ``%EDGEAI_HOME%\\bin\\python\\python``, then the bundled runtime.  Nothing
    is added to the kit's Python.  No user or machine environment variable
    is changed.
    """
    kind = str(profile.get("profile") or "client-setup")
    shared_home = Path(os.path.expandvars(str(edgeai_home or default_edgeai_home()))).expanduser()
    pointed = usable_pointed_python(shared_home)
    if pointed is not None:
        exe, probe = pointed
        version = probe.get("python") or ""
        pywin = f"、pywin32 {probe['pywin32']}" if probe.get("pywin32") else ""
        print(f"       Python: 共通キットの {version} を共用します（複写なし{pywin}）", flush=True)
        bundled = profile.get("runtime") if isinstance(profile.get("runtime"), dict) else {}
        return {
            "profile": kind,
            "source": "bundled" if kind == "standalone" else "client-setup",
            "python_mode": "shared",
            "copied_files": 0,
            "runtime_id": bundled.get("id"),
            "python_abs": str(exe),
            "python_rel": None,
            "edgeai_home": str(shared_home),
            "python_version": version,
            "pywin32_version": probe.get("pywin32") or "",
        }
    if kind == "client-setup":
        raw = python_override or str(shared_python(shared_home))
        if is_pointed(raw, shared_home):
            # install.cmd が選んだ共通キットの Python は、上の確認で使えなかった。
            raw = str(shared_python(shared_home))
        exe = Path(raw).expanduser().resolve()
        if not exe.is_file():
            # Direct invocation without install.cmd.  Keep the convenience,
            # but the distribution always passes the shared Python.
            raw = sys.executable
            exe = Path(raw).expanduser().resolve()
        if not exe.is_file():
            raise InstallError(f"client-setup の Python が見つかりません: {exe}")
        probe = probe_python(exe)
        require_supported_python(probe, exe)
        version = probe.get("python") or sys.version.split()[0]
        print(
            f"       Python: 共有の Python {version} を再利用します（複写なし）",
            flush=True,
        )
        return {
            "profile": kind,
            "source": "client-setup",
            "python_mode": "shared",
            "copied_files": 0,
            "runtime_id": None,
            "python_abs": str(exe),
            "python_rel": None,
            "edgeai_home": str(shared_home),
            "python_version": version,
            "pywin32_version": probe.get("pywin32") or "",
        }

    runtime = profile.get("runtime") if isinstance(profile.get("runtime"), dict) else {}
    rid = str(runtime.get("id") or "")
    if not VERSION_RE.match(rid):
        raise InstallError(f"runtime の識別子が不正です: {rid}")
    src = source / str(runtime.get("path") or RUNTIME_DIR)
    if not src.is_dir():
        raise InstallError(f"runtime がありません: {src}")
    manifest_path = source / str(runtime.get("manifest") or f"{RUNTIME_DIR}/runtime-manifest.json")
    if not manifest_path.is_file():
        raise InstallError(f"runtime manifest がありません: {manifest_path}")
    py_rel = str(runtime.get("python") or "bin/python/python/python.exe")
    safe_relative(py_rel)

    target = shared_home / "bin" / "python"
    exe = shared_python(shared_home)
    copied_files = 0
    if exe.is_file() and not force:
        python_mode = "reused"
    else:
        src_python = src / "bin" / "python"
        if not src_python.is_dir():
            raise InstallError(f"runtime の Python ディレクトリがありません: {src_python}")
        copied_files = sum(1 for path in src_python.rglob("*") if path.is_file())
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name("python.tmp")
        if tmp.exists():
            shutil.rmtree(tmp)
        shutil.copytree(src_python, tmp)
        if target.exists():
            shutil.rmtree(target)
        tmp.rename(target)
        python_mode = "copied"
        exe = shared_python(shared_home)

    if not exe.is_file():
        raise InstallError(f"runtime の Python がありません: {exe}")
    meta_path = src / RUNTIME_META
    meta: dict[str, Any] = {}
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            meta = {}
    probe = probe_python(exe)
    require_supported_python(probe, exe)
    version = probe.get("python") or str(meta.get("python_version") or "")
    pywin32 = probe.get("pywin32") or str(meta.get("pywin32_version") or "")
    detail = f"{copied_files} ファイル複写" if python_mode == "copied" else "複写なし"
    pywin = f"、pywin32 {pywin32}" if pywin32 else ""
    if python_mode == "copied":
        line = f"Python: 同梱の {version} を複写しました（{detail}{pywin}）"
    else:
        line = f"Python: 既存の {version} を再利用します（{detail}{pywin}）"
    print(f"       {line}", flush=True)
    return {
        "profile": kind,
        "source": "bundled",
        "python_mode": python_mode,
        "copied_files": copied_files,
        "runtime_id": rid,
        "python_abs": str(exe),
        "python_rel": "bin/python/python/python.exe",
        "edgeai_home": str(shared_home),
        "python_version": version,
        "pywin32_version": pywin32,
    }


def write_runtime_record(home: Path, runtime: dict[str, Any]) -> Path:
    """Write the local runtime record. It contains paths, not mail content."""
    record = {
        "schema_version": 3,
        "profile": runtime.get("profile"),
        "source": runtime.get("source"),
        "python_mode": runtime.get("python_mode"),
        "copied_files": runtime.get("copied_files"),
        "runtime_id": runtime.get("runtime_id"),
        "python": str(runtime.get("python_abs") or ""),
        "edgeai_home": str(runtime.get("edgeai_home") or ""),
        "python_version": runtime.get("python_version"),
        "pywin32_version": runtime.get("pywin32_version"),
        "installed_at": now_iso(),
    }
    path = home / "runtime.json"
    write_text(path, json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    return path


def refresh_tools(source: Path, home: Path) -> None:
    """更新時の __file__ は導入済みの旧版。検証した配布物を複写元にする。"""
    tools = home / "tools"
    tools.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home, prefix=".tools-") as directory:
        staged = Path(directory)
        for name in TOOL_FILES:
            shutil.copy2(source / name, staged / name)
        for name in TOOL_FILES:
            os.replace(staged / name, tools / name)


def _stop_for_update(
    home: Path,
    lifecycle_before: dict[str, Any],
    previous: str | None,
    chosen: str,
) -> dict[str, Any] | None:
    """新しい版の検証後に古い版を止める。止められないときは導入を中止する。"""
    if not lifecycle_before.get("running"):
        return None
    if lifecycle_before.get("version") == chosen:
        return None
    result = app_control.stop_instance(home, lifecycle_before, to_version=chosen)
    if not result.get("ok"):
        reason = result.get("reason") or "shutdown_failed"
        raise InstallError(
            f"起動中の版を停止できませんでした（{reason}）。現在の版は変えていません。"
        )
    return result


def install(
    source: Path,
    home: Path,
    *,
    version: str | None = None,
    force: bool = False,
    do_selftest: bool = True,
    python_override: str | None = None,
    edgeai_home: Path | None = None,
    configure: bool = False,
    apply_site: bool = False,
    update_manifest_override: str | None = None,
    no_restart: bool = False,
    shortcuts: bool = True,
) -> dict[str, Any]:
    source = source.resolve()
    home = home.resolve()
    manifest = load_manifest(source)
    profile = load_profile(source)
    kind = str(profile.get("profile") or "client-setup")
    kind_label = (
        "standalone（Python 同梱）"
        if kind == "standalone"
        else "client-setup（共有 Python を使う）"
    )
    print(f"[1/5] 配布物を確認しています: {kind_label}", flush=True)
    print(f"       場所: {source}", flush=True)
    chosen = version or str(manifest.get("version"))
    if not VERSION_RE.match(chosen):
        raise InstallError(f"版数の形式が不正です: {chosen}")
    try:
        checked = verify_manifest(source, manifest)
    except ManifestError as exc:
        for line in describe_verify_failure(exc):
            print(line, flush=True)
        log_path = write_failure_log(home, source, chosen, exc)
        if log_path is not None:
            print(f"  ログ: {log_path}", flush=True)
        raise
    print(f"       {checked} ファイルの SHA-256 を確認しました", flush=True)
    try:
        runtime_files = verify_runtime(source, profile)
    except ManifestError as exc:
        for line in describe_verify_failure(exc):
            print(line, flush=True)
        log_path = write_failure_log(home, source, chosen, exc, stage="runtime")
        if log_path is not None:
            print(f"  ログ: {log_path}", flush=True)
        raise
    if runtime_files:
        print(f"       runtime {runtime_files} ファイルの SHA-256 を確認しました", flush=True)
    home.mkdir(parents=True, exist_ok=True)
    needs_configure = home / ".needs-configure"
    needs_configure.unlink(missing_ok=True)
    releases = home / "releases"
    releases.mkdir(parents=True, exist_ok=True)
    target = releases / chosen
    previous = (home / "current.txt").read_text(encoding="utf-8").strip() if (home / "current.txt").is_file() else None
    lifecycle_before = app_control.inspect(home)
    try:
        if update_manifest_override is not None:
            update_manifest = normalize_update_manifest(update_manifest_override)
        else:
            update_manifest = read_update_manifest(source)
    except SiteManifestError as exc:
        log_path = write_site_manifest_failure_log(home, source, chosen, exc)
        if log_path is not None:
            print(f"  ログ: {log_path}", flush=True)
        raise
    apply_update_manifest, update_manifest_reason = update_manifest_action(
        previous,
        chosen,
        site_exists=(home / "site" / "config.json").is_file(),
        present=update_manifest is not None,
        apply_site=apply_site,
    )
    print(f"[2/5] アプリとランタイムを複写しています: {target}", flush=True)
    copied = copy_app(
        source,
        target,
        force=force,
        reuse=previous == chosen,
        retry=previous is None or _version_tuple(chosen) > _version_tuple(previous),
    )
    app = target / "app"
    print("[3/5] 設定とデータの場所を用意しています", flush=True)
    site_created = ensure_runtime(
        home,
        app,
        update_manifest=update_manifest,
        overwrite_update_manifest=apply_update_manifest,
    )
    if update_manifest is not None:
        if apply_update_manifest:
            print("       配布先設定を反映しました", flush=True)
        elif update_manifest_reason == "same_version":
            print("       配布先設定は変更しません（同じ版のため）", flush=True)
        elif update_manifest_reason == "downgrade":
            print("       配布先設定は変更しません（前の版へ戻すため）", flush=True)
        else:
            print("       配布先設定は変更しません", flush=True)
    runtime = prepare_runtime(
        source,
        home,
        profile,
        force=force,
        python_override=python_override,
        edgeai_home=edgeai_home,
    )
    write_runtime_record(home, runtime)
    pin_site_environment(home, runtime)

    test_result: dict[str, Any] | None = None
    if do_selftest and copied:
        print("[4/5] 自己点検をしています（実メールとAIは呼びません）", flush=True)
        test_result = selftest(home, chosen, python_exe=runtime["python_abs"])
        if not test_result.get("ok"):
            raise InstallError(f"自己点検に失敗しました: {test_result}")
    elif copied:
        print("[4/5] 自己点検を省略しました", flush=True)
    else:
        print("[4/5] 自己点検を省略しました（導入済みの版を使います）", flush=True)

    lifecycle_stop = _stop_for_update(home, lifecycle_before, previous, chosen)
    should_restart = bool(lifecycle_before.get("running")) and lifecycle_before.get("version") != chosen
    if lifecycle_stop is not None:
        print(f"       起動中の版を停止しました: {lifecycle_before.get('version') or '版不明'}", flush=True)
        if lifecycle_stop.get("method") == "pid":
            print("       古い画面が残っている場合は stop.cmd を実行してください。", flush=True)

    print("[5/5] 起動用ファイルを書いています", flush=True)
    lifecycle_restart: dict[str, Any] | None = None
    switched = False
    try:
        write_config_defaults(home, app)
        config_backup = None
        if previous and previous != chosen:
            config_backup = backup_site_config(home)
            if config_backup is not None:
                print(f"       前の設定を退避しました: {config_backup.name}", flush=True)
        write_current(home, chosen)
        switched = True
        write_launcher(home, runtime)
        write_quiet_launcher(home, runtime)
        write_stop(home, runtime)
        write_rollback(home, runtime)
        write_verify(home, runtime)
        write_update(home, runtime)
        write_configure(home, runtime)
        refresh_tools(source, home)
        if any(item["path"] == "icon.ico" for item in manifest["files"]):
            shutil.copy2(source / "icon.ico", home / "icon.ico")

        shortcut_result: dict[str, Any] | None = None
        if shortcuts and home == default_home().resolve():
            shortcut_result = create_shortcuts(
                home, pythonw_for(runtime), edgeai_home=Path(runtime["edgeai_home"])
            )
            if not shortcut_result.get("ok"):
                print("       ショートカットを作成できませんでした。SituationBoard.cmd から起動できます。", flush=True)
        elif not shortcuts:
            shortcut_result = {"ok": True, "reason": "no_shortcuts", "created": 0}

        configure_reason = "first" if (previous is None or site_created) else "forced" if configure else ""
        if configure_reason:
            write_text(needs_configure, configure_reason + "\n")

        mode = "first_install" if previous is None else "same_version" if previous == chosen else "update"
        write_airgap_setup(
            home,
            app,
            mode=mode,
            previous=previous,
            chosen=chosen,
            configure_reason=configure_reason,
            test_result=test_result,
            runtime=runtime,
        )

        if should_restart:
            if no_restart:
                lifecycle_restart = {
                    "ok": True,
                    "result": "skip",
                    "reason": "no_restart",
                }
            else:
                lifecycle_restart = app_control.start(home)
                if not lifecycle_restart.get("ok"):
                    print("       新しい版を起動できませんでした。SituationBoard.cmd から起動してください。", flush=True)
    except BaseException:
        # 切り替えた後に失敗したら、使えていた版へ戻す。画面を開いたままにしない。
        if switched:
            restored = restore_after_failed_update(
                home,
                previous,
                chosen,
                was_running=bool(lifecycle_before.get("running")),
                no_restart=no_restart,
            )
            if restored.get("restored"):
                print("       更新に失敗したため、前の版に戻しました。", flush=True)
            if restored.get("restart") and not restored["restart"].get("ok"):
                print("       SituationBoard.cmd から起動してください。", flush=True)
        raise

    lifecycle = {
        "before": {
            "running": bool(lifecycle_before.get("running")),
            "version": str(lifecycle_before.get("version") or ""),
            "reason": str(lifecycle_before.get("reason") or ""),
        },
        "stop": lifecycle_stop,
        "restart": lifecycle_restart,
    }

    record = {
        "installed_at": now_iso(),
        "version": chosen,
        "previous_version": previous,
        "home": str(home),
        "release": str(target),
        "profile": profile.get("profile"),
        "runtime": {
            "source": runtime.get("source"),
            "python_mode": runtime.get("python_mode"),
            "copied_files": runtime.get("copied_files"),
            "runtime_id": runtime.get("runtime_id"),
            "python_version": runtime.get("python_version"),
            "pywin32_version": runtime.get("pywin32_version"),
        },
        "manifest_verified": True,
        "manifest_files": checked,
        "runtime_files": runtime_files,
        "reused": not copied,
        "site_config_created": site_created,
        "site_update_manifest": {
            "present": update_manifest is not None,
            "applied": apply_update_manifest,
            "reason": update_manifest_reason,
            "sha256": (
                hashlib.sha256(update_manifest.encode("utf-8")).hexdigest()[:12]
                if update_manifest
                else None
            ),
        },
        "configure_required": bool(configure_reason),
        "configure_reason": configure_reason or None,
        "config_backup": str(config_backup) if config_backup is not None else None,
        "selftest": test_result,
        "app_lifecycle": lifecycle,
        "shortcuts": shortcut_result,
        "source": str(source),
    }
    record = redact(record, (str(home), str(source), str(target)))
    log_path = home / "logs" / f"install-{stamp()}.json"
    write_text(log_path, json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    history = home / "logs" / "install-history.jsonl"
    with history.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(flush=True)
    if previous is None:
        print(f"SituationBoard {chosen} を導入しました。", flush=True)
    elif previous == chosen:
        print(f"SituationBoard {chosen} を確認しました（変更はありません）。", flush=True)
    else:
        print(f"SituationBoard を {previous} から {chosen} へ更新しました。", flush=True)
    print(f"  起動: {home / 'launcher.cmd'}", flush=True)
    print(f"  再設定: {home / 'setup.cmd'} --configure", flush=True)
    print(f"  ログ: {log_path.parent}", flush=True)
    return record


def restore_after_failed_update(
    home: Path,
    previous: str | None,
    chosen: str,
    *,
    was_running: bool,
    no_restart: bool,
) -> dict[str, Any]:
    """切り替えた後に失敗したとき、使えていた版へ戻して起動し直す。"""
    result: dict[str, Any] = {"restored": False, "restart": None}
    if not previous or previous == chosen:
        return result
    try:
        write_current(home, previous)
    except OSError:
        return result
    result["restored"] = True
    if was_running and not no_restart:
        result["restart"] = app_control.start(home)
    return result


def release_names(home: Path) -> list[str]:
    root = home / "releases"
    if not root.is_dir():
        return []
    return sorted([p.name for p in root.iterdir() if p.is_dir() and not p.name.endswith(".tmp")])


def rollback(home: Path) -> dict[str, Any]:
    home = home.resolve()
    names = release_names(home)
    current_file = home / "current.txt"
    current = current_file.read_text(encoding="utf-8").strip() if current_file.is_file() else None
    if not names:
        raise InstallError("release がありません")
    if current in names:
        index = names.index(current)
        if index == 0:
            raise InstallError("戻せる前の版がありません")
        target = names[index - 1]
    else:
        target = names[-1]
    write_current(home, target)
    record = redact({"rolled_back_at": now_iso(), "from": current, "to": target, "home": str(home)}, (str(home),))
    log_path = home / "logs" / f"rollback-{stamp()}.json"
    write_text(log_path, json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    return record


def verify(home: Path) -> dict[str, Any]:
    home = home.resolve()
    current_file = home / "current.txt"
    if not current_file.is_file():
        raise InstallError("current.txt がありません")
    current = current_file.read_text(encoding="utf-8").strip()
    runtime_path = home / "runtime.json"
    python_exe = None
    if runtime_path.is_file():
        try:
            record = json.loads(runtime_path.read_text(encoding="utf-8"))
            raw = str(record.get("python") or "")
            if raw:
                path = Path(raw)
                python_exe = str(path if path.is_absolute() else home / path)
        except (OSError, json.JSONDecodeError):
            python_exe = None
    result = selftest(home, current, python_exe=python_exe)
    result["version"] = current
    result["home"] = str(home)
    result = redact(result, (str(home),))
    write_text(
        home / "logs" / f"verify-{stamp()}.json",
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SituationBoard airgap installer")
    parser.add_argument("--source", default=".", help="展開した配布パッケージのフォルダ")
    parser.add_argument("--home", default=str(default_home()), help="導入先。既定は %%LOCALAPPDATA%%\\SituationBoard")
    parser.add_argument("--version", help="manifest の版数を上書きする（通常は不要）")
    parser.add_argument("--python", help="client-setup 版で使う Python。通常は install.cmd が選ぶ")
    parser.add_argument("--edgeai-home", default="", help="client-setup と共有する Python のルート。既定は %%LOCALAPPDATA%%\\EdgeAI")
    parser.add_argument("--force", action="store_true", help="同じ版を置き換える")
    parser.add_argument("--configure", action="store_true", help="導入後に設定案内を開く")
    parser.add_argument(
        "--apply-site",
        action="store_true",
        help="同じ版でも update-manifest.txt の配布先設定を反映する",
    )
    parser.add_argument(
        "--set-manifest",
        help="配布先だけを変更して保存する。latest.json の場所",
    )
    parser.add_argument("--no-selftest", action="store_true", help="導入後の自己点検を省略する")
    parser.add_argument("--no-restart", action="store_true", help="更新後にアプリを起動し直さない")
    parser.add_argument("--no-shortcuts", action="store_true", help="スタートメニューとデスクトップにショートカットを作らない")
    parser.add_argument("--rollback", action="store_true", help="直前の release に戻す")
    parser.add_argument("--verify", action="store_true", help="現在の release を自己点検する")
    parser.add_argument("--list", action="store_true", help="release の一覧を出す")
    args = parser.parse_args(argv)

    home = Path(normalize_path_arg(args.home))
    try:
        if args.set_manifest:
            result = set_update_manifest(home, args.set_manifest)
            if result.get("changed"):
                print("更新先を変更しました。")
            else:
                print("更新先は既に設定されています。")
            return 0
        if args.list:
            print(json.dumps({"home": str(home), "releases": release_names(home)}, ensure_ascii=False, indent=2))
            return 0
        if args.rollback:
            record = rollback(home)
            print(json.dumps(record, ensure_ascii=False, indent=2))
            return 0
        if args.verify:
            result = verify(home)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result.get("ok") else 1
        record = install(
            Path(normalize_path_arg(args.source)),
            home,
            version=args.version,
            force=args.force,
            do_selftest=not args.no_selftest,
            python_override=args.python,
            edgeai_home=Path(normalize_path_arg(args.edgeai_home)) if args.edgeai_home else None,
            configure=args.configure,
            apply_site=args.apply_site,
            no_restart=args.no_restart,
            shortcuts=not args.no_shortcuts,
        )
        print(json.dumps(record, ensure_ascii=False, indent=2))
        print()
        print(f"Installed: {home}")
        print(f"Run:       {home / 'launcher.cmd'}")
        print(f"Config:    {home / 'site' / 'config.json'}")
        print(f"Logs:      {home / 'logs'}")
        return 0
    except InstallError as exc:
        print(f"NG: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"NG: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
