"""表示データの組み立てと保存のテスト。"""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import change_baseline, mail_cache, sources  # noqa: E402
from situation_board.build import build_view, load_view, write_view  # noqa: E402
from situation_board.config import load_config  # noqa: E402
from situation_board.models import MailLoadResult, MailMessage  # noqa: E402


class BuildViewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.config["sources"]["outlook"]["mode"] = "dummy"
        # 表示データのテストではホストの AI 接続先を呼ばない。
        self.config["ai"]["enabled"] = False

    def tearDown(self):
        self.tmp.cleanup()

    def test_dummy_mail_source_audit_is_null(self):
        view = build_view(self.config, force_dummy=True, skip_ai=True, summaries=False)
        self.assertGreaterEqual(view["meta"]["metrics"]["stages"]["thread_cpu_ms"], 0)
        self.assertNotIn("load_wait", view["meta"]["metrics"]["stages"])
        self.assertIsNone(view["sources"][0]["audit"])
        for source in view["sources"][1:]:
            self.assertNotIn("audit", source)

    def test_startup_fallback_notice_is_cause_only(self):
        view = build_view(self.config, force_dummy=True, skip_ai=True, summaries=False)
        for key in ("brief", "weekly"):
            panel = view[key]
            self.assertEqual(panel["status"], "fallback")
            self.assertEqual(
                panel["notice"],
                "起動時は AI を使いません。更新すると AI の要約に切り替わります。",
            )
            self.assertEqual(panel["unknowns"], [])

    def test_previous_summary_is_marked_stale(self):
        first = build_view(self.config, force_dummy=True, skip_ai=True, summaries=False)
        previous = copy.deepcopy(first)
        for key in ("brief", "weekly"):
            previous[key]["status"] = "ok"
            previous[key]["notice"] = None
            previous[key]["headline"] = previous[key].get("headline") or "前回の要約"
            previous[key]["unknowns"] = []
        view = build_view(
            self.config,
            force_dummy=True,
            skip_ai=True,
            previous_view=previous,
        )
        for key in ("brief", "weekly"):
            self.assertEqual(view[key]["status"], "stale")
            self.assertIsNone(view[key]["notice"])

    def test_mail_audit_reaches_sources(self):
        audit = {"window_days": 7, "folders": [], "totals": {"kept": 0}}
        result = MailLoadResult(
            messages=[],
            as_of="2026-11-20T12:00:00+09:00",
            period_start=None,
            period_end=None,
            audit=audit,
        )
        with mock.patch("situation_board.build.load_mail", return_value=result):
            view = build_view(self.config, skip_ai=True, summaries=False)
        self.assertEqual(view["sources"][0]["audit"], audit)
        for source in view["sources"][1:]:
            self.assertNotIn("audit", source)

    def test_dummy_view_has_schema_and_panels(self):
        view = build_view(self.config, force_dummy=True)
        self.assertEqual(view["schema_version"], 20)
        self.assertEqual(view["meta"]["source"], "dummy")
        self.assertEqual(view["counts"]["threads"], 30)
        self.assertTrue(view["threads"])
        self.assertTrue(view["brief"]["bullets"])
        self.assertTrue(view["weekly"]["bullets"])
        for panel in (view["brief"], view["weekly"]):
            self.assertIsInstance(panel["activity"], list)
            self.assertIsInstance(panel["report"], list)
            self.assertIsInstance(panel["insights"], list)
            self.assertEqual(set(panel["overview"]), {"activity", "report", "insights", "work"})
            self.assertEqual(set(panel["overview"]["work"]), {"done", "received", "doing", "blocked"})
            for note in panel["activity"]:
                self.assertIn(note["importance"], {"high", "mid", "low"})
            for bullet in panel["bullets"]:
                self.assertIn(bullet["importance"], {"high", "mid", "low"})
        self.assertIn("organized", view["meta"])
        self.assertEqual(view["meta"]["organized"]["total"], 30)
        self.assertEqual(view["meta"]["organized"]["days"], 30)
        self.assertGreaterEqual(view["meta"]["organized"]["remaining"], 0)
        self.assertEqual(view["meta"]["display"]["days"], 7)
        self.assertEqual(view["meta"]["display"]["summaries_days"], 7)
        self.assertIn(7, view["meta"]["display"]["range_options"])
        self.assertEqual(len(view["splits"]), 3)
        self.assertEqual([s["name"] for s in view["sources"]], ["mail", "ai", "embed", "ticket"])
        self.assertEqual(view["sources"][0]["status"], "go")
        for thread in view["threads"]:
            self.assertIn(thread["category"], {"act", "wait", "read", "unknown"})
            self.assertIsInstance(thread["tags"], list)
            self.assertIsInstance(thread["ticket_refs"], list)
            self.assertIsInstance(thread["answered_by_reply"], bool)
            self.assertIn(thread["answer_source"], {None, "rule", "rule+ai", "ai"})
            self.assertIn(thread["closed_by_reply"], {True, False})
            self.assertIsInstance(thread["last_to"], list)
            self.assertIsInstance(thread["last_cc"], list)
            self.assertIsInstance(thread["last_to_emails"], list)
            self.assertIsInstance(thread["last_cc_emails"], list)
            self.assertEqual(len(thread["last_to"]), len(thread["last_to_emails"]))
            self.assertIn("latest_received_at", thread)
            self.assertIn("latest_received_from", thread)
            self.assertIn("latest_received_excerpt", thread)

    def test_new_and_updated_are_compared_with_change_baseline(self):
        first = build_view(self.config, force_dummy=True, skip_ai=True)
        self.assertGreater(first["counts"]["new"], 0)
        self.assertEqual(first["counts"]["updated"], 0)

        baseline = change_baseline.from_view(first)
        same = build_view(
            self.config,
            force_dummy=True,
            skip_ai=True,
            change_baseline=baseline,
        )
        self.assertEqual(same["counts"]["new"], 0)
        self.assertEqual(same["counts"]["updated"], 0)

        # 前回のビューを渡しても、新着の基準には使わない。
        # AI 要約の維持だけに使う。
        still_new = build_view(
            self.config,
            force_dummy=True,
            skip_ai=True,
            previous_view=first,
        )
        self.assertGreater(still_new["counts"]["new"], 0)

        chosen = first["threads"][0]
        missing = copy.deepcopy(baseline)
        missing["threads"] = [t for t in missing["threads"] if t["id"] != chosen["id"]]
        newer = build_view(
            self.config,
            force_dummy=True,
            skip_ai=True,
            change_baseline=missing,
        )
        found = next(t for t in newer["threads"] if t["id"] == chosen["id"])
        self.assertTrue(found["new"])
        self.assertFalse(found["updated"])

        older = copy.deepcopy(baseline)
        for thread in older["threads"]:
            if thread["id"] == chosen["id"]:
                thread["last_at"] = "2000-01-01T00:00:00+09:00"
                thread["message_count"] = max(0, int(thread["message_count"]) - 1)
        updated = build_view(
            self.config,
            force_dummy=True,
            skip_ai=True,
            change_baseline=older,
        )
        found = next(t for t in updated["threads"] if t["id"] == chosen["id"])
        self.assertFalse(found["new"])
        self.assertTrue(found["updated"])

    def test_change_baseline_saves_only_id_and_times(self):
        view = build_view(self.config, force_dummy=True, skip_ai=True)
        baseline = change_baseline.from_view(view)
        self.assertIsNotNone(baseline)
        path = change_baseline.save(self.config, baseline)
        self.assertTrue(path.is_file())

        loaded = change_baseline.load(self.config)
        self.assertEqual(loaded["version"], change_baseline.BASELINE_VERSION)
        self.assertEqual(len(loaded["threads"]), len(view["threads"]))
        for item in loaded["threads"]:
            self.assertEqual(set(item), {"id", "last_at", "message_count"})

    def test_startup_keeps_previous_ai_summary(self):
        previous = build_view(self.config, force_dummy=True)
        previous["brief"] = {
            "status": "ok", "headline": "前回のAI要約", "bullets": [],
            "activity": [], "report": [], "insights": [],
            "overview": {"activity": None, "report": None, "insights": None,
                         "work": {"done": None, "received": None, "doing": None, "blocked": None}},
        }
        previous["weekly"] = dict(previous["brief"], headline="前回の週次AI要約")
        previous["meta"]["digest_days"] = 7
        view = build_view(
            self.config,
            force_dummy=True,
            skip_ai=True,
            previous_view=previous,
        )
        self.assertEqual(view["brief"]["headline"], "前回のAI要約")
        self.assertEqual(view["weekly"]["headline"], "前回の週次AI要約")
        self.assertEqual(view["meta"]["digest_days"], 7)

    def test_hidden_thread_does_not_discard_previous_ai_summary(self):
        from situation_board import triage

        first = build_view(self.config, force_dummy=True)
        triage.set_thread_status(self.config, first["threads"][0]["id"], "done")
        previous = build_view(self.config, force_dummy=True)
        previous["brief"] = {
            "status": "ok", "headline": "AIの今日の要約", "bullets": [],
            "activity": [], "report": [], "insights": [],
            "overview": {"activity": None, "report": None, "insights": None,
                         "work": {"done": None, "received": None, "doing": None, "blocked": None}},
        }
        previous["weekly"] = dict(previous["brief"], headline="AIの週次要約")
        view = build_view(
            self.config,
            force_dummy=True,
            skip_ai=True,
            previous_view=previous,
        )
        self.assertGreaterEqual(view["hidden"]["count"], 1)
        self.assertEqual(view["brief"]["headline"], "AIの今日の要約")
        self.assertEqual(view["weekly"]["headline"], "AIの週次要約")

    def test_ai_summary_survives_hidden_case_and_all_ranges(self):
        from situation_board import triage
        from situation_board.view_range import filter_view

        triage.set_status(self.config, "name:A案件", "done", reason="テスト")
        previous = build_view(self.config, force_dummy=True)
        previous["brief"] = {
            "status": "ok", "headline": "AIの今日の要約", "bullets": [],
            "activity": [], "report": [], "insights": [],
            "overview": {"activity": None, "report": None, "insights": None,
                         "work": {"done": None, "received": None, "doing": None, "blocked": None}},
        }
        previous["weekly"] = dict(previous["brief"], headline="AIの週次要約")
        view = build_view(
            self.config,
            force_dummy=True,
            skip_ai=True,
            previous_view=previous,
        )
        self.assertGreaterEqual(view["hidden"]["count"], 1)
        for days in (1, 3, 7, 14, 30):
            out = filter_view(view, days)
            self.assertEqual(out["brief"]["status"], "stale", days)
            self.assertIsNone(out["brief"]["notice"], days)
            self.assertEqual(out["brief"]["headline"], "AIの今日の要約", days)
            self.assertEqual(out["weekly"]["status"], "stale", days)
            self.assertIsNone(out["weekly"]["notice"], days)
            self.assertEqual(out["weekly"]["headline"], "AIの週次要約", days)

    def test_hidden_thread_is_removed_from_previous_splits(self):
        import copy

        from situation_board import triage

        first = build_view(self.config, force_dummy=True)
        target = first["splits"][0]["thread_id"]
        triage.set_thread_status(self.config, target, "done")
        previous = copy.deepcopy(first)
        view = build_view(
            self.config,
            force_dummy=True,
            skip_ai=True,
            previous_view=previous,
        )
        self.assertNotIn(target, [s["thread_id"] for s in view["splits"]])

    def test_write_and_load_roundtrip(self):
        view = build_view(self.config, force_dummy=True)
        path = write_view(self.config, view)
        self.assertTrue(path.is_file())
        loaded = load_view(self.config)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["counts"]["threads"], 30)
        self.assertEqual(loaded["schema_version"], 20)

    def test_missing_view_returns_none(self):
        empty = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        empty["app"]["data_dir"] = str(Path(self.tmp.name) / "empty")
        self.assertIsNone(load_view(empty))

    def test_build_no_write_keeps_existing_view(self):
        import io
        from contextlib import redirect_stdout

        from situation_board.__main__ import main as cli_main
        from situation_board.logging_util import close_logs

        self.config["logging"]["dir"] = str(Path(self.tmp.name) / "logs")
        view_path = Path(self.tmp.name) / "view.json"
        view_path.write_text('{"sentinel": true}\n', encoding="utf-8")
        config_path = Path(self.tmp.name) / "config.json"
        config_path.write_text(json.dumps(self.config), encoding="utf-8")
        fake_view = {
            "counts": {"threads": 0},
            "meta": {"source": "dummy", "classify_mode": "rule"},
        }
        out = io.StringIO()
        try:
            with (
                mock.patch("situation_board.__main__.build_view", return_value=fake_view),
                mock.patch("situation_board.__main__.write_view") as write,
                redirect_stdout(out),
            ):
                code = cli_main(["build", "--dummy", "--no-write", "--config", str(config_path)])
        finally:
            close_logs()
        self.assertEqual(code, 0)
        write.assert_not_called()
        self.assertEqual(view_path.read_text(encoding="utf-8"), '{"sentinel": true}\n')
        self.assertIsNone(json.loads(out.getvalue())["path"])

    def _failed_mail(self) -> MailLoadResult:
        return MailLoadResult(
            messages=[],
            as_of="2026-11-20T12:00:00+09:00",
            period_start=None,
            period_end=None,
            source_status="nogo",
            error_code="com_timeout",
            is_dummy=False,
            detail="Outlook の取得が60秒を超えた",
        )

    def test_archive_defers_until_both_display_workers_finish(self):
        self.config["sources"]["outlook"]["mode"] = "live"
        self.config["sources"]["outlook_calendar"] = {"enabled": True, "mode": "live"}
        self.config["logging"]["dir"] = str(Path(self.tmp.name) / "logs")
        order = []

        def worker(command, **kwargs):
            mode = json.loads(kwargs["input"])["mode"]
            order.append(mode)
            # 予定の失敗時にも保管を再開できることを確かめる。
            response = {"ok": mode != "calendar", "error": "com_timeout", "messages": []}
            kwargs["stdout"].write(json.dumps(response).encode())
            return mock.Mock(returncode=0)

        def probe():
            if not sources._WORKER_LOCK.acquire(blocking=False):
                return False
            sources._WORKER_LOCK.release()
            return True

        def between_workers(*args, **kwargs):
            self.assertFalse(pool.submit(probe).result(timeout=2))
            with self.assertRaises(sources.SourceError) as error:
                pool.submit(sources._run_worker, {"mode": "archive"}).result(timeout=2)
            self.assertEqual(error.exception.code, "busy")
            return []

        with (
            mock.patch.object(sources, "is_windows", return_value=True),
            mock.patch.object(sources.subprocess, "run", side_effect=worker),
            mock.patch.object(mail_cache, "update", side_effect=between_workers),
            ThreadPoolExecutor(max_workers=1) as pool,
        ):
            view = build_view(self.config, skip_ai=True, summaries=False)
            self.assertEqual(order, ["collect", "calendar"])
            pool.submit(sources._run_worker, {"mode": "archive"}).result(timeout=2)
        self.assertEqual(order, ["collect", "calendar", "archive"])
        stages = view["meta"]["metrics"]["stages"]
        for key in ("load_wait", "load_mail", "load_mail_cache", "load_calendar"):
            self.assertGreaterEqual(stages[key], 0)
            self.assertLessEqual(stages[key], stages["load"])

    def test_mail_failure_uses_cached_messages(self):
        saved_at = "2026-11-19T10:00:00+09:00"
        cached = MailMessage(
            id="mail:cached",
            subject="前回のメール",
            sender_name="sender",
            sender_email="sender@example.invalid",
            to=["me@example.invalid"],
            cc=[],
            received_at="2026-11-19T09:00:00+09:00",
            body="本文",
            folder="inbox",
        )
        mail_cache.update(self.config, [cached], as_of=saved_at, days=30)
        with (
            mock.patch("situation_board.build.load_mail", return_value=self._failed_mail()),
            mock.patch.object(mail_cache, "_read", wraps=mail_cache._read) as read,
        ):
            view = build_view(self.config, skip_ai=True, summaries=False)
        read.assert_called_once()
        self.assertEqual(view["meta"]["source"], "outlook")
        self.assertEqual(view["as_of"], saved_at)
        self.assertEqual(view["counts"]["threads"], 1)
        self.assertEqual(view["threads"][0]["subject"], "前回のメール")
        self.assertEqual(view["sources"][0]["status"], "nogo")
        self.assertEqual(view["sources"][0]["error_code"], "com_timeout")
        self.assertEqual(view["sources"][0]["as_of"], saved_at)
        self.assertIn("60秒", view["sources"][0]["detail"])
        self.assertIn("前回の内容", view["meta"]["coverage_note"])

    def test_mail_failure_without_cache_shows_no_demo_mail(self):
        with mock.patch("situation_board.build.load_mail", return_value=self._failed_mail()):
            view = build_view(self.config, skip_ai=True, summaries=False)
        self.assertEqual(view["meta"]["source"], "outlook")
        self.assertIsNone(view["as_of"])
        self.assertEqual(view["counts"]["threads"], 0)
        self.assertEqual(view["threads"], [])
        self.assertIn("メールを取得できませんでした", view["meta"]["coverage_note"])



if __name__ == "__main__":
    unittest.main()
