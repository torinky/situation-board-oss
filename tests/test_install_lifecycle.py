"""更新時に古い版を止める判断のテスト。"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("sb_install_lifecycle", ROOT / "packaging" / "install.py")
assert SPEC is not None and SPEC.loader is not None
install = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(install)


class StopForUpdateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="sb-install-life-")
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_not_running_does_not_stop(self):
        with mock.patch.object(install.app_control, "stop_instance") as stop:
            result = install._stop_for_update(
                self.home,
                {"running": False, "version": ""},
                "0.1.50",
                "0.1.52",
            )
        self.assertIsNone(result)
        stop.assert_not_called()

    def test_same_version_does_not_stop(self):
        with mock.patch.object(install.app_control, "stop_instance") as stop:
            result = install._stop_for_update(
                self.home,
                {"running": True, "version": "0.1.52"},
                "0.1.52",
                "0.1.52",
            )
        self.assertIsNone(result)
        stop.assert_not_called()

    def test_version_mismatch_stops(self):
        stopped = {"ok": True, "result": "stopped", "reason": "version_mismatch", "method": "api"}
        with mock.patch.object(install.app_control, "stop_instance", return_value=stopped) as stop:
            result = install._stop_for_update(
                self.home,
                {"running": True, "version": "0.1.50"},
                "0.1.50",
                "0.1.52",
            )
        self.assertEqual(result, stopped)
        stop.assert_called_once()

    def test_current_already_new_but_old_process_stops(self):
        stopped = {"ok": True, "result": "stopped", "reason": "version_mismatch", "method": "api"}
        with mock.patch.object(install.app_control, "stop_instance", return_value=stopped) as stop:
            result = install._stop_for_update(
                self.home,
                {"running": True, "version": "0.1.50"},
                "0.1.52",
                "0.1.52",
            )
        self.assertEqual(result, stopped)
        stop.assert_called_once()

    def test_missing_version_stops_as_old(self):
        stopped = {"ok": True, "result": "stopped", "reason": "version_unknown", "method": "pid"}
        with mock.patch.object(install.app_control, "stop_instance", return_value=stopped):
            result = install._stop_for_update(
                self.home,
                {"running": True, "version": ""},
                "0.1.50",
                "0.1.52",
            )
        self.assertEqual(result, stopped)

    def test_stop_failure_raises_before_current_changes(self):
        with mock.patch.object(
            install.app_control,
            "stop_instance",
            return_value={"ok": False, "reason": "pid_mismatch"},
        ):
            with self.assertRaises(install.InstallError):
                install._stop_for_update(
                    self.home,
                    {"running": True, "version": "0.1.50"},
                    "0.1.50",
                    "0.1.52",
                )


class RestoreAfterFailedUpdateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="sb-install-restore-")
        self.home = Path(self.tmp.name) / "home"
        (self.home / "releases").mkdir(parents=True)
        (self.home / "current.txt").write_text("0.1.78\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def current(self) -> str:
        return (self.home / "current.txt").read_text(encoding="utf-8").strip()

    def test_restores_previous_and_restarts_when_running(self):
        with mock.patch.object(
            install.app_control, "start", return_value={"ok": True, "pid": 1}
        ) as start:
            result = install.restore_after_failed_update(
                self.home,
                "0.1.77",
                "0.1.78",
                was_running=True,
                no_restart=False,
            )
        self.assertTrue(result["restored"])
        self.assertEqual(self.current(), "0.1.77")
        start.assert_called_once_with(self.home)

    def test_restores_without_restart_when_not_running(self):
        with mock.patch.object(install.app_control, "start") as start:
            result = install.restore_after_failed_update(
                self.home,
                "0.1.77",
                "0.1.78",
                was_running=False,
                no_restart=False,
            )
        self.assertTrue(result["restored"])
        self.assertEqual(self.current(), "0.1.77")
        start.assert_not_called()

    def test_no_restart_keeps_app_closed(self):
        with mock.patch.object(install.app_control, "start") as start:
            result = install.restore_after_failed_update(
                self.home,
                "0.1.77",
                "0.1.78",
                was_running=True,
                no_restart=True,
            )
        self.assertTrue(result["restored"])
        start.assert_not_called()

    def test_first_install_has_nothing_to_restore(self):
        with mock.patch.object(install.app_control, "start") as start:
            result = install.restore_after_failed_update(
                self.home,
                None,
                "0.1.78",
                was_running=True,
                no_restart=False,
            )
        self.assertFalse(result["restored"])
        self.assertEqual(self.current(), "0.1.78")
        start.assert_not_called()

    def test_same_version_is_not_restored(self):
        with mock.patch.object(install.app_control, "start") as start:
            result = install.restore_after_failed_update(
                self.home,
                "0.1.78",
                "0.1.78",
                was_running=True,
                no_restart=False,
            )
        self.assertFalse(result["restored"])
        start.assert_not_called()


if __name__ == "__main__":
    unittest.main()
