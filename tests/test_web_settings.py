"""設定画面のエラーコードが、日本語の文へ対応付いていることを静的に確かめる。

サーバは `ValueError` のコードや `OSError` の型名を返す。
画面はそのコードをそのまま出さず、原因と次の行動を日本語で示す。
実行: PYTHONPATH=src python3 -m unittest tests.test_web_settings -v
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "src" / "situation_board" / "web" / "sb.js"
SETTINGS = ROOT / "src" / "situation_board" / "settings.py"

DYNAMIC_CODES = {
    "identity_me",
    "identity_team",
    "identity_me_names",
    "identity_team_names",
    "organize_days",
    "organize_interval",
    "organize_summary",
    "organize_diff",
    "organize_batch",
}


def _mapping_keys() -> set[str]:
    text = JS.read_text(encoding="utf-8")
    match = re.search(r"var SETTINGS_ERROR_MESSAGES = \{(.*?)\n  \};", text, re.S)
    if match is None:
        raise AssertionError("SETTINGS_ERROR_MESSAGES が見つからない")
    return set(re.findall(r"^\s*'([^']+)':", match.group(1), re.M))


def _prefixes() -> set[str]:
    text = JS.read_text(encoding="utf-8")
    match = re.search(r"var SETTINGS_ERROR_PREFIXES = \[(.*?)\n  \];", text, re.S)
    if match is None:
        raise AssertionError("SETTINGS_ERROR_PREFIXES が見つからない")
    return set(re.findall(r"\['([^']+)'", match.group(1)))


class SettingsErrorTextTest(unittest.TestCase):
    def test_every_literal_server_code_has_japanese_message(self):
        text = SETTINGS.read_text(encoding="utf-8")
        codes = set(re.findall(r'raise ValueError\("([^"]+)"\)', text))
        codes |= DYNAMIC_CODES
        keys = _mapping_keys()
        prefixes = _prefixes()
        for code in sorted(codes):
            self.assertTrue(
                code in keys or code in prefixes,
                f"日本語の文がない設定エラーコード: {code}",
            )

    def test_prompt_contract_uses_prefix_message(self):
        self.assertIn("prompt_contract:", _prefixes())

    def test_raw_error_concatenation_is_gone(self):
        text = JS.read_text(encoding="utf-8")
        self.assertNotIn("'保存できません: ' +", text)
        self.assertNotIn("'設定を読み込めません: ' +", text)

    def test_identity_editor_uses_labels_for_all_groups(self):
        text = JS.read_text(encoding="utf-8")
        self.assertNotIn("function identityTagList", text)
        self.assertIn("out[groupId].groups = identityGroupsFromPairs(out[groupId]);", text)
        self.assertIn("card.appendChild(identityLabelGroups(draft, group));", text)
        self.assertIn("var groups = Array.isArray(value.groups) && value.groups.length", text)
        self.assertIn("function identityLabelProblem", text)
        self.assertIn("表示名（ラベル）を入れてください。", text)

    def test_card_classification_adds_team_to_label_groups(self):
        text = JS.read_text(encoding="utf-8")
        start = text.index("function applyPendingClassify")
        end = text.index("function settingsButton", start)
        block = text[start:end]
        self.assertIn("group.groups = group.groups || []", block)
        self.assertIn("target.addresses.push(candidate.email)", block)
        self.assertNotIn("group.addresses.push(candidate.email)", block)

    def test_mock_card_classification_uses_label_groups(self):
        mock = (ROOT / "mock" / "sb.js").read_text(encoding="utf-8")
        start = mock.index("function classifyFromCard")
        end = mock.index("function recipientChip", start)
        block = mock[start:end]
        self.assertIn("entry.groups = entry.groups || []", block)
        self.assertIn("found.addresses.push(email)", block)
        self.assertNotIn("entry.addresses.push(email)", block)

    def test_unknown_code_is_kept_only_in_details(self):
        text = JS.read_text(encoding="utf-8")
        self.assertIn("SETTINGS_UNKNOWN_MESSAGE", text)
        self.assertIn("settingsErrorNeedsCode", text)
        self.assertIn("sb-settings-error-detail", text)
        self.assertIn("settingsErrorWithCode", text)


if __name__ == "__main__":
    unittest.main()
