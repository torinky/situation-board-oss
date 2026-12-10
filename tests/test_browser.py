"""画面を開く経路のテスト。

実際のブラウザは起動しない。URL とトークンがログに出ないことは、
呼び出しの引数だけを確認して固定する。
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path, PureWindowsPath
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import browser  # noqa: E402


class BrowserTest(unittest.TestCase):
    def test_windows_prefers_app_window(self):
        edge = Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")
        with (
            mock.patch.object(browser.sys, "platform", "win32"),
            mock.patch.object(browser, "find_app_browser", return_value=edge),
            mock.patch.object(browser.subprocess, "Popen") as popen,
        ):
            result = browser.open_window("http://127.0.0.1:8765/?token=secret")

        self.assertEqual(result, browser.APP_WINDOW)
        popen.assert_called_once_with(
            [str(edge), "--app=http://127.0.0.1:8765/?token=secret"],
            close_fds=True,
        )

    def test_windows_falls_back_when_app_window_fails(self):
        edge = Path(r"C:\Edge\msedge.exe")
        with (
            mock.patch.object(browser.sys, "platform", "win32"),
            mock.patch.object(browser, "find_app_browser", return_value=edge),
            mock.patch.object(browser.subprocess, "Popen", side_effect=OSError("no")),
            mock.patch.object(browser.webbrowser, "open", return_value=True) as opened,
        ):
            result = browser.open_window("http://127.0.0.1:8765/")

        self.assertEqual(result, browser.DEFAULT_BROWSER)
        opened.assert_called_once_with("http://127.0.0.1:8765/")

    def test_windows_falls_back_when_no_browser_is_found(self):
        with (
            mock.patch.object(browser.sys, "platform", "win32"),
            mock.patch.object(browser, "find_app_browser", return_value=None),
            mock.patch.object(browser.webbrowser, "open", return_value=True) as opened,
        ):
            result = browser.open_window("http://127.0.0.1:8765/")

        self.assertEqual(result, browser.DEFAULT_BROWSER)
        opened.assert_called_once_with("http://127.0.0.1:8765/")

    def test_non_windows_does_not_look_for_an_app_browser(self):
        with (
            mock.patch.object(browser.sys, "platform", "linux"),
            mock.patch.object(browser, "find_app_browser") as find,
            mock.patch.object(browser.webbrowser, "open", return_value=True),
        ):
            result = browser.open_window("http://127.0.0.1:8765/")

        self.assertEqual(result, browser.DEFAULT_BROWSER)
        find.assert_not_called()

    def test_returns_none_when_default_browser_fails(self):
        with (
            mock.patch.object(browser.sys, "platform", "linux"),
            mock.patch.object(browser.webbrowser, "open", return_value=False),
        ):
            result = browser.open_window("http://127.0.0.1:8765/")

        self.assertEqual(result, browser.NOT_OPENED)

    def test_returns_none_when_default_browser_raises(self):
        with (
            mock.patch.object(browser.sys, "platform", "linux"),
            mock.patch.object(browser.webbrowser, "open", side_effect=RuntimeError("no")),
        ):
            result = browser.open_window("http://127.0.0.1:8765/")

        self.assertEqual(result, browser.NOT_OPENED)

    def test_app_window_args_use_dedicated_profile(self):
        edge = Path(r"C:\Edge\msedge.exe")
        args = browser.app_window_args(edge, "http://127.0.0.1:8765/?token=secret", Path(r"C:\home\browser-profile"))
        self.assertIn("--app=http://127.0.0.1:8765/?token=secret", args)
        self.assertIn(r"--user-data-dir=C:\home\browser-profile", args)
        self.assertIn("--disable-background-mode", args)

    def test_launch_app_window_returns_process(self):
        edge = Path(r"C:\Edge\msedge.exe")
        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.object(browser.sys, "platform", "win32"),
                mock.patch.object(browser, "find_app_browser", return_value=edge),
                mock.patch.object(browser.subprocess, "Popen") as popen,
            ):
                popen.return_value = mock.sentinel.process
                profile = Path(tmp) / "browser-profile"
                result = browser.launch_app_window("http://127.0.0.1:8765/", profile)
                self.assertTrue(profile.is_dir())
        self.assertIs(result, mock.sentinel.process)
        args = popen.call_args.args[0]
        self.assertIn("--disable-background-mode", args)

    def test_open_app_window_returns_process_and_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            with (
                # アプリウィンドウを使うのは Windows だけ。判定を通すため platform も差し替える。
                mock.patch.object(browser.sys, "platform", "win32"),
                mock.patch.object(browser, "launch_app_window", return_value=mock.sentinel.process) as launch,
                mock.patch.object(browser, "open_default_window") as fallback,
            ):
                mode, process = browser.open_app_window(
                    "http://127.0.0.1:8765/",
                    Path(tmp) / "browser-profile",
                )
        self.assertEqual(mode, browser.APP_WINDOW)
        self.assertIs(process, mock.sentinel.process)
        launch.assert_called_once()
        fallback.assert_not_called()

    def test_open_app_window_falls_back_to_default_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.object(browser, "launch_app_window", return_value=None),
                mock.patch.object(browser, "open_default_window", return_value=True) as fallback,
            ):
                mode, process = browser.open_app_window(
                    "http://127.0.0.1:8765/",
                    Path(tmp) / "browser-profile",
                )
        self.assertEqual(mode, browser.DEFAULT_BROWSER)
        self.assertIsNone(process)
        fallback.assert_called_once()

    def test_launch_app_window_returns_none_on_failure(self):
        edge = Path(r"C:\Edge\msedge.exe")
        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.object(browser.sys, "platform", "win32"),
                mock.patch.object(browser, "find_app_browser", return_value=edge),
                mock.patch.object(browser.subprocess, "Popen", side_effect=OSError("no")),
            ):
                self.assertIsNone(browser.launch_app_window("http://127.0.0.1:8765/", Path(tmp) / "profile"))

    def test_find_app_browser_uses_path(self):
        with mock.patch.object(
            browser.shutil,
            "which",
            side_effect=[None, r"C:\Chrome\chrome.exe"],
        ):
            result = browser.find_app_browser()

        self.assertEqual(result, Path(r"C:\Chrome\chrome.exe"))

    def test_app_browser_name_returns_role_only(self):
        self.assertEqual(
            browser.app_browser_name(PureWindowsPath(r"C:\Edge\msedge.exe")), "edge"
        )
        self.assertEqual(
            browser.app_browser_name(PureWindowsPath(r"C:\Chrome\chrome.exe")), "chrome"
        )
        self.assertIsNone(
            browser.app_browser_name(PureWindowsPath(r"C:\Other\browser.exe"))
        )

    def test_known_paths_puts_edge_before_chrome(self):
        with mock.patch.dict(
            browser.os.environ,
            {
                "ProgramFiles(x86)": r"C:\Program Files (x86)",
                "ProgramFiles": r"C:\Program Files",
                "LOCALAPPDATA": r"C:\Users\user\AppData\Local",
            },
            clear=False,
        ):
            paths = browser._known_paths()

        self.assertIn("Microsoft", str(paths[0]))
        self.assertIn("Edge", str(paths[0]))
        self.assertTrue(any("Chrome" in str(path) for path in paths))


if __name__ == "__main__":
    unittest.main()
