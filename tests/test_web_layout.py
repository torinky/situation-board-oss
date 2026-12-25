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

    def test_panel_header_wraps_instead_of_squeezing_the_question(self):
        # 幅が足りないときに nowrap のままだと、問いが1文字幅まで縮み、
        # パネルヘッダだけが縦に伸びる。
        body = _block(".sb-panel-head")
        self.assertIn("flex-wrap: wrap", body)
        self.assertIn("gap: var(--sb-space-1) var(--sb-space-3)", body)

    def test_focus_row_subject_does_not_overlap_other_cells(self):
        # 拡大表示の行では、長い件名をセルの中で省略し、隣のセルにかぶらせない。
        js = JS.read_text(encoding="utf-8")
        css = CSS.read_text(encoding="utf-8")
        mock_css = (ROOT / "mock" / "sb.css").read_text(encoding="utf-8")
        self.assertIn("el('span', 'sb-ft-cell ' + cls)", js)
        self.assertIn("el('span', 'sb-subject', show(t.subject))", js)
        for source in (css, mock_css):
            cell = re.search(r"\.sb-ft-cell\s*\{([^}]*)\}", source)
            self.assertIsNotNone(cell)
            for declaration in (
                "min-inline-size: 0",
                "overflow: hidden",
                "text-overflow: ellipsis",
                "white-space: nowrap",
            ):
                self.assertIn(declaration, cell.group(1))
        subject = re.search(r"\.sb-ft-subject\s*\{([^}]*)\}", css)
        self.assertIsNotNone(subject)
        self.assertIn("display: flex", subject.group(1))
        subject_text = re.search(r"\.sb-ft-subject \.sb-subject\s*\{([^}]*)\}", css)
        self.assertIsNotNone(subject_text)
        for declaration in (
            "overflow: hidden",
            "text-overflow: ellipsis",
            "white-space: nowrap",
        ):
            self.assertIn(declaration, subject_text.group(1))

    def test_identity_names_are_edited_as_labels(self):
        # 表示名は「山田 太郎」のように空白を含む。タグ入力で分割しない。
        text = JS.read_text(encoding="utf-8")
        self.assertNotIn("function identityTagList", text)
        self.assertIn("function identityLabelGroups", text)
        self.assertIn("card.appendChild(identityLabelGroups(draft, group));", text)
        self.assertIn("labelGroup.label = labelInput.value;", text)

    def test_fallback_summary_shows_mode_in_header_once(self):
        for path in (JS, MOCK_JS):
            text = path.read_text(encoding="utf-8")
            self.assertIn("AI を使わない要約", text)
            self.assertNotIn("AI を使わずに作った要約", text)
            self.assertNotIn("AI は未接続", text)
        self.assertIn("if (w.status === 'stale')", JS.read_text(encoding="utf-8"))

    def test_split_does_not_open_first_item_and_has_fold_controls(self):
        text = JS.read_text(encoding="utf-8")
        self.assertNotIn("if (index === 0) { item.open = true; }", text)
        self.assertIn("topics.slice(0, 3)", text)
        self.assertIn("もっと見る（残り ' + (topics.length - 3)", text)
        self.assertIn("split-more:", text)
        self.assertIn("'閉じる'", text)
        self.assertNotIn("'もう見ない'", text)
        self.assertIn("sb-quote-toggle", text)

    def test_completion_candidate_is_visible_without_opening(self):
        text = JS.read_text(encoding="utf-8")
        css = CSS.read_text(encoding="utf-8")
        self.assertIn("completionCandidate", text)
        self.assertIn("完了候補", text)
        self.assertIn("is-completion-chip", text)
        self.assertIn("sb-completion-mark", text)

    def test_report_lines_use_kind_icons(self):
        text = JS.read_text(encoding="utf-8")
        self.assertIn("var kind = line.kind === 'done' ? 'done' : line.kind === 'risk' ? 'risk' : 'decision'", text)
        self.assertIn("add(kindBox, icon(kind), el('span', null, label))", text)
        self.assertNotIn(
            "row.appendChild(el('span', 'sb-kind is-' + (line.kind === 'done' ? 'done' : line.kind === 'risk' ? 'risk' : 'decision')",
            text,
        )

    def test_nested_details_use_their_own_summary_state(self):
        css = CSS.read_text(encoding="utf-8")
        mock = (ROOT / "mock" / "sb.css").read_text(encoding="utf-8")
        for source in (css, mock):
            self.assertIn("details[open] > summary .sb-when-open", source)
            self.assertIn("details[open] > summary .sb-when-closed", source)
            self.assertNotIn("details[open] .sb-when-open", source)
            self.assertNotIn("details[open] .sb-when-closed", source)

    def test_folder_display_matches_mock(self):
        text = JS.read_text(encoding="utf-8")
        css = CSS.read_text(encoding="utf-8")
        self.assertIn("function folderChip", text)
        self.assertIn("kv(dl, 'フォルダ'", text)
        self.assertIn("isDefaultInbox", text)
        self.assertIn(".sb-chip.is-folder", css)
        self.assertIn("sb-completion-btn", text)
        self.assertIn("sb-completion-hint", text)
        self.assertIn("completion_source", text)
        self.assertIn("answered_by_reply", text)
        self.assertIn("'回答あり'", text)
        self.assertNotIn("回答あり（完了候補）", text)
        self.assertIn("AI 推定の完了", text)
        self.assertIn("latest_message_total", text)
        self.assertIn("thread_message_count", text)
        self.assertIn("@keyframes sb-completion-glow", css)
        self.assertIn('data-sb-motion="reduce"', css)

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
        self.assertIn("'sb-chip is-to', 'TO'", text)
        self.assertIn("'sb-chip is-from', 'FROM'", text)
        self.assertIn("toChip.title = '最新の送信先'", text)
        self.assertIn("fromChip.title = '最新の送信者'", text)
        self.assertIn("caseLabels.join('、')", text)
        self.assertNotIn("strings(t.case_labels).slice(0, 2).forEach", text)

    def test_returned_from_hidden_shows_new_inbound_chip(self):
        text = JS.read_text(encoding="utf-8")
        mock = (ROOT / "mock" / "sb.js").read_text(encoding="utf-8")
        for source in (text, mock):
            self.assertIn("t.returned_from_hidden === 'new_inbound'", source)
            self.assertIn("'完了後に新着'", source)

    def test_sent_detail_shows_recipients_without_self_addressed(self):
        text = JS.read_text(encoding="utf-8")
        mock = (ROOT / "mock" / "sb.js").read_text(encoding="utf-8")
        for source in (text, mock):
            # 送信メールでは「自分宛」を出さず、送信先だけを出す。
            self.assertIn("// 送信メールの詳細は送信先だけを出す", source)
            self.assertIn("if (!fromMe && t.addressed === 'cc')", source)
            self.assertIn(
                "kv(dl, '宛先', t.addressed === 'to' ? '自分宛（TO）'",
                source,
            )

    def test_wait_card_shows_recipients_and_latest_received(self):
        text = JS.read_text(encoding="utf-8")
        css = CSS.read_text(encoding="utf-8")
        self.assertIn("最新の送信先", text)
        self.assertIn("最新の受信", text)
        self.assertIn("strings(t.last_to)", text)
        self.assertIn("strings(t.last_cc)", text)
        self.assertIn("sb-latest-toggle", text)
        self.assertIn("もっと見る", text)
        self.assertIn("animateHeight", text)
        self.assertNotIn("kv(dl, '相手'", text)
        self.assertIn(".sb-latest-toggle", css)
        self.assertIn("min-height: 44px", css)
        self.assertIn("overflow-wrap: anywhere", css)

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

    def test_settings_toast_and_decision_labels_are_plain(self):
        app = APP.read_text(encoding="utf-8")
        self.assertIn("設定を保存しました。分類は次回の更新で反映されます。", app)
        self.assertIn("設定を保存しました。AI 要約を更新しています。", app)
        self.assertIn("設定を保存しました。AI を使わない要約を表示しています。", app)
        self.assertIn("AI 要約は後で更新します", app)
        self.assertIn("summary_refresh === 'started'", app)
        text = JS.read_text(encoding="utf-8")
        self.assertIn("rule: 'ルール'", text)
        self.assertIn("knn: '類似'", text)
        self.assertIn("llm: 'AI'", text)
        self.assertIn("本文の語句で判定", text)
        self.assertIn("AI による判定", text)
        self.assertIn("判定の理由: ", text)

    def test_confidence_meter_has_no_visible_label(self):
        for path in (JS, MOCK_JS):
            text = path.read_text(encoding="utf-8")
            self.assertIn("rule: 'ルール'", text, str(path))
            self.assertIn("knn: '類似'", text, str(path))
            self.assertIn("llm: 'AI'", text, str(path))
            self.assertNotIn("'AI 確信度 ' + CONF[level]", text, str(path))
            self.assertNotIn("（AI の確信度: ' + CONF", text, str(path))
            self.assertIn("c.setAttribute('role', 'img')", text, str(path))
            self.assertIn("c.setAttribute('aria-label', label)", text, str(path))

    def test_removed_ai_less_summary_phrase(self):
        paths = [ROOT / "AGENTS.md", ROOT / "README.md"]
        for folder in ("src", "tests", "docs", "mock", "config"):
            paths.extend(
                path
                for path in (ROOT / folder).rglob("*")
                if path.is_file() and path.suffix in {".py", ".md", ".js", ".json"}
            )
        old_label = "決定的" + "な要約"
        old_short = "決定的" + "要約"
        for path in paths:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(old_label, text, str(path))
            self.assertNotIn(old_short, text, str(path))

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

    def test_folder_settings_show_hierarchy(self):
        text = JS.read_text(encoding="utf-8")
        self.assertIn("function settingsFolderLabel", text)
        self.assertIn("parts.join(' / ')", text)
        self.assertIn("取得するフォルダ", text)
        self.assertIn("sb-settings-folder-list", text)

    def test_settings_match_mode_and_compact_layout(self):
        text = JS.read_text(encoding="utf-8")
        css = CSS.read_text(encoding="utf-8")
        for phrase in (
            "function identityModeSwitch",
            "function identityMatchModeOf",
            "out[groupId].match_mode = identityMatchModeOf(value)",
            "out[groupId].match_mode = identityMatchModeOf(raw)",
            "sb-settings-mode-btn",
            "sb-settings-mode-static",
            "メールアドレス",
            "name@example.invalid",
            "同じドメインの相手を、このグループとして扱います。",
            "メールアドレスが完全に一致する相手だけを、このグループとして扱います。",
            "sb-settings-panels",
            "sb-settings-nav",
            "キャンセル",
        ):
            self.assertIn(phrase, text)
        for phrase in (
            "height: min(720px, calc(100vh - 2rem))",
            "grid-template-columns: 13rem minmax(0, 1fr)",
            ".sb-settings-panels {",
            "overflow-y: auto",
            ".sb-settings-mode-btn.is-selected",
            ".sb-settings-nav-btn.is-selected",
            "min-height: 44px",
            "@media (max-width: 760px)",
            "@media (max-width: 640px)",
        ):
            self.assertIn(phrase, css)

    def test_schedule_open_event_uses_backend_action(self):
        text = JS.read_text(encoding="utf-8")
        for phrase in (
            "function sched2OpenEventButton",
            "action.kind !== 'open_event'",
            "typeof window.SB_OPEN_EVENT !== 'function'",
            "window.SB_OPEN_EVENT(action)",
            "button.title = 'Outlook で開く'",
            "button.setAttribute('aria-label', 'Outlook で開く')",
            "icon('external')",
            "sched2OpenEventButton(e, 'sb-sched2-card-open')",
        ):
            self.assertIn(phrase, text)
        self.assertGreaterEqual(text.count("sched2OpenEventButton("), 5)
        # 生の ID は action の中だけに置き、DOM や表示文へ出さない。
        self.assertNotIn("entry_id", text)
        self.assertNotIn("store_id", text)

    def test_schedule_short_card_expands_for_open_action(self):
        text = CSS.read_text(encoding="utf-8")
        for phrase in (
            ".sb-sched2-eventopen",
            ".sb-sched2-event:hover .sb-sched2-eventopen",
            ".sb-sched2-event:focus-within .sb-sched2-eventopen",
            "min-height: 60px",
            "z-index: 60 !important",
            "min-height: 32px",
            "inset: -6px -2px",
            ".sb-sched2-card-open",
            ".sb-sched2-actions .sb-sched-open::after",
        ):
            self.assertIn(phrase, text)

    def test_literal_icon_names_are_defined(self):
        # icon() は未知の名前を黙って代替アイコンにしない。ここで落とす。
        for path in (JS, MOCK_JS):
            defined, used = _icon_names(path)
            missing = sorted(used - defined)
            self.assertEqual(missing, [], f"{path}: ICONS にない名前 {missing}")

    def test_about_links_are_static_public_pages(self):
        # 社内の URL や利用者の設定を混ぜず、公開リポジトリの固定リンクだけを置く。
        for path in (JS, MOCK_JS):
            text = path.read_text(encoding="utf-8")
            self.assertIn(
                "var APP_HOME_URL = 'https://github.com/torinky/situation-board-oss';",
                text,
            )
            self.assertIn("link.target = '_blank';", text)
            self.assertIn("link.rel = 'noopener noreferrer';", text)
            for label in ('使い方と仕様', '変更点', '不具合の報告', 'ライセンスと同梱物'):
                self.assertIn(label, text)
        text = JS.read_text(encoding="utf-8")
        self.assertIn("openUpdateTab('about');", text)

    def test_about_text_matches_mock(self):
        src = JS.read_text(encoding="utf-8")
        mock = MOCK_JS.read_text(encoding="utf-8")
        for phrase in (
            'メールを読み取り、3つの分類と1日の要約を1枚で見せます。'
            'メールの送信、削除、移動はしません。',
            '不具合を連絡するときは、このバージョンを伝えてください。',
            'インターネットに接続していない端末では開けません。'
            'URL を控えて、接続できる端末で開いてください。',
            'MIT または Apache-2.0 で公開しています。'
            '同梱するソフトウェアの著作権表示もここにあります。',
        ):
            self.assertIn(phrase, src)
            self.assertIn(phrase, mock)


if __name__ == "__main__":
    unittest.main()
