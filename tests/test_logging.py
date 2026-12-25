"""ログと持ち帰りバンドルのテスト。"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import logging_util  # noqa: E402
from situation_board.build import write_view  # noqa: E402
from situation_board.config import load_config  # noqa: E402
from situation_board.logging_util import (  # noqa: E402
    EventLogger,
    RunRecorder,
    bundle_logs,
    close_logs,
    complete_first_run,
    ensure_logs,
    first_run_info,
    increment_usage,
    list_logs,
    save_doctor,
    usage,
)


class LoggingTest(unittest.TestCase):
    def test_scrub_drops_api_keys(self):
        cleaned = logging_util._scrub({"api_key": "secret", "embed_api_key": "secret2", "ok": 1})
        self.assertNotIn("api_key", cleaned)
        self.assertNotIn("embed_api_key", cleaned)
        self.assertEqual(cleaned["ok"], 1)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = str(Path(self.tmp.name) / "data")
        self.config["logging"]["dir"] = str(Path(self.tmp.name) / "logs")
        ensure_logs(self.config)

    def tearDown(self):
        # Windows では開いたままのログファイルを削除できない。
        close_logs()
        self.tmp.cleanup()

    def test_ensure_logs_refreshes_readme_for_new_version(self):
        readme = Path(self.tmp.name) / "logs" / "README.txt"
        readme.write_text("version: 0.0.0\n", encoding="utf-8")
        ensure_logs(self.config)
        text = readme.read_text(encoding="utf-8")
        self.assertIn(f"version: {logging_util.__version__}", text)
        self.assertNotIn("version: 0.0.0", text)

    def test_run_recorder_writes_metrics_without_content(self):
        recorder = RunRecorder(self.config, "build", source="dummy")
        with recorder.stage("load"):
            pass
        view = {
            "counts": {"threads": 3, "act": 1, "wait": 1, "read": 1},
            "meta": {
                "source": "dummy",
                "prompt_versions": {"daily": "daily-v6"},
                "metrics": {
                    "quality": {"threads": 3, "messages": 5, "act_ratio": 0.33},
                    "ai": {
                        "calls": 2,
                        "logical_calls": 2,
                        "cache_hits": 1,
                        "attempts": 2,
                        "success": 2,
                        "tasks": {
                            "daily": {"logical_calls": 2, "attempts": 2, "success": 2, "failure": 0, "cache_hits": 1}
                        },
                    },
                    "features": {"ai_enabled": True, "ai_used": False, "ai_fallback": True},
                    "stages": {"thread": 2, "total": 7},
                },
            },
        }
        result = recorder.finish("ok", view=view)
        self.assertEqual(result["counts"]["threads"], 3)
        self.assertEqual(result["quality"]["messages"], 5)
        self.assertTrue(result["app_version"])
        self.assertTrue(result["release"])
        self.assertEqual(result["started_from"], "server")
        self.assertTrue(result["config_hash"])
        self.assertEqual(result["prompt_versions"]["daily"], "daily-v6")
        self.assertEqual(result["stages"]["load"], 0)
        self.assertEqual(result["stages"]["thread"], 2)
        self.assertEqual(result["stages"]["total"], 7)
        self.assertEqual(result["ai"]["tasks"]["daily"]["attempts"], 2)
        self.assertFalse(result["features"]["ai_used"])
        self.assertTrue(result["features"]["ai_fallback"])
        self.assertFalse(result["privacy"]["content_logged"])
        last = json.loads((Path(self.config["logging"]["dir"]) / "last-run.json").read_text(encoding="utf-8"))
        self.assertEqual(last["quality"]["threads"], 3)
        self.assertEqual(last["ai"]["tasks"]["daily"]["cache_hits"], 1)
        self.assertNotIn("subject", last)
        self.assertNotIn("excerpt", last)

    def test_usage_write_failure_is_an_event(self):
        with mock.patch.object(logging_util, "_write_json", side_effect=OSError("disk full")):
            data = increment_usage(self.config, "open_mail")
        self.assertEqual(data["open_mail"], 1)
        events = (Path(self.config["logging"]["dir"]) / "events.jsonl").read_text(encoding="utf-8")
        self.assertIn("usage_write_failed", events)

    def test_event_logger_drops_content_fields(self):
        EventLogger(self.config).event("test", subject="秘密の件名", body="本文", count=1)
        path = Path(self.config["logging"]["dir"]) / "events.jsonl"
        line = path.read_text(encoding="utf-8").strip()
        value = json.loads(line)
        self.assertEqual(value["event"], "test")
        self.assertEqual(value["count"], 1)
        self.assertNotIn("subject", value)
        self.assertNotIn("body", value)

    def test_bundle_contains_metrics_but_not_view_content(self):
        view = {
            "schema_version": 3,
            "counts": {"threads": 1, "act": 1},
            "threads": [{"id": "t1", "subject": "秘密の件名", "excerpt": "秘密の本文"}],
            "meta": {"source": "dummy", "metrics": {"quality": {"threads": 1}}},
        }
        write_view(self.config, view)
        RunRecorder(self.config, "build", source="dummy").finish("ok", view=view)
        save_doctor(self.config, {"summary": {"go": 1}, "checks": [{"id": "app_data", "status": "go", "detail": str(Path.home() / "x")}]})
        info = bundle_logs(self.config)
        self.assertTrue(Path(info["path"]).is_file())
        with zipfile.ZipFile(info["path"]) as zf:
            names = set(zf.namelist())
            self.assertIn("README.txt", names)
            self.assertIn("last-run.json", names)
            self.assertIn("run-history.jsonl", names)
            self.assertIn("events.jsonl", names)
            self.assertIn("doctor-latest.json", names)
            self.assertIn("view-summary.json", names)
            self.assertIn("manifest.json", names)
            self.assertNotIn("view.json", names)
            summary = zf.read("view-summary.json").decode("utf-8")
            self.assertNotIn("秘密の件名", summary)
            self.assertNotIn("秘密の本文", summary)
            self.assertIn("threads", summary)
            doctor = zf.read("doctor-latest.json").decode("utf-8")
            self.assertNotIn(str(Path.home()), doctor)
            self.assertIn("%USERPROFILE%", doctor)
            manifest = json.loads(zf.read("manifest.json"))
            self.assertFalse(manifest["privacy"]["content_included"])
            self.assertTrue(manifest["files"])

    def test_bundle_summary_drops_folder_paths_but_keeps_counts(self):
        raw_path = "C:\\fixture\\mail-roots\\alpha"
        folder_name = "受信箱の実名"
        view = {
            "schema_version": 3,
            "counts": {"threads": 1},
            "sources": [
                {
                    "name": "mail",
                    "status": "go",
                    "audit": {
                        "window_days": 7,
                        "folders": [
                            {
                                "role": "inbox",
                                "name": folder_name,
                                "path": raw_path,
                                "path_hash": "hash-1234",
                                "total": 9,
                                "kept": 7,
                                "window_out": 2,
                                "cap_hit": False,
                            }
                        ],
                    },
                }
            ],
            "meta": {"source": "dummy"},
        }
        write_view(self.config, view)
        info = bundle_logs(self.config)
        with zipfile.ZipFile(info["path"]) as zf:
            summary_text = zf.read("view-summary.json").decode("utf-8")
            summary = json.loads(summary_text)
            folder = summary["sources"][0]["audit"]["folders"][0]
            self.assertNotIn("path", folder)
            self.assertNotIn("folder_path", folder)
            self.assertNotIn("folder_name", folder)
            self.assertNotIn("name", folder)
            self.assertEqual(folder["path_hash"], "hash-1234")
            self.assertEqual(folder["role"], "inbox")
            self.assertEqual(folder["kept"], 7)
            self.assertEqual(folder["total"], 9)
            self.assertNotIn(folder_name, summary_text)
            self.assertNotIn(json.dumps(raw_path)[1:-1], summary_text)
            # バンドル全体でも、実パスとフォルダ名が残らない。
            for name in zf.namelist():
                if name == "manifest.json":
                    continue
                data = zf.read(name).decode("utf-8", errors="replace")
                self.assertNotIn(folder_name, data, name)
                self.assertNotIn(json.dumps(raw_path)[1:-1], data, name)
            manifest = json.loads(zf.read("manifest.json"))
            self.assertFalse(manifest["privacy"]["content_included"])

    def test_first_run_info_and_list(self):
        info = bundle_logs(self.config, first_run=True)
        result = complete_first_run(self.config, info, {"summary": {"go": 0}})
        self.assertTrue(result["completed_at"])
        loaded = first_run_info(self.config)
        # 記録するパスは %USERPROFILE% などに置き換わる。画面に出す戻り値は実パス。
        self.assertEqual(loaded["bundle"]["path"], logging_util._redact(info["path"]))
        names = [item["name"] for item in list_logs(self.config)]
        self.assertIn("README.txt", names)
        self.assertIn("first-run.json", names)

    def test_usage_counts_are_not_lost_when_written_concurrently(self):
        def bump(_: int) -> None:
            increment_usage(self.config, "open_mail")

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(bump, range(40)))

        self.assertEqual(usage(self.config)["open_mail"], 40)

    def test_write_json_retries_when_file_is_busy(self):
        path = Path(self.config["logging"]["dir"]) / "busy.json"
        real_replace = os.replace
        calls = {"count": 0}

        def flaky_replace(src: str | os.PathLike[str], dst: str | os.PathLike[str]) -> None:
            calls["count"] += 1
            if calls["count"] == 1:
                raise PermissionError(32, "in use")
            real_replace(src, dst)

        with mock.patch.object(logging_util.os, "replace", side_effect=flaky_replace):
            logging_util._write_json(path, {"ok": True})

        self.assertEqual(calls["count"], 2)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"ok": True})
        self.assertEqual(list(path.parent.glob(".*.tmp")), [])

    def test_increment_usage_does_not_fail_the_request(self):
        with mock.patch.object(logging_util, "_write_json", side_effect=OSError("disk full")):
            data = increment_usage(self.config, "open_mail")

        self.assertEqual(data["open_mail"], 1)


if __name__ == "__main__":
    unittest.main()
