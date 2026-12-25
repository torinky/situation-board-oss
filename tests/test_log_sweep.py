"""持ち帰りログのスイープのテスト。匿名の合成ログだけを使う。"""

from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.log_sweep import build_digest


def _line(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False) + "\n"


def _fixture() -> dict[str, str]:
    events = [
        {
            "event": "update_check",
            "force": True,
            "ok": True,
            "available": True,
            "configured": True,
            "current": "0.1.77",
            "latest": "0.1.78",
            "duration_ms": 120,
            "subject": "秘密の件名",
            "email": "person@example.invalid",
            "path": "/home/secret/site",
        },
        {"event": "update_apply", "ok": True, "version": "0.1.78", "trigger": "ui"},
        {
            "event": "update_notice",
            "action": "prompted",
            "version": "0.1.78",
            "critical": True,
            "source": "card",
        },
        {"event": "update_notice", "action": "snoozed", "version": "0.1.78"},
        {
            "event": "settings_open",
            "source": "first_run",
            "tab": "connection",
            "update_available": False,
        },
        {
            "event": "settings",
            "folder_mode": "selected",
            "folder_path_count": 2,
            "folder_setup_done": True,
        },
        {"event": "about", "action": "link", "link": "issues"},
        {"event": "client_error", "message": "秘密の例外", "source": "/home/secret/sb.js"},
    ]
    airgap = [
        {
            "event": "airgap.update",
            "ts": "2026-12-12T09:00:05+09:00",
            "result": "ok",
            "reason": "installed",
            "app_version": "0.1.78",
            "details": {
                "from_version": "0.1.77",
                "to_version": "0.1.78",
                "profile_selected": "standalone",
                "rollback_available": True,
                "backup_created": True,
                "current_after": "0.1.78",
            },
        },
        {
            "event": "airgap.startup",
            "result": "ok",
            "app_version": "0.1.78",
            "details": {"second_instance": False, "item_count": 10},
        },
        {
            "event": "airgap.mail",
            "result": "ok",
            "app_version": "0.1.78",
            "details": {
                "source": "outlook",
                "status": "go",
                "item_count": 10,
                "thread_count": 4,
                "folder_count": 3,
                "audit": {
                    "folder_mode": "selected",
                    "folder_selected_count": 2,
                    "folder_setup_done": True,
                    "collect": {
                        "offset": 0,
                        "next_offset": 2,
                        "total_folders": 3,
                        "processed": 2,
                        "deferred": 1,
                        "partial": True,
                    },
                    "totals": {
                        "total": 20,
                        "kept": 10,
                        "missing_conversation_id": 3,
                    },
                    "folder_flags": {"time_capped": 1, "cap_reasons": {"max_items": 2}},
                },
            },
        },
        {
            "event": "airgap.ai",
            "details": {"enabled": True, "status": "ok", "fallback_reason": None},
        },
    ]
    diag = [
        {
            "event": "collect_error",
            "code": "com_timeout",
            "detail": "秘密の詳細",
            "timeout_seconds": 60,
            "progress": {
                "last": {"stage": "folder", "folder": "顧客名", "scanned": 5, "elapsed_ms": 100}
            },
        },
        {
            "event": "thread_hidden_summary",
            "hidden": 3,
            "hidden_reason_codes": {"peer": 2},
        },
        {
            "event": "reply_link_summary",
            "links": 4,
            "conversation_id_match": 2,
            "parent_missing": 1,
        },
        {
            "event": "archive_collect",
            "ok": True,
            "done": True,
            "stored": 5,
            "scanned": 8,
            "folders": 4,
            "partial": False,
            "folder_index": 0,
            "item_offset": 0,
            "total_folders": 4,
            "cycle": 1,
            "duration_ms": 1000,
        },
        {
            "event": "collect",
            "audit": {
                "totals": {"total": 20, "missing_conversation_id": 3},
                "collect": {"offset": 0, "next_offset": 2, "partial": True},
            },
        },
    ]
    return {
        "manifest.json": json.dumps(
            {"version": "0.1.78", "created_at": "2026-12-12T10:00:00+09:00"},
            ensure_ascii=False,
        ),
        "events.jsonl": "".join(_line(row) for row in events),
        "lifecycle-history.jsonl": _line({
            "ts": "2026-12-12T09:00:04+09:00", "event": "start", "result": "started",
            "to_version": "0.1.78", "waited_ms": 930,
        }) + _line({
            "ts": "2026-12-12T09:05:00+09:00", "event": "launcher_exit",
            "result": "clean", "reason": "window_closed", "cleanup_ok": True,
            "child_exited": True, "orphan_replaced": False,
            "instance_present": False, "instance_lock_present": False,
            "shutdown_request_present": False, "launcher_lock_present": False,
        }),
        "airgap-history.jsonl": "".join(_line(row) for row in airgap),
        "outlook-diagnostics.jsonl": "".join(_line(row) for row in diag),
        "doctor-latest.json": json.dumps(
            {
                "summary": "nogo",
                "checks": {
                    "com": {"status": "nogo", "reason": "outlook_not_running"},
                    "ai": {"status": "go", "reason": None},
                },
            }
        ),
        "last-run.json": json.dumps(
            {
                "status": "warn",
                "as_of": "2026-12-12T09:00:00+09:00",
                "errors": [{"stage": "mail", "code": "com_timeout"}],
                "counts": {"act": 2},
                "ai": {"fallback_reasons": ["timeout"]},
            }
        ),
    }


