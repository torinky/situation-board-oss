"""アプリ内の環境確認のテスト。

Windows 固有の確認は実機で行う。ここでは、失敗してもアプリが
止まらないことと、結果の形が崩れないことだけを確かめる。
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import doctor  # noqa: E402


class CheckWrapperTest(unittest.TestCase):
    def test_exception_becomes_nogo(self):
        def boom():
            raise RuntimeError("壊れた")

        result = doctor._check("x", "X", boom)
        self.assertEqual(result["status"], "nogo")
        self.assertEqual(result["id"], "x")
        self.assertIn("壊れた", result["detail"])

    def test_render_text_has_marks(self):
        result = {
            "generated_at": "2026-11-11T00:00:00+09:00",
            "platform": "test",
            "python": "3.12",
            "summary": {"go": 1, "warn": 0, "nogo": 0, "skip": 1},
            "checks": [
                {"label": "A", "status": "go", "detail": "ok"},
                {"label": "B", "status": "skip", "detail": "none"},
            ],
        }
        text = doctor.render_text(result)
        self.assertIn("[GO   ]", text)
        self.assertIn("[SKIP ]", text)
        self.assertIn("go=1", text)


class ChecksTest(unittest.TestCase):
    def test_app_data_is_writable(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"app": {"data_dir": tmp}}
            status, detail = doctor._app_data_check(config)
            self.assertEqual(status, "go")
            self.assertIn(tmp, detail)

    def test_run_checks_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "app": {"data_dir": tmp},
                "environment": {},
                "ai": {"enabled": False},
                "update": {"enabled": False},
            }
            result = doctor.run_checks(config)
            self.assertEqual(len(result["checks"]), 11)
            self.assertEqual(sum(result["summary"].values()), 11)
            ids = {item["id"] for item in result["checks"]}
            self.assertIn("platform", ids)
            self.assertIn("mcp", ids)
            self.assertIn("admin", ids)

    def test_quick_run_checks_and_progress(self):
        events = []
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "app": {"data_dir": tmp},
                "environment": {},
                "ai": {"enabled": False},
                "update": {"enabled": False},
            }
            result = doctor.run_checks(
                config, quick=True, progress=lambda event, label, item: events.append((event, label, item))
            )
        self.assertTrue(result["quick"])
        self.assertEqual(len(result["checks"]), 4)
        ids = {item["id"] for item in result["checks"]}
        self.assertEqual(ids, {"platform", "app_data", "edgeai", "outlook"})
        self.assertIn("com", result["skipped"])
        self.assertIn("admin", result["skipped"])
        self.assertEqual([event for event, _, _ in events].count("start"), 4)
        self.assertEqual([event for event, _, _ in events].count("done"), 4)

    def test_non_windows_skips_are_skip(self):
        if sys.platform.startswith("win"):
            self.skipTest("Windows 実機では別の確認を行う")
        self.assertEqual(doctor._outlook_check({})[0], "skip")
        self.assertEqual(doctor._com_check({})[0], "skip")
        self.assertEqual(doctor._powershell_check({})[0], "skip")
        self.assertEqual(doctor._admin_check({})[0], "skip")
        self.assertEqual(
            doctor._calendar_check({"sources": {"outlook_calendar": {"enabled": False}}})[0],
            "skip",
        )

    def test_standalone_uses_shared_edgeai_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "data").mkdir()
            (home / "runtime.json").write_text(
                json.dumps({"source": "bundled", "profile": "standalone"}),
                encoding="utf-8",
            )
            edgeai = home / "EdgeAI"
            python = edgeai / "bin/python/python/python.exe"
            python.parent.mkdir(parents=True)
            python.write_text("exe", encoding="utf-8")
            config = {
                "app": {"data_dir": str(home / "data")},
                "environment": {
                    "edgeai_home": str(edgeai),
                    "python": str(python),
                },
            }
            self.assertEqual(doctor.runtime_source(config), "standalone")
            status, detail = doctor._edgeai_check(config)
            self.assertEqual(status, "go")
            self.assertIn("client-setup と共有", detail)


if __name__ == "__main__":
    unittest.main()
