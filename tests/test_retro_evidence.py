"""振り返りの証拠集めのテスト。"""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "retro_evidence.py"


class RetroEvidenceTests(unittest.TestCase):
    def run_script(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def test_prints_facts_and_version_check(self):
        proc = self.run_script("--since", "HEAD")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("# 振り返りの証拠", proc.stdout)
        self.assertIn("## 版数", proc.stdout)
        self.assertIn("`pyproject.toml`", proc.stdout)
        self.assertIn("一致:", proc.stdout)
        self.assertIn("## 表示契約", proc.stdout)

    def test_rejects_unknown_revision(self):
        proc = self.run_script("--since", "no-such-revision")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("開始点が見つからない", proc.stderr)

    def test_reads_japanese_commit_log(self):
        parent = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", "HEAD~1"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if parent.returncode != 0:
            self.skipTest("HEAD~1 がない")
        proc = self.run_script("--since", "HEAD~1")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("## コミット", proc.stdout)


if __name__ == "__main__":
    unittest.main()
