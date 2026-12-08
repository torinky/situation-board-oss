"""scripts/check_ui_text.py の検査を、匿名の小さな入力で確かめる。

実行: PYTHONPATH=src python3 -m unittest discover -s tests -p "test_check_ui_text.py" -v
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_ui_text as ct  # noqa: E402


class StringRuleTest(unittest.TestCase):
    def codes(self, text: str) -> list[str]:
        return [finding.rule for finding in ct.check_string(text)]

    def test_full_width_alnum(self):
        self.assertIn("UI001", self.codes("１２３"))

    def test_half_width_kana(self):
        self.assertIn("UI002", self.codes("ｶﾀｶﾅ"))

    def test_exclamation(self):
        self.assertIn("UI003", self.codes("保存しました!"))

    def test_redundant_action(self):
        self.assertIn("UI004", self.codes("検査を実行"))

    def test_generic_error(self):
        self.assertIn("UI005", self.codes("更新に失敗しました"))

    def test_success_already(self):
        self.assertIn("UI006", self.codes("保存済み"))

    def test_kana_usage(self):
        self.assertIn("UI007", self.codes("下さい"))

    def test_direct_translation(self):
        self.assertIn("UI008", self.codes("あなたが保存します"))

    def test_double_negative(self):
        self.assertIn("UI009", self.codes("できないことはない"))

    def test_full_width_space_is_warning(self):
        findings = ct.check_string("保存\u3000しました")
        self.assertEqual([(f.rule, f.severity) for f in findings], [("UI010", "warning")])

    def test_repeated_please(self):
        text = "保存してください。更新してください。削除してください。"
        self.assertIn("UI011", self.codes(text))

    def test_long_sentence_is_warning(self):
        findings = ct.check_string("あ" * 141 + "。")
        self.assertIn(("UI012", "warning"), [(f.rule, f.severity) for f in findings])

    def test_clean_sentence(self):
        self.assertEqual(self.codes("保存しました。"), [])


class TargetTest(unittest.TestCase):
    def test_prompt_is_not_ui_text(self):
        self.assertFalse(ct.is_ui_text("TASK: 保存に失敗しました。"))

    def test_url_is_not_ui_text(self):
        self.assertFalse(ct.is_ui_text("https://example.com/保存"))

    def test_japanese_ui_text_is_target(self):
        self.assertTrue(ct.is_ui_text("保存しました。"))


class ButtonRuleTest(unittest.TestCase):
    def codes(self, label: str) -> list[str]:
        source = f"var b = el('button', 'x', '{label}');\n"
        return [finding.rule for finding in ct.check_buttons(source)]

    def test_button_period(self):
        self.assertIn("UI020", self.codes("保存。"))

    def test_button_yes_no(self):
        self.assertIn("UI021", self.codes("はい"))

    def test_button_suru(self):
        self.assertIn("UI022", self.codes("保存する"))

    def test_clean_button(self):
        self.assertEqual(self.codes("保存"), [])


class RawErrorTest(unittest.TestCase):
    def test_raw_error_concat_is_flagged(self):
        findings = ct.check_raw_error_codes("var x = '保存できません: ' + code;\n")
        self.assertEqual([f.rule for f in findings], ["UI030"])

    def test_english_only_error_code_is_flagged(self):
        findings = ct.check_raw_error_codes("settingsError = 'PermissionError';\n")
        self.assertEqual([f.rule for f in findings], ["UI030"])

    def test_mapped_error_is_clean(self):
        findings = ct.check_raw_error_codes("settingsFail(settingsErrorMessage(code));\n")
        self.assertEqual(findings, [])


class RepositoryTest(unittest.TestCase):
    def test_ignore_comment_skips_next_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "src" / "situation_board" / "web" / "app.js"
            target.parent.mkdir(parents=True)
            target.write_text(
                "// ui-text: ignore\nvar x = '更新に失敗しました';\n",
                encoding="utf-8",
            )
            findings, checked = ct.check_repository(root)
            self.assertEqual(findings, [])
            self.assertEqual(checked, 0)

    def test_html_attribute_is_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "mock" / "sample.html"
            target.parent.mkdir(parents=True)
            target.write_text(
                '<button aria-label="更新に失敗しました">x</button>\n',
                encoding="utf-8",
            )
            findings, checked = ct.check_repository(root)
            self.assertEqual(checked, 1)
            self.assertEqual([f.rule for f in findings], ["UI005"])

    def test_prompt_is_not_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "src" / "situation_board" / "web" / "app.js"
            target.parent.mkdir(parents=True)
            target.write_text(
                "var x = '保存しました。';\nvar y = 'TASK: 保存に失敗しました。';\n",
                encoding="utf-8",
            )
            findings, checked = ct.check_repository(root)
            self.assertEqual(findings, [])
            self.assertEqual(checked, 1)

    def test_main_returns_one_for_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "src" / "situation_board" / "web" / "app.js"
            target.parent.mkdir(parents=True)
            target.write_text("var x = '更新に失敗しました';\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                code = ct.main(["--root", str(root)])
            self.assertEqual(code, 1)


class PreCommitHookTest(unittest.TestCase):
    def test_hook_runs_ui_text_check(self):
        hook = ROOT / ".githooks" / "pre-commit"
        text = hook.read_text(encoding="utf-8")
        self.assertIn("scripts/check_ui_text.py", text)
        self.assertIn("git diff --cached", text)


if __name__ == "__main__":
    unittest.main()
