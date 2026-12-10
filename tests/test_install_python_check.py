"""既存 Python の版を確かめる処理のテスト。"""

from __future__ import annotations

import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

SPEC = importlib.util.spec_from_file_location("sb_install_version", ROOT / "packaging" / "install.py")
assert SPEC is not None and SPEC.loader is not None
install = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(install)

STANDALONE = {
    "profile": "standalone",
    "runtime": {
        "id": "py314-win64-pywin32-312",
        "path": "runtime",
        "manifest": "runtime/runtime-manifest.json",
        "python": "bin/python/python/python.exe",
    },
}


class PythonVersionGuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sb-python-check-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.source = self.tmp / "src"
        (self.source / "runtime" / "bin" / "python").mkdir(parents=True)
        (self.source / "runtime" / "bin" / "python" / "python.exe").write_bytes(b"src")
        (self.source / "runtime" / "runtime-manifest.json").write_text("{}", encoding="utf-8")

    def make_shared(self, path: Path, content: bytes = b"existing") -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_client_setup_rejects_old_python(self):
        exe = self.make_shared(self.tmp / "edgeai" / "bin/python/python/python.exe")
        with mock.patch.object(
            install, "probe_python", return_value={"python": "3.9.13", "pywin32": "306"}
        ):
            with self.assertRaises(install.InstallError) as caught:
                install.prepare_runtime(
                    self.source,
                    self.tmp / "home",
                    {"profile": "client-setup"},
                    force=False,
                    python_override=str(exe),
                    edgeai_home=self.tmp / "edgeai",
                )
        message = str(caught.exception)
        self.assertIn("3.9.13", message)
        self.assertIn("3.10", message)

    def test_standalone_reuse_rejects_old_python_and_keeps_it(self):
        edgeai = self.tmp / "edgeai"
        exe = self.make_shared(edgeai / "bin/python/python/python.exe")
        marker = self.make_shared(edgeai / "bin/python/python/marker.txt", b"keep")
        with mock.patch.object(
            install, "probe_python", return_value={"python": "3.8.10", "pywin32": "306"}
        ):
            with self.assertRaises(install.InstallError) as caught:
                install.prepare_runtime(
                    self.source,
                    self.tmp / "home",
                    STANDALONE,
                    force=False,
                    edgeai_home=edgeai,
                )
        self.assertIn("3.8.10", str(caught.exception))
        self.assertEqual(exe.read_bytes(), b"existing")
        self.assertTrue(marker.is_file())

    def test_standalone_reuse_accepts_supported_python(self):
        edgeai = self.tmp / "edgeai"
        self.make_shared(edgeai / "bin/python/python/python.exe")
        with mock.patch.object(
            install, "probe_python", return_value={"python": "3.12.9", "pywin32": "306"}
        ):
            runtime = install.prepare_runtime(
                self.source,
                self.tmp / "home",
                STANDALONE,
                force=False,
                edgeai_home=edgeai,
            )
        self.assertEqual(runtime["python_mode"], "reused")
        self.assertEqual(runtime["python_version"], "3.12.9")

    def test_empty_probe_does_not_block(self):
        edgeai = self.tmp / "edgeai"
        self.make_shared(edgeai / "bin/python/python/python.exe")
        with mock.patch.object(install, "probe_python", return_value={}):
            runtime = install.prepare_runtime(
                self.source,
                self.tmp / "home",
                STANDALONE,
                force=False,
                edgeai_home=edgeai,
            )
        self.assertEqual(runtime["python_mode"], "reused")


if __name__ == "__main__":
    unittest.main()
