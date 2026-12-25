from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("check_harness", ROOT / "scripts" / "check_harness.py")
assert SPEC is not None and SPEC.loader is not None
harness = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(harness)


class HarnessCheckTest(unittest.TestCase):
    def test_task_baseline_cannot_approve_missing_steps_or_relabel_the_primary_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            path = root / "tests/task-parity.json"
            for kind, label in (("見出し", "仕事の詳細"), ("主操作", "変更"),
                                ("モックのみ", "関連案件に戻る"), ("本体のみ", "この内容で投稿する"),
                                ("無効", "投稿内容を確認する"), ("モックのみ", "このチケットに結び付ける")):
                with self.subTest(kind=kind, label=label):
                    path.write_text(json.dumps({"画面": {kind: [label]}}), encoding="utf-8")
                    errors = []
                    harness.check_task_parity(root, errors)
                    self.assertEqual(len(errors), 1)
            path.write_text("{}", encoding="utf-8")
            errors = []
            harness.check_task_parity(root, errors)
            self.assertFalse(errors)

    def test_repository_is_consistent(self):
        errors, warnings = harness.check_repository(ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_shell_ask_must_come_before_allow(self):
        base = [
            {"action": "external_directory", "resource": "*", "effect": "ask"},
            {"action": "read", "resource": "site/**", "effect": "deny"},
            {"action": "read", "resource": "data/**", "effect": "deny"},
            {"action": "read", "resource": "logs/**", "effect": "deny"},
        ]
        for name in ("site", "data", "logs", "backups", "releases", "update", ".git"):
            base.append({"action": "edit", "resource": f"{name}/**", "effect": "deny"})
        allow = {"action": "shell", "resource": "python -m unittest *", "effect": "allow"}
        errors: list[str] = []
        harness.check_permissions({"permissions": base + [
            {"action": "shell", "resource": "*", "effect": "ask"},
            allow,
        ]}, errors)
        self.assertEqual(errors, [])
        errors = []
        harness.check_permissions({"permissions": base + [
            allow,
            {"action": "shell", "resource": "*", "effect": "ask"},
        ]}, errors)
        self.assertTrue(any("後ろ" in item for item in errors))

    def test_mcp_parity_compares_command_and_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".opencode").mkdir()
            (root / ".claude").mkdir()
            (root / ".opencode" / "opencode.json").write_text(json.dumps({
                "mcp": {"servers": {
                    "playwright": {"type": "local", "command": ["npx", "-y", "pkg@1.0.0"]},
                    "context7": {"type": "remote", "url": "https://example.invalid/mcp"},
                }},
            }), encoding="utf-8")
            (root / ".mcp.json").write_text(json.dumps({
                "mcpServers": {
                    "playwright": {"type": "stdio", "command": "npx", "args": ["-y", "pkg@1.0.0"]},
                    "context7": {"type": "http", "url": "https://example.invalid/mcp"},
                },
            }), encoding="utf-8")
            (root / ".claude" / "settings.json").write_text(json.dumps({
                "enabledMcpjsonServers": ["playwright", "context7"],
            }), encoding="utf-8")
            errors: list[str] = []
            harness.check_mcp(root, errors)
            self.assertEqual(errors, [])
            (root / ".mcp.json").write_text(json.dumps({
                "mcpServers": {
                    "playwright": {"command": "npx", "args": ["-y", "pkg@2.0.0"]},
                    "context7": {"url": "https://example.invalid/mcp"},
                },
            }), encoding="utf-8")
            errors = []
            harness.check_mcp(root, errors)
            self.assertTrue(any("起動コマンド" in item for item in errors))

    def test_skill_folder_hash_matches_v2_vector(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "SKILL.md").write_bytes(b"# hi\n")
            self.assertEqual(
                harness.skill_folder_hash(folder),
                "93c36952d8843b33e68ae970ebabcc03e1687c9bb0dd1ecaf357060318952f55",
            )

    def test_frontmatter_requires_name_and_description(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "SKILL.md"
            path.write_text("---\nname: sample\ndescription: test\n---\n\n本文\n", encoding="utf-8")
            meta, body = harness._frontmatter(path)
            self.assertEqual(meta["name"], "sample")
            self.assertEqual(meta["description"], "test")
            self.assertIn("本文", body)


if __name__ == "__main__":
    unittest.main()
