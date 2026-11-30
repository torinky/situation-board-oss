"""Windows のビルド入口の静的な検査。"""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WindowsBuildEntryTest(unittest.TestCase):
    def test_build_ps1_is_utf8_bom_with_reference_style_contract(self):
        path = ROOT / "scripts" / "build.ps1"
        data = path.read_bytes()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"), "build.ps1 は UTF-8 BOM 付きにする")
        text = data.decode("utf-8-sig")
        self.assertIn("#Requires -Version 5.1", text)
        for name in (
            "ClientSetupZip",
            "SourceDir",
            "PythonExe",
            "OutDir",
            "StageDir",
            "SkipPrecheck",
            "PackageProfile",
        ):
            self.assertIn(name, text)
        self.assertIn("build_runtime.py", text)
        self.assertIn("package.py", text)
        self.assertIn("latest.json", text)
        self.assertIn("Get-FileHash", text)
        self.assertIn("EDGEAI_HOME", text)
        self.assertIn("pack-distribute-", text)
        self.assertIn('[string]$PackageProfile = "standalone"', text)

    def test_build_cmd_is_ascii_crlf_and_calls_build_ps1(self):
        path = ROOT / "scripts" / "build.cmd"
        data = path.read_bytes()
        self.assertFalse(data.startswith(b"\xef\xbb\xbf"), "build.cmd に BOM を付けない")
        self.assertTrue(all(byte < 128 for byte in data), "build.cmd は ASCII だけにする")
        self.assertIn(b"\r\n", data)
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""), "build.cmd は CRLF にする")
        text = data.decode("ascii")
        self.assertIn("build.ps1", text)
        self.assertIn("-ExecutionPolicy Bypass", text)

    def test_build_scripts_are_not_in_the_app_payload(self):
        package = (ROOT / "scripts" / "package.py").read_text(encoding="utf-8")
        self.assertNotIn('"build.ps1"', package)
        self.assertNotIn('"build.cmd"', package)


if __name__ == "__main__":
    unittest.main()
