"""導入時の自己点検ログのテスト。"""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

SPEC = importlib.util.spec_from_file_location("sb_install", ROOT / "packaging" / "install.py")
assert SPEC is not None and SPEC.loader is not None
install = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(install)


class SafeTextTest(unittest.TestCase):
    def test_string_and_none(self):
        self.assertEqual(install._safe_text("abc"), "abc")
        self.assertEqual(install._safe_text(None), "")
        self.assertEqual(install._safe_text(12), "12")


class ExceptionDetailTest(unittest.TestCase):
    def test_detail_has_location_and_redacts_paths(self):
        home = str(Path.home())
        try:
            raise AttributeError(f"missing attribute under {home}")
        except AttributeError as exc:
            detail = install._exception_detail(exc, (home,))
        self.assertEqual(detail["type"], "AttributeError")
        self.assertIn("%SB_HOME%", detail["message"])
        self.assertNotIn(home, detail["message"])
        self.assertTrue(detail["file"])
        self.assertGreater(detail["line"], 0)
        self.assertEqual(detail["function"], "test_detail_has_location_and_redacts_paths")


class SelftestWarningsTest(unittest.TestCase):
    def clean(self):
        return {
            "doctor": {"ok": True},
            "doctor_exit": 0,
            "doctor_stderr": False,
            "build": {"ok": True},
            "build_exit": 0,
            "build_stderr": False,
            "ok": True,
        }

    def test_clean_has_no_warnings(self):
        self.assertEqual(install._selftest_warnings(self.clean()), [])

    def test_doctor_error_wins_over_missing(self):
        result = self.clean()
        result["doctor"] = None
        result["doctor_error"] = "AttributeError"
        self.assertEqual(install._selftest_warnings(result), ["doctor_error"])

    def test_doctor_and_build_warnings_are_kept(self):
        result = self.clean()
        result["doctor"] = None
        result["doctor_exit"] = 1
        result["doctor_stderr"] = True
        result["build"] = {"ok": False}
        result["build_exit"] = 1
        result["build_stderr"] = True
        result["ok"] = False
        self.assertEqual(
            install._selftest_warnings(result),
            [
                "doctor_missing",
                "doctor_nonzero",
                "doctor_stderr",
                "build_nonzero",
                "build_stderr",
                "build_not_ok",
                "selftest_failed",
            ],
        )

    def test_invalid_json_is_distinguished_from_missing(self):
        result = self.clean()
        result["doctor"] = None
        result["doctor_json_error"] = True
        self.assertEqual(install._selftest_warnings(result), ["doctor_invalid_json"])


class CopyAppTest(unittest.TestCase):
    def _source(self, root: Path, version: str) -> Path:
        package = root / "pkg"
        app = package / "app"
        (app / "src" / "situation_board").mkdir(parents=True)
        (app / "src" / "situation_board" / "__init__.py").write_text(
            f'__version__ = "{version}"\n', encoding="utf-8"
        )
        return package

    def test_retry_after_failed_install_reuses_the_same_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._source(root, "0.1.35")
            target = root / "releases" / "0.1.35"
            self.assertTrue(
                install.copy_app(source, target, force=False, reuse=False, retry=True)
            )
            # 複写の後で自己点検や runtime の準備に失敗した場合のやり直し。
            self.assertFalse(
                install.copy_app(source, target, force=False, reuse=False, retry=True)
            )
            # 古い版へ戻す場面では再利用しない。
            with self.assertRaises(install.InstallError):
                install.copy_app(source, target, force=False, reuse=False, retry=False)

    def test_different_version_still_requires_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = self._source(root, "0.1.34")
            target = root / "releases" / "0.1.35"
            install.copy_app(old, target, force=False, reuse=False)
            new = root / "new"
            (new / "app" / "src" / "situation_board").mkdir(parents=True)
            (new / "app" / "src" / "situation_board" / "__init__.py").write_text(
                '__version__ = "0.1.35"\n', encoding="utf-8"
            )
            with self.assertRaises(install.InstallError):
                install.copy_app(new, target, force=False, reuse=False)


class ConfigDefaultsTest(unittest.TestCase):
    def test_copies_release_defaults_to_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            app = root / "app"
            (app / "config").mkdir(parents=True)
            (app / "config" / "config.example.json").write_text("{}", encoding="utf-8")
            home.mkdir()
            self.assertTrue(install.write_config_defaults(home, app))
            self.assertEqual(
                (home / "config-defaults.json").read_text(encoding="utf-8"),
                "{}",
            )

    def test_missing_example_is_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            app = Path(tmp) / "app"
            home.mkdir()
            app.mkdir()
            self.assertFalse(install.write_config_defaults(home, app))


class RunCommandEncodingTest(unittest.TestCase):
    def test_reads_utf8_child_output(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        proc = install.run_command(
            [sys.executable, "-c", "print('日本語')"],
            ROOT,
            env,
        )
        self.assertEqual(proc.stdout.strip(), "日本語")

    def test_passes_utf8_encoding_to_subprocess(self):
        with mock.patch.object(install.subprocess, "run", return_value=mock.Mock()) as run:
            install.run_command(["python"], ROOT, {})
        self.assertEqual(run.call_args.kwargs["encoding"], "utf-8")
        self.assertEqual(run.call_args.kwargs["errors"], "replace")


if __name__ == "__main__":
    unittest.main()
