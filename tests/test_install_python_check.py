"""既存 Python の版を確かめる処理のテスト。"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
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


KEY = "0123456789abcdef01234567"
GOOD = f"edgeai-common-v1/{KEY}/python/python/python.exe"


class SharedPointerTest(unittest.TestCase):
    """共通キットの入口ファイルを使う Python の選び方。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sb pointer-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.edgeai, self.home = self.tmp / "Edge AI", self.tmp / "home"
        self.shared = self.put(self.edgeai / GOOD)
        self.put(self.shared.with_name("pythonw.exe"))
        self.legacy = self.put(self.edgeai / "bin/python/python/python.exe")
        self.source = self.tmp / "src"
        self.put(self.source / "runtime/bin/python/python/python.exe")
        self.put(self.source / "runtime/runtime-manifest.json", b"{}")
        self.point(GOOD)

    @staticmethod
    def put(path: Path, content: bytes = b"exe") -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def point(self, line: str) -> None:
        self.put(self.edgeai / install.POINTER, (line + "\r\npython 3.14.11\r\n").encode("utf-8"))

    def prepare(self, profile=STANDALONE, probe=None, **kwargs):
        good = {"python": "3.14.11", "pywin32": "312"}
        with mock.patch.object(install, "probe_python", side_effect=probe or (lambda exe: good)):
            return install.prepare_runtime(
                self.source, self.home, profile, edgeai_home=self.edgeai, **{"force": False, **kwargs}
            )

    def test_both_profiles_share_the_kit_python(self):
        before = sorted(self.edgeai.rglob("*"))
        for profile in (STANDALONE, {"profile": "client-setup"}):
            with self.subTest(profile["profile"]):
                runtime = self.prepare(profile, force=True, python_override=str(self.legacy))
                self.assertEqual(Path(runtime["python_abs"]), self.shared)
                self.assertEqual((runtime["python_mode"], runtime["copied_files"]), ("shared", 0))
                self.assertEqual(runtime["profile"], profile["profile"])
        self.assertEqual(sorted(self.edgeai.rglob("*")), before)

    def test_kit_python_without_older_python(self):
        shutil.rmtree(self.edgeai / "bin")
        self.assertEqual(Path(self.prepare()["python_abs"]), self.shared)
        self.assertFalse((self.edgeai / "bin").exists())

    def test_bad_pointer_falls_back(self):
        bad = ("", "C:/Windows/python.exe", "../python.exe", "edgeai-common-v1/../bin/python/python/python.exe",
               GOOD.replace("0123", "9999"), GOOD.replace("/", "\\"), GOOD + " ", "x\r\n" + GOOD, "edgeai-common-v1/日本/python.exe")
        for line in bad:
            with self.subTest(line):
                self.point(line)
                self.assertEqual(Path(self.prepare()["python_abs"]), self.legacy)
        (self.edgeai / install.POINTER).unlink()
        self.assertEqual(Path(self.prepare()["python_abs"]), self.legacy)
        shutil.rmtree(self.edgeai / "bin")
        self.assertEqual(self.prepare()["python_mode"], "copied")

    def test_unusable_kit_python_falls_back(self):
        def probe(exe):
            if Path(exe) == self.shared:
                raise install.InstallError("win32com")
            return {"python": "3.14.7", "pywin32": "311"}

        for profile in (STANDALONE, {"profile": "client-setup"}):
            runtime = self.prepare(profile, probe, python_override=str(self.shared))
            self.assertEqual(Path(runtime["python_abs"]), self.legacy)
        old = lambda exe: {"python": "3.9.1" if Path(exe) == self.shared else "3.14.7"}  # noqa: E731
        self.assertEqual(Path(self.prepare(probe=old)["python_abs"]), self.legacy)

    def test_shortcut_keeps_cache_out_of_the_kit(self):
        launcher = self.home / "tools/launcher.py"
        pythonw = self.shared.with_name("pythonw.exe")
        self.assertIn("pycache_prefix", install.shortcut_arguments(self.home, launcher, pythonw, self.edgeai))
        self.assertEqual(install.shortcut_arguments(self.home, launcher, self.legacy, self.edgeai),
                         f'"{launcher}" --home "{self.home}"')

    @unittest.skipUnless(os.name == "nt", "cmd.exe が必要")
    def test_generated_cmd_follows_the_pointer(self):
        def resolve(runtime):
            script = self.home / "probe.cmd"
            install.write_cmd(script, ["setlocal", 'set "SB_HOME=%~dp0"', *install.python_setup_lines(runtime),
                                       "echo PY=%PY%", "echo PYW=%PYW%", "echo CACHE=%PYTHONPYCACHEPREFIX%"])
            env = {k: v for k, v in os.environ.items() if k.upper() != "PYTHONPYCACHEPREFIX"}
            out = subprocess.run(["cmd.exe", "/d", "/c", str(script)], capture_output=True, text=True,
                                 timeout=30, env={**env, "EDGEAI_HOME": str(self.edgeai)}).stdout
            return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)

        self.home.mkdir()
        runtime = self.prepare()
        found = resolve(runtime)
        self.assertEqual(Path(found["PY"]), self.shared)
        self.assertEqual(Path(found["PYW"]), self.shared.with_name("pythonw.exe"))
        self.assertTrue(found["CACHE"])
        # キットの更新で場所が変わっても、書き直さずに新しい方を使う。
        newer = self.put(self.edgeai / GOOD.replace("0123", "abcd"))
        self.point(GOOD.replace("0123", "abcd"))
        self.assertEqual(Path(resolve(runtime)["PY"]), newer)
        for line in ("", "edgeai-common-v1/../bin/python/python/python.exe", '"&echo x', GOOD.replace("0123", "9999")):
            with self.subTest(line):
                self.point(line)
                found = resolve(runtime)
                self.assertEqual(Path(found["PY"]), self.legacy)
                self.assertFalse(found["CACHE"])
        # 以前の Python を選んだ導入先は、入口ファイルがあっても変わらない。
        (self.edgeai / install.POINTER).unlink()
        legacy = self.prepare()
        self.point(GOOD)
        self.assertEqual(Path(resolve(legacy)["PY"]), self.legacy)


if __name__ == "__main__":
    unittest.main()
