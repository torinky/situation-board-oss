"""配布パッケージと導入スクリプトのテスト。"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]


def build_package(
    version: str,
    out_dir: Path,
    *,
    profile: str = "client-setup",
    runtime_dir: Path | None = None,
    extra_args: list[str] | None = None,
) -> Path:
    args = [
        sys.executable,
        str(ROOT / "scripts" / "package.py"),
        "--version",
        version,
        "--profile",
        profile,
        "--out-dir",
        str(out_dir),
        "--skip-tests",
        "--skip-retrospective",
    ]
    if runtime_dir is not None:
        args.extend(["--runtime-dir", str(runtime_dir)])
    if extra_args:
        args.extend(extra_args)
    proc = subprocess.run(
        args,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(proc.stdout + proc.stderr)
    return out_dir / f"situation-board-{version}-{profile}.zip"


def fake_runtime_files() -> dict[str, bytes]:
    return {
        "bin/python/python/python.exe": b"exe",
        "bin/python/python/pythonw.exe": b"windowed",
        "bin/python/python/python3.dll": b"dll",
        "bin/python/python/python314.dll": b"dll314",
        "bin/python/python/vcruntime140.dll": b"vcruntime",
        "bin/python/python/DLLs/_sqlite3.pyd": b"sqlite",
        "bin/python/python/Lib/os.py": b"# os\n",
        "bin/python/python/Lib/json/__init__.py": b"# json\n",
        "bin/python/python/Lib/site-packages/win32com/client/__init__.py": b"# win32com\n",
        "bin/python/python/Lib/site-packages/win32/lib/pywintypes.py": b"# pywintypes\n",
        "bin/python/python/Lib/site-packages/win32/lib/pywin32_bootstrap.py": b"# bootstrap\n",
        "bin/python/python/Lib/site-packages/pywin32_system32/__init__.py": b"# system32\n",
        "bin/python/python/Lib/site-packages/pywin32_system32/pywintypes314.dll": b"dll",
        "bin/python/python/Lib/site-packages/pywin32.pth": b"win32\nwin32\\lib\nimport pywin32_bootstrap\n",
        "bin/python/python/Lib/site-packages/pywin32.version.txt": b"311\n",
        "bin/python/python/Lib/site-packages/pythoncom.py": b"# pythoncom\n",
        "bin/python/python/Lib/site-packages/pandas/__init__.py": b"# not needed\n",
        "vscode-portable/Code.exe": b"not needed",
    }


def build_fake_runtime(base: Path) -> Path:
    """client-setup zip の最小形から runtime を作る。Windows の実行はしない。"""
    base.mkdir(parents=True, exist_ok=True)
    zip_path = base / "client-setup.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for name, data in fake_runtime_files().items():
            zf.writestr(name, data)
    out = base / "runtime"
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "build_runtime.py"),
            "--client-setup-zip",
            str(zip_path),
            "--out",
            str(out),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(proc.stdout + proc.stderr)
    return out


def build_fake_source_dir(base: Path) -> Path:
    """インストール済み client-setup と同じ並びの Python home を作る。"""
    prefix = "bin/python/python/"
    source = base / "edgeai" / "bin" / "python" / "python"
    for name, data in fake_runtime_files().items():
        if name.startswith(prefix):
            rel = name[len(prefix):]
        elif name == "vscode-portable/Code.exe":
            rel = name
        else:
            continue
        path = source.joinpath(*PurePosixPath(rel).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return source


def extract(zip_path: Path, dest: Path) -> Path:
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(dest)
    return dest


def run_install(
    pkg: Path,
    home: Path,
    *extra: str,
    edgeai_home: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    edgeai = edgeai_home or (home.parent / (home.name + "-edgeai"))
    env = os.environ.copy()
    env["SB_SKIP_PYTHON_PROBE"] = "1"
    return subprocess.run(
        [
            sys.executable,
            str(pkg / "install.py"),
            "--source",
            str(pkg),
            "--home",
            str(home),
            "--edgeai-home",
            str(edgeai),
            "--python",
            sys.executable,
            *extra,
        ],
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
        env=env,
    )


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(prefix="sb-package-test-")
        cls.base = Path(cls.tmp.name)
        cls.out = cls.base / "dist"
        cls.zip = build_package("9.9.1", cls.out)
        cls.pkg = extract(cls.zip, cls.base / "pkg")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_offline_help_covers_permissions_and_release_notes(self):
        with zipfile.ZipFile(self.zip) as zf:
            guide = zf.read("README.md").decode("utf-8")
            self.assertIn("この内容で投稿する", guide)
            self.assertIn("自分の操作を反映", guide)
            self.assertIn("0.1.85 以前", guide)
            self.assertNotIn("API を使わず", guide)
            self.assertIn("app/docs/guides/airgap-verification.md", zf.namelist())
            for line in zf.read("app/docs/README.md").decode("utf-8").splitlines():
                if "](releases/" in line:
                    target = line.split("](", 1)[1].split(")", 1)[0]
                    self.assertIn("app/docs/" + target, zf.namelist())

    def test_zip_contains_required_files(self):
        with zipfile.ZipFile(self.zip) as zf:
            names = set(zf.namelist())
        for name in (
            "README.md",
            "profile.json",
            "install.py",
            "install.cmd",
            "setup.cmd",
            "configure.py",
            "configure.cmd",
            "update.py",
            "app_control.py",
            "launcher.py",
            "splash.py",
            "icon.ico",
            "manifest.json",
            "app/run.py",
            "app/src/situation_board/__main__.py",
            "app/config/site.example.json",
            "app/fixtures/mock/normal.json",
        ):
            self.assertIn(name, names)
        self.assertFalse(any(name.startswith(("app/data/", "app/site/", "app/logs/")) for name in names))
        self.assertNotIn("app/view.json", names)

    def test_zip_has_parent_directory_entries(self):
        with zipfile.ZipFile(self.zip) as zf:
            infos = zf.infolist()
            dirs = {info.filename.rstrip("/") for info in infos if info.is_dir()}
            files = [info.filename for info in infos if not info.is_dir()]
        self.assertIn("app", dirs)
        self.assertIn("app/src/situation_board", dirs)
        for name in files:
            parent = PurePosixPath(name).parent.as_posix()
            if parent != ".":
                self.assertIn(parent, dirs, name)

    def test_manifest_hashes_match_zip(self):
        with zipfile.ZipFile(self.zip) as zf:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            for item in manifest["files"]:
                digest = hashlib.sha256(zf.read(item["path"])).hexdigest()
                self.assertEqual(digest, item["sha256"], item["path"])
        self.assertEqual(manifest["version"], "9.9.1")
        self.assertGreater(len(manifest["files"]), 20)

    def test_latest_json_and_sha(self):
        latest = json.loads((self.out / "latest.json").read_text(encoding="utf-8"))
        digest = hashlib.sha256(self.zip.read_bytes()).hexdigest()
        self.assertEqual(latest["sha256"], digest)
        self.assertEqual(latest["version"], "9.9.1")
        self.assertIn("manifest_sha256", latest)

    def test_cmd_files_are_ascii_crlf_no_bom(self):
        for name in ("install.cmd", "setup.cmd", "configure.cmd"):
            data = (self.pkg / name).read_bytes()
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"), name)
            self.assertTrue(all(byte < 128 for byte in data), name)
            self.assertIn(b"\r\n", data, name)
            self.assertNotIn(b"\n", data.replace(b"\r\n", b""), name)

    def test_install_creates_versioned_home(self):
        home = self.base / "home-install"
        proc = run_install(self.pkg, home, "--no-selftest")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((home / "current.txt").read_text(encoding="utf-8").strip(), "9.9.1")
        app = home / "releases" / "9.9.1" / "app"
        self.assertTrue((app / "run.py").is_file())
        self.assertTrue((home / "site" / "config.json").is_file())
        self.assertTrue((home / "data").is_dir())
        self.assertTrue((home / "logs").is_dir())
        for name in (
            "launcher.cmd",
            "SituationBoard.cmd",
            "stop.cmd",
            "rollback.cmd",
            "verify.cmd",
            "configure.cmd",
            "update.cmd",
        ):
            path = home / name
            self.assertTrue(path.is_file(), name)
            data = path.read_bytes()
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"), name)
            self.assertTrue(all(byte < 128 for byte in data), name)
            self.assertIn(b"\r\n", data, name)
            self.assertNotIn(b"\n", data.replace(b"\r\n", b""), name)
        self.assertTrue((home / "tools" / "install.py").is_file())
        self.assertTrue((home / "tools" / "configure.py").is_file())
        self.assertTrue((home / "tools" / "update.py").is_file())
        self.assertTrue((home / "tools" / "app_control.py").is_file())
        self.assertTrue((home / "tools" / "launcher.py").is_file())
        self.assertTrue((home / "tools" / "splash.py").is_file())
        self.assertTrue((home / "icon.ico").is_file())
        launcher = (home / "launcher.cmd").read_text(encoding="ascii")
        self.assertIn("app_control.py", launcher)
        self.assertIn("--prepare", launcher)
        verify = (home / "verify.cmd").read_text(encoding="ascii")
        self.assertIn("build --dummy --no-write", verify)
        self.assertNotRegex(verify, r"(?m)^pause\s*$")
        airgap = json.loads((home / "logs" / "airgap-setup.json").read_text(encoding="utf-8"))
        self.assertEqual(airgap["event"], "airgap.setup")
        self.assertEqual(airgap["details"]["mode"], "first_install")
        self.assertNotIn(str(home), json.dumps(airgap, ensure_ascii=False))
        self.assertEqual((home / ".needs-configure").read_text(encoding="utf-8").strip(), "first")
        site = json.loads((home / "site" / "config.json").read_text(encoding="utf-8"))
        # macOS の一時ディレクトリは /var が /private/var への symlink なので、
        # 導入側が解決したパスと比較する。
        self.assertEqual(Path(site["app"]["data_dir"]).resolve(), (home / "data").resolve())
        self.assertEqual(Path(site["logging"]["dir"]).resolve(), (home / "logs").resolve())
        history = (home / "logs" / "install-history.jsonl").read_text(encoding="utf-8")
        self.assertNotIn(str(home), history)
        self.assertIn("%SB_HOME%", history)

    def test_installed_updater_refreshes_tools_from_verified_zip(self):
        home = self.base / "home-old-tools"
        proc = run_install(self.pkg, home, "--no-selftest", "--version", "9.9.0")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        names = ("launcher.py", "app_control.py", "update.py", "install.py", "configure.py", "splash.py")
        for name in names:
            with (home / "tools" / name).open("ab") as handle:
                handle.write(b"\n# previous version\n")
        proc = subprocess.run(
            [sys.executable, str(home / "tools/update.py"), "--home", str(home),
             "--manifest", str(self.out / "latest.json"), "--yes"],
            cwd=home, capture_output=True, text=True, timeout=180,
            env={**os.environ, "SB_SKIP_PYTHON_PROBE": "1", "PYTHONUTF8": "1"},
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((home / "current.txt").read_text().strip(), "9.9.1")
        for name in names:
            self.assertTrue((home / "tools" / name).read_bytes() == (self.pkg / name).read_bytes(), name)

    def test_install_selftest(self):
        home = self.base / "home-selftest"
        proc = run_install(self.pkg, home)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        records = list((home / "logs").glob("install-*.json"))
        self.assertTrue(records)
        record = json.loads(records[0].read_text(encoding="utf-8"))
        self.assertTrue(record["selftest"]["ok"])
        self.assertTrue(record["selftest"]["build"]["ok"])

    def test_selftest_does_not_touch_real_data(self):
        home = self.base / "home-selftest-data"
        data = home / "data"
        data.mkdir(parents=True)
        view = data / "view.json"
        view.write_text('{"sentinel": true}\n', encoding="utf-8")
        logs = home / "logs"
        logs.mkdir(parents=True)
        last_run = logs / "last-run.json"
        last_run.write_text('{"sentinel": true}\n', encoding="utf-8")

        proc = run_install(self.pkg, home)

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(view.read_text(encoding="utf-8"), '{"sentinel": true}\n')
        self.assertEqual(last_run.read_text(encoding="utf-8"), '{"sentinel": true}\n')

    def test_tamper_is_rejected(self):
        pkg = self.base / "pkg-tamper"
        shutil.copytree(self.pkg, pkg)
        with (pkg / "app" / "src" / "situation_board" / "__init__.py").open("a", encoding="utf-8") as fh:
            fh.write("\n# tampered\n")
        home = self.base / "home-tamper"
        proc = run_install(pkg, home, "--no-selftest")
        self.assertNotEqual(proc.returncode, 0)
        self.assertFalse((home / "current.txt").is_file())

    def test_incomplete_extraction_reports_missing_and_writes_log(self):
        pkg = self.base / "pkg-partial"
        shutil.copytree(self.pkg, pkg)
        shutil.rmtree(pkg / "app")
        home = self.base / "home-partial"
        proc = run_install(pkg, home, "--no-selftest")
        self.assertNotEqual(proc.returncode, 0)
        output = proc.stdout + proc.stderr
        self.assertIn("app/README.md", output)
        self.assertIn("展開が不完全です", output)
        self.assertIn("すべて展開", output)
        self.assertFalse((home / "current.txt").is_file())
        logs = sorted((home / "logs").glob("install-failed-*.json"))
        self.assertEqual(len(logs), 1)
        text = logs[0].read_text(encoding="utf-8")
        record = json.loads(text)
        self.assertEqual(record["stage"], "verify")
        self.assertEqual(record["version"], "9.9.1")
        self.assertEqual(record["missing_count"], record["expected_files"] - record["found_files"])
        self.assertIn("app/README.md", record["missing"])
        self.assertNotIn(str(home), text)
        self.assertNotIn(str(pkg), text)

    def test_same_version_rerun_skips_copy(self):
        home = self.base / "home-same"
        self.assertEqual(run_install(self.pkg, home, "--no-selftest").returncode, 0)
        marker = home / "releases" / "9.9.1" / "app" / "marker.txt"
        marker.write_text("keep", encoding="utf-8")

        second = run_install(self.pkg, home, "--no-selftest")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertTrue(marker.is_file())
        self.assertIn("複写を飛ばします", second.stdout)
        self.assertFalse((home / ".needs-configure").exists())

        records = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in (home / "logs").glob("install-*.json")
        ]
        self.assertTrue(any(record.get("reused") for record in records))

        forced = run_install(self.pkg, home, "--no-selftest", "--force")
        self.assertEqual(forced.returncode, 0, forced.stderr)
        self.assertFalse(marker.is_file())

    def test_configure_flag_writes_marker_on_same_version(self):
        home = self.base / "home-configure"
        self.assertEqual(run_install(self.pkg, home, "--no-selftest").returncode, 0)
        (home / ".needs-configure").unlink()
        again = run_install(self.pkg, home, "--no-selftest", "--configure")
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertEqual((home / ".needs-configure").read_text(encoding="utf-8").strip(), "forced")

    def test_install_cmd_reads_profile_not_runtime_folder(self):
        text = (self.pkg / "install.cmd").read_text(encoding="ascii")
        self.assertIn("profile.json", text)
        self.assertIn("findstr", text)
        self.assertNotIn('if exist "%~dp0runtime" set "SB_STANDALONE=1"', text)

    def test_setup_cmd_configures_only_with_marker(self):
        text = (self.pkg / "setup.cmd").read_text(encoding="ascii")
        self.assertIn(".needs-configure", text)
        self.assertIn("configure.cmd", text)
        self.assertIn("--configure", text)
        self.assertIn("SB_NO_PAUSE", text)
        self.assertIn("pause", text)
        self.assertNotIn("Settings can be changed", text)
        self.assertNotIn("if exist \"%LOCALAPPDATA%\\SituationBoard\\configure.cmd\"", text)

    def test_older_version_without_force_does_not_switch_back(self):
        home = self.base / "home-downgrade"
        self.assertEqual(run_install(self.pkg, home, "--no-selftest").returncode, 0)
        zip2 = build_package("9.9.2", self.base / "dist-downgrade")
        pkg2 = extract(zip2, self.base / "pkg-downgrade")
        self.assertEqual(run_install(pkg2, home, "--no-selftest").returncode, 0)

        again = run_install(self.pkg, home, "--no-selftest")
        self.assertNotEqual(again.returncode, 0)
        self.assertIn("--force", again.stderr)
        self.assertEqual((home / "current.txt").read_text(encoding="utf-8").strip(), "9.9.2")

    def test_generated_cmd_home_argument_has_no_trailing_backslash(self):
        home = self.base / "home-cmd-args"
        self.assertEqual(run_install(self.pkg, home, "--no-selftest").returncode, 0)
        for path in (
            home / "configure.cmd",
            home / "rollback.cmd",
            home / "launcher.cmd",
            home / "SituationBoard.cmd",
            home / "stop.cmd",
            self.pkg / "configure.cmd",
        ):
            text = path.read_text(encoding="ascii")
            self.assertIn('if "%SB_HOME:~-1%"=="\\" set "SB_HOME=%SB_HOME:~0,-1%"', text, path.name)
            for line in text.splitlines():
                if "--home" not in line:
                    continue
                self.assertIn('--home "%SB_HOME%"', line, path.name)
                self.assertNotIn('--home "%SB_HOME%\\"', line, path.name)

    def test_generated_cmd_paths_have_separator_after_home_strip(self):
        home = self.base / "home-cmd-paths"
        self.assertEqual(run_install(self.pkg, home, "--no-selftest").returncode, 0)
        for name in ("launcher.cmd", "SituationBoard.cmd"):
            text = (home / name).read_text(encoding="ascii")
            self.assertIn('if "%SB_HOME:~-1%"=="\\" set "SB_HOME=%SB_HOME:~0,-1%"', text, name)
            self.assertIn("%SB_HOME%\\current.txt", text, name)
            self.assertIn("%SB_HOME%\\releases", text, name)
        quiet = (home / "SituationBoard.cmd").read_text(encoding="ascii")
        self.assertIn('if not exist "%PYW%" set "PYW=%PY%"', quiet)
        self.assertIn("exit /b %ERRORLEVEL%", quiet)
        diagnostic = (home / "launcher.cmd").read_text(encoding="ascii")
        self.assertIn("pause >nul", diagnostic)

    @unittest.skipUnless(sys.platform == "win32", "cmd.exe が必要")
    def test_generated_launcher_cmd_passes_prepare_option(self):
        home = self.base / "home-cmd-exec"
        self.assertEqual(run_install(self.pkg, home, "--no-selftest").returncode, 0)
        self.assertTrue((home / "current.txt").is_file(), "current.txt missing")
        args_path = home / "args.json"
        stub = home / "tools" / "app_control.py"
        stub.write_text(
            "import json, sys\n"
            f"open({str(args_path)!r}, 'w', encoding='utf-8').write(json.dumps(sys.argv[1:]))\n",
            encoding="utf-8",
            newline="\n",
        )
        launcher = home / "launcher.cmd"
        lines = []
        for line in launcher.read_text(encoding="ascii").splitlines():
            if line.startswith('set "PY='):
                line = f'set "PY={sys.executable}"'
            elif line.startswith(r'"%PY%" -X utf8 "%APP%\run.py" serve'):
                line = "exit /b 0"
            lines.append(line)
        launcher.write_text("\r\n".join(lines) + "\r\n", encoding="ascii", newline="")
        proc = subprocess.run(
            ["cmd.exe", "/d", "/c", str(launcher)],
            cwd=home,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        args = json.loads(args_path.read_text(encoding="utf-8"))
        self.assertIn("--prepare", args)
        self.assertNotIn("--prepare", args[args.index("--home") + 1])
        self.assertEqual(Path(args[args.index("--home") + 1]).resolve(), home.resolve())

    def test_install_accepts_home_with_trailing_quote(self):
        home = self.base / "home-quoted"
        env = os.environ.copy()
        env["SB_SKIP_PYTHON_PROBE"] = "1"
        proc = subprocess.run(
            [
                sys.executable,
                str(self.pkg / "install.py"),
                "--source",
                str(self.pkg),
                "--home",
                str(home) + '"',
                "--edgeai-home",
                str(self.base / "edgeai-quoted"),
                "--python",
                sys.executable,
                "--no-selftest",
            ],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue((home / "current.txt").is_file())

    def test_upgrade_preserves_site_and_data_and_rollback(self):
        home = self.base / "home-upgrade"
        self.assertEqual(run_install(self.pkg, home, "--no-selftest").returncode, 0)
        site_path = home / "site" / "config.json"
        site = json.loads(site_path.read_text(encoding="utf-8"))
        site["marker"] = "keep"
        site_path.write_text(json.dumps(site, ensure_ascii=False), encoding="utf-8")
        (home / "data" / "marker.txt").write_text("keep", encoding="utf-8")

        out2 = self.base / "dist2"
        zip2 = build_package("9.9.2", out2)
        pkg2 = extract(zip2, self.base / "pkg2")
        proc = run_install(pkg2, home, "--no-selftest")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((home / "current.txt").read_text(encoding="utf-8").strip(), "9.9.2")
        self.assertFalse((home / ".needs-configure").exists())
        self.assertTrue(list((home / "site").glob("config.json.bak-*")))
        site_after = json.loads(site_path.read_text(encoding="utf-8"))
        self.assertEqual(site_after.get("marker"), "keep")
        self.assertEqual((home / "data" / "marker.txt").read_text(encoding="utf-8"), "keep")

        rollback = subprocess.run(
            [sys.executable, str(home / "tools" / "install.py"), "--home", str(home), "--rollback"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(rollback.returncode, 0, rollback.stderr)
        self.assertEqual((home / "current.txt").read_text(encoding="utf-8").strip(), "9.9.1")

    def test_client_setup_profile_has_no_runtime(self):
        with zipfile.ZipFile(self.zip) as zf:
            profile = json.loads(zf.read("profile.json").decode("utf-8"))
            names = set(zf.namelist())
        self.assertEqual(profile["profile"], "client-setup")
        self.assertIsNone(profile["runtime"])
        self.assertFalse(any(name.startswith("runtime/") for name in names))

    def test_runtime_from_installed_dir_matches_zip(self):
        zip_runtime = build_fake_runtime(self.base / "runtime-zip-source")
        source = build_fake_source_dir(self.base / "runtime-installed-source")
        out = self.base / "runtime-installed"
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "build_runtime.py"),
                "--source-dir",
                str(source),
                "--out",
                str(out),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        zip_manifest = json.loads((zip_runtime / "runtime-manifest.json").read_text(encoding="utf-8"))
        dir_manifest = json.loads((out / "runtime-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(zip_manifest["runtime_id"], dir_manifest["runtime_id"])
        self.assertEqual(zip_manifest["python_version"], dir_manifest["python_version"])
        self.assertEqual(zip_manifest["pywin32_version"], dir_manifest["pywin32_version"])
        zip_files = {
            item["path"]: item["sha256"]
            for item in zip_manifest["files"]
            if item["path"] != "runtime-meta.json"
        }
        dir_files = {
            item["path"]: item["sha256"]
            for item in dir_manifest["files"]
            if item["path"] != "runtime-meta.json"
        }
        self.assertEqual(zip_files, dir_files)
        meta = json.loads((out / "runtime-meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["source"], "installed-client-setup")
        self.assertEqual(meta["source_archive"], "")
        self.assertFalse((out / "bin/python/python/Lib/site-packages/pandas").exists())
        self.assertFalse((out / "vscode-portable").exists())

        zip_path = build_package(
            "9.9.4",
            self.base / "dist-installed",
            profile="standalone",
            runtime_dir=out,
        )
        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
            bundled_meta = json.loads(zf.read("runtime/runtime-meta.json").decode("utf-8"))
        self.assertIn("runtime/runtime-meta.json", names)
        self.assertEqual(bundled_meta["source"], "installed-client-setup")

    def test_runtime_rejects_missing_source_dir(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "build_runtime.py"),
                "--source-dir",
                str(self.base / "no-python"),
                "--out",
                str(self.base / "runtime-no-source"),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Python home がありません", proc.stderr + proc.stdout)

    def test_runtime_drops_machine_specific_bytecode(self):
        """ビルド機の Python が書いた __pycache__ を配布物に入れない。"""
        source = build_fake_source_dir(self.base / "pycache-source")
        stale = source / "Lib" / "encodings" / "__pycache__" / "stale.cpython-314.pyc"
        stale.parent.mkdir(parents=True, exist_ok=True)
        stale.write_bytes(b"not a real module")
        out = self.base / "runtime-no-pyc"
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "build_runtime.py"),
                "--source-dir",
                str(source),
                "--out",
                str(out),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertFalse(list(out.rglob("*.pyc")))
        self.assertFalse(list(out.rglob("__pycache__")))
        manifest = json.loads((out / "runtime-manifest.json").read_text(encoding="utf-8"))
        self.assertFalse([item for item in manifest["files"] if "__pycache__" in item["path"]])

    def test_runtime_auto_source_is_windows_only(self):
        """引数なしの自動検出は、Windows 以外では runtime を作らずに止まる。"""
        if sys.platform.startswith("win"):
            self.skipTest("Windows ではビルド機の Python から作れる")
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "build_runtime.py"),
                "--out",
                str(self.base / "runtime-auto"),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Windows でだけ", proc.stderr + proc.stdout)

    def test_standalone_profile_contains_runtime_and_installs(self):
        runtime = build_fake_runtime(self.base / "fake-runtime-source")
        self.assertFalse((runtime / "bin/python/python/Lib/site-packages/pandas").exists())
        self.assertTrue((runtime / "bin/python/python/Lib/site-packages/win32com").is_dir())
        self.assertFalse((runtime / "vscode-portable").exists())

        zip_path = build_package(
            "9.9.3",
            self.base / "dist-standalone",
            profile="standalone",
            runtime_dir=runtime,
        )
        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
            profile = json.loads(zf.read("profile.json").decode("utf-8"))
        self.assertEqual(profile["profile"], "standalone")
        self.assertIn("runtime/runtime-manifest.json", names)
        self.assertIn("runtime/bin/python/python/python.exe", names)
        self.assertIn("runtime/bin/python/python/pythonw.exe", names)
        self.assertIn("runtime/bin/python/python/Lib/site-packages/win32com/client/__init__.py", names)

        pkg = extract(zip_path, self.base / "pkg-standalone")
        home = self.base / "home-standalone"
        edgeai = self.base / "edgeai-standalone"
        proc = run_install(pkg, home, "--no-selftest", edgeai_home=edgeai)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        runtime_json = json.loads((home / "runtime.json").read_text(encoding="utf-8"))
        self.assertEqual(runtime_json["profile"], "standalone")
        self.assertEqual(runtime_json["source"], "bundled")
        self.assertEqual(runtime_json["edgeai_home"], str(edgeai))
        self.assertTrue(Path(runtime_json["python"]).is_file())
        self.assertTrue((edgeai / "bin/python/python/python.exe").is_file())
        site = json.loads((home / "site" / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(site["environment"]["edgeai_home"]), edgeai)
        self.assertEqual(Path(site["environment"]["python"]), edgeai / "bin/python/python/python.exe")
        launcher = (home / "launcher.cmd").read_text(encoding="ascii")
        self.assertIn("%EDGEAI_HOME%\\bin\\python\\python\\python.exe", launcher)
        self.assertNotIn("SB_QUIET", launcher)
        self.assertIn("app_control.py", launcher)
        self.assertIn("--prepare", launcher)
        self.assertNotIn("%SB_HOME%runtime\\", launcher)
        self.assertIn("PYTHONNOUSERSITE=1", launcher)
        self.assertNotIn('set "PY=python"', launcher)
        quiet = (home / "SituationBoard.cmd").read_text(encoding="ascii")
        self.assertIn("tools\\launcher.py", quiet)
        self.assertIn('start "" /D "%SB_HOME%"', quiet)
        self.assertNotIn("SB_QUIET", quiet)
        self.assertTrue((home / "stop.cmd").is_file())
        self.assertTrue((home / "tools" / "launcher.py").is_file())
        self.assertTrue((home / "tools" / "splash.py").is_file())
        install_cmd = (pkg / "install.cmd").read_text(encoding="ascii")
        self.assertNotIn('set "PY=python"', install_cmd)
        self.assertIn("--edgeai-home", install_cmd)
        self.assertIn("standalone package", install_cmd)

    def test_standalone_reuses_existing_shared_python(self):
        runtime = build_fake_runtime(self.base / "fake-runtime-reuse")
        zip_path = build_package(
            "9.9.6",
            self.base / "dist-standalone-reuse",
            profile="standalone",
            runtime_dir=runtime,
        )
        pkg = extract(zip_path, self.base / "pkg-standalone-reuse")
        home = self.base / "home-standalone-reuse"
        edgeai = self.base / "edgeai-reuse"
        existing = edgeai / "bin/python/python/python.exe"
        existing.parent.mkdir(parents=True)
        existing.write_text("existing", encoding="utf-8")
        marker = edgeai / "bin/python/python/marker.txt"
        marker.write_text("keep", encoding="utf-8")

        proc = run_install(pkg, home, "--no-selftest", edgeai_home=edgeai)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(existing.read_text(encoding="utf-8"), "existing")
        self.assertTrue(marker.is_file())
        runtime_json = json.loads((home / "runtime.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(runtime_json["python"]), existing)

    def test_setup_output_shows_distribution_and_python_handling(self):
        runtime = build_fake_runtime(self.base / "fake-runtime-cui")
        standalone_zip = build_package(
            "9.9.8",
            self.base / "dist-cui-standalone",
            profile="standalone",
            runtime_dir=runtime,
        )
        client_zip = build_package("9.9.8", self.base / "dist-cui-client", profile="client-setup")
        standalone = extract(standalone_zip, self.base / "pkg-cui-standalone")
        client = extract(client_zip, self.base / "pkg-cui-client")
        edgeai = self.base / "edgeai-cui"

        home = self.base / "home-cui-copied"
        copied = run_install(standalone, home, "--no-selftest", edgeai_home=edgeai)
        self.assertEqual(copied.returncode, 0, copied.stderr)
        self.assertIn("standalone（Python 同梱）", copied.stdout)
        self.assertIn("同梱の", copied.stdout)
        self.assertIn("ファイル複写", copied.stdout)
        setup = json.loads((home / "logs" / "airgap-setup.json").read_text(encoding="utf-8"))
        details = setup["details"]
        self.assertEqual(details["profile"], "standalone")
        self.assertEqual(details["runtime_source"], "copied")
        self.assertGreater(details["runtime_copied_files"], 0)
        self.assertTrue(details["python_version"])
        self.assertTrue(details["pywin32_version"])
        record = json.loads(
            sorted((home / "logs").glob("install-*.json"))[-1].read_text(encoding="utf-8")
        )
        self.assertEqual(record["runtime"]["python_mode"], "copied")
        self.assertEqual(record["runtime"]["copied_files"], details["runtime_copied_files"])

        reuse_home = self.base / "home-cui-reused"
        reused = run_install(standalone, reuse_home, "--no-selftest", edgeai_home=edgeai)
        self.assertEqual(reused.returncode, 0, reused.stderr)
        self.assertIn("既存の", reused.stdout)
        self.assertIn("再利用します", reused.stdout)
        reuse_setup = json.loads(
            (reuse_home / "logs" / "airgap-setup.json").read_text(encoding="utf-8")
        )
        self.assertEqual(reuse_setup["details"]["runtime_source"], "reused")

        client_home = self.base / "home-cui-client"
        client_run = run_install(client, client_home, "--no-selftest", edgeai_home=edgeai)
        self.assertEqual(client_run.returncode, 0, client_run.stderr)
        self.assertIn("client-setup（共有 Python を使う）", client_run.stdout)
        self.assertIn("共有の", client_run.stdout)
        client_setup = json.loads(
            (client_home / "logs" / "airgap-setup.json").read_text(encoding="utf-8")
        )
        self.assertEqual(client_setup["details"]["runtime_source"], "shared")

        def line_with(text: str, needle: str) -> str:
            return next(line for line in text.splitlines() if needle in line)

        self.assertNotEqual(
            line_with(copied.stdout, "配布物を確認しています"),
            line_with(client_run.stdout, "配布物を確認しています"),
        )
        self.assertNotEqual(
            line_with(copied.stdout, "Python:"),
            line_with(client_run.stdout, "Python:"),
        )

    def test_profiles_share_app_payload(self):
        runtime = build_fake_runtime(self.base / "fake-runtime-both")
        out = self.base / "dist-both"
        client = build_package("9.9.5", out, profile="client-setup")
        standalone = build_package(
            "9.9.5",
            out,
            profile="standalone",
            runtime_dir=runtime,
        )
        payloads: dict[str, dict[str, str]] = {}
        for label, path in (("client", client), ("standalone", standalone)):
            with zipfile.ZipFile(path) as zf:
                payloads[label] = {
                    name: hashlib.sha256(zf.read(name)).hexdigest()
                    for name in zf.namelist()
                    if name.startswith("app/") and not name.endswith("/")
                }
        self.assertEqual(payloads["client"], payloads["standalone"])
        latest = json.loads((out / "latest.json").read_text(encoding="utf-8"))
        self.assertEqual(set(latest["profiles"]), {"client-setup", "standalone"})

    def test_default_profile_builds_both(self):
        """引数なし（既定）で client-setup と standalone の両方ができる。"""
        runtime = build_fake_runtime(self.base / "fake-runtime-default")
        out = self.base / "dist-default"
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "package.py"),
                "--version",
                "9.9.7",
                "--out-dir",
                str(out),
                "--runtime-dir",
                str(runtime),
                "--skip-tests",
                "--skip-retrospective",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("profiles=client-setup,standalone ", proc.stdout)
        self.assertTrue((out / "situation-board-9.9.7-standalone.zip").is_file())
        self.assertTrue((out / "situation-board-9.9.7-client-setup.zip").is_file())
        latest = json.loads((out / "latest.json").read_text(encoding="utf-8"))
        self.assertEqual(set(latest["profiles"]), {"client-setup", "standalone"})
        self.assertNotIn("client-setup だけを作りました", proc.stdout)

        subset = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "package.py"),
                "--version",
                "9.9.7",
                "--profile",
                "client-setup",
                "--out-dir",
                str(out),
                "--runtime-dir",
                str(runtime),
                "--skip-tests",
                "--skip-retrospective",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        self.assertEqual(subset.returncode, 0, subset.stdout + subset.stderr)
        self.assertIn("profiles=client-setup ", subset.stdout)
        self.assertIn("client-setup だけを作りました", subset.stdout)

    def test_standalone_missing_runtime_is_rejected(self):
        runtime = build_fake_runtime(self.base / "fake-runtime-missing")
        zip_path = build_package(
            "9.9.4",
            self.base / "dist-standalone-missing",
            profile="standalone",
            runtime_dir=runtime,
        )
        pkg = extract(zip_path, self.base / "pkg-standalone-missing")
        (pkg / "runtime" / "bin" / "python" / "python" / "python.exe").unlink()
        home = self.base / "home-standalone-missing"
        proc = run_install(pkg, home, "--no-selftest")
        self.assertNotEqual(proc.returncode, 0)
        output = proc.stdout + proc.stderr
        self.assertIn("runtime", output)
        self.assertFalse((home / "current.txt").is_file())
        logs = sorted((home / "logs").glob("install-failed-*.json"))
        self.assertEqual(len(logs), 1)
        record = json.loads(logs[0].read_text(encoding="utf-8"))
        self.assertEqual(record["stage"], "runtime")
        self.assertIn("python.exe", " ".join(record["missing"]))


class NotesTests(unittest.TestCase):
    """latest.json の変更点の読み書き。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(prefix="sb-notes-")
        cls.base = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def write_notes(self, name: str, text: str) -> Path:
        path = self.base / name
        path.write_text(text, encoding="utf-8")
        return path

    def module(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "sb_package_notes", ROOT / "scripts" / "package.py"
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_read_notes_skips_blank_and_comment_lines(self):
        path = self.write_notes("notes.txt", "# 見出し\n\n設定画面から更新できる\n\n# 補足\n配布先を変えられる\n")
        self.assertEqual(
            self.module().read_notes(path),
            ["設定画面から更新できる", "配布先を変えられる"],
        )

    def test_read_notes_limits_count_and_length(self):
        lines = [f"変更点{i}" + "あ" * 300 for i in range(8)]
        path = self.write_notes("notes-long.txt", "\n".join(lines) + "\n")
        notes = self.module().read_notes(path)
        self.assertEqual(len(notes), 5)
        self.assertTrue(all(len(note) <= 200 for note in notes))

    def test_read_notes_removes_control_characters(self):
        path = self.write_notes("notes-ctl.txt", "改行\tと\x07制御\x00文字\n")
        notes = self.module().read_notes(path)
        self.assertEqual(notes, ["改行 と 制御 文字"])

    def test_read_notes_rejects_empty_and_missing_files(self):
        empty = self.write_notes("notes-empty.txt", "\n# だけ\n")
        with self.assertRaises(SystemExit):
            self.module().read_notes(empty)
        with self.assertRaises(SystemExit):
            self.module().read_notes(self.base / "no-such-notes.txt")

    def test_latest_json_has_notes_and_critical(self):
        out = self.base / "dist-notes"
        notes = self.write_notes("notes-build.txt", "更新を画面から実行できる\n失敗したら前の版に戻る\n")
        build_package(
            "9.9.6",
            out,
            extra_args=["--notes-file", str(notes), "--critical"],
        )
        latest = json.loads((out / "latest.json").read_text(encoding="utf-8"))
        self.assertEqual(
            latest["notes"],
            ["更新を画面から実行できる", "失敗したら前の版に戻る"],
        )
        self.assertIs(latest["critical"], True)

    def test_latest_json_drops_stale_notes_on_rebuild(self):
        out = self.base / "dist-notes-rebuild"
        notes = self.write_notes("notes-rebuild.txt", "一度だけの変更点\n")
        build_package("9.9.7", out, extra_args=["--notes-file", str(notes), "--critical"])
        build_package("9.9.7", out, extra_args=[])
        latest = json.loads((out / "latest.json").read_text(encoding="utf-8"))
        self.assertNotIn("notes", latest)
        self.assertNotIn("critical", latest)


if __name__ == "__main__":
    unittest.main()