class LogSweepTest(unittest.TestCase):
    def test_cpu_samples_keep_the_last_session_and_missing_worker_times(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_dir(root)
            self.assertIsNone(build_digest(root)["signals"]["cpu"]["server_cpu_ms"])
            (root / "events.jsonl").write_text("".join(
                _line({"event": "cpu_sample", "session": session,
                       "elapsed_ms": 60000, "server_cpu_ms": cpu})
                for session, cpu in (("a", 60000), ("b", 730), ("b", 0))
            ), encoding="utf-8")
            (root / "outlook-diagnostics.jsonl").write_text(
                _line({"event": "collect", "worker_cpu_ms": 60}), encoding="utf-8")
            cpu = build_digest(root)["signals"]["cpu"]
            self.assertEqual(cpu["samples"], 2)
            self.assertEqual(cpu["elapsed_ms"], 120000)
            self.assertEqual(cpu["server_cpu_ms"], 730)
            self.assertEqual(cpu["last_worker_cpu_ms"],
                             {"collect": 60, "calendar": None, "archive_collect": None})

    def _write_dir(self, root: Path) -> None:
        for name, text in _fixture().items():
            (root / name).write_text(text, encoding="utf-8")

    def test_digest_reads_signals_and_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_dir(root)
            digest = build_digest(root)
        self.assertEqual(digest["source"]["manifest_version"], "0.1.78")
        update = digest["signals"]["update"]
        self.assertEqual(update["installer"]["result"], "ok")
        self.assertTrue(update["apply"]["last_ok"])
        self.assertEqual(update["notice"], {"prompted": 1, "snoozed": 1})
        settings = digest["signals"]["settings"]
        self.assertTrue(settings["first_run_opened"])
        self.assertEqual(settings["last_save"]["folder_mode"], "selected")
        mail = digest["signals"]["mail"]
        self.assertEqual(mail["collect"]["next_offset"], 2)
        self.assertTrue(mail["collect"]["partial"])
        self.assertEqual(mail["time_capped"], 1)
        archive = digest["signals"]["archive"]
        self.assertEqual(archive["done_runs"], 1)
        self.assertEqual(archive["last"]["cycle"], 1)
        threads = digest["signals"]["threads"]
        self.assertEqual(threads["hidden"]["reason_codes"], {"peer": 2})
        self.assertEqual(threads["last_collect_error"]["code"], "com_timeout")
        self.assertEqual(digest["signals"]["runtime"]["client_error_count"], 1)
        lifecycle = digest["signals"]["lifecycle"]
        self.assertEqual(lifecycle["exits"], 1)
        self.assertEqual(lifecycle["clean_runs"], 1)
        self.assertEqual(lifecycle["leftover_runs"], 0)
        self.assertEqual(lifecycle["orphan_replaced_runs"], 0)
        self.assertTrue(lifecycle["last"]["cleanup_ok"])
        self.assertFalse(lifecycle["last"]["instance_present"])
        self.assertFalse(lifecycle["last"]["instance_lock_present"])
        actions = {(item["issue"], item["action"]) for item in digest["candidates"]}
        self.assertIn(("120", "close-candidate"), actions)
        self.assertIn(("153", "close-candidate"), actions)
        self.assertIn(("111", "close-candidate"), actions)
        self.assertIn(("110", "close-candidate"), actions)
        self.assertIn(("123", "verify"), actions)
        self.assertIn(("126", "verify"), actions)
        self.assertIn(("103", "verify"), actions)
        self.assertIn(("75", "verify"), actions)
        self.assertIn(("new", "new-issue-candidate"), actions)
        self.assertNotIn("collect-error", {item["issue"] for item in digest["candidates"]})

    def test_lifecycle_leftover_marks_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "lifecycle-history.jsonl").write_text(
                _line({
                    "ts": "2026-12-12T09:05:00+09:00", "event": "launcher_exit",
                    "result": "leftover", "reason": "stop_failed", "cleanup_ok": False,
                    "child_exited": False, "orphan_replaced": False,
                    "instance_present": True, "instance_lock_present": True,
                    "shutdown_request_present": False, "launcher_lock_present": False,
                }),
                encoding="utf-8",
            )
            digest = build_digest(root)
        lifecycle = digest["signals"]["lifecycle"]
        self.assertEqual(lifecycle["exits"], 1)
        self.assertEqual(lifecycle["clean_runs"], 0)
        self.assertEqual(lifecycle["leftover_runs"], 1)
        self.assertFalse(lifecycle["last"]["cleanup_ok"])
        self.assertTrue(lifecycle["last"]["instance_present"])
        self.assertIn(("153", "verify"),
                      {(item["issue"], item["action"]) for item in digest["candidates"]})

    def test_update_distinguishes_launch_from_version_response(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_dir(root)
            path = root / "lifecycle-history.jsonl"
            for version, time, result, expected in (
                (None, "09:00:03", "started", "launch_only"),
                ("0.1.77", "09:00:03", "started", "unknown"),
                ("0.1.78", "08:30:00", "started", "unknown"),
                ("0.1.78", "09:00:06", "started", "unknown"),
                ("0.1.78", "09:00:03", "fail", "failed"),
                ("0.1.78", "09:00:03", "started", "responding"),
            ):
                with self.subTest(version=version, time=time, result=result):
                    start = {"ts": f"2026-12-12T{time}+09:00", "event": "start",
                             "result": result, "to_version": version, "waited_ms": 0}
                    window = {"ts": "2026-12-12T09:01:00+09:00", "event": "window",
                              "result": "opened", "to_version": "0.1.78"}
                    path.write_text(_line(start) + _line(window), encoding="utf-8")
                    digest = build_digest(root)
                    self.assertEqual(digest["signals"]["update"]["restart"], expected)
                    self.assertEqual([r["action"] for r in digest["candidates"] if r["issue"] == "120"],
                                     ["close-candidate" if expected == "responding" else "verify"])
            path.unlink()
            self.assertEqual(build_digest(root)["signals"]["update"]["restart"], "unknown")

    def test_digest_does_not_carry_real_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_dir(root)
            digest = build_digest(root)
        text = json.dumps(digest, ensure_ascii=False)
        for value in (
            "秘密の件名",
            "person@example.invalid",
            "/home/secret",
            "秘密の例外",
            "秘密の詳細",
            "顧客名",
        ):
            self.assertNotIn(value, text)
        self.assertEqual(
            set(digest["signals"]["threads"]["last_collect_error"]),
            {"code", "timeout_seconds", "stage", "scanned", "elapsed_ms"},
        )

    def test_zip_input_uses_known_files_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_dir(root)
            path = root / "logs.zip"
            with zipfile.ZipFile(path, "w") as zf:
                for name, text in _fixture().items():
                    zf.writestr("situation-board-logs/" + name, text)
                zf.writestr("../unknown.txt", "秘密")
            digest = build_digest(path)
        self.assertEqual(digest["source"]["kind"], "zip")
        self.assertEqual(digest["source"]["name"], "logs.zip")
        self.assertIn("events.jsonl", digest["source"]["files"])
        self.assertEqual(digest["signals"]["update"]["installer"]["to_version"], "0.1.78")

    def test_bad_lines_and_missing_files_do_not_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "events.jsonl").write_text(
                _line({"event": "update_check", "ok": True}) + "{broken\n", encoding="utf-8"
            )
            digest = build_digest(root)
        self.assertTrue(digest["signals"]["update"]["check"]["ok"])
        self.assertTrue(any("bad_lines:events.jsonl" in note for note in digest["notes"]))
        self.assertEqual(digest["candidates"], [])

    def test_missing_source_files_are_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            digest = build_digest(Path(tmp))
        self.assertEqual(digest["source"]["files"], [])
        self.assertEqual(digest["candidates"], [])


if __name__ == "__main__":
    unittest.main()
