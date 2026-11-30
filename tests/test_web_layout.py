"""画面の配置が、古いグリッド指定で崩れないことを静的に確かめる。

ブラウザを使わず、CSS の宣言だけを見る。
実行: python3 -m unittest discover -s tests -p "test_web_layout.py" -v
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "src" / "situation_board" / "web" / "sb.css"
JS = ROOT / "src" / "situation_board" / "web" / "sb.js"
MOCK_JS = ROOT / "mock" / "sb.js"
APP = ROOT / "src" / "situation_board" / "web" / "app.js"

_ICON_LITERAL = re.compile(r"icon\(\s*(?:[A-Za-z_$][\w$]*\s*\|\|\s*)?['\"]([a-z][\w-]*)['\"]\s*\)")
_ICON_BUTTON_LITERAL = re.compile(r"iconButton\(\s*['\"]([a-z][\w-]*)['\"]")
_ICONIZE_LITERAL = re.compile(r"iconize\([^,]+,\s*['\"]([a-z][\w-]*)['\"]")


def _icon_names(path: Path) -> tuple[set[str], set[str]]:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"var ICONS = \{(.*?)\n  \};", text, re.S)
    if match is None:
        raise AssertionError(f"ICONS の定義が見つからない: {path}")
    defined = set(re.findall(r"^\s*([A-Za-z][\w-]*):", match.group(1), re.M))
    used: set[str] = set()
    for pattern in (_ICON_LITERAL, _ICON_BUTTON_LITERAL, _ICONIZE_LITERAL):
        used |= set(pattern.findall(text))
    return defined, used


def _block(selector: str) -> str:
    text = CSS.read_text(encoding="utf-8")
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", text)
    return match.group(1) if match else ""


class LayoutTest(unittest.TestCase):
    def test_flex_children_do_not_use_named_grid_areas(self):
        # .sb-app は flex column。子に grid-area: brief などが残ると、
        # 2カラムの内側で別の列に飛ばされ、細いパネルになる。
        text = CSS.read_text(encoding="utf-8")
        names = ("head", "tele", "brief", "cols", "split", "foot")
        for match in re.finditer(r"([^{}]+)\{([^}]*)\}", text):
            selector, body = match.group(1), match.group(2)
            if not re.search(r"\.sb-(header|tele|brief|columns|split|footer)\b", selector):
                continue
            for name in names:
                self.assertNotIn(f"grid-area: {name}", body, selector)

    def test_dashboard_and_bottom_are_full_width_lanes(self):
        for selector in (".sb-dashboard", ".sb-bottom"):
            body = _block(selector)
            self.assertIn("grid-template-columns", body)
            self.assertEqual(body.count("minmax(0,"), 1, selector)
        self.assertIn("sb-brief-lanes", JS.read_text(encoding="utf-8"))

    def test_app_uses_flex_column(self):
        text = CSS.read_text(encoding="utf-8")
        self.assertIn("flex-direction: column", text)

    def test_split_does_not_open_first_item_and_has_fold_controls(self):
        text = JS.read_text(encoding="utf-8")
        self.assertNotIn("if (index === 0) { item.open = true; }", text)
        self.assertIn("topics.slice(0, 3)", text)
        self.assertIn("もっと見る（残り ' + (topics.length - 3)", text)
        self.assertIn("'もう見ない'", text)
        self.assertIn("sb-quote-toggle", text)

    def test_completion_candidate_is_visible_without_opening(self):
        text = JS.read_text(encoding="utf-8")
        css = CSS.read_text(encoding="utf-8")
        self.assertIn("completionCandidate", text)
        self.assertIn("完了候補", text)
        self.assertIn("is-completion-chip", text)
        self.assertIn("sb-completion-mark", text)
        self.assertIn("sb-completion-btn", text)
        self.assertIn("sb-completion-hint", text)
        self.assertIn("completion_source", text)
        self.assertIn("answered_by_reply", text)
        self.assertIn("回答あり（完了候補）", text)
        self.assertIn("AI 推定の完了", text)
        self.assertIn("latest_message_total", text)
        self.assertIn("thread_message_count", text)
        self.assertIn("@keyframes sb-completion-glow", css)
        self.assertIn("prefers-reduced-motion", css)

    def test_ai_tune_dialog_shows_automatic_status(self):
        text = APP.read_text(encoding="utf-8")
        self.assertIn("起動後にも裏で自動的に検査します", text)
        self.assertIn("起動後に自動で検査しています", text)
        self.assertIn("起動後の自動検査が終わりました", text)
        self.assertIn("renderLearned", text)
        self.assertIn("分類の実測", text)
        self.assertIn("items_ceiling", text)

    def test_card_has_thread_done_and_reveal_target(self):
        text = JS.read_text(encoding="utf-8")
        self.assertIn("data-thread-id", text)
        self.assertIn("SB_THREAD_TRIAGE", text)
        self.assertIn("このメールだけを非表示にします", text)
        self.assertIn("revealThread", text)

    def test_card_direction_uses_to_and_from(self):
        text = JS.read_text(encoding="utf-8")
        self.assertIn("fromMe ? 'TO' : 'FROM'", text)
        self.assertIn("FROM ' + show(t.last_from)", text)
        self.assertIn("caseLabels.join('、')", text)
        self.assertNotIn("strings(t.case_labels).slice(0, 2).forEach", text)

    def test_app_does_not_use_sbjs_add_helper(self):
        app = (ROOT / "src" / "situation_board" / "web" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("add(foot,", app)
        self.assertIn("foot.appendChild(cancel)", app)
        self.assertIn("foot.appendChild(ok)", app)

    def test_card_jump_links_use_one_icon(self):
        text = JS.read_text(encoding="utf-8")
        self.assertGreaterEqual(text.count("iconButton('card'"), 1)
        self.assertGreaterEqual(text.count("cardJumpButton("), 4)
        self.assertNotIn("sb-lens-src", text)
        self.assertNotIn("sb-note-jump", text)
        self.assertNotIn("'元: '", text)

    def test_range_is_plain_links(self):
        text = JS.read_text(encoding="utf-8")
        self.assertIn("sb-range-btn", text)
        self.assertIn("link.href = '?days='", text)
        self.assertNotIn("range.addEventListener('change'", text)

    def test_legacy_browser_has_fetch_and_promise_fallback(self):
        app = (ROOT / "src" / "situation_board" / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("window.Promise = SB_Promise", app)
        self.assertIn("window.fetch = function", app)
        self.assertIn("XMLHttpRequest", app)
        self.assertNotIn("new URLSearchParams", app)
        self.assertNotIn("new URL(", app)

    def test_actions_show_loading_and_sync_after_success(self):
        app = (ROOT / "src" / "situation_board" / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("function actionStart", app)
        self.assertIn("function syncSoon", app)
        self.assertIn("sb-busy", app)
        self.assertIn("setTimeout(pollView, 1200)", app)
        self.assertIn("sb-progress-lock", app)
        self.assertIn("hideProgress()", app)
        self.assertIn("!data.manual", app)
        self.assertIn("sb-bg-status", app)
        self.assertIn("lock_wait", (ROOT / "src" / "situation_board" / "server.py").read_text(encoding="utf-8"))

    def test_split_explains_action_and_can_complete_thread(self):
        text = JS.read_text(encoding="utf-8")
        self.assertIn("function topicActionText", text)
        self.assertIn("'要処置: ' + who", text)
        self.assertIn("チケット候補: ", text)
        self.assertIn("'スレッドを完了'", text)
        self.assertIn("分割候補ごと非表示", text)

    def test_auto_organize_settings_are_visible(self):
        for path in (JS, MOCK_JS):
            text = path.read_text(encoding="utf-8")
            self.assertIn("自動整理を続ける", text)
            self.assertIn("進み具合の表示", text)
        app = (ROOT / "src" / "situation_board" / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("自動整理中", app)
        self.assertIn("自動整理の進み具合", app)
        self.assertIn("ポートの変更は再起動後に反映されます", app)

    def test_literal_icon_names_are_defined(self):
        # icon() は未知の名前を黙って代替アイコンにしない。ここで落とす。
        for path in (JS, MOCK_JS):
            defined, used = _icon_names(path)
            missing = sorted(used - defined)
            self.assertEqual(missing, [], f"{path}: ICONS にない名前 {missing}")


if __name__ == "__main__":
    unittest.main()
