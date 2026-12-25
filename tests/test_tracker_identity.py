from __future__ import annotations

import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from situation_board import config as config_module
from situation_board import settings, tracker_identity

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "config" / "config.example.json"


class _RedmineHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 - BaseHTTPRequestHandler
        server = self.server
        server.seen_path = self.path
        server.seen_key = self.headers.get("X-Redmine-API-Key")
        if getattr(server, "redirect", False):
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1/other")
            self.end_headers()
            return
        if self.path != "/users/current.json":
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps({"user": {"id": 7, "login": "my-login"}}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):  # noqa: A002
        return


class TrackerIdentityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = config_module.load_config(EXAMPLE, root=ROOT)
        self.config["_meta"]["user_config_path"] = str(self.root / "site" / "config.json")
        self.config["_meta"]["root"] = str(self.root)
        self.config["sources"]["redmine"]["base_url"] = "https://redmine.example.invalid"
        self.config["sources"]["redmine"]["api_key"] = ""
        self.config["sources"]["redmine"]["api_key_env"] = "REDMINE_API_KEY"
        self.config["identity"]["me_emails"] = ["me@example.invalid"]
        self.config["identity"]["tracker_accounts"] = {
            "redmine": [],
            "gitlab": [],
            "github": [],
        }

    def tearDown(self):
        self.tmp.cleanup()

    def test_accounts_fall_back_to_email_local_part(self):
        accounts = tracker_identity.tracker_accounts(self.config)
        self.assertEqual(accounts["redmine"], ["me"])

    def test_explicit_account_wins_over_email_candidate(self):
        self.config["identity"]["tracker_accounts"]["redmine"] = ["saved-login"]
        accounts = tracker_identity.tracker_accounts(self.config)
        self.assertEqual(accounts["redmine"], ["saved-login"])

    def test_not_configured_without_api_key(self):
        self.assertFalse(tracker_identity.redmine_configured(self.config))
        with self.assertRaises(tracker_identity.TrackerIdentityError) as ctx:
            tracker_identity.fetch_redmine_username(self.config)
        self.assertEqual(ctx.exception.code, "not_configured")

    def _serve(self, *, redirect: bool = False):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _RedmineHandler)
        server.redirect = redirect
        server.seen_path = None
        server.seen_key = None
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        port = server.server_address[1]
        self.config["sources"]["redmine"]["base_url"] = f"http://127.0.0.1:{port}"
        self.config["sources"]["redmine"]["api_key"] = "test-key"
        return server

    def test_fetch_reads_login_and_sends_api_key(self):
        server = self._serve()
        login = tracker_identity.fetch_redmine_username(self.config, timeout=2)
        self.assertEqual(login, "my-login")
        self.assertEqual(server.seen_path, "/users/current.json")
        self.assertEqual(server.seen_key, "test-key")

    def test_fetch_does_not_follow_redirect(self):
        self._serve(redirect=True)
        with self.assertRaises(tracker_identity.TrackerIdentityError) as ctx:
            tracker_identity.fetch_redmine_username(self.config, timeout=2)
        self.assertEqual(ctx.exception.code, "redirect")

    def test_ensure_persists_login_without_putting_it_in_logs(self):
        self._serve()
        login = tracker_identity.ensure_redmine_identity(self.config, timeout=2)
        self.assertEqual(login, "my-login")
        self.assertEqual(
            self.config["identity"]["tracker_accounts"]["redmine"], ["my-login"]
        )
        saved = json.loads(
            Path(self.config["_meta"]["user_config_path"]).read_text(encoding="utf-8")
        )
        self.assertEqual(
            saved["identity"]["tracker_accounts"]["redmine"], ["my-login"]
        )

    def test_ensure_does_not_override_saved_value(self):
        self._serve()
        self.config["identity"]["tracker_accounts"]["redmine"] = ["saved-login"]
        login = tracker_identity.ensure_redmine_identity(self.config, timeout=2)
        self.assertEqual(login, "saved-login")
        self.assertEqual(
            self.config["identity"]["tracker_accounts"]["redmine"], ["saved-login"]
        )

    def test_ensure_returns_none_when_fetch_fails(self):
        # 接続できないポートでも起動を止めない。
        self.config["sources"]["redmine"]["base_url"] = "http://127.0.0.1:1"
        self.config["sources"]["redmine"]["api_key"] = "test-key"
        self.assertIsNone(tracker_identity.ensure_redmine_identity(self.config, timeout=0.2))
        self.assertEqual(self.config["identity"]["tracker_accounts"]["redmine"], [])

    def test_settings_view_includes_tracker_accounts_default(self):
        view = settings.settings_view(self.config)
        self.assertEqual(view["identity"]["tracker_accounts"]["redmine"], ["me"])

    def test_validate_identity_accepts_and_rejects_tracker_accounts(self):
        payload = {
            group: {"addresses": [], "names": [], "match_mode": "domain"}
            for group in ("internal", "customer", "partner")
        }
        payload["me"] = {"addresses": ["me@example.invalid"], "names": ["自分"]}
        payload["team"] = {"addresses": [], "names": []}
        payload["tracker_accounts"] = {"redmine": [" my-login "], "gitlab": [], "github": []}
        result = settings.validate_identity(payload)
        self.assertEqual(result["tracker_accounts"]["redmine"], ["my-login"])
        payload["tracker_accounts"] = {"redmine": ["bad value"], "gitlab": [], "github": []}
        with self.assertRaisesRegex(ValueError, "identity_tracker_value"):
            settings.validate_identity(payload)
        payload["tracker_accounts"] = {"redmine": [str(i) for i in range(11)], "gitlab": [], "github": []}
        with self.assertRaisesRegex(ValueError, "identity_tracker_limit"):
            settings.validate_identity(payload)


if __name__ == "__main__":
    unittest.main()
