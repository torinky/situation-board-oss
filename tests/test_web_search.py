"""検索画面の契約を静的に確かめる。

検索はヘッダーに常時表示し、/api/search（FTS5 索引）の結果で盤面を絞り込む。
ブラウザを使わず、JS と CSS の宣言だけを見る。

実行: python3 -m unittest discover -s tests -p "test_web_search.py" -v
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "src" / "situation_board" / "web" / "sb.js"
CSS = ROOT / "src" / "situation_board" / "web" / "sb.css"

SEARCH_START = "// ---- 検索 ----"
SEARCH_END = "function roleSelect("


def _block(selector: str) -> str:
    text = CSS.read_text(encoding="utf-8")
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", text)
    return match.group(1) if match else ""


class SearchUiTest(unittest.TestCase):
    def setUp(self):
        self.js = JS.read_text(encoding="utf-8")
        self.css = CSS.read_text(encoding="utf-8")

    def search_code(self) -> str:
        start = self.js.index(SEARCH_START)
        end = self.js.index(SEARCH_END, start)
        return self.js[start:end]

    def test_header_has_always_visible_search(self):
        self.assertIn("h.appendChild(searchBar());", self.js)
        self.assertIn("function searchBar()", self.js)
        self.assertIn("el('form', 'sb-searchbar')", self.js)
        self.assertIn("input.placeholder = 'メール・課題・要約・予定を検索'", self.js)
        self.assertIn("input.setAttribute('aria-label', '検索')", self.js)
        self.assertNotIn("actions.appendChild(searchPanel())", self.js)
        self.assertNotIn("function searchPanel()", self.js)
        self.assertNotIn("function searchResultsPanel()", self.js)

    def test_search_help_is_a_tooltip_not_always_visible(self):
        code = self.search_code()
        self.assertIn(
            "input.title = '空白で絞り込み、OR でいずれか、-語 で除外します。';",
            code,
        )
        self.assertIn("input.setAttribute('aria-description', input.title);", code)
        self.assertNotIn("'sb-search-help'", code)
        self.assertNotIn(".sb-search-help", self.css)

    def test_search_uses_fts_api_instead_of_local_matching(self):
        code = self.search_code()
        self.assertIn("'/api/search?q='", code)
        self.assertIn("window.fetch(url, options)", code)
        self.assertIn("AbortController", code)
        self.assertIn("options.signal = controller.signal;", code)
        self.assertIn("encodeURIComponent(text)", code)
        self.assertIn("scopes=", code)
        self.assertIn("fields=", code)
        self.assertNotIn("function searchMatches(", code)
        self.assertIn("function searchFacets(d)", code)
        self.assertIn("検索そのものは /api/search（FTS5 索引）に任せ", code)

    def test_debounce_abort_and_stale_response(self):
        code = self.search_code()
        self.assertIn("SEARCH_TIMER", code)
        self.assertIn("SEARCH_CONTROLLER.abort();", code)
        self.assertIn("SEARCH_SEQ", code)
        self.assertIn("}, 200);", code)
        self.assertIn("runSearch(SEARCH_QUERY, true);", code)
        self.assertIn("if (seq !== SEARCH_SEQ) { return; }", code)
        self.assertIn("error.name === 'AbortError'", code)
        self.assertIn("cancelSearch();", code)

    def test_api_results_filter_the_board_by_key(self):
        code = self.search_code()
        self.assertIn("function applySearchFilter(hits, route)", code)
        self.assertIn("clientEvent('search_filter', { panels: panelCounts, total: hits.length, route:route })", code)
        self.assertIn("function clearSearchFilter()", code)
        self.assertIn("var key = str(hit.key) || str(hit.id) || '';", code)
        self.assertIn("node.hidden = !matched;", code)
        self.assertIn("if (!matched || !matched.length) { return; }", code)
        self.assertIn("data-search-key", code)
        self.assertIn("data-search-panel", code)
        self.assertIn("data-search-count", code)
        self.assertIn("data-search-empty", code)

    def test_search_covers_all_panels_and_fields(self):
        code = self.search_code()
        for token in (
            "mail:",
            "brief:",
            "weekly:",
            "split:",
            "schedule:",
            "SEARCH_SCOPES",
            "SEARCH_FIELDS",
            "'完了・非表示'",
        ):
            self.assertIn(token, code, token)
        for field in (
            "subject", "excerpt", "sender", "folder", "category", "ticket", "due"
        ):
            self.assertIn(field + ":", code, field)
        self.assertIn("searchEventKey(e)", code)
        self.assertIn("splits", code)
        self.assertIn("schedule", code)

    def test_scopes_and_fields_are_sent_to_api(self):
        code = self.search_code()
        self.assertIn("function searchQueryParams()", code)
        self.assertIn("scopes.push(meta.key)", code)
        self.assertIn("fields.push(field)", code)
        self.assertIn("selected.scopes.join(',')", code)
        self.assertIn("selected.fields.join(',')", code)

    def test_hidden_and_offscreen_results_are_not_dropped(self):
        code = self.search_code()
        self.assertIn("function searchResultCard(hit)", code)
        self.assertIn("function renderSearchOffscreen(hits, page, total, size)", code)
        self.assertIn("function searchHiddenTray(hits)", code)
        self.assertIn("sb-search-offscreen", self.js)
        self.assertIn("検索結果", self.js)
        self.assertIn("完了・非表示", self.js)
        self.assertIn("list.appendChild(searchResultCard(hit));", code)
        self.assertIn("det.open = true;", code)

    def test_panel_counts_empty_and_restore(self):
        code = self.search_code()
        self.assertIn("function searchEmptyNote()", self.js)
        self.assertIn("data-search-original", code)
        self.assertIn("count.textContent = String(visible);", code)
        self.assertIn("empty.hidden = visible > 0;", code)
        self.assertIn("'このパネルに一致なし'", self.js)
        self.assertIn("node.hidden = false;", code)
        self.assertIn("if (count && count.hasAttribute('data-search-original'))", code)

    def test_search_results_are_paged_with_total_and_all_keys(self):
        code = self.search_code()
        self.assertIn("var SEARCH_PAGE = 0;", self.js)
        self.assertIn("var SEARCH_PAGE_SIZE = 10;", self.js)
        self.assertIn("var SEARCH_TOTAL = 0;", self.js)
        self.assertIn("var SEARCH_PAGER = null;", self.js)
        self.assertIn("+ '&limit=' + SEARCH_PAGE_SIZE", code)
        self.assertIn("+ '&offset=' + (requestedPage * SEARCH_PAGE_SIZE)", code)
        self.assertIn("num(data.total)", code)
        self.assertIn("strings(data.keys)", code)
        self.assertIn("data.keys_truncated", code)
        self.assertIn("applySearchFilter(allHits, route);", code)
        self.assertIn("renderSearchOffscreen(pageHits, safePage, total, SEARCH_PAGE_SIZE);", code)
        self.assertIn("pageNav('検索結果のページ送り')", self.js)
        self.assertIn("runSearch(SEARCH_QUERY, false, SEARCH_PAGE - 1)", self.js)
        self.assertIn("runSearch(SEARCH_QUERY, false, SEARCH_PAGE + 1)", self.js)

    def test_sort_control_uses_design_system_compact_buttons(self):
        code = self.search_code()
        self.assertIn("var SEARCH_SORT = 'relevance';", self.js)
        self.assertIn("function searchSortControl()", self.js)
        self.assertIn("el('summary', 'sb-btn is-compact is-ghost sb-search-sort-btn')", self.js)
        self.assertIn("&sort=' + encodeURIComponent(SEARCH_SORT)", code)
        for token in ("'relevance'", "'newest'", "'due'", "関連度", "新しい順", "期限順"):
            self.assertIn(token, self.js, token)
        self.assertIn("min-block-size: var(--sb-hit);", _block(".sb-search-sort-option"))
        compact = _block(".sb-btn.is-compact")
        self.assertIn("min-block-size: var(--sb-btn-compact);", compact)
        self.assertIn("var(--sb-btn-compact-hit)", _block(".sb-btn.is-compact::after"))

    def test_search_result_actions_open_detail_and_outlook(self):
        code = self.search_code()
        self.assertIn("function searchActionButton(name, label, title, onClick, disabled)", code)
        self.assertIn("'メールを開く'", code)
        self.assertIn("'Outlook で開く'", code)
        self.assertIn("action.kind === 'open_mail'", code)
        self.assertIn("window.SB_OPEN_MAIL(action)", code)
        self.assertIn("function searchThreadById(threadId)", code)
        actions = _block(".sb-search-hit-actions")
        self.assertIn("gap: var(--sb-btn-compact-gap);", actions)
        self.assertIn("border-color: var(--sb-line-strong);", _block(".sb-search-hit-actions .sb-btn"))
        self.assertIn(".sb-search-hit-action-label { display: none; }", self.css)
        self.assertIn(".sb-search-hit-actions .sb-btn .sb-search-hit-action-label { display: inline; }", self.css)

    def test_search_results_offer_a_way_back_for_every_kind(self):
        code = self.search_code()
        for token in ("'分割候補を開く'", "'要約を開く'", "'予定を開く'", "'メールを開く'"):
            self.assertIn(token, code, token)
        self.assertIn("function searchPrimary(hit)", code)
        self.assertIn("function searchMailActions(actions, threadId)", code)
        self.assertIn("function revealSearchNode(key)", code)
        self.assertIn("function searchSplitParts(key)", code)
        self.assertIn("str(bullet.thread_id)", code)

    def test_search_split_and_schedule_switch_the_visible_page(self):
        code = self.search_code()
        self.assertIn("var page = Math.floor(pos / SPLIT_PAGE_SIZE);", code)
        self.assertIn("SPLIT_PAGE = page;", code)
        self.assertIn("SCHED2_STATE.date = day.date;", code)
        self.assertIn("function searchScheduleDayOf(key)", code)

    def test_unavailable_search_targets_are_explained_not_hidden(self):
        code = self.search_code()
        self.assertIn("labelledChip('lock', '開けません', 'is-na', primary.reason)", code)
        self.assertIn("button.disabled = true;", code)
        self.assertIn("button.setAttribute('aria-label', label + ': ' + title);", code)
        self.assertIn("'この分割候補は今の画面にありません。メールを開いて確認してください。'", code)
        self.assertIn("'この予定は今の画面にありません。予定を更新してください。'", code)

    def test_completed_summaries_are_marked_in_search_results(self):
        code = self.search_code()
        self.assertIn("str(bullet && bullet.kind) === 'done'", code)
        self.assertIn("'完了'", code)
        self.assertIn("'完了・非表示'", code)
        self.assertIn("var done = hit.hidden === true", code)

    def test_search_hit_labels_follow_the_available_width(self):
        self.assertIn("@container (max-width: 43.99rem)", self.css)
        self.assertIn("@container (min-width: 44rem)", self.css)
        self.assertIn("min-block-size: 2.75rem;", self.css)
        self.assertIn(".sb-search-hit.is-done { border-inline-start-color: var(--sb-go); }", self.css)
        self.assertIn("cursor: not-allowed;", _block(".sb-search-hit-actions .sb-btn:disabled"))

    def test_search_result_marks_use_icons_tooltips_and_width_labels(self):
        code = self.search_code()
        for token in (
            "function searchResultMarks(hit)",
            "'更新 '",
            "'受信 '",
            "'開始 '",
            "'期限 '",
            "node.title = item.text;",
            "node.setAttribute('aria-label', item.text);",
            "label.setAttribute('aria-hidden', 'true');",
        ):
            self.assertIn(token, code, token)
        self.assertIn("@container (min-width: 28rem)", self.css)
        self.assertIn("display: none;", _block(".sb-search-hit-mark-label"))
        self.assertIn("3.25rem", _block(".sb-search-hit-head"))

    def test_search_badge_does_not_expand_narrow_bullets(self):
        self.assertIn(".sb-bullet > summary .sb-bullet-text { grid-area: text; }", self.css)
        self.assertIn("grid-template-areas:", self.css)
        self.assertIn('"text text text"', self.css)

    def test_act_search_badge_does_not_squeeze_title(self):
        code = self.search_code()
        self.assertIn(
            "if (caret && !host.classList.contains('sb-card-top')) { host.insertBefore(badge, caret); } else { host.appendChild(badge); }",
            code,
        )
        self.assertIn(".sb-card-top > .sb-search-match { flex-basis: 100%; justify-content: flex-start; margin-inline-start: 0; }", self.css)
        self.assertIn("text-wrap: balance;", _block(".sb-card[open] .sb-subject"))

    def test_status_distinguishes_empty_and_failure(self):
        code = self.search_code()
        self.assertIn("function searchStatus(text, tone)", code)
        self.assertIn("'検索中…'", code)
        self.assertIn("'検索の準備中です。'", code)
        self.assertIn("'検索できませんでした。もう一度お試しください。'", code)
        self.assertIn("state === 'empty'", code)
        self.assertIn("state === 'error'", code)

    def test_filtered_panels_show_a_flag_and_border(self):
        code = self.search_code()
        self.assertIn("function panelFilterFlag(panel)", code)
        self.assertIn("el('span', 'sb-filter-flag')", code)
        self.assertIn("'フィルタ中'", code)
        self.assertIn("panel.classList.toggle('is-search-filtered', on);", code)
        self.assertIn("renderSearchState(panel, true, nodes.length);", code)
        self.assertIn("renderSearchState(panel, false, 0);", code)
        self.assertIn("function applyPanelSearchContent(panel, active, visible)", code)
        self.assertIn("body.hidden = !!active && visible === 0;", code)
        self.assertIn("item.hidden = !!active && !hasTopic;", code)
        self.assertIn("'このパネルに一致なし'", self.js)
        self.assertIn(".sb-filter-flag", self.css)
        self.assertIn(".sb-panel.is-search-filtered", self.css)

    def test_search_status_keeps_query_count_and_clear(self):
        code = self.search_code()
        self.assertIn("searchStatus('検索中「' + text + '」 一致 ' + total + '件' + warning);", code)
        self.assertIn("課題が未取得のプロジェクト", code)
        self.assertIn("'検索を消す'", code)
        self.assertIn("function resetSearch()", code)
        self.assertIn("statusClear.addEventListener('click', resetSearch);", code)
        self.assertIn(".sb-search-status-clear", self.css)
        self.assertIn("min-block-size: var(--sb-hit);", _block(".sb-search-status-clear"))
        status = _block(".sb-search-status")
        self.assertIn("position: fixed;", status)
        self.assertIn("inset-block-end: var(--sb-space-3);", status)
        self.assertIn("z-index: 110;", status)
        self.assertNotIn(":has(#sb-search-status", self.css)
        self.assertNotIn("toast('検索結果'", code)
        self.assertNotIn("toast('検索できませんでした'", code)

    def test_match_badge_and_toast_component(self):
        code = self.search_code()
        self.assertIn("function searchMatchBadge(matched, issue)", code)
        self.assertIn("fields.slice(0, 3)", code)
        self.assertIn("fields.length > 3", code)
        self.assertIn("'一致'", code)
        self.assertIn("function toast(title, message, options)", code)
        self.assertIn("'sb-toast-title'", code)
        self.assertIn("'sb-toast-message'", code)
        self.assertIn("role", code)
        self.assertIn("aria-live", code)

    def test_data_attributes_are_added_to_rendered_items(self):
        for phrase in (
            "item.setAttribute('data-search-key', 'mail:' + t.id);",
            "item.setAttribute('data-search-key', (prefix || 'list') + ':' + index);",
            "card.setAttribute('data-search-key', 'split:' + str(s.thread_id) + ':' + topicIndex);",
            "card.setAttribute('data-search-key', 'schedule:' + searchEventKey(e));",
            "sec.setAttribute('data-search-panel', key);",
            "sec.setAttribute('data-search-panel', 'brief');",
            "sec.setAttribute('data-search-panel', 'weekly');",
            "sec.setAttribute('data-search-panel', 'split');",
            "sec.setAttribute('data-search-panel', 'schedule');",
            "sec.setAttribute('data-search-panel', 'action');",
            "row.setAttribute('data-search-key', str(a.thread_id) ? 'mail:' + str(a.thread_id) : 'action:' + index);",
            "li.setAttribute('data-search-key', key);",
            "f.wrap.setAttribute('data-search-panel', 'hidden');",
            "row.setAttribute('data-search-key', 'mail:' + hiddenKey);",
            "badge.setAttribute('data-search-count', '');",
        ):
            self.assertIn(phrase, self.js, phrase)

    def test_search_panel_is_wide_and_responsive(self):
        self.assertIn("inline-size: min(46rem, calc(100vw - 2rem));", _block(".sb-search-opt-body"))
        self.assertIn("inset-inline-end: 0;", _block(".sb-search-opt-body"))
        self.assertIn("grid-template-columns: repeat(3, minmax(0, 1fr));", _block(".sb-search-opt-grid"))
        self.assertIn("@media (max-width: 520px)", self.css)
        self.assertIn("@media (max-width: 360px)", self.css)
        for selector in (".sb-search-input", ".sb-search-filter", ".sb-search-option"):
            block = _block(selector)
            self.assertTrue("min-height: 44px" in block or "var(--sb-hit)" in block, selector)
        self.assertIn("44px", _block(".sb-page-btn"))
        self.assertIn("flex-basis: 100%;", _block(".sb-search-status"))

    def test_filter_button_is_compact_and_badge_appears_only_when_filtering(self):
        code = self.search_code()
        self.assertIn("sum.title = '絞り込み';", code)
        self.assertIn("sum.setAttribute('aria-label', '絞り込み');", code)
        self.assertIn("badge.hidden = true;", code)
        self.assertIn("badge.hidden = excluded === 0;", code)
        self.assertIn("'絞り込み（' + excluded + '件を除外）'", code)
        filter_block = _block(".sb-search-filter")
        self.assertIn("inline-size: var(--sb-hit);", filter_block)
        self.assertIn("block-size: var(--sb-hit);", filter_block)
        self.assertIn("--sb-z-popover: 100;", self.css)
        self.assertIn("z-index: var(--sb-z-popover);", _block(".sb-search-opt-body"))
        self.assertNotIn("clip-path", _block(".sb-header"))

    def test_ime_composition_defers_search_until_commit(self):
        code = self.search_code()
        self.assertIn("var SEARCH_COMPOSING = false;", self.js)
        self.assertIn("if (SEARCH_COMPOSING) { return; }", code)
        self.assertIn("input.addEventListener('compositionstart'", code)
        self.assertIn("input.addEventListener('compositionend'", code)
        self.assertIn("event.isComposing", code)

    def test_toast_is_wide_with_icon_and_two_lines(self):
        self.assertIn("inline-size: max-content;", _block(".sb-toast"))
        self.assertIn("min-inline-size: min(20rem, calc(100vw - 2rem));", _block(".sb-toast"))
        self.assertIn("max-inline-size: min(36rem, calc(100vw - 2rem));", _block(".sb-toast"))
        self.assertIn(".sb-toast-icon", self.css)
        self.assertIn(".sb-toast-title", self.css)
        self.assertIn(".sb-toast-message", self.css)

    def test_offscreen_and_status_styles_exist(self):
        for selector in (
            ".sb-search-results",
            ".sb-search-list",
            ".sb-search-hit",
            ".sb-search-hit-title",
            ".sb-search-hit-excerpt",
            ".sb-search-status",
        ):
            self.assertTrue(_block(selector), selector)

    def test_client_events_record_counts_and_ime_guard(self):
        code = self.search_code()
        self.assertIn("clientEvent('search_filter'", code)
        self.assertIn("clientEvent('search_ime'", code)
        self.assertIn("SEARCH_DEFERRED += 1", code)
        self.assertIn("composition_guard: true", code)

    def test_no_inner_html_and_no_unsafe_actions(self):
        code = self.search_code()
        self.assertNotIn(".innerHTML", code)
        self.assertNotIn(".outerHTML", code)
        for forbidden in (
            "SB_TRIAGE",
            "SB_THREAD_SPLIT",
            "SB_THREAD_MERGE",
            "SB_SENDER_RULE",
            "SB_EFFORT",
            "SB_OPEN_EVENT",
            "method: 'POST'",
        ):
            self.assertNotIn(forbidden, code, forbidden)


if __name__ == "__main__":
    unittest.main()
