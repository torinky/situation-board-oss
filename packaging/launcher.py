"""ローカルアプリのように、画面とサーバの寿命をまとめて持つランチャー。

``SituationBoard.cmd`` とスタートメニューのショートカットから ``pythonw`` で起動する。
サーバを子プロセスで起動し、アプリウィンドウが閉じたらサーバを止める。
サーバの起動に失敗したときは、URL と起動トークンを出さずにダイアログで知らせる。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import app_control  # noqa: E402

# 起動時の再構築はメールの件数に比例して数分かかる。実測では 100 秒前後かかった。
# 短い待ち時間で打ち切ると、正常に動いているサーバを止めて
# 「起動できない」と誤って伝える。
DEFAULT_WAIT_SECONDS = 300.0

JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
# 画面からの更新は CREATE_BREAKAWAY_FROM_JOB を付けた子プロセスだけ Job の外へ出す。
# これを許さない Job の中では、古い版を止めたときに更新処理と新しいランチャーまで終了する。
JOB_OBJECT_LIMIT_BREAKAWAY_OK = 0x800
JOB_LIMIT_FLAGS = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_BREAKAWAY_OK


class WindowsJob:
    """ランチャーが強制終了しても子プロセスを残さない Job Object。"""

    def __init__(self) -> None:
        self._handle: Any = None
        self._kernel32: Any = None
        if os.name != "nt":
            return
        try:
            import ctypes
            from ctypes import wintypes

            class BasicLimits(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_longlong),
                    ("PerJobUserTimeLimit", ctypes.c_longlong),
                    ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD),
                ]

            class IoCounters(ctypes.Structure):
                _fields_ = [
                    ("ReadOperationCount", ctypes.c_ulonglong),
                    ("WriteOperationCount", ctypes.c_ulonglong),
                    ("OtherOperationCount", ctypes.c_ulonglong),
                    ("ReadTransferCount", ctypes.c_ulonglong),
                    ("WriteTransferCount", ctypes.c_ulonglong),
                    ("OtherTransferCount", ctypes.c_ulonglong),
                ]

            class ExtendedLimits(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", BasicLimits),
                    ("IoInfo", IoCounters),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CreateJobObjectW.restype = wintypes.HANDLE
            kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
            kernel32.SetInformationJobObject.argtypes = [
                wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD
            ]
            kernel32.SetInformationJobObject.restype = wintypes.BOOL
            kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
            kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

            handle = kernel32.CreateJobObjectW(None, None)
            if not handle:
                return
            info = ExtendedLimits()
            info.BasicLimitInformation.LimitFlags = JOB_LIMIT_FLAGS
            if not kernel32.SetInformationJobObject(
                handle, 9, ctypes.byref(info), ctypes.sizeof(info)
            ):
                kernel32.CloseHandle(handle)
                return
            self._handle = handle
            self._kernel32 = kernel32
        except Exception:  # noqa: BLE001 - Job Object は補助。無くても起動する
            self._handle = None

    @property
    def active(self) -> bool:
        return self._handle is not None

    def assign(self, process: subprocess.Popen | None) -> None:
        if self._handle is None or self._kernel32 is None or process is None:
            return
        try:
            if process.poll() is None:
                self._kernel32.AssignProcessToJobObject(self._handle, int(process._handle))
        except Exception:  # noqa: BLE001 - 割り当て失敗は起動を止めない
            pass

    def close(self) -> None:
        if self._handle is None or self._kernel32 is None:
            return
        try:
            self._kernel32.CloseHandle(self._handle)
        finally:
            self._handle = None
            self._kernel32 = None


def read_app_config(home: Path) -> dict[str, Any]:
    path = home / "site" / "config.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def browser_enabled(home: Path) -> bool:
    config = read_app_config(home)
    app = config.get("app") if isinstance(config.get("app"), dict) else {}
    return bool(app.get("open_browser_on_start", True))


def app_path(home: Path, current: str) -> Path:
    return home / "releases" / current / "app"


def splash_marker(home: Path) -> Path:
    return home / "data" / "splash.stop"


def start_splash(home: Path) -> subprocess.Popen | None:
    """起動待ちのスプラッシュを別プロセスで出す。Tk が無ければ何もしない。"""
    script = HERE / "splash.py"
    if not script.is_file():
        return None
    try:
        splash_marker(home).parent.mkdir(parents=True, exist_ok=True)
        try:
            splash_marker(home).unlink()
        except OSError:
            pass
        kwargs: dict[str, Any] = {"close_fds": True}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        return subprocess.Popen([sys.executable, str(script), str(home)], **kwargs)
    except OSError:
        return None


def stop_splash(home: Path, process: subprocess.Popen | None) -> None:
    if process is None:
        return
    marker = splash_marker(home)
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("1\n", encoding="ascii")
    except OSError:
        pass
    if process.poll() is None:
        try:
            process.wait(timeout=1.5)
        except subprocess.TimeoutExpired:
            terminate_process(process)
    try:
        marker.unlink()
    except OSError:
        pass


def heartbeat_managed(home: Path) -> bool:
    """画面を開く環境ではサーバ側の heartbeat を使う。

    ブラウザのプロセスを追えても、既定のブラウザへのフォールバックや
    プロセスの残存でウィンドウの終了を取りこぼすことがある。
    画面からの ``/api/leave`` でもサーバが終了できるように常に有効にする。
    """
    return browser_enabled(home)


def failure_text(reason: str) -> str:
    """起動失敗の案内。URL、トークン、実パスを入れない。"""
    messages = {
        "current_missing": "current.txt がありません。setup.cmd を実行してください。",
        "app_missing": "起動する版のファイルが見つかりません。setup.cmd を実行してください。",
        "launcher_busy": "起動の準備が別のウィンドウで進んでいます。少し待って、もう一度開いてください。",
        "server_start_failed": "サーバを起動できませんでした。",
        "storage_failed": "データの置き場所を用意できませんでした。",
        "window_failed": "画面を開けませんでした。既定のブラウザで開けません。",
        "server_stopped": "起動したサーバが終了しました。",
        "stop_failed": "終了処理に失敗しました。",
    }
    message = messages.get(reason, "起動できませんでした。")
    return (
        "SituationBoard を起動できませんでした。\n"
        + message
        + "\n\nログ: %LOCALAPPDATA%\\SituationBoard\\logs"
        + "\nlauncher.cmd で詳しい状況を確認できます。"
    )


def show_error(reason: str, *, dialog: bool = True) -> None:
    text = failure_text(reason)
    if dialog and os.name == "nt":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, text, "SituationBoard", 0x10)
            return
        except Exception:  # noqa: BLE001 - ダイアログを出せなくても終了する
            pass
    print(text, file=sys.stderr)


def record_airgap_window(config: dict[str, Any] | None, mode: str) -> None:
    """airgap-latest.json に画面の開き方を残す。実パスと URL は入れない。"""
    if config is None:
        return
    try:
        from situation_board import airgap_log, browser

        if mode == "app":
            browser_name = browser.app_browser_name()
        elif mode == "browser":
            browser_name = "default"
        else:
            browser_name = "none"
        airgap_log.record(
            config,
            "airgap.window",
            "ok" if mode in {"app", "browser"} else "fail",
            None
            if mode == "app"
            else "browser_fallback"
            if mode == "browser"
            else "app_window_failed",
            {
                "mode": mode,
                "browser": browser_name,
                "browser_version": None,
                "webview2_version": None,
                "reused_process": None,
            },
        )
    except Exception:  # noqa: BLE001 - 記録に失敗しても起動を止めない
        pass


def record_window(
    home: Path,
    result: str,
    reason: str,
    version: str,
    *,
    config: dict[str, Any] | None = None,
    mode: str = "",
) -> None:
    app_control.record(
        home,
        "window",
        {
            "ok": result in {"opened", "closed"},
            "result": result,
            "reason": "window_opened" if result == "opened" else reason,
            "method": reason if result == "opened" else "",
            "from_version": version,
            "to_version": version,
            "waited_ms": 0,
        },
    )
    if result == "opened":
        record_airgap_window(config, mode)


def record_failure(home: Path, reason: str, *, waited_ms: int = 0) -> None:
    app_control.record(
        home,
        "startup_prepare",
        {
            "ok": False,
            "result": "fail",
            "reason": reason,
            "method": "",
            "from_version": "",
            "to_version": app_control.read_current(home),
            "waited_ms": waited_ms,
        },
    )


def open_startup_log(home: Path) -> Any:
    """サーバの標準出力と標準エラーを logs\\startup.log に残す。

    画面のない pythonw では失敗の理由が見えない。次の障害で読めるように、
    起動のたびに上書きする。開けなくても起動は続ける。
    """
    try:
        directory = home / "logs"
        directory.mkdir(parents=True, exist_ok=True)
        return (directory / "startup.log").open("w", encoding="utf-8", errors="replace")
    except OSError:
        return None


def start_server(
    home: Path,
    app: Path,
    *,
    managed: bool,
    extra_args: list[str] | None = None,
) -> subprocess.Popen[str] | None:
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONNOUSERSITE", "1")
    if managed:
        env["SB_MANAGED_WINDOW"] = "1"
    else:
        env.pop("SB_MANAGED_WINDOW", None)
    command = [
        sys.executable,
        "-X", "utf8", str(app / "run.py"),
        "serve",
        "--no-browser",
        "--config",
        str(home / "site" / "config.json"),
    ]
    if extra_args:
        command.extend(extra_args)
    startup_log = open_startup_log(home)
    kwargs: dict[str, Any] = {"close_fds": True}
    if startup_log is not None:
        kwargs["stdout"] = startup_log
        kwargs["stderr"] = subprocess.STDOUT
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        return subprocess.Popen(
            command,
            cwd=str(app),
            env=env,
            **kwargs,
        )
    except OSError:
        return None
    finally:
        # 子プロセスは自分の複製を持つ。親の側はここで閉じてよい。
        if startup_log is not None:
            startup_log.close()


def wait_for_endpoint(home: Path, current: str, process: subprocess.Popen | None, timeout: float) -> str:
    path = app_control.instance_path(home)
    deadline = time.monotonic() + max(1.0, timeout)
    while time.monotonic() < deadline:
        if process is not None and process.poll() is not None:
            return ""
        data = app_control.read_instance(home)
        if data.get("url") and str(data.get("version") or "") == current:
            if process is None or not data.get("pid") or int(data["pid"]) == process.pid:
                return str(data["url"])
        time.sleep(0.1)
    return ""


def open_existing(home: Path, url: str) -> None:
    """2回目の起動で、既存のウィンドウを前に出す。"""
    from situation_board import browser

    if browser.focus_window("SituationBoard"):
        return
    process = browser.launch_app_window(url, home / "browser-profile")
    if process is None:
        browser.open_default_window(url)


def open_window(home: Path, url: str) -> tuple[subprocess.Popen | None, str]:
    from situation_board import browser

    mode, process = browser.open_app_window(url, home / "browser-profile")
    return process, mode


def terminate_process(process: subprocess.Popen | None, *, timeout: float = 5.0) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass


def wait_for_window(
    home: Path,
    server: subprocess.Popen,
    window: subprocess.Popen | None,
) -> str:
    """ウィンドウかサーバの終了を待つ。終了理由を返す。"""
    while True:
        if window is not None and window.poll() is not None:
            return "window_closed"
        if server.poll() is not None:
            if window is not None:
                terminate_process(window)
            return "server_stopped"
        time.sleep(0.5)


def wait_for_server(server: subprocess.Popen) -> str:
    code = server.wait()
    return "server_stopped" if code == 0 else "server_failed"


def stop_server(home: Path, server: subprocess.Popen | None) -> bool:
    result = app_control.stop(home, timeout=5.0)
    stopped = bool(result.get("ok"))
    if server is not None and server.poll() is None:
        try:
            server.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            pass
        if server.poll() is None:
            terminate_process(server)
    child_stopped = server is None or server.poll() is not None
    if server is not None:
        pid = server.pid
    else:
        try:
            pid = app_control.read_instance(home).get("pid")
        except Exception:  # noqa: BLE001 - 後始末を止めない
            pid = None
    if child_stopped:
        app_control.clear_instance(home, int(pid) if pid else None)
        app_control.clear_stale_lock(home)
    app_control.clear_shutdown_request(home)
    return stopped and child_stopped


def run(
    home: Path,
    *,
    timeout: float = DEFAULT_WAIT_SECONDS,
    dialog: bool = True,
    server_args: list[str] | None = None,
) -> int:
    current = app_control.read_current(home)
    if not current:
        record_failure(home, "current_missing")
        show_error("current_missing", dialog=dialog)
        return 1
    app = app_path(home, current)
    if not app.is_dir():
        record_failure(home, "app_missing")
        show_error("app_missing", dialog=dialog)
        return 1
    src = app / "src"
    if src.is_dir() and str(src) not in sys.path:
        sys.path.insert(0, str(src))

    try:
        from situation_board.config import load_config

        config = load_config(home / "site" / "config.json")
    except Exception:  # noqa: BLE001 - 記録できなくても起動は続ける
        config = None

    from situation_board.instance import InstanceLock

    data = app_control.data_dir(home)
    try:
        data.mkdir(parents=True, exist_ok=True)
    except OSError:
        record_failure(home, "storage_failed")
        show_error("storage_failed", dialog=dialog)
        return 1
    lock = InstanceLock(data / "launcher.lock")
    deadline = time.monotonic() + max(1.0, timeout)
    while not lock.acquire():
        url = wait_for_endpoint(home, current, None, 0.4)
        if url:
            if browser_enabled(home):
                open_existing(home, url)
            return 0
        if time.monotonic() >= deadline:
            show_error("launcher_busy", dialog=dialog)
            return 1
        time.sleep(0.2)

    app_control.clear_shutdown_request(home)
    server: subprocess.Popen | None = None
    job = WindowsJob()
    splash = start_splash(home)
    job.assign(splash)
    exit_reason = "launcher_exception"
    orphan_replaced = False
    try:
        prepared = app_control.prepare(home, current=current, timeout=5.0)
        if not prepared.get("ok"):
            exit_reason = "server_start_failed"
            record_failure(home, "server_start_failed")
            show_error("server_start_failed", dialog=dialog)
            return 1
        app_control.clear_shutdown_request(home)
        state = app_control.inspect(home)
        if state.get("running"):
            if str(state.get("version") or "") == current and state.get("url"):
                # ランチャーロックを取れているのに同じ版のサーバが動いているなら、
                # 以前のランチャーが残した孤児である。止めてから管理下で起動し直す。
                stopped = app_control.stop(home, timeout=5.0)
                app_control.clear_shutdown_request(home)
                state = app_control.inspect(home)
                if not stopped.get("ok") or state.get("running"):
                    exit_reason = "server_start_failed"
                    record_failure(home, "server_start_failed")
                    show_error("server_start_failed", dialog=dialog)
                    return 1
                orphan_replaced = True
            else:
                exit_reason = "server_start_failed"
                record_failure(home, "server_start_failed")
                show_error("server_start_failed", dialog=dialog)
                return 1

        # 画面を開くかと、サーバ側の heartbeat を使うかは別の判断である。
        # heartbeat を切っただけで画面を開かない、という取り違えをしない。
        window_enabled = browser_enabled(home)
        heartbeat = heartbeat_managed(home)
        server = start_server(home, app, managed=heartbeat, extra_args=server_args)
        if server is None:
            exit_reason = "server_start_failed"
            record_failure(home, "server_start_failed")
            show_error("server_start_failed", dialog=dialog)
            return 1
        job.assign(server)
        wait_started = time.monotonic()
        url = wait_for_endpoint(home, current, server, timeout)
        if not url:
            terminate_process(server)
            exit_reason = "server_start_failed"
            record_failure(
                home,
                "server_start_failed",
                waited_ms=int((time.monotonic() - wait_started) * 1000),
            )
            show_error("server_start_failed", dialog=dialog)
            return 1

        if not window_enabled:
            stop_splash(home, splash)
            splash = None
            reason = wait_for_server(server)
            requested = app_control.shutdown_requested(home)
            if reason == "server_failed" and not requested:
                exit_reason = "server_stopped"
                record_failure(home, "server_stopped")
                show_error("server_stopped", dialog=dialog)
                return 1
            exit_reason = "shutdown_requested" if requested else "server_stopped"
            app_control.clear_shutdown_request(home)
            return 0

        window, mode = open_window(home, url)
        job.assign(window)
        stop_splash(home, splash)
        splash = None
        if mode == "none":
            exit_reason = "window_failed"
            stop_server(home, server)
            record_failure(home, "window_failed")
            record_airgap_window(config, "none")
            show_error("window_failed", dialog=dialog)
            return 1
        record_window(home, "opened", mode, current, config=config, mode=mode)
        reason = wait_for_window(home, server, window)
        if reason == "server_stopped":
            if app_control.shutdown_requested(home):
                exit_reason = "shutdown_requested"
                app_control.clear_shutdown_request(home)
                record_window(home, "closed", "shutdown_requested", current)
                return 0
            if server.returncode == 0:
                exit_reason = "heartbeat_timeout"
                record_window(home, "closed", "heartbeat_timeout", current)
                return 0
            exit_reason = "server_stopped"
            record_failure(home, "server_stopped")
            show_error("server_stopped", dialog=dialog)
            return 1
        exit_reason = "window_closed"
        record_window(home, "closed", "window_closed", current)
        if not stop_server(home, server):
            exit_reason = "stop_failed"
            record_failure(home, "stop_failed")
            show_error("stop_failed", dialog=dialog)
            return 1
        return 0
    finally:
        stop_splash(home, splash)
        if server is not None:
            if server.poll() is None:
                try:
                    stop_server(home, server)
                except Exception:  # noqa: BLE001 - 終了処理を止めない
                    terminate_process(server)
            if server.poll() is None:
                terminate_process(server)
            if server.poll() is not None:
                try:
                    pid = int(server.pid)
                except (AttributeError, TypeError, ValueError):
                    pid = None
                try:
                    app_control.clear_instance(home, pid)
                    app_control.clear_stale_lock(home)
                except Exception:  # noqa: BLE001 - 後始末を止めない
                    pass
        job.close()
        lock.release()
        try:
            (data / "launcher.lock").unlink()
        except OSError:
            pass
        try:
            instance_present = app_control.instance_path(home).is_file()
            instance_lock_present = app_control.lock_path(home).is_file()
            shutdown_present = app_control.shutdown_request_path(home).is_file()
            launcher_lock_present = (data / "launcher.lock").is_file()
            child_exited = server is None or server.poll() is not None
            lock_clean = os.name != "nt" or not instance_lock_present
            launcher_lock_clean = os.name != "nt" or not launcher_lock_present
            cleanup_ok = bool(
                child_exited
                and not instance_present
                and lock_clean
                and not shutdown_present
                and launcher_lock_clean
            )
            app_control.record(
                home,
                "launcher_exit",
                {
                    "ok": cleanup_ok,
                    "result": "clean" if cleanup_ok else "leftover",
                    "reason": exit_reason,
                    "method": "",
                    "from_version": current,
                    "to_version": current,
                    "waited_ms": 0,
                    "child_exited": child_exited,
                    "orphan_replaced": orphan_replaced,
                    "instance_present": instance_present,
                    "instance_lock_present": instance_lock_present,
                    "shutdown_request_present": shutdown_present,
                    "launcher_lock_present": launcher_lock_present,
                    "cleanup_ok": cleanup_ok,
                },
            )
        except Exception:  # noqa: BLE001 - 記録できなくても終了する
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start SituationBoard and wait for its window")
    parser.add_argument("--home", default=str(Path.home() / "AppData" / "Local" / "SituationBoard"))
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_WAIT_SECONDS,
        help="起動を待つ秒数",
    )
    parser.add_argument("--no-dialog", action="store_true", help="失敗時にダイアログを出さない")
    args, extra = parser.parse_known_args(argv)
    if sys.pycache_prefix:
        # ショートカットの引数で渡された場所を、子プロセスにも引き継ぐ。
        os.environ.setdefault("PYTHONPYCACHEPREFIX", sys.pycache_prefix)
    return run(
        Path(args.home).expanduser(),
        timeout=args.timeout,
        dialog=not args.no_dialog,
        server_args=extra,
    )


if __name__ == "__main__":
    raise SystemExit(main())
