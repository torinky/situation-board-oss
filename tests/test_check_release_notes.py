from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_release_notes as checker  # noqa: E402


def write_release(root: Path, version: str, body: str, *, meta_version: str | None = None) -> Path:
    path = root / "docs" / "releases" / f"v{version}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "---\n"
        "status: active\n"
        "type: release\n"
        "owner: torinky\n"
        "updated: 2026-12-08\n"
        f'applies_to: v{version}\n'
        f'version: "{meta_version if meta_version is not None else version}"\n'
        "supersedes: []\n"
        "superseded_by: null\n"
        "---\n\n"
        f"# {version}\n\n"
        f"{body}\n",
        encoding="utf-8",
    )
    (root / "CHANGELOG.md").write_text(f"## [Unreleased]\n\n版数は {version}。\n", encoding="utf-8")
    return path


class CheckReleaseNotesTest(unittest.TestCase):
    def test_current_release_notes_pass(self) -> None:
        self.assertEqual(checker.check_repository(ROOT), [])

    def test_banned_term_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            path = write_release(root, "0.1.54", "1画面の状況盤です。")
            errors = checker.check_repository(root)
            self.assertTrue(any("状況盤" in error for error in errors), errors)
            self.assertTrue(any(path.name in error for error in errors), errors)

    def test_version_must_match_file_name(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            write_release(root, "0.1.54", "本文。", meta_version="0.1.53")
            errors = checker.check_repository(root)
            self.assertTrue(any("version" in error for error in errors), errors)

    def test_version_must_appear_in_changelog(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            write_release(root, "0.1.54", "本文。")
            (root / "CHANGELOG.md").write_text("## [Unreleased]\n", encoding="utf-8")
            errors = checker.check_repository(root)
            self.assertTrue(any("CHANGELOG" in error for error in errors), errors)

    def test_body_drops_front_matter(self) -> None:
        _, body = checker.split_front_matter("---\nversion: \"1\"\n---\n\n# 1\n\n本文。\n")
        self.assertEqual(body, "# 1\n\n本文。")

    def test_output_is_utf8_without_bom(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            path = write_release(root, "0.1.54", "本文。")
            out = root / "notes.md"
            code = checker.main(
                ["--root", str(root), "--body", str(path), "--output", str(out)]
            )
            self.assertEqual(code, 0)
            data = out.read_bytes()
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"))
            self.assertEqual(data.decode("utf-8"), "# 0.1.54\n\n本文。\n")

    def test_bom_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            path = write_release(root, "0.1.54", "本文。")
            path.write_text("\ufeff" + path.read_text(encoding="utf-8"), encoding="utf-8")
            errors = checker.check_repository(root)
            self.assertTrue(any("BOM" in error for error in errors), errors)


if __name__ == "__main__":
    unittest.main()
