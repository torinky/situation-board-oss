"""MCP の最小クライアントのテスト。

偽の stdio サーバを立て、initialize と tools/list の往復だけを見る。
実機の MCP サーバや認証情報は使わない。
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import mcp_client  # noqa: E402

FAKE_SERVER = textwrap.dedent(
    """
    import json
    import sys

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        method = msg.get("method")
        if method == "initialize":
            print(json.dumps({
                "jsonrpc": "2.0",
                "id": msg.get("id"),
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "serverInfo": {"name": "fake", "version": "0.0.1"},
                },
            }), flush=True)
        elif method == "tools/list":
            print(json.dumps({
                "jsonrpc": "2.0",
                "id": msg.get("id"),
                "result": {"tools": [{"name": "ping"}, {"name": "echo"}]},
            }), flush=True)
    """
)


class ProbeTest(unittest.TestCase):
    def test_fake_server_lists_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "fake_mcp.py"
            script.write_text(FAKE_SERVER, encoding="utf-8")
            result = mcp_client.probe_server(
                "fake",
                {"command": sys.executable, "args": [str(script)]},
                timeout=4.0,
            )
        self.assertEqual(result["status"], "go")
        self.assertEqual(result["tools"], 2)
        self.assertEqual(result["tool_names"], ["ping", "echo"])
        self.assertEqual(result["server"], "fake")

    def test_missing_command_is_nogo(self):
        result = mcp_client.probe_server(
            "missing",
            {"command": str(Path(tempfile.gettempdir()) / "does-not-exist-sb")},
            timeout=2.0,
        )
        self.assertEqual(result["status"], "nogo")
        self.assertEqual(result["error"], "command_not_found")

    def test_http_transport_is_skipped(self):
        result = mcp_client.probe_server("web", {"type": "sse", "url": "https://example.invalid"})
        self.assertEqual(result["status"], "skip")
        self.assertEqual(result["error"], "not_stdio")


class ConfigTest(unittest.TestCase):
    def test_finds_vscode_user_mcp_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            user_dir = Path(tmp) / "Code" / "User"
            user_dir.mkdir(parents=True)
            path = user_dir / "mcp.json"
            path.write_text(
                json.dumps({"servers": {"outlook": {"command": "python", "args": ["x.py"]}}}),
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"APPDATA": tmp}):
                found, servers = mcp_client.load_mcp_servers({"environment": {}})
        self.assertEqual(found, path)
        self.assertIn("outlook", servers)

    def test_loads_mcp_servers_from_configured_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mcp.json"
            path.write_text(
                json.dumps({"mcpServers": {"fake": {"command": "python", "args": ["x.py"]}}}),
                encoding="utf-8",
            )
            config = {"environment": {"mcp_config": str(path)}}
            found, servers = mcp_client.load_mcp_servers(config)
        self.assertEqual(found, path)
        self.assertIn("fake", servers)
        self.assertEqual(servers["fake"]["command"], "python")


if __name__ == "__main__":
    unittest.main()
