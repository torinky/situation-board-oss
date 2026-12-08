"""起動中の版の判定、停止、再起動のテスト。プロセスは実際に止めない。"""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "situation_board_app_control", ROOT / "packaging" / "app_control.py"
)
assert SPEC is not None and SPEC.loader is not None
app_control = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(app_control)

TOKEN = "secret-token"
URL = f"http://127.0.0.1:8765/?token={TOKEN}"


class AppControlTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="sb-app-control-")
        self.home = Path(self.tmp.name) / "home"
        (self.home / "site").mkdir(parents=True)
        (self.home / "logs").mkdir(parents=True)
        (self.home / "data").mkdir(parents=True)
        (self.home / "current.txt").write_text("0.1.52\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_instance(self, version: str = "0.1.50", pid: int = 4321) -> Path:
        path = self.home / "data" / "instance.json"
        path.write_text(
            json.dumps({"pid": pid, "version": version, "url": URL}),
            encoding="utf-8",
        )
        return path

    def test_same_version_is_noop(self):
        self.write_instance("0.1.52")
        with mock.patch.object(app_control, "pid_alive", return_value=True), mock.patch.object(
            app_control, "request_shutdown"
        ) as shutdown:
            result = app_control.prepare(self.home)
        self.assertTrue(result["ok"])
        self.assertEqual(result["reason"], "same_version")
        shutdown.assert_not_called()

    def test_missing_version_is_old_and_stops_by_api(self):
        self.write_instance("")
        with mock.patch.object(app_control, "pid_alive", return_value=True), mock.patch.object(
            app_control,
            "request_shutdown",
            return_value={"ok": True, "status": 202, "reason": ""},
        ), mock.patch.object(app_control, "wait_pid_gone", return_value=True):
            result = app_control.prepare(self.home)
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"], "stopped")
        self.assertEqual(result["reason"], "version_unknown")
        self.assertEqual(result["method"], "api")
        self.assertFalse((self.home / "data" / "instance.json").exists())

    def test_version_mismatch_falls_back_to_pid(self):
        self.write_instance("0.1.50")
        with mock.patch.object(app_control, "pid_alive", return_value=True), mock.patch.object(
            app_control,
            "request_shutdown",
            return_value={"ok": False, "status": 404, "reason": "shutdown_not_found"},
        ), mock.patch.object(
            app_control, "process_matches", return_value=(True, "")
        ), mock.patch.object(app_control, "terminate_pid", return_value=True), mock.patch.object(
            app_control, "wait_pid_gone", return_value=True
        ):
            result = app_control.prepare(self.home)
        self.assertTrue(result["ok"])
        self.assertEqual(result["reason"], "version_mismatch")
        self.assertEqual(result["method"], "pid")

    def test_unauthorized_shutdown_does_not_kill(self):
        self.write_instance("0.1.50")
        with mock.patch.object(app_control, "pid_alive", return_value=True), mock.patch.object(
            app_control,
            "request_shutdown",
            return_value={"ok": False, "status": 401, "reason": "shutdown_unauthorized"},
        ), mock.patch.object(app_control, "terminate_pid") as terminate:
            result = app_control.prepare(self.home)
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "shutdown_unauthorized")
        terminate.assert_not_called()
        self.assertTrue((self.home / "data" / "instance.json").exists())

    def test_stale_pid_is_removed(self):
        path = self.write_instance("0.1.50", pid=999999)
        with mock.patch.object(app_control, "pid_alive", return_value=False):
            result = app_control.prepare(self.home)
        self.assertTrue(result["ok"])
        self.assertEqual(result["reason"], "stale_instance")
        self.assertFalse(path.exists())

    def test_broken_instance_does_not_crash(self):
        path = self.home / "data" / "instance.json"
        path.write_text("{broken", encoding="utf-8")
        result = app_control.prepare(self.home)
        self.assertTrue(result["ok"])
        self.assertEqual(result["reason"], "broken_instance")
        self.assertTrue(path.exists())

    def test_pid_mismatch_stops_update(self):
        self.write_instance("0.1.50")
        with mock.patch.object(app_control, "pid_alive", return_value=True), mock.patch.object(
            app_control,
            "request_shutdown",
            return_value={"ok": False, "status": 404, "reason": "shutdown_not_found"},
        ), mock.patch.object(
            app_control, "process_matches", return_value=(False, "pid_mismatch")
        ), mock.patch.object(app_control, "terminate_pid") as terminate:
            result = app_control.prepare(self.home)
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "pid_mismatch")
        terminate.assert_not_called()
        self.assertTrue((self.home / "data" / "instance.json").exists())

    def test_current_missing_stops_prepare(self):
        (self.home / "current.txt").unlink()
        result = app_control.prepare(self.home)
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "current_missing")

    def test_lifecycle_log_has_no_url_token_or_path(self):
        self.write_instance("0.1.50")
        with mock.patch.object(app_control, "pid_alive", return_value=True), mock.patch.object(
            app_control,
            "request_shutdown",
            return_value={"ok": True, "status": 202, "reason": ""},
        ), mock.patch.object(app_control, "wait_pid_gone", return_value=True):
            app_control.prepare(self.home)
        text = (self.home / "logs" / "lifecycle-history.jsonl").read_text(encoding="utf-8")
        self.assertIn("0.1.50", text)
        self.assertIn("0.1.52", text)
        self.assertNotIn(TOKEN, text)
        self.assertNotIn("127.0.0.1", text)
        self.assertNotIn(str(self.home), text)

    def test_start_uses_hidden_launcher(self):
        launcher = self.home / "SituationBoard.cmd"
        launcher.write_text("@echo off\r\n", encoding="ascii")
        with (
            mock.patch.object(app_control.os, "name", "nt"),
            # Windows 以外では定数が無い。旗が渡ることだけを見る。
            mock.patch.object(
                app_control.subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True
            ),
            mock.patch.object(
                app_control.subprocess, "DETACHED_PROCESS", 0x00000008, create=True
            ),
            mock.patch.object(app_control.subprocess, "Popen") as popen,
        ):
            result = app_control.start(self.home)
        self.assertTrue(result["ok"])
        command = popen.call_args.args[0]
        self.assertEqual(command[0], "cmd")
        self.assertEqual(command[1], "/c")
        self.assertEqual(Path(command[2]), launcher)
        self.assertTrue(popen.call_args.kwargs["creationflags"])

    def test_start_without_launcher_fails(self):
        result = app_control.start(self.home)
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "launcher_missing")


if __name__ == "__main__":
    unittest.main()
