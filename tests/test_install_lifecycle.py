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


if __name__ == "__main__":
    unittest.main()
