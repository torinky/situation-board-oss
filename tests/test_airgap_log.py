import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from situation_board import airgap_log
from situation_board.logging_util import bundle_logs, close_logs


def _config(root: Path) -> dict:
    return {
        "app": {"data_dir": str(root / "data")},
        "logging": {"dir": str(root / "logs")},
        "_meta": {"config_path": str(root / "site" / "config.json")},
    }


class AirgapLogTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = _config(self.root)
        (self.root / "site").mkdir(parents=True)
        (self.root / "runtime.json").write_text(
            json.dumps({"profile": "standalone", "source": "bundled", "python_mode": "copied"}),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        close_logs()
        self.tmp.cleanup()

    def test_record_writes_history_and_latest(self) -> None:
        entry = airgap_log.record(
            self.config,
            "airgap.window",
            "ok",
            details={"mode": "app", "browser": "edge", "reused_process": False},
            duration_ms=12,
        )
        self.assertIsNotNone(entry)
        self.assertEqual(entry["event"], "airgap.window")
        self.assertEqual(entry["app_version"], entry["app_version"])
        history = (self.root / "logs" / "airgap-history.jsonl").read_text(encoding="utf-8")
        self.assertIn("airgap.window", history)
        latest = json.loads((self.root / "logs" / "airgap-latest.json").read_text(encoding="utf-8"))
        self.assertEqual(latest["schema"], 1)
        self.assertEqual(latest["last_window"]["details"]["mode"], "app")
        self.assertTrue(latest["checks"]["window_ok"])
        self.assertIsNone(latest["checks"]["mail_ok"])

    def test_checks_distinguish_not_tested_failed_and_ok(self) -> None:
        airgap_log.record(self.config, "airgap.mail", "skip", reason="cache_used")
        latest = json.loads((self.root / "logs" / "airgap-latest.json").read_text(encoding="utf-8"))
        self.assertIsNone(latest["checks"]["mail_ok"])
        airgap_log.record(self.config, "airgap.mail", "fail", reason="outlook_not_running")
        latest = json.loads((self.root / "logs" / "airgap-latest.json").read_text(encoding="utf-8"))
        self.assertFalse(latest["checks"]["mail_ok"])
        airgap_log.record(self.config, "airgap.ai", "ok", details={"enabled": False})
        latest = json.loads((self.root / "logs" / "airgap-latest.json").read_text(encoding="utf-8"))
        self.assertTrue(latest["checks"]["ai_ok"])

    def test_details_drop_content_and_paths(self) -> None:
        airgap_log.record(
            self.config,
            "airgap.mail",
            "ok",
            details={
                "source": "outlook",
                "item_count": 3,
                "path": "C:\\secret\\mail",
                "email": "person@example.invalid",
                "subject": "秘密",
                "body": "本文",
                "token": "secret",
                "as_of": "2026-12-02T09:00:00+09:00",
            },
        )
        latest = json.loads((self.root / "logs" / "airgap-latest.json").read_text(encoding="utf-8"))
        details = latest["last_mail"]["details"]
        self.assertEqual(details["source"], "outlook")
        self.assertEqual(details["item_count"], 3)
        for key in ("path", "email", "subject", "body", "token"):
            self.assertNotIn(key, details)
        text = (self.root / "logs" / "airgap-latest.json").read_text(encoding="utf-8")
        self.assertNotIn("C:\\\\secret", text)
        self.assertNotIn("person@example.invalid", text)
        self.assertNotIn("秘密", text)
        self.assertNotIn("本文", text)

    def test_write_failure_does_not_raise(self) -> None:
        with mock.patch.object(airgap_log, "_append_jsonl", side_effect=OSError("disk")):
            self.assertIsNone(
                airgap_log.record(self.config, "airgap.startup", "ok", details={"port": 8765})
            )

    def test_environment_uses_runtime_record(self) -> None:
        env = airgap_log.environment(self.config)
        self.assertEqual(env["profile"], "standalone")
        self.assertEqual(env["runtime"], "embedded")
        self.assertEqual(env["python_mode"], "copied")
        self.assertIn(env["os"]["arch"], {"32", "64"})
        self.assertNotIn("path", env)

    def test_setup_round_trip(self) -> None:
        path = airgap_log.write_setup(
            self.root,
            {
                "event": "airgap.setup",
                "result": "ok",
                "mode": "first_install",
                "from_version": None,
                "to_version": "0.1.50",
                "path": "C:\\secret",
            },
        )
        self.assertEqual(path, self.root / "logs" / "airgap-setup.json")
        value = airgap_log.read_setup(self.root)
        self.assertEqual(value["event"], "airgap.setup")
        self.assertEqual(value["mode"], "first_install")
        self.assertNotIn("path", value)

    def test_bundle_includes_airgap_files(self) -> None:
        (self.root / "logs").mkdir(parents=True, exist_ok=True)
        for name in (
            "airgap-setup.json",
            "airgap-latest.json",
            "airgap-history.jsonl",
            "lifecycle-history.jsonl",
        ):
            (self.root / "logs" / name).write_text('{"schema": 1}\n', encoding="utf-8")
        info = bundle_logs(self.config)
        with zipfile.ZipFile(info["path"]) as zf:
            names = set(zf.namelist())
        self.assertIn("airgap-setup.json", names)
        self.assertIn("airgap-latest.json", names)
        self.assertIn("airgap-history.jsonl", names)
        self.assertIn("lifecycle-history.jsonl", names)
        with zipfile.ZipFile(info["path"]) as zf:
            readme = zf.read("README.txt").decode("utf-8")
        self.assertIn("airgap-latest.json", readme)
        self.assertIn("lifecycle-history.jsonl", readme)
        self.assertIn("後始末", readme)


if __name__ == "__main__":
    unittest.main()
