"""匿名 fixture で操作から持ち帰りまでを検査する。"""

import json
import tempfile
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from situation_board import activity, log_export, logging_util
from scripts.log_sweep import build_digest


class TestActivity(unittest.TestCase):
    def test_cpu_samples_survive_export_after_build_with_separate_run_id(self):
        events = logging_util.EventLogger(self.config)
        events.event("cpu_sample", elapsed_ms=60000, server_cpu_ms=234, pid=13)
        logging_util.RunRecorder(self.config, "build").finish(
            view={"meta": {"metrics": {"stages": {"thread_cpu_ms": 57}}}})
        path = Path(logging_util.bundle_logs(self.config)["path"])
        cpu = build_digest(path)["signals"]["cpu"]
        self.assertEqual(cpu["samples"], 1)
        self.assertEqual(cpu["server_cpu_ms"], 234)
        self.assertEqual(cpu["last_thread_cpu_ms"], 57)
        with zipfile.ZipFile(path) as z:
            self.assertNotIn(b'"pid"', z.read("events.jsonl"))

    def test_cpu_and_archive_evidence_has_no_process_identifiers_or_free_text(self):
        for sample in (
            {"event": "cpu_sample", "server_cpu_ms": 120, "elapsed_ms": 60000},
            {"event": "archive_collect", "worker_cpu_ms": 64, "stored": 2,
             "done": False, "pending": 1, "item_offset": 3, "cycle": 1, "total_folders": 4},
            {"stages": {"load_wait": 2, "load_mail": 4, "load_mail_cache": 5,
                        "load_calendar": 6, "thread_cpu_ms": 12}},
        ):
            self.assertEqual(log_export.project({**sample, "pid": 13, "cmdline": "private"}), sample)
        self.assertEqual(log_export.project({"worker_cpu_ms": "private", "server_cpu_ms": -1, "pending": "private"}), {})

    def test_motion_evidence_exports_only_booleans_and_update_action(self):
        flags = {"event": "browser", "reduced_motion": True, "animations_enabled": False}
        self.assertEqual(log_export.project({**flags, "user_agent": "private"}), flags)
        self.assertEqual(log_export.project({"reduced_motion": "sensitive", "animations_enabled": 42}), {})
        update = {"event": "update_apply", "ok": True, "version": "0.1.78"}
        self.assertEqual(log_export.project({**update, "url": "private"}), update)

    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.addCleanup(logging_util.close_logs)
        self.root = Path(root.name)
        self.config = {
            "app": {"data_dir": str(self.root)},
            "logging": {"dir": str(self.root / "logs")},
        }
        self.logs = logging_util.ensure_logs(self.config)
        self.monitor = activity.Activity(self.logs)

    def rows(self):
        return [
            json.loads(line)
            for line in dict(activity.bundle(self.logs))["activity.jsonl"].splitlines()
        ]

    def test_project_selection_and_restart_export_only_safe_evidence(self):
        for name, count in [("project_list", 3104), ("project_selection", 2), ("project_probe", 2)]:
            self.assertTrue(self.monitor.client({"name": name, "count": count, "query": "sensitive"}))
        rows = self.rows()[-3:]
        self.assertEqual([r["count"] for r in rows], [3104, 2, 2])
        self.assertNotIn("sensitive", str(rows))
        evidence = {"event": "start", "result": "fail", "reason": "restart_timeout",
                    "from_version": "0.1.1", "to_version": "0.1.2", "waited_ms": 123}
        self.assertEqual(log_export.project({**evidence, "url": "sensitive", "pid": 13}), evidence)
        self.assertEqual(log_export.project({"to_version": "sensitive", "reason": "sensitive"}), {})

    def test_unknown_fields_old_logs_and_nested_values_do_not_reach_zip(self):
        secret = "private-host.invalid"
        contaminated = dict(
            status=secret,
            reason=secret,
            event="refresh",
            source=secret,
            ts=secret,
            messages=3,
            entry_id=secret,
            query=secret,
            api_key=secret,
            host=secret,
            **{secret: 1},
        )
        self.monitor.record(
            "flag", ref="mail-" + secret, reason=secret, done=secret, action="set_due"
        )
        self.assertFalse(self.monitor.client({"name": "flag", "status": "ok"}))
        self.assertFalse(self.monitor.client({"name": secret}))
        self.assertTrue(
            self.monitor.client(dict(name="help", page=secret, ref=secret, count=[secret]))
        )
        self.assertNotIn(secret, self.monitor.path.read_text())
        old = self.rows()[0]
        with self.monitor.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({**old, **contaminated, "seq": 4}) + "\n" + secret + "\n")
        view = dict(
            meta={"metrics": {"quality": contaminated}},
            sources=[{"audit": {"folders": [{"role": "inbox", "kept": 3, **contaminated}]}}],
        )
        (self.root / "view.json").write_text(json.dumps(view))
        for file in (
            "events.jsonl",
            "last-run.json",
            "airgap-history.jsonl",
            "app.log",
            "lifecycle-history.jsonl",
            "outlook-diagnostics.jsonl",
            "doctor-latest.json",
            "usage.json",
        ):
            (self.logs / file).write_text(json.dumps({**contaminated, "details": [contaminated]}))
        with zipfile.ZipFile(logging_util.bundle_logs(self.config)["path"]) as z:
            self.assertIn("activity.jsonl", z.namelist())
            self.assertIn("activity.txt", z.namelist())
            for file in z.namelist():
                self.assertNotIn(secret.encode(), z.read(file), file)
            self.assertEqual(json.loads(z.read("last-run.json"))["messages"], 3)
            self.assertIn("読めない記録や範囲外のデータ　1 件", z.read("activity.txt").decode())
            self.assertEqual(
                json.loads(z.read("view-summary.json"))["sources"][0]["audit"]["folders"][0][
                    "kept"
                ],
                3,
            )

    def test_flags_correlate_within_session_only_and_failures_are_nonblocking(self):
        for _ in range(2):
            self.monitor.record("flag", ref="mail-abc", status="ok")
        with patch.object(logging_util, "_append_jsonl", side_effect=OSError):
            self.monitor.record("flag", ref="mail-abc")
        self.monitor.record("flag", ref="mail-abc", status="failed", reason="reminder")
        other = activity.Activity(self.logs)
        other.record("flag", ref="mail-abc", status="ok")
        rows = self.rows()
        self.assertEqual(rows[1]["ref"], rows[2]["ref"])
        self.assertNotEqual(rows[1]["ref"], rows[-1]["ref"])
        self.assertEqual([r["seq"] for r in rows], [1, 2, 3, 5, 1, 2])
        self.assertIn("欠落 あり", dict(activity.bundle(self.logs))["activity.txt"].decode())

    def test_concurrent_records_rollover_and_snapshot_deduplication(self):
        self.monitor.snapshot({}, 7)
        self.monitor.snapshot({}, 7)
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(lambda _: self.monitor.record("search_reuse"), range(30)))
        self.monitor.path.rename(self.monitor.path.with_suffix(".jsonl.1"))
        self.monitor.record("stop")
        self.assertEqual([r["seq"] for r in self.rows()], list(range(1, 34)))

    def test_external_changes_are_counts_not_dates(self):
        def sample(due):
            return {
                "threads": [{"task_flags": [{"key": "test-task", "flag": "flagged", "due": due}]}]
            }

        self.monitor.read_flags(sample(None), sample("2026-12-25"))
        self.assertEqual(self.rows()[-1]["changed"], 1)
        self.assertNotIn("2026-12-25", self.monitor.path.read_text())
        self.assertNotIn("test-task", self.monitor.path.read_text())
