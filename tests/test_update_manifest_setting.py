"""配布先設定 (update.manifest) の読み込みと上書きのテスト。"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALL_SPEC = importlib.util.spec_from_file_location(
    "sb_install_manifest_setting", ROOT / "packaging" / "install.py"
)
assert INSTALL_SPEC and INSTALL_SPEC.loader
install = importlib.util.module_from_spec(INSTALL_SPEC)
INSTALL_SPEC.loader.exec_module(install)

UPDATE_SPEC = importlib.util.spec_from_file_location(
    "sb_update_manifest_setting", ROOT / "packaging" / "update.py"
)
assert UPDATE_SPEC and UPDATE_SPEC.loader
update = importlib.util.module_from_spec(UPDATE_SPEC)
UPDATE_SPEC.loader.exec_module(update)


class ReadUpdateManifestTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.source = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text: str, *, encoding: str = "utf-8") -> None:
        (self.source / install.UPDATE_MANIFEST_FILE).write_text(text, encoding=encoding)

    def test_missing_file_is_none(self):
        self.assertIsNone(install.read_update_manifest(self.source))

    def test_one_line_with_comments_and_bom(self):
        self.write("\ufeff# 配布先\n\n  \\\\server\\share\\latest.json  \n")
        self.assertEqual(
            install.read_update_manifest(self.source),
            "\\\\server\\share\\latest.json",
        )

    def test_empty_file_is_rejected(self):
        self.write("# only a comment\n\n")
        with self.assertRaises(install.SiteManifestError) as ctx:
            install.read_update_manifest(self.source)
        self.assertEqual(ctx.exception.reason, "site_manifest_empty")

    def test_two_paths_are_rejected(self):
        self.write("\\\\a\\latest.json\n\\\\b\\latest.json\n")
        with self.assertRaises(install.SiteManifestError) as ctx:
            install.read_update_manifest(self.source)
        self.assertEqual(ctx.exception.reason, "site_manifest_multiple")

    def test_url_is_rejected(self):
        self.write("https://example.invalid/latest.json\n")
        with self.assertRaises(install.SiteManifestError) as ctx:
            install.read_update_manifest(self.source)
        self.assertEqual(ctx.exception.reason, "site_manifest_invalid")

    def test_value_is_not_in_message(self):
        self.write("\\\\secret-host\\share\\latest.json\n\\\\other-host\\share\\latest.json\n")
        with self.assertRaises(install.SiteManifestError) as ctx:
            install.read_update_manifest(self.source)
        self.assertNotIn("secret-host", str(ctx.exception))


class UpdateManifestActionTest(unittest.TestCase):
    def test_first_install_applies(self):
        self.assertEqual(
            install.update_manifest_action(
                None, "1.0.0", site_exists=False, present=True
            ),
            (True, "first_install"),
        )

    def test_new_version_applies(self):
        self.assertEqual(
            install.update_manifest_action(
                "1.0.0", "1.0.1", site_exists=True, present=True
            ),
            (True, "new_version"),
        )

    def test_same_version_does_not_apply_without_flag(self):
        self.assertEqual(
            install.update_manifest_action(
                "1.0.0", "1.0.0", site_exists=True, present=True
            ),
            (False, "same_version"),
        )

    def test_same_version_applies_with_flag(self):
        self.assertEqual(
            install.update_manifest_action(
                "1.0.0",
                "1.0.0",
                site_exists=True,
                present=True,
                apply_site=True,
            ),
            (True, "apply_site"),
        )

    def test_downgrade_does_not_apply(self):
        self.assertEqual(
            install.update_manifest_action(
                "1.0.1", "1.0.0", site_exists=True, present=True
            ),
            (False, "downgrade"),
        )

    def test_no_sidecar_does_not_apply(self):
        self.assertEqual(
            install.update_manifest_action(
                None, "1.0.0", site_exists=False, present=False
            ),
            (False, "missing"),
        )


class EnsureRuntimeUpdateManifestTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.app = self.home / "app"
        (self.app / "config").mkdir(parents=True)
        (self.app / "config" / "site.example.json").write_text(
            json.dumps(
                {
                    "app": {"data_dir": "old"},
                    "sources": {"outlook": {"enabled": True, "mode": "auto"}},
                }
            ),
            encoding="utf-8",
        )
        self.site = self.home / "site" / "config.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_site_gets_manifest(self):
        created = install.ensure_runtime(
            self.home, self.app, update_manifest="\\\\server\\share\\latest.json"
        )
        self.assertTrue(created)
        data = json.loads(self.site.read_text(encoding="utf-8"))
        self.assertEqual(data["update"]["manifest"], "\\\\server\\share\\latest.json")

    def test_existing_site_is_kept_without_overwrite(self):
        self.site.parent.mkdir(parents=True)
        self.site.write_text(
            json.dumps(
                {
                    "update": {"manifest": "\\\\old\\latest.json"},
                    "sources": {"outlook": {"folders": ["all"]}},
                }
            ),
            encoding="utf-8",
        )
        install.ensure_runtime(
            self.home,
            self.app,
            update_manifest="\\\\new\\latest.json",
            overwrite_update_manifest=False,
        )
        data = json.loads(self.site.read_text(encoding="utf-8"))
        self.assertEqual(data["update"]["manifest"], "\\\\old\\latest.json")
        self.assertEqual(list((self.home / "site").glob("config.json.bak-*")), [])

    def test_existing_site_is_overwritten_with_backup(self):
        self.site.parent.mkdir(parents=True)
        self.site.write_text(
            json.dumps(
                {
                    "marker": "keep",
                    "update": {"enabled": False, "manifest": "\\\\old\\latest.json"},
                }
            ),
            encoding="utf-8",
        )
        install.ensure_runtime(
            self.home,
            self.app,
            update_manifest="\\\\new\\latest.json",
            overwrite_update_manifest=True,
        )
        data = json.loads(self.site.read_text(encoding="utf-8"))
        self.assertEqual(data["marker"], "keep")
        self.assertEqual(data["update"]["enabled"], False)
        self.assertEqual(data["update"]["manifest"], "\\\\new\\latest.json")
        backups = list((self.home / "site").glob("config.json.bak-*"))
        self.assertEqual(len(backups), 1)
        backed_up = json.loads(backups[0].read_text(encoding="utf-8"))
        self.assertEqual(backed_up["update"]["manifest"], "\\\\old\\latest.json")

    def test_existing_non_dict_update_is_rejected(self):
        self.site.parent.mkdir(parents=True)
        self.site.write_text(json.dumps({"update": "broken"}), encoding="utf-8")
        with self.assertRaises(install.InstallError):
            install.ensure_runtime(
                self.home,
                self.app,
                update_manifest="\\\\new\\latest.json",
                overwrite_update_manifest=True,
            )


class SetUpdateManifestTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.site = self.home / "site" / "config.json"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, data: dict) -> None:
        self.site.parent.mkdir(parents=True, exist_ok=True)
        self.site.write_text(json.dumps(data), encoding="utf-8")

    def test_changes_only_manifest_and_backs_up(self):
        self.write(
            {
                "marker": "keep",
                "update": {"enabled": False, "manifest": "\\\\old\\latest.json"},
            }
        )
        result = install.set_update_manifest(self.home, "\\\\new\\latest.json")
        self.assertTrue(result["changed"])
        data = json.loads(self.site.read_text(encoding="utf-8"))
        self.assertEqual(data["marker"], "keep")
        self.assertEqual(data["update"]["enabled"], False)
        self.assertEqual(data["update"]["manifest"], "\\\\new\\latest.json")
        backups = list((self.home / "site").glob("config.json.bak-*"))
        self.assertEqual(len(backups), 1)

    def test_same_value_does_not_write_or_back_up(self):
        self.write({"update": {"manifest": "\\\\same\\latest.json"}})
        result = install.set_update_manifest(self.home, "\\\\same\\latest.json")
        self.assertFalse(result["changed"])
        self.assertEqual(list((self.home / "site").glob("config.json.bak-*")), [])

    def test_missing_site_is_rejected(self):
        with self.assertRaises(install.InstallError):
            install.set_update_manifest(self.home, "\\\\new\\latest.json")

    def test_invalid_value_is_rejected(self):
        self.write({"update": {"manifest": "\\\\old\\latest.json"}})
        with self.assertRaises(install.SiteManifestError):
            install.set_update_manifest(self.home, "https://example.invalid/latest.json")


class SetManifestCommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.site = self.home / "site" / "config.json"
        self.site.parent.mkdir(parents=True)
        self.site.write_text(
            json.dumps({"update": {"manifest": "\\\\old\\latest.json"}}),
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_update_command_changes_value(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = update.main(
                ["--home", str(self.home), "--set-manifest", "\\\\new\\latest.json"]
            )
        self.assertEqual(code, 0)
        self.assertIn("更新先を変更しました", out.getvalue())
        data = json.loads(self.site.read_text(encoding="utf-8"))
        self.assertEqual(data["update"]["manifest"], "\\\\new\\latest.json")

    def test_update_command_rejects_manifest_conflict(self):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = update.main(
                [
                    "--home",
                    str(self.home),
                    "--set-manifest",
                    "\\\\new\\latest.json",
                    "--manifest",
                    "\\\\other\\latest.json",
                ]
            )
        self.assertEqual(code, 2)
        self.assertIn("同時に使えません", err.getvalue())

    def test_install_command_changes_value(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = install.main(
                ["--home", str(self.home), "--set-manifest", "\\\\new\\latest.json"]
            )
        self.assertEqual(code, 0)
        self.assertIn("更新先を変更しました", out.getvalue())
        data = json.loads(self.site.read_text(encoding="utf-8"))
        self.assertEqual(data["update"]["manifest"], "\\\\new\\latest.json")


if __name__ == "__main__":
    unittest.main()
