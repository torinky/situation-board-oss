"""手動更新のテスト。実ネットワークと実メールは使わない。"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("situation_board_update", ROOT / "packaging" / "update.py")
assert SPEC is not None and SPEC.loader is not None
update = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(update)
install = update.install


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_package(
    base: Path,
    version: str,
    *,
    profile: str = "client-setup",
    inner_version: str | None = None,
    unsafe_name: str | None = None,
) -> tuple[Path, Path, dict]:
    """latest.json と zip を作る。manifest の中身は最小にする。"""
    inner_version = inner_version or version
    manifest = {"version": inner_version, "profile": profile, "files": []}
    manifest_bytes = json.dumps(manifest).encode("utf-8")
    profile_bytes = json.dumps({"schema_version": 1, "profile": profile}).encode("utf-8")
    archive = base / f"situation-board-{version}-{profile}.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("manifest.json", manifest_bytes)
        zf.writestr("profile.json", profile_bytes)
        zf.writestr("install.py", b"# install\n")
        if unsafe_name:
            zf.writestr(unsafe_name, b"bad")
    data = {
        "schema_version": 4,
        "package": "situation-board",
        "version": version,
        "profiles": {
            profile: {
                "profile": profile,
                "archive": archive.name,
                "sha256": sha256_bytes(archive.read_bytes()),
                "size": archive.stat().st_size,
                "manifest_sha256": sha256_bytes(manifest_bytes),
                "runtime": profile == "standalone",
            }
        },
    }
    latest = base / "latest.json"
    latest.write_text(json.dumps(data), encoding="utf-8")
    return latest, archive, data


def make_home(
    base: Path,
    version: str,
    profile: str = "client-setup",
    manifest: Path | None = None,
    *,
    unset_manifest: bool = False,
) -> Path:
    home = base / "home"
    (home / "releases" / version).mkdir(parents=True)
    (home / "site").mkdir(parents=True)
    (home / "logs").mkdir(parents=True)
    (home / "current.txt").write_text(version + "\n", encoding="utf-8")
    (home / "runtime.json").write_text(
        json.dumps({"profile": profile, "source": "bundled" if profile == "standalone" else "client-setup"}),
        encoding="utf-8",
    )
    update: dict[str, str] = {}
    if not unset_manifest:
        update["manifest"] = str(manifest or (base / "latest.json"))
    config = {"update": update}
    (home / "site" / "config.json").write_text(json.dumps(config), encoding="utf-8")
    return home


def attach_app(home: Path, version: str) -> None:
    """airgap ログを書けるよう、導入済み app のパッケージを置く。"""
    source = home / "releases" / version / "app" / "src"
    source.mkdir(parents=True)
    shutil.copytree(
        ROOT / "src" / "situation_board",
        source / "situation_board",
        ignore=shutil.ignore_patterns("__pycache__"),
    )


def only_update_log(test: unittest.TestCase, home: Path) -> dict:
    logs = list((home / "logs").glob("update-*.json"))
    test.assertEqual(len(logs), 1)
    return json.loads(logs[0].read_text(encoding="utf-8"))


def airgap_latest(home: Path) -> dict:
    return json.loads((home / "logs" / "airgap-latest.json").read_text(encoding="utf-8"))


def fake_installer(written: list[dict] | None = None, error: Exception | None = None):
    def runner(**kwargs):
        if written is not None:
            written.append(kwargs)
        if error is not None:
            raise error
        source = Path(kwargs["source"])
        manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
        home = Path(kwargs["home"])
        (home / "current.txt").write_text(str(manifest["version"]) + "\n", encoding="utf-8")
        return {"version": manifest["version"]}

    return runner


class UpdateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="sb-update-test-")
        self.base = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_update_installs_new_version(self):
        latest, archive, data = make_package(self.base, "1.0.1")
        home = make_home(self.base, "1.0.0", manifest=latest)
        written: list[dict] = []
        record = update.run(home, yes=True, install_runner=fake_installer(written))
        self.assertEqual(record["result"], "ok")
        self.assertEqual(record["reason"], "installed")
        self.assertEqual((home / "current.txt").read_text(encoding="utf-8").strip(), "1.0.1")
        self.assertEqual(len(written), 1)
        logs = list((home / "logs").glob("update-*.json"))
        self.assertEqual(len(logs), 1)
        log = json.loads(logs[0].read_text(encoding="utf-8"))
        self.assertEqual(log["result"], "ok")
        self.assertEqual(log["from_version"], "1.0.0")
        self.assertEqual(log["to_version"], "1.0.1")

    def test_share_sidecar_is_passed_to_installer(self):
        latest, archive, data = make_package(self.base, "1.0.1")
        (latest.parent / install.UPDATE_MANIFEST_FILE).write_text(
            "\\\\new-server\\share\\latest.json\n", encoding="utf-8"
        )
        home = make_home(self.base, "1.0.0", manifest=latest)
        written: list[dict] = []
        record = update.run(home, yes=True, install_runner=fake_installer(written))
        self.assertEqual(record["result"], "ok")
        self.assertEqual(
            written[0]["update_manifest_override"],
            "\\\\new-server\\share\\latest.json",
        )
        self.assertTrue(record["site_manifest"]["present"])
        self.assertEqual(len(record["site_manifest"]["sha256"]), update.PREFIX_LEN)
        logs = list((home / "logs").glob("update-*.json"))
        log = json.loads(logs[0].read_text(encoding="utf-8"))
        self.assertTrue(log["site_manifest"]["present"])
        self.assertNotIn("new-server", json.dumps(log))

    def test_invalid_share_sidecar_stops_update(self):
        latest, archive, data = make_package(self.base, "1.0.1")
        (latest.parent / install.UPDATE_MANIFEST_FILE).write_text(
            "# empty\n", encoding="utf-8"
        )
        home = make_home(self.base, "1.0.0", manifest=latest)
        with self.assertRaises(update.UpdateError) as ctx:
            update.run(home, yes=True, install_runner=fake_installer())
        self.assertEqual(ctx.exception.reason, "site_manifest_empty")
        self.assertEqual(
            (home / "current.txt").read_text(encoding="utf-8").strip(), "1.0.0"
        )

    def test_airgap_update_log_has_no_paths(self):
        home = make_home(self.base, "1.0.0")
        install.write_airgap_update(
            home,
            ROOT,
            from_version="1.0.0",
            to_version="1.0.1",
            result="ok",
            reason="installed",
            manifest_schema=4,
            manifest_sha256="a" * 64,
            archive_sha256="b" * 64,
            profile="client-setup",
            current_before="1.0.0",
            current_after="1.0.1",
        )
        latest = json.loads((home / "logs" / "airgap-latest.json").read_text(encoding="utf-8"))
        event = latest["last_update"]
        self.assertEqual(event["event"], "airgap.update")
        self.assertEqual(event["result"], "ok")
        self.assertEqual(event["details"]["manifest_sha256"], "a" * 12)
        self.assertNotIn(str(home), json.dumps(latest, ensure_ascii=False))

    def test_no_restart_is_passed_to_installer(self):
        latest, _, _ = make_package(self.base, "1.0.1")
        home = make_home(self.base, "1.0.0", manifest=latest)
        written: list[dict] = []
        update.run(home, yes=True, no_restart=True, install_runner=fake_installer(written))
        self.assertTrue(written[0]["no_restart"])

    def test_installer_lifecycle_is_logged(self):
        latest, _, _ = make_package(self.base, "1.0.1")
        home = make_home(self.base, "1.0.0", manifest=latest)
        lifecycle = {"before": {"running": True}, "stop": {"result": "stopped"}, "restart": {"result": "started"}}

        def runner(**kwargs):
            (home / "current.txt").write_text("1.0.1\n", encoding="utf-8")
            return {"version": "1.0.1", "app_lifecycle": lifecycle}

        record = update.run(home, yes=True, install_runner=runner)
        self.assertEqual(record["app_lifecycle"], lifecycle)
        log = json.loads(next((home / "logs").glob("update-*.json")).read_text(encoding="utf-8"))
        self.assertEqual(log["app_lifecycle"], lifecycle)

    def test_installed_but_restart_failed_is_a_warning(self):
        latest, _, _ = make_package(self.base, "1.0.1")
        home = make_home(self.base, "1.0.0", manifest=latest)

        def runner(**kwargs):
            (home / "current.txt").write_text("1.0.1\n", encoding="utf-8")
            return {"app_lifecycle": {"restart": {"ok": False, "reason": "restart_timeout"}}}

        with mock.patch.object(update.install, "write_airgap_update") as airgap:
            record = update.run(home, yes=True, install_runner=runner)
        self.assertEqual(record["result"], "warn")
        self.assertEqual(record["reason"], "restart_timeout")
        self.assertFalse(record["current_unchanged"])
        self.assertEqual(airgap.call_args.kwargs["result"], "warn")
        self.assertEqual(airgap.call_args.kwargs["reason"], "restart_timeout")
        self.assertEqual(airgap.call_args.kwargs["current_after"], "1.0.1")

    def test_same_version_is_noop(self):
        latest, _, _ = make_package(self.base, "1.0.0")
        home = make_home(self.base, "1.0.0", manifest=latest)
        called: list[dict] = []
        record = update.run(home, yes=True, install_runner=fake_installer(called))
        self.assertEqual(record["result"], "same")
        self.assertEqual(record["reason"], "same_version")
        self.assertEqual(called, [])
        self.assertEqual((home / "current.txt").read_text(encoding="utf-8").strip(), "1.0.0")

    def assert_manifest_failure(self, home: Path, *, reason: str, message_part: str) -> dict:
        with self.assertRaises(update.UpdateError) as ctx:
            update.run(home, yes=True, install_runner=fake_installer())
        self.assertEqual(ctx.exception.reason, reason)
        self.assertIn(message_part, ctx.exception.message)
        self.assertNotIn(str(self.base), ctx.exception.message)
        self.assertEqual((home / "current.txt").read_text(encoding="utf-8").strip(), "1.0.0")
        log = only_update_log(self, home)
        self.assertEqual(log["result"], "fail")
        self.assertEqual(log["reason"], reason)
        self.assertTrue(log["current_unchanged"])
        self.assertNotIn(str(self.base), json.dumps(log, ensure_ascii=False))
        latest = airgap_latest(home)
        self.assertEqual(latest["last_update"]["reason"], reason)
        self.assertIs(latest["checks"]["update_ok"], False)
        self.assertIsNone(latest["checks"]["rollback_ok"])
        self.assertNotIn(str(self.base), json.dumps(latest, ensure_ascii=False))
        return log

    def test_manifest_unset_is_logged(self):
        home = make_home(self.base, "1.0.0", unset_manifest=True)
        attach_app(home, "1.0.0")
        self.assert_manifest_failure(
            home,
            reason="manifest_missing",
            message_part="update.manifest",
        )

    def test_manifest_file_missing_is_logged(self):
        home = make_home(self.base, "1.0.0", manifest=self.base / "share" / "latest.json")
        attach_app(home, "1.0.0")
        self.assert_manifest_failure(
            home,
            reason="manifest_missing",
            message_part="見つかりません: latest.json",
        )

    def test_manifest_unreadable_is_logged(self):
        latest, _, _ = make_package(self.base, "1.0.1")
        home = make_home(self.base, "1.0.0", manifest=latest)
        attach_app(home, "1.0.0")
        real_read = Path.read_bytes

        def read_bytes(path: Path) -> bytes:
            if path == latest:
                raise PermissionError(13, "denied")
            return real_read(path)

        with mock.patch.object(Path, "read_bytes", read_bytes):
            self.assert_manifest_failure(
                home,
                reason="manifest_unreachable",
                message_part="読み取り権限",
            )

    def test_manifest_invalid_json_is_logged(self):
        latest = self.base / "latest.json"
        latest.write_text("{", encoding="utf-8")
        home = make_home(self.base, "1.0.0", manifest=latest)
        attach_app(home, "1.0.0")
        self.assert_manifest_failure(
            home,
            reason="manifest_invalid",
            message_part="JSON",
        )

    def test_archive_hash_mismatch(self):
        latest, _, data = make_package(self.base, "1.0.1")
        data["profiles"]["client-setup"]["sha256"] = "0" * 64
        latest.write_text(json.dumps(data), encoding="utf-8")
        home = make_home(self.base, "1.0.0", manifest=latest)
        with self.assertRaises(update.UpdateError) as ctx:
            update.run(home, yes=True, install_runner=fake_installer())
        self.assertEqual(ctx.exception.reason, "archive_hash")
        self.assertEqual((home / "current.txt").read_text(encoding="utf-8").strip(), "1.0.0")

    def test_archive_size_mismatch(self):
        latest, _, data = make_package(self.base, "1.0.1")
        data["profiles"]["client-setup"]["size"] += 1
        latest.write_text(json.dumps(data), encoding="utf-8")
        home = make_home(self.base, "1.0.0", manifest=latest)
        with self.assertRaises(update.UpdateError) as ctx:
            update.run(home, yes=True, install_runner=fake_installer())
        self.assertEqual(ctx.exception.reason, "archive_size")

    def test_manifest_changed_during_check(self):
        latest, _, _ = make_package(self.base, "1.0.1")
        home = make_home(self.base, "1.0.0", manifest=latest)
        original = install.sha256_file
        state = {"done": False}

        def fake_sha(path: Path) -> str:
            if not state["done"] and Path(path).suffix == ".zip":
                state["done"] = True
                data = json.loads(latest.read_text(encoding="utf-8"))
                data["published_at"] = "changed"
                latest.write_text(json.dumps(data), encoding="utf-8")
            return original(path)

        with mock.patch.object(install, "sha256_file", side_effect=fake_sha):
            with self.assertRaises(update.UpdateError) as ctx:
                update.run(home, yes=True, install_runner=fake_installer())
        self.assertEqual(ctx.exception.reason, "manifest_changed")

    def test_downgrade_is_refused(self):
        latest, _, _ = make_package(self.base, "1.0.0")
        home = make_home(self.base, "2.0.0", manifest=latest)
        with self.assertRaises(update.UpdateError) as ctx:
            update.run(home, yes=True, install_runner=fake_installer())
        self.assertEqual(ctx.exception.reason, "downgrade")

    def test_downgrade_can_be_allowed(self):
        latest, _, _ = make_package(self.base, "1.0.0")
        home = make_home(self.base, "2.0.0", manifest=latest)
        record = update.run(home, yes=True, allow_downgrade=True, install_runner=fake_installer())
        self.assertEqual(record["result"], "ok")
        self.assertEqual((home / "current.txt").read_text(encoding="utf-8").strip(), "1.0.0")

    def test_unsafe_zip_path(self):
        latest, _, _ = make_package(self.base, "1.0.1", unsafe_name="../escape.txt")
        home = make_home(self.base, "1.0.0", manifest=latest)
        with self.assertRaises(update.UpdateError) as ctx:
            update.run(home, yes=True, install_runner=fake_installer())
        self.assertEqual(ctx.exception.reason, "unsafe_zip")

    def test_inner_manifest_hash_mismatch(self):
        latest, _, data = make_package(self.base, "1.0.1")
        data["profiles"]["client-setup"]["manifest_sha256"] = "0" * 64
        latest.write_text(json.dumps(data), encoding="utf-8")
        home = make_home(self.base, "1.0.0", manifest=latest)
        with self.assertRaises(update.UpdateError) as ctx:
            update.run(home, yes=True, install_runner=fake_installer())
        self.assertEqual(ctx.exception.reason, "inner_manifest_hash")

    def test_inner_version_mismatch(self):
        latest, _, _ = make_package(self.base, "1.0.1", inner_version="9.9.9")
        home = make_home(self.base, "1.0.0", manifest=latest)
        with self.assertRaises(update.UpdateError) as ctx:
            update.run(home, yes=True, install_runner=fake_installer())
        self.assertEqual(ctx.exception.reason, "inner_manifest_version")

    def test_cancel(self):
        latest, _, _ = make_package(self.base, "1.0.1")
        home = make_home(self.base, "1.0.0", manifest=latest)
        record = update.run(home, yes=False, confirm=lambda _prompt: False, install_runner=fake_installer())
        self.assertEqual(record["result"], "cancel")
        self.assertEqual(record["reason"], "cancelled")
        self.assertEqual((home / "current.txt").read_text(encoding="utf-8").strip(), "1.0.0")

    def test_install_failure_keeps_current(self):
        latest, _, _ = make_package(self.base, "1.0.1")
        home = make_home(self.base, "1.0.0", manifest=latest)
        with self.assertRaises(update.UpdateError) as ctx:
            update.run(
                home,
                yes=True,
                install_runner=fake_installer(error=install.InstallError("broken")),
            )
        self.assertEqual(ctx.exception.reason, "install_failed")
        self.assertEqual((home / "current.txt").read_text(encoding="utf-8").strip(), "1.0.0")

    def test_profile_missing(self):
        latest, _, _ = make_package(self.base, "1.0.1")
        home = make_home(self.base, "1.0.0", profile="standalone", manifest=latest)
        with self.assertRaises(update.UpdateError) as ctx:
            update.run(home, yes=True, install_runner=fake_installer())
        self.assertEqual(ctx.exception.reason, "profile_missing")

    def test_unsafe_archive_path(self):
        latest, _, data = make_package(self.base, "1.0.1")
        data["profiles"]["client-setup"]["archive"] = "../x.zip"
        latest.write_text(json.dumps(data), encoding="utf-8")
        home = make_home(self.base, "1.0.0", manifest=latest)
        with self.assertRaises(update.UpdateError) as ctx:
            update.run(home, yes=True, install_runner=fake_installer())
        self.assertEqual(ctx.exception.reason, "unsafe_path")

    def test_log_does_not_contain_paths(self):
        latest, archive, _ = make_package(self.base, "1.0.1")
        home = make_home(self.base, "1.0.0", manifest=latest)
        for _ in range(3):
            update.run(home, yes=True, install_runner=fake_installer())
            (home / "current.txt").write_text("1.0.0\n", encoding="utf-8")
        logs = list((home / "logs").glob("update-*.json"))
        self.assertTrue(logs)
        text = "\n".join(path.read_text(encoding="utf-8") for path in logs)
        self.assertNotIn(str(home), text)
        self.assertNotIn(str(latest), text)
        self.assertNotIn(str(archive), text)


if __name__ == "__main__":
    unittest.main()
