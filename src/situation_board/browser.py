"""画面を開く。Windows では Edge か Chrome のアプリウィンドウを先に試す。

URL には起動トークンが入るため、このモジュールは URL をログに出さない。
戻り値は開き方だけを表す。呼び出し側は失敗理由だけを案内する。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

APP_WINDOW = "app"
DEFAULT_BROWSER = "browser"
NOT_OPENED = "none"


def _known_paths() -> list[Path]:
    """Edge と Chrome の既定の場所を、Edge を先にして返す。"""
    roots: list[Path] = []
    for name in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        value = os.environ.get(name)
        if value:
            roots.append(Path(value))
    relative = (
        Path("Microsoft") / "Edge" / "Application" / "msedge.exe",
        Path("Google") / "Chrome" / "Application" / "chrome.exe",
    )
    return [root / item for item in relative for root in roots]


def find_app_browser() -> Path | None:
    """PATH と既定の場所から、アプリウィンドウに使えるブラウザを探す。"""
    for command in ("msedge", "chrome"):
        found = shutil.which(command)
        if found:
            return Path(found)
    for path in _known_paths():
        if path.is_file():
            return path
    return None


def app_browser_name(browser: Path | None = None) -> str | None:
    """アプリウィンドウに使うブラウザ名を返す。ログ用で、パスは返さない。"""
    found = browser or find_app_browser()
    if found is None:
        return None
    name = found.name.lower()
    if name.startswith("msedge"):
        return "edge"
    if name.startswith("chrome"):
        return "chrome"
    return None


def app_window_args(browser: Path, url: str, user_data_dir: Path) -> list[str]:
    """アプリウィンドウ用の引数を返す。URL は引数にだけ置く。"""
    return [
        str(browser),
        f"--app={url}",
        f"--user-data-dir={user_data_dir}",
        "--no-first-run",
        "--disable-background-mode",
    ]


def launch_app_window(url: str, user_data_dir: Path) -> subprocess.Popen | None:
    """専用プロファイルでアプリウィンドウを起動し、プロセスを返す。

    既存のブラウザへ委譲されにくくするため、``--user-data-dir`` を分ける。
    起動できなければ None を返す。URL はログに出さない。
    """
    if sys.platform != "win32":
        return None
    browser = find_app_browser()
    if browser is None:
        return None
    try:
        user_data_dir.mkdir(parents=True, exist_ok=True)
        return subprocess.Popen(
            app_window_args(browser, url, user_data_dir),
            close_fds=True,
        )
    except OSError:
        return None


def open_app_window(url: str, user_data_dir: Path) -> tuple[str, subprocess.Popen | None]:
    """アプリウィンドウを開き、開き方とプロセスを返す。

    アプリウィンドウを開けないときは既定のブラウザへ戻す。
    プロセスを返せない開き方では、ウィンドウの終了は heartbeat で判断する。
    """
    if sys.platform == "win32":
        process = launch_app_window(url, user_data_dir)
        if process is not None:
            return APP_WINDOW, process
    if open_default_window(url):
        return DEFAULT_BROWSER, None
    return NOT_OPENED, None


def open_default_window(url: str) -> bool:
    """既定のブラウザで開く。開けたら True を返す。"""
    try:
        return bool(webbrowser.open(url))
    except Exception:  # noqa: BLE001 - 画面を開けない理由は環境ごとに違う
        return False


def focus_window(title: str = "SituationBoard") -> bool:
    """同じタイトルで始まるアプリウィンドウを前に出す。Windows だけで使う。"""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        found: list[int] = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def collect(handle: int, _param: int) -> bool:
            if not user32.IsWindowVisible(handle):
                return True
            length = user32.GetWindowTextLengthW(handle)
            if length <= 0:
                return True
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(handle, buffer, length + 1)
            if buffer.value.startswith(title):
                found.append(handle)
                return False
            return True

        user32.EnumWindows(collect, 0)
        if not found:
            return False
        handle = found[0]
        user32.ShowWindow(handle, 9)  # SW_RESTORE
        user32.SetForegroundWindow(handle)
        return True
    except Exception:  # noqa: BLE001 - 前面化できない理由は環境ごとに違う
        return False


def open_window(url: str) -> str:
    """URL を開く。Windows ではアプリウィンドウを先に試す。

    戻り値は ``app``、``browser``、``none`` のいずれかである。
    URL と起動トークンはログにも例外メッセージにも出さない。
    """
    if sys.platform == "win32":
        browser = find_app_browser()
        if browser is not None:
            try:
                subprocess.Popen(
                    [str(browser), f"--app={url}"],
                    close_fds=True,
                )
                return APP_WINDOW
            except OSError:
                # アプリウィンドウを開けなくても、既定のブラウザで開く道を残す。
                pass
    try:
        opened = webbrowser.open(url)
    except Exception:  # noqa: BLE001 - 画面を開けない理由は環境ごとに違う
        return NOT_OPENED
    return DEFAULT_BROWSER if opened else NOT_OPENED
