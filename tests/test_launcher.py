"""ランチャーの起動判定と、失敗時の案内のテスト。

実際のブラウザと pythonw は起動しない。
URL と起動トークンがダイアログやログに出ないことを固定する。
"""

from __future__ import annotations

import importlib.util
import inspect
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

_spec = importlib.util.spec_from_file_location("sb_launcher", ROOT / "packaging" / "launcher.py")
launcher = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(launcher)


class LauncherTest(unittest.TestCase):
    def test_failure_text_has_no_url_token_or_real_path(self):
        text = launcher.failure_text("server_start_failed")
        self.assertIn("SituationBoard", text)
        self.assertIn("%LOCALAPPDATA%\\SituationBoard\\logs", text)
        self.assertNotIn("http://", text)
        self.assertNotIn("token", text.lower())
        self.assertNotIn(str(Path.home()), text)

    def test_record_window_writes_airgap_without_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            config = {"app": {"data_dir": str(home / "data")}}
            with (
                mock.patch.object(launcher.app_control, "record") as lifecycle,
                mock.patch("situation_board.airgap_log.record") as airgap,
                mock.patch("situation_board.browser.app_browser_name", return_value="edge"),
            ):
                launcher.record_window(
                    home, "opened", "app", "0.1.55", config=config, mode="app"
                )

        lifecycle.assert_called_once()
        args = airgap.call_args.args
        self.assertEqual(args[0], config)
        self.assertEqual(args[1], "airgap.window")
        self.assertEqual(args[2], "ok")
        self.assertEqual(args[4]["mode"], "app")
        self.assertEqual(args[4]["browser"], "edge")
        self.assertNotIn(str(home), json.dumps(args[4], ensure_ascii=False))

    def test_record_window_closed_does_not_overwrite_airgap(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            with (
                mock.patch.object(launcher.app_control, "record"),
                mock.patch("situation_board.airgap_log.record") as airgap,
            ):
                launcher.record_window(
                    home, "closed", "window_closed", "0.1.55", config={}
                )
        airgap.assert_not_called()

    def test_record_airgap_window_failure_uses_reason(self):
        with mock.patch("situation_board.airgap_log.record") as airgap:
            launcher.record_airgap_window({}, "none")
        args = airgap.call_args.args
        self.assertEqual(args[2], "fail")
        self.assertEqual(args[3], "app_window_failed")
        self.assertEqual(args[4]["browser"], "none")

    def test_browser_defaults_to_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self.assertTrue(launcher.browser_enabled(home))

    def test_heartbeat_is_enabled_whenever_the_window_is_managed_by_browser(self):
        with mock.patch.object(launcher, "browser_enabled", return_value=True):
            with mock.patch("situation_board.browser.find_app_browser", return_value=Path("/tmp/edge")):
                self.assertTrue(launcher.heartbeat_managed(Path("/tmp/home")))
            with mock.patch("situation_board.browser.find_app_browser", return_value=None):
                self.assertTrue(launcher.heartbeat_managed(Path("/tmp/home")))
        with mock.patch.object(launcher, "browser_enabled", return_value=False):
            self.assertFalse(launcher.heartbeat_managed(Path("/tmp/home")))

    def test_browser_can_be_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "site").mkdir()
            (home / "site" / "config.json").write_text(
                json.dumps({"app": {"open_browser_on_start": False}}),
                encoding="utf-8",
            )
            self.assertFalse(launcher.browser_enabled(home))

    def test_wait_for_endpoint_accepts_same_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            data = home / "data"
            data.mkdir()
            (data / "instance.json").write_text(
                json.dumps({"pid": 1234, "version": "0.1.52", "url": "http://127.0.0.1:1/?token=x"}),
                encoding="utf-8",
            )
            url = launcher.wait_for_endpoint(home, "0.1.52", None, 1.0)
            self.assertEqual(url, "http://127.0.0.1:1/?token=x")

    def test_wait_for_endpoint_rejects_other_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            data = home / "data"
            data.mkdir()
            (data / "instance.json").write_text(
                json.dumps({"pid": 1234, "version": "0.1.50", "url": "http://127.0.0.1:1/?token=x"}),
                encoding="utf-8",
            )
            url = launcher.wait_for_endpoint(home, "0.1.52", None, 0.2)
            self.assertEqual(url, "")

    def test_startup_wait_allows_slow_first_build(self):
        # 起動時の再構築はメールの件数に比例して 100 秒前後かかる。
        # 20 秒で打ち切ると、動いているサーバを止めて起動失敗と誤って伝える。
        self.assertGreaterEqual(launcher.DEFAULT_WAIT_SECONDS, 180)
        default = inspect.signature(launcher.run).parameters["timeout"].default
        self.assertEqual(default, launcher.DEFAULT_WAIT_SECONDS)

    def test_start_server_keeps_startup_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "site").mkdir()
            (home / "site" / "config.json").write_text("{}", encoding="utf-8")
            with mock.patch.object(launcher.subprocess, "Popen", return_value=mock.sentinel.process) as popen:
                launcher.start_server(home, home / "app", managed=False)
            kwargs = popen.call_args.kwargs
            self.assertEqual(kwargs.get("stderr"), launcher.subprocess.STDOUT)
            self.assertIn("stdout", kwargs)
            self.assertTrue((home / "logs" / "startup.log").is_file())

    def test_start_server_disables_server_owned_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "site").mkdir()
            (home / "site" / "config.json").write_text("{}", encoding="utf-8")
            with mock.patch.object(launcher.subprocess, "Popen", return_value=mock.sentinel.process) as popen:
                launcher.start_server(
                    home,
                    home / "app",
                    managed=True,
                    extra_args=["--port", "18769"],
                )
        command = popen.call_args.args[0]
        self.assertIn("--no-browser", command)
        self.assertEqual(command[-2:], ["--port", "18769"])
        self.assertEqual(popen.call_args.kwargs["env"]["SB_MANAGED_WINDOW"], "1")
        if os.name == "nt":
            self.assertEqual(
                popen.call_args.kwargs["creationflags"],
                subprocess.CREATE_NO_WINDOW,
            )

    @unittest.skipUnless(sys.platform == "win32", "Job Object は Windows だけで使う")
    def test_job_object_kills_child_when_launcher_closes(self):
        job = launcher.WindowsJob()
        if not job.active:
            self.skipTest("Job Object を作れない環境")
        child = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        try:
            job.assign(child)
            job.close()
            child.wait(timeout=10)
            self.assertIsNotNone(child.poll())
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)

    def test_job_allows_breakaway_for_update(self):
        self.assertTrue(launcher.JOB_LIMIT_FLAGS & launcher.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
        self.assertTrue(launcher.JOB_LIMIT_FLAGS & launcher.JOB_OBJECT_LIMIT_BREAKAWAY_OK)

    @unittest.skipUnless(sys.platform == "win32", "Job Object は Windows だけで使う")
    def test_breakaway_child_survives_job_close(self):
        job = launcher.WindowsJob()
        if not job.active:
            self.skipTest("Job Object を作れない環境")
        spawn = (
            "import subprocess,sys,time;"
            "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)'],"
            "creationflags=subprocess.CREATE_BREAKAWAY_FROM_JOB|subprocess.CREATE_NO_WINDOW);"
            "print(p.pid, flush=True);"
            "time.sleep(30)"
        )
        parent = subprocess.Popen(
            [sys.executable, "-c", spawn],
            stdout=subprocess.PIPE,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        child_pid = None
        try:
            job.assign(parent)
            child_pid = int(parent.stdout.readline().strip())
            job.close()
            parent.wait(timeout=10)
            self.assertTrue(launcher.app_control.pid_alive(child_pid))
        finally:
            if child_pid:
                launcher.app_control.terminate_pid(child_pid)
            if parent.poll() is None:
                parent.kill()
                parent.wait(timeout=5)
            if parent.stdout is not None:
                parent.stdout.close()

    def test_wait_for_window_stops_browser_when_server_stops(self):
        class FakeProcess:
            def __init__(self, code):
                self.code = code
                self.terminated = False

            def poll(self):
                return self.code

            def terminate(self):
                self.terminated = True
                self.code = 0

            def wait(self, timeout=None):
                return self.code

        server = FakeProcess(0)
        window = FakeProcess(None)
        with tempfile.TemporaryDirectory() as tmp:
            reason = launcher.wait_for_window(Path(tmp), server, window)
        self.assertEqual(reason, "server_stopped")
        self.assertTrue(window.terminated)

    def test_wait_for_window_reports_window_closed(self):
        class FakeProcess:
            def __init__(self, code):
                self.code = code

            def poll(self):
                return self.code

        server = FakeProcess(None)
        window = FakeProcess(0)
        with tempfile.TemporaryDirectory() as tmp:
            reason = launcher.wait_for_window(Path(tmp), server, window)
        self.assertEqual(reason, "window_closed")

    def test_shutdown_marker_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self.assertFalse(launcher.app_control.shutdown_requested(home))
            launcher.app_control.mark_shutdown_requested(home)
            self.assertTrue(launcher.app_control.shutdown_requested(home))
            launcher.app_control.clear_shutdown_request(home)
            self.assertFalse(launcher.app_control.shutdown_requested(home))

    def test_start_splash_without_script_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(launcher, "HERE", Path(tmp)):
                self.assertIsNone(launcher.start_splash(Path(tmp)))

    def test_stop_splash_clears_marker(self):
        class FakeProcess:
            def poll(self):
                return None

            def wait(self, timeout=None):
                return 0

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "data").mkdir()
            launcher.stop_splash(home, FakeProcess())
            self.assertFalse((home / "data" / "splash.stop").exists())

    def test_missing_current_fails_without_dialog(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            with mock.patch.object(launcher, "show_error") as show:
                code = launcher.run(home, timeout=0.2, dialog=False)
            self.assertEqual(code, 1)
            show.assert_called_once_with("current_missing", dialog=False)

    def test_stop_server_terminates_child_when_app_is_not_running(self):
        class FakeProcess:
            pid = 4242

            def __init__(self):
                self.returncode = None
                self.terminated = False

            def poll(self):
                return self.returncode

            def wait(self, timeout=None):
                if self.returncode is None:
                    raise subprocess.TimeoutExpired("fake", timeout or 0)
                return self.returncode

            def terminate(self):
                self.terminated = True
                self.returncode = 1

            def kill(self):
                self.returncode = -9

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            data = home / "data"
            data.mkdir()
            lock = data / "instance.lock"
            lock.write_bytes(b"0")
            server = FakeProcess()
            with mock.patch.object(
                launcher.app_control,
                "stop",
                return_value={"ok": True, "result": "skip", "reason": "not_running"},
            ):
                ok = launcher.stop_server(home, server)
        self.assertTrue(ok)
        self.assertTrue(server.terminated)
        if sys.platform == "win32":
            self.assertFalse(lock.exists())

    def test_run_cleans_up_server_when_launcher_raises(self):
        class FakeProcess:
            pid = 4242

            def __init__(self):
                self.returncode = None
                self.terminated = False

            def poll(self):
                return self.returncode

            def wait(self, timeout=None):
                if self.returncode is None:
                    raise subprocess.TimeoutExpired("fake", timeout or 0)
                return self.returncode

            def terminate(self):
                self.terminated = True
                self.returncode = 1

            def kill(self):
                self.returncode = -9

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "site").mkdir()
            (home / "site" / "config.json").write_text("{}", encoding="utf-8")
            (home / "current.txt").write_text("0.1.52\n", encoding="utf-8")
            app = home / "releases" / "0.1.52" / "app"
            (app / "src").mkdir(parents=True)
            data = home / "data"
            data.mkdir()
            (data / "instance.json").write_text(
                json.dumps({"pid": 4242, "version": "0.1.52", "url": "http://127.0.0.1:1/?token=x"}),
                encoding="utf-8",
            )
            (data / "instance.lock").write_bytes(b"0")
            server = FakeProcess()
            job = mock.Mock()
            with (
                mock.patch.object(launcher, "start_splash", return_value=None),
                mock.patch.object(launcher, "WindowsJob", return_value=job),
                mock.patch.object(launcher, "browser_enabled", return_value=True),
                mock.patch.object(launcher, "heartbeat_managed", return_value=True),
                mock.patch.object(
                    launcher.app_control,
                    "prepare",
                    return_value={"ok": True, "result": "skip", "reason": "not_running"},
                ),
                mock.patch.object(
                    launcher.app_control,
                    "inspect",
                    return_value={"running": False, "reason": "not_running"},
                ),
                mock.patch.object(launcher, "start_server", return_value=server),
                mock.patch.object(launcher, "wait_for_endpoint", return_value="http://127.0.0.1:1/?token=x"),
                mock.patch.object(launcher, "open_window", side_effect=RuntimeError("boom")),
                mock.patch.object(launcher, "show_error"),
                mock.patch.object(
                    launcher.app_control,
                    "stop",
                    return_value={"ok": True, "result": "skip", "reason": "not_running"},
                ),
            ):
                with self.assertRaises(RuntimeError):
                    launcher.run(home, timeout=0.2, dialog=False)
            self.assertTrue(server.terminated)
            self.assertFalse((data / "instance.json").exists())
            if sys.platform == "win32":
                self.assertFalse((data / "instance.lock").exists())
            rows = [
                json.loads(line)
                for line in (home / "logs" / "lifecycle-history.jsonl").read_text(
                    encoding="utf-8"
                ).splitlines()
                if line.strip()
            ]
            exits = [row for row in rows if row.get("event") == "launcher_exit"]
            self.assertEqual(len(exits), 1)
            exit_row = exits[0]
            self.assertEqual(exit_row["result"], "clean")
            self.assertEqual(exit_row["reason"], "launcher_exception")
            self.assertTrue(exit_row["cleanup_ok"])
            self.assertTrue(exit_row["child_exited"])
            self.assertFalse(exit_row["instance_present"])
            self.assertFalse(exit_row["shutdown_request_present"])
            if sys.platform == "win32":
                self.assertFalse(exit_row["instance_lock_present"])
                self.assertFalse(exit_row["launcher_lock_present"])
            self.assertNotIn("http://", json.dumps(exit_row, ensure_ascii=False))
            self.assertNotIn("token", json.dumps(exit_row, ensure_ascii=False).lower())

    def test_run_records_leftover_when_child_cannot_be_stopped(self):
        class StuckProcess:
            pid = 4242

            def __init__(self):
                self.returncode = None

            def poll(self):
                return self.returncode

            def wait(self, timeout=None):
                return None

            def terminate(self):
                pass

            def kill(self):
                pass

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "site").mkdir()
            (home / "site" / "config.json").write_text("{}", encoding="utf-8")
            (home / "current.txt").write_text("0.1.90\n", encoding="utf-8")
            app = home / "releases" / "0.1.90" / "app"
            (app / "src").mkdir(parents=True)
            data = home / "data"
            data.mkdir()
            (data / "instance.json").write_text(
                json.dumps({"pid": 4242, "version": "0.1.90", "url": "http://127.0.0.1:1/?token=x"}),
                encoding="utf-8",
            )
            (data / "instance.lock").write_bytes(b"0")
            server = StuckProcess()
            with (
                mock.patch.object(launcher, "start_splash", return_value=None),
                mock.patch.object(launcher, "WindowsJob", return_value=mock.Mock()),
                mock.patch.object(launcher, "browser_enabled", return_value=False),
                mock.patch.object(launcher, "heartbeat_managed", return_value=True),
                mock.patch.object(launcher, "show_error"),
                mock.patch.object(launcher, "record_failure"),
                mock.patch.object(launcher, "terminate_process"),
                mock.patch.object(
                    launcher.app_control,
                    "prepare",
                    return_value={"ok": True, "result": "skip", "reason": "not_running"},
                ),
                mock.patch.object(
                    launcher.app_control,
                    "inspect",
                    return_value={"running": False, "reason": "not_running"},
                ),
                mock.patch.object(launcher, "start_server", return_value=server),
                mock.patch.object(launcher, "wait_for_endpoint", return_value="http://127.0.0.1:1/?token=x"),
                mock.patch.object(launcher, "stop_server", return_value=False),
            ):
                code = launcher.run(home, timeout=0.2, dialog=False)
            rows = [
                json.loads(line)
                for line in (home / "logs" / "lifecycle-history.jsonl").read_text(
                    encoding="utf-8"
                ).splitlines()
                if line.strip()
            ]
        self.assertEqual(code, 1)
        exit_row = next(row for row in rows if row.get("event") == "launcher_exit")
        self.assertEqual(exit_row["result"], "leftover")
        self.assertEqual(exit_row["reason"], "server_stopped")
        self.assertFalse(exit_row["cleanup_ok"])
        self.assertFalse(exit_row["child_exited"])
        self.assertTrue(exit_row["instance_present"])
        self.assertTrue(exit_row["instance_lock_present"])

    def test_run_replaces_unmanaged_same_version_server(self):
        class FakeProcess:
            pid = 5555

            def __init__(self):
                self.returncode = 0

            def poll(self):
                return self.returncode

            def wait(self, timeout=None):
                return self.returncode

        running = {
            "running": True,
            "version": "0.1.52",
            "url": "http://127.0.0.1:1/?token=x",
            "reason": "running",
        }
        stopped = {"running": False, "reason": "not_running"}
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "site").mkdir()
            (home / "site" / "config.json").write_text("{}", encoding="utf-8")
            (home / "current.txt").write_text("0.1.52\n", encoding="utf-8")
            app = home / "releases" / "0.1.52" / "app"
            (app / "src").mkdir(parents=True)
            (home / "data").mkdir()
            server = FakeProcess()

            def fake_stop_server(_home, child):
                child.returncode = 0
                return True

            with (
                mock.patch.object(launcher, "start_splash", return_value=None),
                mock.patch.object(launcher, "WindowsJob", return_value=mock.Mock()),
                mock.patch.object(launcher, "browser_enabled", return_value=True),
                mock.patch.object(launcher, "heartbeat_managed", return_value=True),
                mock.patch.object(launcher, "open_existing") as open_existing,
                mock.patch.object(launcher, "record_window"),
                mock.patch.object(launcher, "show_error"),
                mock.patch.object(launcher, "record_failure"),
                mock.patch.object(
                    launcher.app_control,
                    "prepare",
                    return_value={"ok": True, "result": "skip", "reason": "same_version"},
                ),
                mock.patch.object(
                    launcher.app_control,
                    "inspect",
                    side_effect=[running, stopped],
                ),
                mock.patch.object(
                    launcher.app_control,
                    "stop",
                    return_value={
                        "ok": True,
                        "result": "stopped",
                        "reason": "shutdown_requested",
                        "method": "api",
                    },
                ) as stop,
                mock.patch.object(launcher.app_control, "clear_shutdown_request"),
                mock.patch.object(launcher, "start_server", return_value=server) as start_server,
                mock.patch.object(launcher, "wait_for_endpoint", return_value="http://127.0.0.1:1/?token=x"),
                mock.patch.object(
                    launcher,
                    "open_window",
                    return_value=(FakeProcess(), "app"),
                ),
                mock.patch.object(launcher, "wait_for_window", return_value="window_closed"),
                mock.patch.object(launcher, "stop_server", side_effect=fake_stop_server),
            ):
                code = launcher.run(home, timeout=0.2, dialog=False)
            rows = [
                json.loads(line)
                for line in (home / "logs" / "lifecycle-history.jsonl").read_text(
                    encoding="utf-8"
                ).splitlines()
                if line.strip()
            ]
        self.assertEqual(code, 0)
        stop.assert_called_once()
        open_existing.assert_not_called()
        start_server.assert_called_once()
        exit_row = next(row for row in rows if row.get("event") == "launcher_exit")
        self.assertEqual(exit_row["result"], "clean")
        self.assertEqual(exit_row["reason"], "window_closed")
        self.assertTrue(exit_row["cleanup_ok"])
        self.assertTrue(exit_row["orphan_replaced"])


if __name__ == "__main__":
    unittest.main()
