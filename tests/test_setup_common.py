"""共通版の確認は匿名の小さな ZIP だけで行う。"""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from scripts import e2e_setup


class CommonSetupTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.latest = self.root / "latest"
        self.dest = self.root / "shared"

    def fixture(self, version, *, payload_hash=None, kit=None):
        common = self.latest / version / "common"
        common.mkdir(parents=True)
        archive = common / f"edgeai-dist-common-{version}.zip"
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as z:
            z.writestr("python/python/python.exe", version)
            z.writestr("python/python/Lib/site-packages/pywin32.version.txt", "311")
            z.writestr("other/unrelated", "unrelated")
        data = payload.getvalue()
        meta = {"profile":"common", "versions":{"kit":kit or version, "business-python":"3.14.11"},
                "sha256":{"payload/business.zip":payload_hash or hashlib.sha256(data).hexdigest()}}
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("release.json", json.dumps(meta))
            z.writestr("payload/business.zip", data)
        archive.with_suffix(".zip.sha256").write_text(hashlib.sha256(archive.read_bytes()).hexdigest())
        return archive

    def test_latest_is_numeric_and_uses_business_python(self):
        for version in ("20261220-80", "20261221-9", "20261221-10"):
            self.fixture(version)
        e2e_setup.prepare_common(self.latest, self.dest)
        self.assertEqual((self.dest / "bin/python/python/python.exe").read_text(), "20261221-10")
        self.assertFalse((self.dest / "bin/other").exists())

    def test_incomplete_latest_cannot_silently_use_an_older_kit(self):
        self.fixture("20261220-80")
        (self.latest / "20261221-1").mkdir()
        with self.assertRaises(SystemExit):
            e2e_setup.prepare_common(self.latest, self.dest)
        self.assertFalse(self.dest.exists())

    def test_outer_digest_version_and_payload_are_checked_before_extracting(self):
        for i, options in enumerate(({}, {"kit":"20261221-1"}, {"payload_hash":"0"*64}), 2):
            with self.subTest(i=i):
                archive = self.fixture(f"20261221-{i}", **options)
                if not options:
                    archive.with_suffix(".zip.sha256").write_text("0"*64)
                with self.assertRaises(SystemExit):
                    e2e_setup.prepare_common(self.latest, self.dest)
                self.assertFalse(self.dest.exists())
