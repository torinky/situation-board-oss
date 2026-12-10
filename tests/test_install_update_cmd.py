"""生成する update.cmd が更新の失敗を終了コードで返すこと。"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("sb_install_update_cmd", ROOT / "packaging" / "install.py")
assert SPEC is not None and SPEC.loader is not None
install = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(install)

UPDATE_LINE = '"%PY%" "%SB_HOME%\\tools\\update.py" --home "%SB_HOME%" %*'


class UpdateCmdTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="sb-update-cmd-")
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self) -> str:
        install.write_update(self.home, {"source": "client-setup"})
        return (self.home / "update.cmd").read_text(encoding="ascii")

    def test_pause_is_guarded_and_last_line_returns_code(self):
        text = self.write()
        lines = text.splitlines()
        self.assertIn('set "SB_RC=%ERRORLEVEL%"', lines)
        self.assertIn('if defined SB_NO_PAUSE exit /b %SB_RC%', lines)
        self.assertEqual(lines[-1], "exit /b %SB_RC%")
        guard = lines.index('if defined SB_NO_PAUSE exit /b %SB_RC%')
        self.assertIn("pause", lines)
        self.assertLess(guard, lines.index("pause"))

    @unittest.skipUnless(sys.platform == "win32", "cmd.exe が必要")
    def test_failure_exit_code_is_not_masked(self):
        text = self.write()
        self.assertIn(UPDATE_LINE, text)
        # update.py の代わりに即座に 7 で終わるコマンドを使い、
        # 後続の pause が終了コードを握りつぶさないことを見る。
        text = text.replace(UPDATE_LINE, "cmd /d /c exit 7")
        (self.home / "update.cmd").write_text(text, encoding="ascii", newline="")
        env = os.environ.copy()
        env["SB_NO_PAUSE"] = "1"
        proc = subprocess.run(
            ["cmd.exe", "/d", "/c", str(self.home / "update.cmd")],
            cwd=self.home,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=60,
        )
        self.assertEqual(proc.returncode, 7, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
