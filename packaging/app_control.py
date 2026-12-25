"""起動中の SituationBoard を調べ、止め、起動し直す。

更新とセットアップは、新しい版の検証が終わるまで古い版を止めない。
止めるときは、起動トークン付きの終了 API を先に使い、応答しない版には
PID のフォールバックを使う。URL と起動トークンはログに残さない。

このファイルは配布 zip の直下と、導入後の ``tools`` に置く。
``launcher.cmd``、``install.py``、``update.py`` から呼ばれる。
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib import error, parse, request

INSTANCE_NAME = "instance.json"
LOCK_NAME = "instance.lock"
STILL_ACTIVE = 259
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_TERMINATE = 0x0001
# 更新処理から起動し直すとき、古いランチャーの Job Object の外へ出す。
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def now_iso() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def read_current(home: Path) -> str:
    path = home / "current.txt"
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return ""


def data_dir(home: Path) -> Path:
    """設定の ``app.data_dir`` を読む。無ければ ``home/data`` を使う。"""
    config_path = home / "site" / "config.json"
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        config = {}
    app = config.get("app") if isinstance(config, dict) else None
    raw = app.get("data_dir") if isinstance(app, dict) else None
    if raw:
        return Path(str(raw)).expanduser()
    return home / "data"


def instance_path(home: Path) -> Path:
    return data_dir(home) / INSTANCE_NAME


def lock_path(home: Path) -> Path:
    return data_dir(home) / LOCK_NAME


def clear_stale_lock(home: Path) -> bool:
    """ロックを取得できる、残った ``instance.lock`` だけを片付ける。

    生きたサーバがロックを持っているときは取得できないので、ファイルを消さない。
    POSIX ではロックファイルを残すので、取得できたことだけを返す。
    """
    path = lock_path(home)
    if not path.is_file():
        return False
    try:
        handle = open(path, "r+b")
    except OSError:
        return False
    try:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return False
    try:
        if os.name == "nt":
            import msvcrt

            try:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
            handle.close()
            try:
                path.unlink()
            except OSError:
                return False
            return True
        import fcntl

        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        return True
    finally:
        if not handle.closed:
            handle.close()


def read_instance(home: Path) -> dict[str, Any]:
    """``instance.json`` を読む。壊れていても例外にしない。"""
    path = instance_path(home)
    result: dict[str, Any] = {
        "exists": path.is_file(),
        "broken": False,
        "pid": None,
        "version": "",
        "url": "",
        "path": path,
    }
    if not result["exists"]:
        return result
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        result["broken"] = True
        return result
    if not isinstance(data, dict):
        result["broken"] = True
        return result
    try:
        pid = int(data.get("pid"))
    except (TypeError, ValueError):
        pid = 0
    result["pid"] = pid if pid > 0 else None
    result["version"] = str(data.get("version") or "")
    result["url"] = str(data.get("url") or "")
    if result["pid"] is None or not result["url"]:
        result["broken"] = True
    return result


def _state(home: Path) -> dict[str, Any]:
    info = read_instance(home)
    if not info["exists"]:
        return {**info, "running": False, "reason": "not_running"}
    if info["broken"]:
        return {**info, "running": False, "reason": "broken_instance"}
    if not pid_alive(int(info["pid"])):
        return {**info, "running": False, "reason": "stale_instance"}
    return {**info, "running": True, "reason": "running"}


def inspect(home: Path) -> dict[str, Any]:
    """起動中の状態を、URL と実パスを含めて返す。ログにはそのまま書かない。"""
    return _state(home)


def _open_process(pid: int, access: int):
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    return kernel32.OpenProcess(access, False, pid)


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        handle = _open_process(pid, PROCESS_QUERY_LIMITED_INFORMATION)
        if not handle:
            return False
        try:
            from ctypes import wintypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.GetExitCodeProcess.argtypes = [
                wintypes.HANDLE,
                ctypes.POINTER(wintypes.DWORD),
            ]
            kernel32.GetExitCodeProcess.restype = wintypes.BOOL
            code = wintypes.DWORD()
            return bool(kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == STILL_ACTIVE
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _windows_process_info(pid: int) -> tuple[str, float | None] | None:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.GetProcessTimes.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
    ]
    kernel32.GetProcessTimes.restype = wintypes.BOOL
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return None
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buffer))
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return None
        creation = wintypes.FILETIME()
        exit_time = wintypes.FILETIME()
        kernel_time = wintypes.FILETIME()
        user_time = wintypes.FILETIME()
        if not kernel32.GetProcessTimes(
            handle,
            ctypes.byref(creation),
            ctypes.byref(exit_time),
            ctypes.byref(kernel_time),
            ctypes.byref(user_time),
        ):
            created = None
        else:
            ticks = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
            created = ticks / 10_000_000 - 11644473600
        return Path(buffer.value).name, created
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def process_matches(pid: int, instance_file: Path) -> tuple[bool, str]:
    """PID が同じデータ置き場のサーバらしいかを確かめる。

    PID は再利用される。実行ファイルが Python であることと、プロセスの
    開始時刻が ``instance.json`` より後ではないことを見る。
    """
    if not pid_alive(pid):
        return False, "stale_instance"
    if os.name == "nt":
        info = _windows_process_info(pid)
        if info is None:
            return False, "pid_mismatch"
        image, created = info
        if image.lower() not in {"python.exe", "pythonw.exe"}:
            return False, "pid_mismatch"
        if created is not None:
            try:
                written = instance_file.stat().st_mtime
            except OSError:
                return False, "pid_mismatch"
            if created > written + 5:
                return False, "pid_mismatch"
        return True, ""
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return False, "pid_mismatch"
    if b"situation_board" not in raw or b"serve" not in raw:
        return False, "pid_mismatch"
    return True, ""


def terminate_pid(pid: int) -> bool:
    if not pid_alive(pid):
        return True
    if os.name == "nt":
        import ctypes

        handle = _open_process(pid, PROCESS_TERMINATE)
        if not handle:
            return False
        try:
            from ctypes import wintypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
            kernel32.TerminateProcess.restype = wintypes.BOOL
            return bool(kernel32.TerminateProcess(handle, 1))
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    return True


def wait_pid_gone(pid: int, timeout: float, interval: float = 0.1) -> bool:
    deadline = time.monotonic() + max(0.0, timeout)
    while True:
        if not pid_alive(pid):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(interval)


def request_shutdown(url: str, timeout: float = 2.0) -> dict[str, Any]:
    """起動トークン付きで終了 API を呼ぶ。URL は戻り値に含めない。"""
    parsed = parse.urlsplit(url)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}:
        return {"ok": False, "status": 0, "reason": "shutdown_url"}
    token = (parse.parse_qs(parsed.query).get("token") or [""])[0]
    if not token:
        return {"ok": False, "status": 0, "reason": "shutdown_token"}
    endpoint = f"http://{parsed.netloc}/api/shutdown"
    req = request.Request(
        endpoint,
        data=b"",
        method="POST",
        headers={
            "X-SituationBoard-Token": token,
            "Content-Type": "application/json",
        },
    )
    try:
        with request.urlopen(req, timeout=timeout) as response:
            status = int(response.status)
    except error.HTTPError as exc:
        status = int(exc.code)
    except Exception:  # noqa: BLE001 - 接続できない理由は環境ごとに違う
        return {"ok": False, "status": 0, "reason": "shutdown_unreachable"}
    if status == 202:
        return {"ok": True, "status": status, "reason": ""}
    if status == 401:
        return {"ok": False, "status": status, "reason": "shutdown_unauthorized"}
    if status == 403:
        return {"ok": False, "status": status, "reason": "shutdown_forbidden"}
    if status == 404:
        return {"ok": False, "status": status, "reason": "shutdown_not_found"}
    return {"ok": False, "status": status, "reason": "shutdown_failed"}


def clear_instance(home: Path, pid: int | None) -> None:
    path = instance_path(home)
    info = read_instance(home)
    if pid is None or info.get("pid") == pid:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass


def shutdown_request_path(home: Path) -> Path:
    return data_dir(home) / "shutdown.requested"


def mark_shutdown_requested(home: Path) -> None:
    try:
        path = shutdown_request_path(home)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("1\n", encoding="ascii")
    except OSError:
        pass


def clear_shutdown_request(home: Path) -> None:
    try:
        shutdown_request_path(home).unlink()
    except OSError:
        pass


def shutdown_requested(home: Path) -> bool:
    return shutdown_request_path(home).is_file()


def _result(
    *,
    ok: bool,
    result: str,
    reason: str,
    method: str = "",
    from_version: str = "",
    to_version: str = "",
    waited_ms: int = 0,
) -> dict[str, Any]:
    return {
        "ok": ok,
        "result": result,
        "reason": reason,
        "method": method,
        "from_version": from_version,
        "to_version": to_version,
        "waited_ms": waited_ms,
    }


def stop_instance(
    home: Path,
    state: dict[str, Any],
    timeout: float = 5.0,
    *,
    to_version: str | None = None,
) -> dict[str, Any]:
    pid = int(state["pid"])
    from_version = str(state.get("version") or "")
    to_version = to_version if to_version is not None else read_current(home)
    if not from_version:
        reason = "version_unknown"
    elif from_version != to_version:
        reason = "version_mismatch"
    else:
        reason = "shutdown_requested"
    started = time.monotonic()
    shutdown = request_shutdown(str(state.get("url") or ""), timeout=min(2.0, timeout))
    if shutdown["ok"]:
        mark_shutdown_requested(home)
        if wait_pid_gone(pid, timeout):
            clear_instance(home, pid)
            clear_stale_lock(home)
            return _result(
                ok=True,
                result="stopped",
                reason=reason,
                method="api",
                from_version=from_version,
                to_version=to_version,
                waited_ms=int((time.monotonic() - started) * 1000),
            )
    elif shutdown["reason"] not in {"shutdown_not_found", "shutdown_unreachable"}:
        return _result(
            ok=False,
            result="fail",
            reason=str(shutdown["reason"]),
            from_version=from_version,
            to_version=to_version,
            waited_ms=int((time.monotonic() - started) * 1000),
        )

    matched, mismatch = process_matches(pid, instance_path(home))
    if not matched:
        clear_shutdown_request(home)
        if mismatch == "stale_instance":
            # 待っている間にプロセスが自分で終了した。後始末だけをして成功とする。
            clear_instance(home, pid)
            clear_stale_lock(home)
            return _result(
                ok=True,
                result="stopped",
                reason=reason,
                method="pid",
                from_version=from_version,
                to_version=to_version,
                waited_ms=int((time.monotonic() - started) * 1000),
            )
        return _result(
            ok=False,
            result="fail",
            reason=mismatch or "pid_mismatch",
            from_version=from_version,
            to_version=to_version,
            waited_ms=int((time.monotonic() - started) * 1000),
        )
    mark_shutdown_requested(home)
    if not terminate_pid(pid):
        clear_shutdown_request(home)
        return _result(
            ok=False,
            result="fail",
            reason="pid_terminate_failed",
            from_version=from_version,
            to_version=to_version,
            waited_ms=int((time.monotonic() - started) * 1000),
        )
    if not wait_pid_gone(pid, timeout):
        clear_shutdown_request(home)
        return _result(
            ok=False,
            result="fail",
            reason="shutdown_failed",
            from_version=from_version,
            to_version=to_version,
            waited_ms=int((time.monotonic() - started) * 1000),
        )
    clear_instance(home, pid)
    clear_stale_lock(home)
    return _result(
        ok=True,
        result="stopped",
        reason=reason,
        method="pid",
        from_version=from_version,
        to_version=to_version,
        waited_ms=int((time.monotonic() - started) * 1000),
    )


def prepare(home: Path, *, current: str | None = None, timeout: float = 5.0) -> dict[str, Any]:
    """ランチャーの起動前に、版の違うサーバを止める。"""
    current = current if current is not None else read_current(home)
    if not current:
        return _result(ok=False, result="fail", reason="current_missing")
    state = _state(home)
    if not state["running"]:
        if state["reason"] == "stale_instance":
            clear_instance(home, state.get("pid"))
        clear_stale_lock(home)
        result = _result(
            ok=True,
            result="skip",
            reason=str(state["reason"]),
            from_version=str(state.get("version") or ""),
            to_version=current,
        )
        record(home, "startup_prepare", result)
        return result
    if str(state.get("version") or "") == current:
        result = _result(
            ok=True,
            result="skip",
            reason="same_version",
            from_version=current,
            to_version=current,
        )
        record(home, "startup_prepare", result)
        return result
    result = stop_instance(home, state, timeout=timeout, to_version=current)
    record(home, "startup_prepare", result)
    return result


def stop(home: Path, *, timeout: float = 5.0) -> dict[str, Any]:
    """起動中の版を、版に関係なく止める。"""
    state = _state(home)
    if not state["running"]:
        if state["reason"] == "stale_instance":
            clear_instance(home, state.get("pid"))
        clear_stale_lock(home)
        return _result(ok=True, result="skip", reason=str(state["reason"]))
    result = stop_instance(home, state, timeout=timeout)
    record(home, "stop", result)
    return result


def _server_version(url: str) -> str:
    """起動トークンは送らず、ローカルの版数だけを読む。転送先は追わない。"""
    try:
        parsed = parse.urlsplit(url)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"} or not parsed.port:
            return ""
        connection = http.client.HTTPConnection("127.0.0.1", parsed.port, timeout=1.0)
        try:
            connection.request("GET", "/versionz")
            response = connection.getresponse()
            if response.status != 200:
                return ""
            data = json.loads(response.read(1024))
            return str(data.get("version") or "") if isinstance(data, dict) else ""
        finally:
            connection.close()
    except (OSError, ValueError, http.client.HTTPException):
        return ""


def _restart_ready(home: Path, current: str) -> bool:
    state = inspect(home)
    return bool(
        state["running"] and state["version"] == current
        and _server_version(state["url"]) == current
    )


def start(home: Path, *, timeout: float = 300.0) -> dict[str, Any]:
    started = time.monotonic()
    current = read_current(home)

    def finish(reason: str) -> dict[str, Any]:
        ok = reason == "started"
        result = _result(
            ok=ok, result="started" if ok else "fail", reason=reason, to_version=current,
            waited_ms=int((time.monotonic() - started) * 1000),
        )
        record(home, "start", result)
        return result

    launcher = home / "SituationBoard.cmd"
    if not launcher.is_file():
        return finish("launcher_missing")
    if not current:
        return finish("current_missing")
    if os.name != "nt":
        return finish("unsupported_platform")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)

    def launch(creationflags: int) -> subprocess.Popen:
        # DETACHED_PROCESS にはコンソールがない。標準ハンドルを渡さないと
        # cmd の set /p が current.txt を読み込めず、ランチャーに届かない。
        return subprocess.Popen(
            ["cmd.exe", "/d", "/c", launcher.name],
            cwd=str(home),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=creationflags,
        )

    try:
        try:
            process = launch(flags | CREATE_BREAKAWAY_FROM_JOB)
        except OSError:
            # Job がブレークアウェイを許さない環境では、通常の子プロセスとして起動する。
            process = launch(flags)
        if process.wait(timeout=15) != 0:
            return finish("restart_failed")
    except (OSError, subprocess.TimeoutExpired):
        return finish("restart_failed")

    deadline = time.monotonic() + timeout
    while not _restart_ready(home, current):
        if time.monotonic() >= deadline:
            return finish("restart_timeout")
        time.sleep(0.25)
    return finish("started")


def record(home: Path, event: str, result: dict[str, Any]) -> None:
    """URL、トークン、実パスを残さず、版と理由だけを書く。"""
    entry = {
        "ts": now_iso(),
        "event": event,
        "result": result.get("result"),
        "reason": result.get("reason") or None,
        "method": result.get("method") or None,
        "from_version": result.get("from_version") or None,
        "to_version": result.get("to_version") or None,
        "waited_ms": result.get("waited_ms"),
    }
    for key in (
        "child_exited",
        "orphan_replaced",
        "instance_present",
        "instance_lock_present",
        "shutdown_request_present",
        "launcher_lock_present",
        "cleanup_ok",
    ):
        value = result.get(key)
        if isinstance(value, bool):
            entry[key] = value
    logs = home / "logs"
    try:
        logs.mkdir(parents=True, exist_ok=True)
        with (logs / "lifecycle-history.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
    except OSError:
        pass


def _describe(result: dict[str, Any]) -> str:
    reason = str(result.get("reason") or "")
    if result.get("ok") and reason == "same_version":
        return f"SituationBoard {result.get('to_version')} is already running."
    if result.get("ok") and result.get("result") == "started":
        return "Started SituationBoard."
    if result.get("ok") and result.get("result") == "skip":
        return "No running SituationBoard was found."
    if result.get("ok"):
        text = f"Stopped the running SituationBoard {result.get('from_version') or ''}".rstrip()
        if result.get("method") == "pid":
            text += " and closed the old process. Close the old window."
        return text
    return f"Could not stop or start SituationBoard: {reason}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stop or start a running SituationBoard")
    parser.add_argument("--home", default=str(Path.home() / "AppData" / "Local" / "SituationBoard"))
    parser.add_argument("--current", help="current.txt の版を上書きする")
    parser.add_argument("--timeout", type=float, default=5.0, help="停止を待つ秒数")
    parser.add_argument("--prepare", action="store_true", help="版が違えば止める")
    parser.add_argument("--stop", action="store_true", help="版に関係なく止める")
    parser.add_argument("--start", action="store_true", help="SituationBoard.cmd を起動する")
    parser.add_argument("--json", action="store_true", help="結果を JSON で出す")
    args = parser.parse_args(argv)
    home = Path(args.home).expanduser()
    if args.prepare:
        result = prepare(home, current=args.current, timeout=args.timeout)
    elif args.stop:
        result = stop(home, timeout=args.timeout)
    elif args.start:
        result = start(home)
    else:
        parser.error("one of --prepare, --stop, or --start is required")
    if args.json:
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    else:
        print(_describe(result))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
