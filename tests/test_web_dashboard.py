"""WEEK の部分要約と TODAY、SCHEDULE の空き時間を匿名データで描画する。"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

try:
    from playwright.sync_api import Error, sync_playwright
except ImportError:
    sync_playwright = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_mock import build_html  # noqa: E402

WEB = ROOT / "src" / "situation_board" / "web"
MOCK = ROOT / "mock"


@unittest.skipUnless(sync_playwright, "Playwright 未導入")
class DashboardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        try:
            cls.browser = pw.chromium.launch(args=["--disable-logging"])
        except Error as exc:
            if "Executable doesn't exist" in str(exc):
                raise unittest.SkipTest("Chromium 未導入") from exc
            raise
        cls.addClassCleanup(cls.browser.close)
        cls.mock_html = build_html(ROOT)

    def setUp(self):
        self.data = json.loads((ROOT / "fixtures/mock/normal.json").read_text(encoding="utf-8"))

    def page(self, directory, *, animate=False):
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        if directory == MOCK:
            page.context.set_offline(True)
            page.set_content(self.mock_html)
            # 操作直後の状態を調べる試験は、ボードのスイッチをオフにする。
            if not animate:
                page.evaluate("document.documentElement.dataset.sbMotion = 'reduce'")
            return page
        page.set_content('<div class="sb-app" id="sb-app"></div>')
        page.add_script_tag(path=directory / "sb.js")
        return page

    def board_page(self, directory):
        page = self.browser.new_page(reduced_motion="reduce", viewport={"width": 1345, "height": 974})
        self.addCleanup(page.close)
        page.set_default_timeout(3000)
        page.clock.set_fixed_time("2026-11-12T09:00:00Z")
        if directory == MOCK:
            page.context.set_offline(True)
            page.set_content(self.mock_html)
        else:
            page.set_content('<!doctype html><html lang="ja"><div class="sb-app" id="sb-app"></div></html>')
            index = (WEB / "index.html").read_text(encoding="utf-8")
            for css in re.findall(r'<link rel="stylesheet" href="/([^"]+)">', index):
                page.add_style_tag(path=WEB / css)
            for name in ("help.js", "sb.js"):
                page.add_script_tag(path=WEB / name)
            jobs = [
                dict(key=f"work-{i}", role="mine", threads=[t["id"]], due=t.get("due") or "2026-11-14",
                     title=t["subject"], next="内容を確認する")
                for i, t in enumerate(self.data["threads"][:7])
            ]
            data = dict(self.data, work=dict(items=jobs, candidates=[], today=[j["key"] for j in jobs],
                                             projects=[], revision="sample"))
            page.evaluate("d => {window.SB_DATA=d; SB.render(d);}", data)
        return page

    def test_board_toolbar_and_agenda_match(self):
        for directory in (WEB, MOCK):
            with self.subTest(directory=directory.name):
                page = self.board_page(directory)
                nav = page.get_by_role("navigation", name="ボード内の表示")
                self.assertEqual(nav.locator("button").all_text_contents(),
                                 ["7日間の予定", "1日の要約", "メールの集計", "3分類へ", "週報へ"])
                agenda = page.locator(".sb-agenda")
                self.assertIn("今日の予定", agenda.inner_text())
                self.assertIn("あと20分", agenda.locator(".sb-next-event").inner_text())
                self.assertIn("11:00–13:30", agenda.locator(".sb-day-gap-label").inner_text())
                self.assertIn("2.5時間", page.locator(".sb-today-line").inner_text())
                self.assertIn("10:00", agenda.locator(".sb-day-overlap").first.inner_text())
                for width in (320, 390, 985, 1345, 1440, 1920):
                    page.set_viewport_size({"width": width, "height": 974})
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width)
                    today, plan = page.locator(".sb-today").bounding_box(), agenda.bounding_box()
                    if width >= 985:
                        self.assertAlmostEqual(today["y"], plan["y"], delta=1)
                        self.assertLess(today["x"] + today["width"], plan["x"])
                        self.assertTrue(agenda.locator(".sb-day-track").is_visible())
                    else:
                        self.assertLess(plan["y"] + plan["height"], today["y"])
                    self.assertGreater(nav.bounding_box()["y"], today["y"] + today["height"])
                    self.assertLess(nav.bounding_box()["y"], page.locator(".sb-columns").bounding_box()["y"])
                    for name in (".sb-next-event", ".sb-day-overlap"):
                        opener = agenda.locator(name).first
                        opener.click()
                        dialog = page.locator("dialog.sb-sched2-dialog[open]")
                        self.assertTrue(dialog.is_visible())
                        page.keyboard.press("Escape")
                        dialog.wait_for(state="hidden")
                        self.assertTrue(opener.evaluate("e=>document.activeElement===e"))
                    for key, inner in (("schedule", ".sb-sched"), ("brief", ".sb-brief"), ("stats", ".sb-tele")):
                        control = nav.locator("#sb-extra-" + key + "-toggle")
                        control.press("Enter")
                        page.evaluate("SB.render(SB_DATA)")
                        self.assertEqual(control.get_attribute("aria-expanded"), "true")
                        self.assertTrue(page.locator("#sb-extra-" + key).locator(inner).is_visible())
                        self.assertEqual(page.locator("details.sb-board-extra[open]").count(), 1)
                    control.press("Enter")
                    self.assertEqual(page.locator("details.sb-board-extra[open]").count(), 0)
                    for name, target in (("3分類へ", ".sb-columns"), ("週報へ", ".sb-weekly")):
                        nav.get_by_role("button", name=name).click()
                        self.assertTrue(page.locator(target).evaluate("n=>n.contains(document.activeElement)"))

    def test_closing_schedule_does_not_steal_focus_from_next_action(self):
        page = self.board_page(WEB)
        for selector in (".sb-next-event", ".sb-day-overlap"):
            page.locator(selector).first.click()
            active = page.locator("dialog.sb-sched2-dialog[open]").evaluate("""async d => {
                const closed = new Promise(resolve => d.addEventListener('close', resolve, {once:true}));
                d.close();
                const next = document.getElementById('sb-extra-schedule-toggle');
                next.focus();
                await closed;
                return document.activeElement === next;
            }""")
            self.assertTrue(active)

    def test_pager_arrows_point_in_the_direction_of_travel(self):
        # SVG の始点・頂点・終点に CSS の回転も適用する。両画面で同じ誤りがあっても検出する。
        direction = """svg => {
    const p = svg.querySelector("path"), m = p.getScreenCTM();
    const point = f => p.getPointAtLength(p.getTotalLength()*f).matrixTransform(m);
    const start = point(0), tip = point(.5), end = point(1);
    const dx = tip.x - (start.x + end.x)/2, dy = tip.y - (start.y + end.y)/2;
    return Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up');
}"""
        for directory in (WEB, MOCK):
            page = self.board_page(directory)
            for selector in (".sb-today", ".sb-col-act", ".sb-col-wait", ".sb-col-read"):
                with self.subTest(directory=directory.name, panel=selector):
                    panel = page.locator(selector)
                    buttons = panel.locator(".sb-page-btn svg")
                    self.assertEqual([svg.evaluate(direction) for svg in buttons.all()], ["left", "right"])
                    before = panel.locator(".sb-page-label").inner_text()
                    panel.get_by_role("button", name="次のページ").click()
                    # View Transition の更新は次の描画で確定する。
                    panel.locator(".sb-page-label").filter(has_not_text=before).wait_for()
                    self.assertNotEqual(panel.locator(".sb-page-label").inner_text(), before)
                    panel.get_by_role("button", name="前のページ").click()
                    panel.locator(".sb-page-label").filter(has_text=before).wait_for()
                    self.assertEqual(panel.locator(".sb-page-label").inner_text(), before)

    def test_board_brief_is_open_on_first_visit_and_closed_choice_is_remembered(self):
        context = self.browser.new_context(reduced_motion="reduce", viewport={"width": 1345, "height": 740})
        self.addCleanup(context.close)
        context.route("**/*", lambda route: route.fulfill(content_type="text/html", body=self.mock_html))
        url = "http://mock.test/"
        page = context.new_page()
        page.clock.set_fixed_time("2026-11-12T09:00:00Z")
        page.goto(url)
        self.assertEqual(page.locator("#sb-extra-brief-toggle").get_attribute("aria-expanded"), "true")
        self.assertTrue(page.locator("#sb-extra-brief").is_visible())
        self.assertEqual(page.locator("details.sb-board-extra[open]").count(), 1)
        self.assertIsNone(page.evaluate("localStorage.getItem('sb-board-panel-v1')"))
        page.locator("#sb-extra-brief-toggle").click()
        self.assertEqual(page.locator("details.sb-board-extra[open]").count(), 0)
        self.assertEqual(page.evaluate("localStorage.getItem('sb-board-panel-v1')"), "none")
        page.reload()
        self.assertEqual(page.locator("details.sb-board-extra[open]").count(), 0)
        self.assertEqual(page.locator("#sb-extra-brief-toggle").get_attribute("aria-expanded"), "false")
        other = context.new_page()
        other.goto(url)
        self.assertEqual(other.locator("details.sb-board-extra[open]").count(), 0)
        page.locator("#sb-extra-schedule-toggle").click()
        page.locator("#sb-extra-schedule").wait_for(state="visible")
        self.assertEqual(page.locator("#sb-extra-schedule-toggle").get_attribute("aria-expanded"), "true")
        self.assertEqual(page.evaluate("localStorage.getItem('sb-board-panel-v1')"), "schedule")
        third = context.new_page()
        third.goto(url)
        self.assertEqual(third.locator("#sb-extra-schedule-toggle").get_attribute("aria-expanded"), "true")
        self.assertEqual(third.locator("#sb-extra-brief-toggle").get_attribute("aria-expanded"), "false")
        third.evaluate("localStorage.setItem('sb-board-panel-v1', 'unknown')")
        third.reload()
        self.assertEqual(third.locator("#sb-extra-brief-toggle").get_attribute("aria-expanded"), "true")
        self.assertEqual(third.locator("details.sb-board-extra[open]").count(), 1)

    def test_board_preferences_survive_a_new_tab_but_positions_expire(self):
        context = self.browser.new_context(reduced_motion="reduce", viewport={"width": 1345, "height": 740})
        self.addCleanup(context.close)
        context.route("**/*", lambda route: route.fulfill(content_type="text/html", body=self.mock_html))
        url = "http://mock.test/"
        page = context.new_page()
        page.clock.set_fixed_time("2026-11-12T09:00:00Z")
        page.goto(url)
        page.locator("#sb-extra-schedule-toggle").click()
        self.assertEqual(page.evaluate("localStorage.getItem('sb-board-panel-v1')"), "schedule")
        page.locator(".sb-col-read select.sb-page-size").select_option("10")
        page.locator(".sb-col-wait .sb-page-next").click()
        page.locator(".sb-col-wait .sb-page-label").filter(has_text="6〜7").wait_for()
        page.evaluate("scrollTo(0, 450)")
        page.reload()
        self.assertTrue(page.locator("#sb-extra-schedule").is_visible())
        self.assertIn("6〜7", page.locator(".sb-col-wait .sb-page-label").inner_text())
        self.assertAlmostEqual(page.evaluate("scrollY"), 450, delta=2)
        other = context.new_page()
        other.goto(url)
        self.assertEqual(other.locator("#sb-extra-schedule-toggle").get_attribute("aria-expanded"), "true")
        self.assertEqual(other.locator(".sb-col-read select.sb-page-size").input_value(), "10")
        self.assertIn("1〜5", other.locator(".sb-col-wait .sb-page-label").inner_text())
        # 検索結果から一時的に開いた要約で、利用者が選んだ予定を上書きしない。
        other.evaluate("document.getElementById('sb-extra-brief').open=true")
        other.locator('#sb-extra-brief-toggle[aria-expanded="true"]').wait_for()
        self.assertEqual(other.evaluate("localStorage.getItem('sb-board-panel-v1')"), "schedule")
        page.clock.set_fixed_time("2026-11-13T09:00:00Z")
        page.reload()
        self.assertTrue(page.locator("#sb-extra-schedule").is_visible())
        self.assertIn("1〜5", page.locator(".sb-col-wait .sb-page-label").inner_text())
        self.assertEqual(page.evaluate("scrollY"), 0)
        page.locator("#sb-extra-schedule-toggle").click()
        self.assertEqual(page.evaluate("localStorage.getItem('sb-board-panel-v1')"), "none")
        page.reload()
        self.assertFalse(page.locator("details.sb-board-extra[open]").count())
        another = context.new_page()
        another.goto(url)
        self.assertFalse(another.locator("details.sb-board-extra[open]").count())

    def test_unlinked_issue_mail_can_be_read_and_revealed_on_another_page(self):
        for directory in (WEB, MOCK):
            with self.subTest(directory=directory.name):
                self.check_candidate_jump(directory)

    def check_candidate_jump(self, directory):
        page = self.board_page(directory)
        if directory == WEB:
            page.evaluate("""() => {
                const item = {key:'migration-45', role:'review', title:'移行手順のレビュー', ref:'GITLAB-45',
                              project:'基盤移行', service:'gitlab', url:'https://web.test/a/-/issues/45',
                              threads:[], due:'2026-11-11', next:'内容を確認する'};
                SB_DATA.work.items.push(item);
                SB_DATA.work.today.unshift(item.key);
                SB.render(SB_DATA);
            }""")
        drawer = page.locator("dialog.sb-work[open], dialog.sb-job-drawer[open]")
        for width in (320, 390, 985, 1345, 1440, 1920):
            page.set_viewport_size({"width": width, "height": 900})
            page.locator('.sb-today .sb-action-detail').filter(has_text='移行手順のレビュー').click()
            self.assertIn("メール未紐づけ", drawer.inner_text())
            self.assertIn("番号が一致したメール", drawer.inner_text())
            self.assertNotIn("紐づけ済み", drawer.inner_text())
            match = drawer.locator(".sb-mail-route").filter(has_text="ACT で見る")
            match.get_by_role("button", name="メール本文を見る").click()
            self.assertIn(self.data["threads"][7]["excerpt"][:18], drawer.inner_text())
            drawer.get_by_role("button", name="仕事の詳細に戻る").click()
            match.get_by_role("button", name="ACT で見る").click()
            target = page.locator('.sb-col-act .sb-card[data-thread-id="mail:thread:008"]')
            target.wait_for()
            self.assertTrue(target.evaluate("n=>n.open"))
            self.assertIn("6〜8 / 8件", page.locator(".sb-col-act .sb-page-label").inner_text())
            self.assertNotIn("紐づけ済み", target.inner_text())
            page.locator(".sb-col-act .sb-page-prev").click()

    def test_weekly_optional_sections(self):
        page = self.page(WEB)
        weekly = self.data["weekly"]
        weekly.update(status="ok", headline="今週の判断を確認する。")
        for report, insights in ((False, False), (False, True), (True, False), (True, True)):
            with self.subTest(report=report, insights=insights):
                weekly["report"] = [{"text": "共有する。"}] if report else []
                weekly["insights"] = []
                weekly["overview"] = {"insights": "停滞を確認する。" if insights else None}
                page.evaluate("data => window.SB.render(data)", self.data)
                self.assertEqual(page.locator(".sb-weekly .sb-headline").text_content(), weekly["headline"])
                self.assertEqual(page.locator(".sb-weekly .is-report").count(), int(report))
                self.assertEqual(page.locator(".sb-weekly .is-insight").count(), int(insights))
                self.assertEqual(page.locator(".sb-col").count(), 3)
                self.assertEqual(page.locator(".sb-search-input").count(), 1)

    def task_page(self, example=""):
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(3500)
        page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=self.mock_html))
        page.add_init_script("localStorage.setItem('sb-motion-v1','reduce')")
        page.goto("http://mock.test/?panel=tasks&example=" + example)
        drawer = page.locator("dialog.sb-work[open]")
        drawer.get_by_role("heading", name="仕事一覧").wait_for()
        return page, drawer

    def test_mock_todos_group_under_their_own_issue_and_keep_unlinked_rows(self):
        page, drawer = self.task_page()
        drawer.get_by_text("Outlook To Do 57件", exact=True).wait_for()
        pager = drawer.get_by_role("navigation", name="仕事一覧のページ送り")
        self.assertIn("1〜10 / 25件", pager.inner_text())
        pager.get_by_role("button", name="次のページ").click()
        self.assertIn("11〜20 / 25件", pager.inner_text())
        pager.get_by_role("button", name="次のページ").click()
        self.assertIn("21〜25 / 25件", pager.inner_text())
        self.assertTrue(pager.get_by_role("button", name="次のページ").is_disabled())
        pager.get_by_label("表示件数").select_option("25")
        for w in (320, 390, 985, 1440, 1920):
            page.set_viewport_size({"width": w, "height": 850})
            self.assertEqual(drawer.locator(".sb-w-row").count(), 25)
            self.assertEqual(drawer.locator(".sb-w-row").filter(has_text="Outlook To Do").count(), 14)
            self.assertEqual(drawer.locator(".sb-todo-leaf").count(), 43)
            self.assertFalse(drawer.locator(".sb-todo-leaf:visible").count())
            box = drawer.locator(".sb-todo-branches").first
            box.locator("summary").press("Enter")
            self.assertEqual(drawer.locator(".sb-todo-leaf:visible").count(), 3)
            self.assertTrue(drawer.evaluate("d=>d.scrollWidth <= d.clientWidth + 1"))
            box.locator("summary").press("Enter")
        drawer.locator(".sb-w-row").filter(has_text="REDMINE-10001").click()
        drawer.locator(".sb-todo-branches summary").click()
        self.assertEqual(drawer.locator(".sb-todo-leaf:visible").count(), 3)

    def test_walkthrough_finish_child_return_to_filter_and_undo(self):
        page, d = self.task_page()
        for w in (320, 390, 985, 1440, 1920):
            page.set_viewport_size({"width": w, "height": 850})
            d.locator(".sb-w-count.mine").click()
            d.locator(".sb-list-tools .sb-w-field select").select_option("operations")
            parent = d.locator(".sb-w-row").filter(has_text="REDMINE-10001")
            box = d.locator(".sb-todo-branches").first
            box.locator("summary").press("Enter")
            child = box.locator(".sb-todo-leaf").first
            child.press("Enter")
            back = d.get_by_role("button", name="一覧に戻る")
            self.assertTrue(back.evaluate("b=>b===document.activeElement"))
            back.press("Enter")
            self.assertTrue(child.evaluate("b=>b===document.activeElement"))
            child.click()
            finish = d.get_by_role("button", name="完了してフラグを外す")
            self.assertTrue(finish.is_visible())
            self.assertIn("外部課題とほかのメールは変更しません", d.inner_text())
            finish.click()
            back.click()
            self.assertEqual(d.locator(".sb-list-tools .sb-w-field select").input_value(), "operations")
            self.assertEqual(d.locator(".sb-w-count.mine").get_attribute("aria-pressed"), "true")
            self.assertEqual(parent.count(), 1)
            self.assertEqual(box.locator(".sb-todo-leaf:visible").count(), 2)
            self.assertIn("56件", d.locator(".sb-todo-summary").inner_text())
            self.assertEqual(d.locator(".sb-w-count.done").count(), 1)
            d.locator(".sb-w-count.done").click()
            d.locator(".sb-w-row").click()
            d.get_by_role("button", name="完了を取り消す").click()
            back.click()
            d.locator(".sb-w-count.all").click()
            self.assertIn("57件", d.locator(".sb-todo-summary").inner_text())
            self.assertEqual(box.locator(".sb-todo-leaf").count(), 3)
            self.assertTrue(d.evaluate("d=>d.scrollWidth<=d.clientWidth+1"))

    def test_drawer_keeps_my_children_under_wait_and_closed_parents(self):
        _, d = self.task_page()
        d.get_by_label("表示件数").select_option("25")
        d.locator(".sb-w-count.mine").click()
        self.assertEqual(d.locator(".sb-todo-leaf").count(), 43)
        parent = d.locator(".sb-w-row").filter(has_text="REDMINE-10005")
        self.assertIn("回答待ち", parent.inner_text())
        parent.click()
        d.get_by_text("外部の状態変化を試す", exact=True).click()
        d.get_by_text("完了した例を見る", exact=True).click()
        d.get_by_text("一覧に戻る", exact=True).click()
        self.assertIn("完了", parent.inner_text())
        self.assertEqual(d.locator(".sb-todo-leaf").count(), 43)
        d.locator(".sb-w-count.all").click()
        self.assertEqual(d.locator(".sb-todo-leaf").count(), 43)

    def test_drawer_revise_retains_text_and_checks_duplicate_before_post(self):
        p, d = self.task_page()
        d.get_by_text("閉じる", exact=True).click()
        entry = p.locator(".sb-col-wait .sb-w-entry").first
        entry.click()
        d.get_by_text("日程の回答確認", exact=True).click()
        d.get_by_text("回答が届いた例を見る", exact=True).click()
        p.keyboard.press("Escape")
        entry.click()
        self.assertTrue(d.get_by_text("コメント案を作る", exact=True).is_visible())
        d.get_by_text("コメント案を作る", exact=True).click()
        text = d.locator("textarea")
        text.fill("修正した回答です。")
        d.get_by_text("投稿内容を確認する", exact=True).click()
        d.get_by_text("文面を修正する", exact=True).click()
        self.assertEqual(text.input_value(), "修正した回答です。")
        d.get_by_text("メールに戻る", exact=True).click()
        d.get_by_text("コメント案を開く", exact=True).click()
        self.assertEqual(text.input_value(), "修正した回答です。")
        text.fill("検収日程の回答を待っています。")
        self.assertTrue(d.get_by_text("投稿内容を確認する", exact=True).is_disabled())
        self.assertIn("同じ文面", d.inner_text())

    def test_drawer_help_keeps_route_and_selection_after_examples(self):
        _, d = self.task_page()
        d.locator(".sb-w-count.mine").click()
        d.get_by_text("使い方を見る", exact=True).click()
        d.get_by_text("見本を試す", exact=True).click()
        d.get_by_text("総合ヘルプに戻る", exact=True).click()
        self.assertTrue(d.get_by_text("仕事に戻る", exact=True).is_visible())
        d.get_by_text("仕事に戻る", exact=True).click()
        self.assertEqual(d.locator(".sb-w-count.mine").get_attribute("aria-pressed"), "true")

    def test_drawer_child_conflict_rechecks_one_mail_and_keeps_parent(self):
        _, d = self.task_page("conflict")
        d.get_by_label("表示件数").select_option("25")
        d.locator(".sb-todo-branches summary").first.click()
        d.locator(".sb-todo-leaf").first.click()
        d.get_by_text("完了してフラグを外す", exact=True).click()
        self.assertIn("ボード · 完了", d.inner_text())
        self.assertIn("Outlook · 11/12", d.inner_text())
        d.get_by_text("Outlook の状態に戻す", exact=True).click()
        d.get_by_text("一覧に戻る", exact=True).click()
        self.assertEqual(d.locator(".sb-todo-leaf").count(), 43)
        self.assertEqual(d.locator(".sb-todo-leaf:visible").count(), 3)
        self.assertEqual(d.locator(".sb-w-row").count(), 25)

    def test_drawer_search_resumes_after_help_and_settings(self):
        p, d = self.task_page()
        d.get_by_text("閉じる", exact=True).click()
        p.locator('.sb-col-act [data-thread-id="mail:thread:003"] .sb-w-entry').click()
        d.get_by_text("チームで共有", exact=True).click()
        d.locator(".sb-w-path").last.click()
        d.get_by_label("登録するプロジェクト").select_option("migration")
        d.get_by_text("チケットを探す", exact=True).click()
        d.get_by_role("searchbox").fill("45")
        d.get_by_text("使い方を見る", exact=True).click()
        d.get_by_role("button", name="連携設定と接続確認", exact=True).click()
        d.get_by_text("Outlook の設定を開く", exact=True).click()
        p.locator("#sb-connection-section").wait_for()
        p.locator(".sb-settings-close").click()
        d.get_by_role("searchbox").wait_for()
        self.assertEqual(d.get_by_role("searchbox").input_value(), "45")
        self.assertEqual(d.locator(".sb-w-match").count(), 2)
        d.get_by_text("共有に戻る", exact=True).click()
        self.assertEqual(d.get_by_label("登録するプロジェクト").input_value(), "migration")
        self.assertEqual(d.locator(".sb-w-path").last.get_attribute("aria-pressed"), "true")

    def test_walkthrough_individual_task_and_external_only_actions(self):
        page, d = self.task_page()
        d.get_by_label("表示件数").select_option("25")
        rows = d.locator(".sb-w-row")
        back = d.get_by_role("button", name="一覧に戻る")
        for label in ("REDMINE-10001", "月次資料の確認", "件名は非表示です"):
            rows.filter(has_text=label).click()
            self.assertEqual(d.get_by_text("完了してフラグを外す", exact=True).count(), 0)
            back.click()
        for label in ("打ち合わせの準備", "四半期"):
            rows.filter(has_text=label).click()
            d.get_by_role("button", name="完了してフラグを外す").click()
            d.get_by_role("button", name="完了を取り消す").click()
            back.click()
            self.assertTrue(rows.filter(has_text=label).evaluate("b=>b===document.activeElement"))
        for group in ("mine", "wait", "watch", "review"):
            tab = d.locator(".sb-w-count." + group)
            tab.click()
            rows.first.click()
            back.click()
            self.assertEqual(tab.get_attribute("aria-pressed"), "true")

    def test_walkthrough_todo_empty_pending_and_failure(self):
        for ex, count in (("loading", "—"), ("empty", "0"), ("error", "—")):
            _, d = self.task_page(ex)
            self.assertIn("To Do " + count + "件", d.locator(".sb-todo-summary").inner_text())
            self.assertGreater(d.locator(".sb-w-row").count(), 0)
            if ex == "error":
                d.get_by_role("button", name="再取得する").click()
                self.assertIn("57件", d.locator(".sb-todo-summary").inner_text())

    def test_search_reuses_pending_and_ready_pages_but_invalidates_on_change(self):
        page = self.page(WEB)
        page.set_default_timeout(2800)
        page.evaluate("""d => {
            window.probe = {requests: [], view: {...d, search_revision:'a', archive_revision:'0'}}
            window.fetch = (url, opts) => !url.startsWith('/api/search?') ? Promise.resolve({ok:true})
                : new Promise(resolve => probe.requests.push({url, opts,
                finish: () => resolve({ok:true, json:()=>Promise.resolve({state:'ready', results:[], total:0})})}))
            SB.render(probe.view)
        }""", self.data)
        control = page.locator("#sb-search-input")
        control.fill("alpha")
        page.wait_for_function("probe.requests.length === 1")
        page.evaluate("()=>{SB.render(probe.view); SB.render(probe.view)}")
        self.assertEqual(page.evaluate("probe.requests.length"), 1)
        page.evaluate("probe.requests[0].finish()")
        page.wait_for_function("document.querySelector('#sb-search-status').textContent.includes('0件')")
        page.evaluate("""()=>{SB.render({...probe.view, generated_at:'new'}); SB.render(probe.view)}""")
        self.assertEqual(page.evaluate("probe.requests.length"), 1)
        self.assertIn("0件", page.locator("#sb-search-status").inner_text())
        page.evaluate("()=>{probe.view.search_revision='b'; SB.render(probe.view)}")
        self.assertEqual(page.evaluate("probe.requests.length"), 2)
        control.fill("beta")
        self.assertTrue(page.evaluate("probe.requests[1].opts.signal.aborted"))
        page.evaluate("probe.requests[1].finish()")
        page.wait_for_function("probe.requests.length === 3")
        self.assertIn("q=beta", page.evaluate("probe.requests[2].url"))
        page.evaluate("()=>{probe.view.archive_revision='1'; SB.render(probe.view)}")
        self.assertEqual(page.evaluate("probe.requests.length"), 4)
        control.fill("")
        page.evaluate("probe.requests[3].finish()")
        self.assertTrue(page.locator("#sb-search-status").is_hidden())

    def test_archive_progress_distinguishes_wait_failure_and_pending_before_completion(self):
        page = self.page(WEB)
        page.add_style_tag(path=WEB / "sb.css")
        page.evaluate("""() => {
          window.fetch = async () => ({ok:true,json:async()=>({})})
          window.SB_PREVIEW = {}
        }""")
        page.add_script_tag(path=WEB / "app.js")
        frame = page.locator(".sb-bg-status")
        for status, title, detail, bar in [
            ({"running":True}, "取り込み中", "152件", True),
            ({"last":{"partial":True}}, "待機中", "152件", True),
            ({"last":{"ok":False,"error":"com_timeout"}}, "取得できません", "再試行待ち", False),
            ({"pending":1,"cursor":{"folder_index":33,"total_folders":33},"last":{"ok":True,"done":True}},
             "一部を保留", "保留 1件", False),
            ({"last":{"ok":True,"done":True}}, "取り込み完了", "33 / 33", True),
        ]:
            page.evaluate("d => SB.renderArchiveStatus(d)", {"messages":100,
                "cursor":{"folder_index":30,"total_folders":33,"item_offset":152}, **status})
            self.assertIn(title, frame.inner_text())
            self.assertIn(detail, frame.inner_text())
            self.assertEqual(frame.locator(".sb-bg-bar").is_visible(), bar)

    def test_shared_background_progress_prioritizes_actions_and_restores_archive(self):
        page = self.page(WEB)
        page.add_style_tag(path=WEB / "sb.css")
        page.set_default_timeout(2800)
        page.evaluate("""() => {
          window.setInterval = (fn, ms) => { if (ms === 15000) window.pollAuto = fn }
          window.autoRunning = false
          window.fetch = async url => ({ok:true,json:async()=>url==='/api/archive/status'
            ? {running:true,cursor:{folder_index:30,total_folders:33,item_offset:152}}
            : url==='/api/refresh/status' && autoRunning ? {status:'running',manual:false,steps:[]} : {}})
        }""")
        page.add_script_tag(path=WEB / "app.js")
        frame = page.locator(".sb-bg-status")
        frame.filter(has_text="152件").wait_for()
        self.assertEqual(frame.count(), 1)
        for width in (320, 390, 985, 1440, 1920):
            page.set_viewport_size({"width":width, "height":810})
            self.assertGreaterEqual(frame.bounding_box()["x"], 0)
            for css in ("sb-progress is-active", "sb-toast", "sb-busy"):
                page.evaluate("""css => {
                  const node = document.createElement('div')
                  node.className = css; node.id='overlay'; document.body.append(node)
                  document.body.classList.toggle('is-busy',css === 'sb-busy')
                }""", css)
                self.assertTrue(frame.is_hidden(), (width, css))
                page.evaluate("document.getElementById('overlay').remove();document.body.classList.remove('is-busy')")
                self.assertTrue(frame.is_visible())
        page.evaluate("autoRunning=true;pollAuto()")
        frame.filter(has_text="自動整理中").wait_for()
        self.assertNotIn("152件", frame.inner_text())
        page.evaluate("autoRunning=false;pollAuto()")
        frame.filter(has_text="152件").wait_for()
        self.assertEqual(frame.count(), 1)

    def test_archive_only_poll_does_not_rebuild_dashboard(self):
        page = self.page(WEB)
        page.set_default_timeout(2500)
        page.evaluate("""d => {
            window.SB_DATA = {...d, generated_at:'v1', scope:{days:7}, archive_revision:'1'}
            SB.render(SB_DATA)
            window.header = document.querySelector('.sb-header')
            window.setInterval = (fn,ms) => { if(ms === 30000) window.tick = fn }
            window.archive = '2'
            window.calls = 0
            window.fetch = async url => {
                if (url.startsWith('/api/view?')) return {ok:true,json:async()=>({...SB_DATA,archive_revision:archive})}
                if (url.startsWith('/api/search?')) {
                    calls++
                    return {ok:true,json:async()=>({state:'ready', total:0, results:[]})}
                }
                return {ok:true,json:async()=>({})}
            }
        }""", self.data)
        page.add_script_tag(path=WEB / "app.js")
        page.evaluate("tick()")
        self.assertTrue(page.evaluate("header.isConnected"))
        self.assertEqual(page.evaluate("calls"), 0)
        page.locator(".sb-search-input").fill("alpha")
        page.wait_for_function("calls === 1")
        page.evaluate("header = document.querySelector('.sb-header'); archive='3'; tick()")
        page.wait_for_function("calls === 2")
        page.evaluate("tick()")
        self.assertTrue(page.evaluate("header.isConnected"))
        self.assertEqual(page.evaluate("calls"), 2)

    def test_live_range_last_selection_wins_and_failure_keeps_previous_days(self):
        page = self.page(WEB)
        page.set_default_timeout(2300)
        page.evaluate("""d => {
            window.pending = {}
            window.fetch = url => new Promise(resolve => {
                if (!url.startsWith('/api/view?')) return
                const days = Number(url.split('=')[1])
                pending[days] = ok => resolve({ok, json: async () => ({
                    ...d, generated_at: 'v'+days, scope:{days}, meta:{display:{days}}
                })})
            })
            history.replaceState = (a,b,url) => window.lastUrl = url
            window.SB_DATA = {...d, scope:{days:7}, meta:{display:{days:7}}}
            SB.render(SB_DATA)
        }""", self.data)
        page.add_script_tag(path=WEB / "app.js")
        ranges = page.locator(".sb-range-btn")
        self.assertEqual(ranges.all_text_contents(), ["今日", "3日", "7日", "14日", "30日"])
        ranges.first.click()
        ranges.nth(3).click()
        page.evaluate("pending[14](true)")
        page.evaluate("pending[1](true)")
        active = page.locator(".sb-range-btn.is-active")
        self.assertEqual(active.inner_text(), "14日")
        ranges.nth(1).click()
        page.evaluate("pending[3](false)")
        self.assertEqual(active.inner_text(), "14日")
        self.assertTrue(page.evaluate("lastUrl.endsWith('?days=14')"))
        ranges.nth(1).click()
        page.evaluate("pending[3](true)")
        self.assertEqual(active.inner_text(), "3日")

    def test_mock_help_opens_overview_with_panel_and_case_reference(self):
        page = self.page(MOCK)
        page.set_default_timeout(1900)
        page.locator("#sb-today-next").click()
        before = page.locator(".sb-today-pager .sb-page-label").inner_text()
        page.get_by_role("button", name="使い方を見る", exact=True).click()
        drawer = page.locator("dialog.sb-work")
        self.assertIn("ダッシュボード全体", drawer.inner_text())
        self.assertEqual(drawer.locator("select").count(), 0)
        drawer.get_by_role("button", name="TODAY 今日の3手").click()
        self.assertIn("3件ずつ", drawer.inner_text())
        drawer.get_by_role("button", name="案件詳細", exact=True).click()
        self.assertIn("担当", drawer.inner_text())
        drawer.get_by_role("button", name="戻る", exact=True).click()
        self.assertIn("3件ずつ", drawer.inner_text())
        drawer.get_by_role("button", name="目次", exact=True).click()
        search = drawer.get_by_role("searchbox")
        search.fill("zzzz")
        self.assertIn("見つかりません", drawer.inner_text())
        search.fill("競合")
        drawer.get_by_role("button", name="期限が食い違ったとき").click()
        self.assertIn("Outlook の状態に戻す", drawer.inner_text())
        drawer.get_by_role("button", name="戻る", exact=True).click()
        self.assertEqual(search.input_value(), "競合")
        page.keyboard.press("Escape")
        self.assertEqual(page.locator(".sb-today-pager .sb-page-label").inner_text(), before)
        self.assertEqual(page.locator(".sb-work-strip .all b").inner_text(), "12")

    def test_mock_integration_settings_probe_save_cancel_and_validation(self):
        page = self.page(MOCK)
        page.set_default_timeout(3200)
        page.set_viewport_size({"width": 320, "height": 760})
        requests = []
        page.on("request", lambda r: requests.append(r.resource_type))

        def open_tab():
            page.locator(".sb-settings-open").click()
            page.get_by_role("tab", name="連携", exact=True).click()

        open_tab()
        section = page.locator("#sb-integrations-section")
        redmine = section.get_by_label("Redmine の接続先 URL")
        gitlab = section.get_by_label("GitLab の接続先 URL")
        redmine.select_option(index=1)
        section.get_by_text("候補を取得する", exact=True).click()
        section.get_by_role("checkbox", name="運用改善").check()
        section.get_by_role("button", name="GitLab", exact=True).click()
        gitlab.select_option(index=1)
        self.assertEqual(section.locator(".sb-project-row").count(), 0)
        section.get_by_text("候補を取得する", exact=True).click()
        section.get_by_role("checkbox", name="運用改善").check()
        section.get_by_role("checkbox", name="基盤移行").check()
        section.get_by_role("checkbox", name="このサービスの課題を表示する").check()
        section.get_by_role("checkbox", name="品質管理").check()
        check = section.get_by_role("button", name="GitLab の接続を確認")
        check.click()
        self.assertTrue(check.is_disabled())
        section.get_by_text("読み取りを確認しました", exact=False).first.wait_for()
        section.get_by_label("取得間隔（分）").fill("0")
        self.assertNotIn("読み取りを確認しました", section.inner_text())
        page.locator("#sb-settings-save").click()
        self.assertTrue(section.is_visible())
        self.assertIn("1440", section.inner_text())
        section.get_by_label("取得間隔（分）").fill("30")
        page.get_by_role("tab", name="勤務時間", exact=True).click()
        page.get_by_role("tab", name="連携", exact=True).click()
        self.assertEqual(gitlab.input_value(), "https://git.example.invalid")
        page.locator("#sb-settings-save").click()
        page.locator(".sb-settings").wait_for(state="hidden")
        open_tab()
        self.assertEqual(gitlab.input_value(), "https://git.example.invalid")
        self.assertTrue(section.get_by_role("checkbox", name="品質管理").is_checked())
        self.assertEqual(section.locator(".sb-project-row input:checked").count(), 3)
        section.get_by_role("button", name="Redmine", exact=True).click()
        self.assertEqual(redmine.input_value(), "https://team.example.invalid")
        redmine.select_option(index=0)
        page.locator(".sb-settings-cancel").click()
        open_tab()
        self.assertEqual(gitlab.input_value(), "https://git.example.invalid")
        section.get_by_role("button", name="Redmine", exact=True).click()
        self.assertEqual(redmine.input_value(), "https://team.example.invalid")
        self.assertEqual(requests, [])

    def test_mock_project_selection_is_scoped_and_respects_cancel_and_empty(self):
        page = self.page(MOCK)
        page.set_default_timeout(3200)
        section = page.locator("#sb-integrations-section")

        def open_tab():
            page.locator(".sb-settings-open").click()
            page.get_by_role("tab", name="連携", exact=True).click()

        open_tab()
        query = section.get_by_role("searchbox")
        count = section.locator(".sb-project-count")
        self.assertIn("選択 2件", count.inner_text())
        query.fill("quality")
        section.get_by_text("表示中をすべて選ぶ").click()
        self.assertIn("選択 3件", count.inner_text())
        query.fill("基盤")
        section.get_by_text("表示中の選択を解除").click()
        query.fill("該当なし")
        self.assertIn("選択 2件", count.inner_text())
        self.assertTrue(section.locator(".sb-project-empty").is_visible())
        query.fill("")
        section.get_by_role("button", name="GitLab", exact=True).click()
        self.assertFalse(section.get_by_role("checkbox", name="品質管理", exact=True).is_checked())
        section.get_by_role("button", name="Redmine", exact=True).click()
        self.assertTrue(section.get_by_role("checkbox", name="品質管理", exact=True).is_checked())
        page.locator("#sb-settings-save").click()
        page.locator(".sb-settings").wait_for(state="hidden")
        self.assertEqual(page.locator('[data-work-key="基盤移行/REDMINE-10042"]').count(), 0)
        self.assertTrue(page.locator('.sb-action-detail[data-work-key="品質管理/REDMINE-10052"]').is_visible())
        open_tab()
        section.get_by_text("選択を解除", exact=True).click()
        page.locator("#sb-settings-save").click()
        self.assertIn("1件以上", section.locator(".sb-link-error").inner_text())
        self.assertTrue(section.locator('input[aria-invalid="true"]').is_visible())
        page.locator(".sb-settings-cancel").click()
        open_tab()
        self.assertTrue(section.get_by_role("checkbox", name="品質管理", exact=True).is_checked())
        self.assertFalse(section.get_by_label("基盤移行").is_checked())

    def test_mock_both_services_keep_projects_and_probes_separate(self):
        page = self.page(MOCK)
        page.set_default_timeout(3500)
        area = page.locator("#sb-integrations-section")
        page.locator(".sb-settings-open").click()
        page.locator("#sb-settings-tab-integrations").click()
        area.get_by_label("運用改善", exact=True).uncheck()
        area.get_by_role("switch", name="基盤移行 へのコメント投稿を許可").check()
        area.get_by_role("button", name="Redmine の接続を確認").click()
        area.get_by_role("button", name="GitLab", exact=True).click()
        self.assertFalse(area.get_by_role("switch", name="基盤移行 へのコメント投稿を許可").is_checked())
        area.get_by_label("基盤移行", exact=True).uncheck()
        area.get_by_label("取得する範囲").select_option("assigned")
        area.get_by_role("button", name="Redmine", exact=True).click()
        area.get_by_text("確認済み", exact=True).wait_for()
        self.assertTrue(area.get_by_role("switch").is_checked())
        page.locator("#sb-settings-save").click()
        page.locator(".sb-settings").wait_for(state="hidden")
        page.locator(".sb-work-strip .all").click()
        drawer = page.locator("dialog.sb-work")
        rows = drawer.locator(".sb-w-row").all_inner_texts()
        self.assertFalse(any("REDMINE-10001" in row for row in rows))
        self.assertTrue(any("REDMINE-10042" in row for row in rows))
        self.assertEqual(sum("GITLAB-45" in row for row in rows), 1)
        page.keyboard.press("Escape")
        page.locator(".sb-col-act .sb-w-entry").nth(2).click()
        drawer.get_by_role("button", name="チームで共有", exact=True).click()
        drawer.get_by_text("自分が担当を続ける", exact=True).click()
        dest = drawer.locator("#ticket-draft-system")
        self.assertEqual(dest.locator("option").count(), 2)
        dest.select_option("gitlab")
        self.assertEqual(drawer.get_by_label("登録するプロジェクト").input_value(), "operations")
        drawer.get_by_text("ほかの人に引き渡す", exact=True).click()
        self.assertTrue(dest.locator('option[value=gitlab]').is_disabled())
        self.assertNotEqual(dest.input_value(), "gitlab")

    def test_mock_project_probe_and_lookup_keep_same_numbers_distinct(self):
        page = self.page(MOCK)
        page.set_default_timeout(3100)
        section = page.locator("#sb-integrations-section")
        page.locator(".sb-settings-open").click()
        page.get_by_role("tab", name="連携", exact=True).click()
        section.get_by_role("checkbox", name="このサービスの課題を表示する").uncheck()
        section.get_by_text("GitLab", exact=True).click()
        section.get_by_role("checkbox", name="このサービスの課題を表示する").check()
        section.get_by_label("顧客サポート").check()
        section.locator("summary").click()
        section.get_by_label("GitLab の確認結果").select_option("partial")
        section.get_by_role("button", name="GitLab の接続を確認").click()
        section.locator(".sb-project-state").get_by_text("権限なし", exact=True).wait_for()
        self.assertTrue(section.get_by_role("switch", name="顧客サポート へのコメント投稿を許可").is_disabled())
        self.assertEqual(section.get_by_text("確認済み", exact=True).count(), 2)
        page.locator("#sb-settings-save").click()
        page.locator(".sb-settings").wait_for(state="hidden")
        page.locator(".sb-work-strip .all").click()
        drawer = page.locator("dialog.sb-work")
        self.assertEqual(drawer.locator(".sb-w-row").count(), 3)
        self.assertNotIn("顧客サポート", drawer.inner_text())
        drawer.get_by_label("プロジェクト").select_option("migration")
        self.assertEqual(drawer.locator(".sb-w-row").count(), 1)
        self.assertIn("基盤移行", drawer.locator(".sb-w-row").inner_text())
        page.keyboard.press("Escape")
        page.locator(".sb-w-guide").click()
        drawer.get_by_role("button", name="見本を試す", exact=True).click()
        drawer.locator(".sb-w-path").first.click()
        drawer.get_by_text("チケットを探す", exact=True).click()
        query = drawer.locator("#sb-work-query")
        query.fill("45")
        query.press("Enter")
        self.assertEqual(drawer.locator(".sb-w-match").count(), 2)
        drawer.get_by_label("検索するプロジェクト").select_option("migration")
        self.assertEqual(drawer.locator(".sb-w-match").count(), 1)
        self.assertIn("基盤移行", drawer.locator(".sb-w-match").inner_text())

    def test_mock_help_opens_connections_and_invalidates_outdated_probe(self):
        page = self.page(MOCK)
        page.set_default_timeout(2500)
        page.locator(".sb-w-guide").click()
        page.get_by_role("button", name="連携設定と接続確認", exact=True).click()
        page.get_by_role("button", name="連携設定を開く").click()
        page.locator("#sb-integrations-section").wait_for()
        page.wait_for_function("document.activeElement.id === 'sb-settings-tab-integrations'")
        self.assertEqual(page.locator("dialog[open]").count(), 0)
        page.keyboard.press("ArrowDown")
        self.assertEqual(page.get_by_role("tab", name="作業時間の見積り").get_attribute("aria-selected"), "true")
        page.keyboard.press("ArrowUp")
        area = page.locator("#sb-integrations-section")
        area.locator("summary").click()
        area.get_by_label("Redmine の確認結果").select_option("partial")
        probe = area.get_by_role("button", name="Redmine の接続を確認")
        probe.click()
        area.get_by_text("プロジェクトの閲覧権限", exact=False).wait_for()
        probe.click()
        area.get_by_role("checkbox", name="品質管理").check()
        self.assertIn("未確認", area.locator('[data-probe="redmine"]').inner_text())
        page.get_by_role("tab", name="Outlook と画面").click()
        area = page.locator("#sb-connection-section .sb-link-outlook")
        self.assertFalse(area.locator('[data-probe="redmine"]').count())
        area.locator("summary").click()
        area.get_by_label("Outlook の確認結果").select_option("offline")
        area.get_by_role("button", name="Outlook の接続を確認").click()
        area.get_by_text("Outlook を起動してから", exact=False).wait_for()
        self.assertFalse(area.locator('[data-probe="redmine"]').count())
        area.get_by_label("期限フラグ", exact=True).select_option("read")
        page.locator("#sb-settings-save").click()
        page.locator(".sb-w-guide").click()
        page.get_by_role("button", name="見本を試す", exact=True).click()
        page.locator(".sb-w-path").first.click()
        self.assertIn("読み取りのみ", page.locator(".sb-w-prompt").inner_text())
        self.assertEqual(page.locator(".sb-w-flag").count(), 0)

    def test_mock_personal_flags_are_explicit_and_reversible(self):
        page = self.page(MOCK)
        page.set_default_timeout(2200)
        drawer = page.locator("dialog.sb-work")
        guide = page.locator(".sb-w-guide")
        flag = drawer.locator(".sb-w-flag")
        self.assertIn("15:00", page.locator(".sb-w-briefing").inner_text())
        guide.click()
        drawer.get_by_role("button", name="見本を試す", exact=True).click()
        drawer.get_by_text("Outlook 側で期限を変えた例を見る", exact=True).click()
        self.assertIn("11/12", flag.inner_text())
        flag.locator("summary").click()
        save = flag.get_by_role("button", name="Outlook に期限を設定する")
        self.assertTrue(save.is_disabled())
        flag.locator("input").fill("2026-11-10")
        self.assertTrue(page.evaluate("SB_DATA.actions[0].due !== '2026-11-10'"))
        save.click()
        self.assertEqual(page.evaluate("SB_DATA.actions[0].due"), "2026-11-10")
        self.assertEqual(page.evaluate("SB_DATA.actions[0].thread_id"), "mail:thread:007")
        flag.locator("summary").click()
        flag.get_by_text("完了してフラグを外す", exact=True).click()
        self.assertNotIn("mail:thread:007", page.evaluate("SB_DATA.actions.map(a => a.thread_id)"))
        page.keyboard.press("Escape")
        page.locator(".sb-work-strip .done").click()
        drawer.locator(".sb-w-row").click()
        flag.get_by_text("完了を取り消す", exact=True).click()
        self.assertIn("11/10", flag.inner_text())
        self.assertEqual(page.evaluate("SB_DATA.actions[0].due"), "2026-11-10")

    def test_mock_due_row_side_by_side_and_loading_keeps_other_controls(self):
        context = self.browser.new_context(reduced_motion="reduce", viewport={"width": 985, "height": 900})
        self.addCleanup(context.close)
        context.route("**/*", lambda route: route.fulfill(content_type="text/html", body=self.mock_html))
        page = context.new_page()
        page.set_default_timeout(5000)
        page.goto("http://mock.test/?panel=flag-progress")
        page.wait_for_timeout(150)
        flag = page.locator("dialog[open] .sb-w-flag").first
        flag.locator("summary").click()
        row = flag.locator(".sb-w-due-row")
        date_input = row.locator("input[type=date]")
        save = row.get_by_role("button", name="Outlook に期限を設定する")
        date_input.wait_for(state="visible")
        self.assertTrue(date_input.is_visible())
        self.assertTrue(save.is_visible())
        boxes = [date_input.bounding_box(), save.bounding_box()]
        self.assertLess(abs((boxes[0]["y"] + boxes[0]["height"]) - (boxes[1]["y"] + boxes[1]["height"])), 2)
        date_input.fill("2026-12-30")
        save.click()
        save_button = row.locator("button").first
        self.assertIn("Outlook に反映中…", save_button.inner_text())
        self.assertTrue(save_button.is_disabled())
        self.assertTrue(date_input.is_disabled())
        self.assertTrue(flag.locator("details").evaluate("node => node.open"))
        close = page.locator("dialog[open]").get_by_role("button", name="閉じる").first
        self.assertFalse(close.is_disabled())
        page.wait_for_function("() => document.querySelector('.sb-w-flag').innerText.includes('12/30')", timeout=6000)

    def test_mock_pending_flag_shows_both_values_and_never_retries_implicitly(self):
        page = self.page(MOCK)
        page.set_default_timeout(2200)
        drawer = page.locator("dialog.sb-work")
        for outcome in ("failed", "conflict", "unknown"):
            page.locator(".sb-w-guide").click()
            drawer.get_by_role("button", name="見本を試す", exact=True).click()
            drawer.get_by_label("次の Outlook 反映の見本").select_option(outcome)
            drawer.locator(".sb-w-path").first.click()
            drawer.locator(".sb-w-flag summary").click()
            drawer.locator("input[type=date]").fill("2026-11-09")
            drawer.get_by_text("Outlook に期限を設定する", exact=True).click()
            page.keyboard.press("Escape")
            page.locator(".sb-range-btn").nth(2).click()
            page.locator(".sb-w-alert").click()
            status = drawer.locator(".sb-w-prompt")
            self.assertIn("11/09", status.inner_text())
            if outcome == "unknown":
                self.assertNotIn("ボードの内容を反映する", status.inner_text())
                status.get_by_text("Outlook の状態を再確認する", exact=True).click()
            prior = "11/16" if outcome == "failed" else "11/12"
            self.assertIn(prior, status.inner_text())
            status.get_by_text("Outlook の状態に戻す", exact=True).click()
            self.assertIn(prior, drawer.locator(".sb-w-flag").inner_text())
            self.assertEqual(page.locator(".sb-w-alert").count(), 0)
            page.keyboard.press("Escape")

    def test_mock_search_keeps_global_matches_when_switching_all_calendar_ranges(self):
        page = self.page(MOCK)
        page.set_default_timeout(2500)
        page.evaluate("""() => {
            const fetch = window.fetch
            window.queries = 0
            window.fetch = (url, ...args) => {
                if (url.startsWith('/api/search?')) queries++
                return fetch(url, ...args)
            }
        }""")
        page.locator(".sb-search-input").fill("REDMINE")
        page.wait_for_function("queries === 1 && document.querySelector('#sb-search-status').innerText.includes('4件')")
        for index, days, count in ((0, 1, 18), (1, 3, 26), (2, 7, 30), (3, 14, 30), (4, 30, 30), (0, 1, 18)):
            with self.subTest(days=days):
                page.locator(".sb-range-btn").nth(index).click()
                self.assertEqual(page.evaluate("[SB_DATA.scope.days, SB_DATA.threads.length]"), [days, count])
                self.assertIn("4件", page.locator("#sb-search-status").inner_text())
                self.assertEqual(page.evaluate("queries"), 1)

    def test_mock_schedule_buttons_match_mail_and_share_outlook_icon(self):
        page = self.page(MOCK)
        page.set_default_timeout(2000)
        page.locator(".sb-col-act .sb-card summary").first.click()
        card = page.locator(".sb-col-act .sb-card[open]").get_by_role("button", name="Outlook で開く", exact=True)
        style = """b => [getComputedStyle(b).fontSize, b.offsetHeight, b.querySelector('svg').getBoundingClientRect().width]"""
        reference = card.evaluate(style)
        self.assertEqual(reference, ["14px", 32, 16])
        path = card.locator("path").get_attribute("d")
        page.locator(".sb-agenda .sb-next-event").first.click()
        actions = page.locator("#sb-sched2-event-dialog .sb-sched2-actions")
        for button in (actions.locator("a"), actions.locator("button")):
            self.assertEqual(button.evaluate(style), reference)
        self.assertEqual(actions.locator("button path").get_attribute("d"), path)

    def test_mock_uses_live_header_and_independent_pagers(self):
        mock = self.page(MOCK)
        live = self.page(WEB)
        data = mock.evaluate("() => window.SB_DATA")
        live.evaluate("d => window.SB.render(d)", data)
        for selector in (".sb-header", ".sb-col-act .sb-pager", ".sb-col-wait .sb-pager", ".sb-col-read .sb-pager"):
            with self.subTest(selector=selector):
                self.assertEqual(mock.locator(selector).count(), 1)
                self.assertEqual(mock.locator(selector).text_content(), live.locator(selector).text_content())
                controls = "el => [...el.querySelectorAll('button, a, input, select, summary')].map(x=>x.className)"
                self.assertEqual(mock.locator(selector).evaluate(controls), live.locator(selector).evaluate(controls))
        self.assertEqual(mock.locator(".sb-today-pager .sb-page-label").inner_text(), "1〜3 / 8件")
        mock.locator(".sb-col-act .sb-page-next").click()
        mock.locator("#sb-today-next").click()
        self.assertEqual(mock.locator(".sb-col-act .sb-page-label").inner_text(), "6〜8 / 8件")
        self.assertEqual(mock.locator(".sb-today-pager .sb-page-label").inner_text(), "4〜6 / 8件")
        mock.locator("#sb-today-next").click()
        self.assertEqual(mock.locator(".sb-today-pager .sb-page-label").inner_text(), "7〜8 / 8件")
        self.assertTrue(mock.locator("#sb-today-next").is_disabled())
        mock.locator(".sb-today .sb-effort-toggle").first.click()
        mock.locator(".sb-today .sb-effort-number").first.fill("5")
        mock.locator(".sb-today .sb-effort-save").first.click()
        self.assertIn("足りません", mock.locator(".sb-today-line").text_content())
        self.assertTrue(mock.locator("#sb-today-next").is_disabled())
        mock.locator(".sb-today .sb-effort-toggle").first.click()
        mock.locator(".sb-today .sb-effort-reset").first.click()
        self.assertNotIn("足りません", mock.locator(".sb-today-line").text_content())
        mock.locator(".sb-range-btn").first.click()
        self.assertEqual(mock.locator(".sb-scope-note").inner_text(), "直近 1日")
        self.assertEqual(mock.locator(".sb-today-pager .sb-page-label").inner_text(), "1〜3 / 5件")
        self.assertEqual(mock.locator(".sb-action-detail[data-work-key]").count(), 2)
        mock.locator(".sb-range-btn").nth(2).click()
        self.assertTrue(mock.locator("#sb-today-prev").is_disabled())

    def test_mock_today_row_opens_the_selected_mail_without_stealing_controls(self):
        page = self.page(MOCK)
        page.set_default_timeout(2500)
        drawer = page.locator(".sb-ticket-drawer")
        row = page.locator(".sb-today .sb-action:has(.is-open)").first
        title = row.locator(".sb-action-detail")
        self.assertEqual(page.locator(".sb-today .sb-ticket-open").count(), 0)
        for trigger in ("reason", "Enter", "Space"):
            with self.subTest(trigger=trigger):
                if trigger == "reason":
                    row.locator(".sb-action-reason").click()
                else:
                    title.press(trigger)
                self.assertTrue(drawer.is_visible())
                selected = page.evaluate("id => SB_DATA.threads.find(t => t.id === id)", title.get_attribute("data-ticket-open"))
                self.assertEqual(drawer.locator(".sb-ticket-mail-detail h3").text_content(), selected["subject"])
                page.keyboard.press("Escape")
                self.assertTrue(drawer.is_hidden())
                # close イベントが届き、クリックした行の見出しに戻るのを待つ。
                page.wait_for_function("el => el === document.activeElement", arg=title.element_handle())
            if trigger == "reason":
                page.locator("#sb-today-next").click()
        row.locator(".sb-effort-toggle").click()
        row.locator(".sb-effort-number").click()
        row.locator(".sb-effort-cancel").click()
        self.assertTrue(drawer.is_hidden())
        row.get_by_role("button", name="Outlook で開く").click()
        self.assertTrue(drawer.is_hidden())
        row.locator("button.is-jump").click()
        self.assertTrue(drawer.is_hidden())

    def test_mock_today_covers_all_visible_deadlines_without_duplicates(self):
        mock = self.page(MOCK)
        threads = self.data["threads"]
        threads[8].update(due="2026-11-10", due_source="ai")
        threads[15].update(due="2026-11-18")
        threads[16].update(due="2026-11-08", hidden=True)
        self.data["actions"] = [
            {"thread_id": t["id"], "title": "確認する", "due": t["due"]} for t in (threads[0], threads[1], threads[3])
        ]
        mock.evaluate("d => SB_PREVIEW.select(d)", self.data)
        ids = []
        for count in (3, 3, 2):
            actions = mock.evaluate("() => SB_DATA.actions.map(a => a.thread_id)")
            self.assertEqual(len(actions), count)
            ids.extend(actions)
            if len(ids) == 6:
                self.assertIn("AI推定", mock.locator(".sb-action-labels").first.inner_text())
            if len(ids) < 8:
                mock.locator("#sb-today-next").click()
        self.assertTrue(mock.locator("#sb-today-next").is_disabled())
        self.assertEqual(ids[:3], [action["thread_id"] for action in self.data["actions"]])
        due = [t for t in threads if t["id"] not in ids[:3] and t.get("due") and not t.get("hidden")]
        self.assertEqual(ids[3:], [t["id"] for t in sorted(due, key=lambda t: t["due"])])
        self.assertEqual(len(ids), len(set(ids)))
        mock.locator("#sb-today-prev").click()
        self.assertEqual(mock.locator(".sb-action-rank").first.inner_text(), "4")
        mock.evaluate("() => SB_PREVIEW.select(SB_FIXTURES.empty)")
        self.assertEqual(mock.locator(".sb-today-pager, .sb-action").count(), 0)

    def test_mock_drawer_resizes_per_axis_and_resets(self):
        page = self.page(MOCK)
        page.set_default_timeout(2500)
        drawer = page.locator("dialog.sb-work")
        grip = drawer.get_by_role("separator")
        toggle = drawer.locator(".sb-drawer-size")
        page.set_viewport_size({"width": 1440, "height": 800})
        page.locator(".sb-work-strip .all").click()

        def dimension(key):
            return round(drawer.bounding_box()[key])

        def drag(dx, dy):
            rect = grip.bounding_box()
            x, y = rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x + dx, y + dy, steps=4)
            page.mouse.up()

        self.assertEqual(dimension("width"), 576)
        self.assertEqual(grip.get_attribute("aria-orientation"), "vertical")
        drag(-70, 0)
        self.assertEqual(dimension("width"), 646)
        grip.press("ArrowLeft")
        self.assertEqual(grip.get_attribute("aria-valuenow"), "662")
        page.keyboard.press("Escape")
        page.locator(".sb-w-guide").click()
        self.assertEqual(dimension("width"), 662)
        drawer.get_by_role("button", name="案件詳細", exact=True).click()
        self.assertEqual(dimension("width"), 662)
        page.set_viewport_size({"width": 985, "height": 800})
        self.assertLessEqual(drawer.bounding_box()["width"], 492.5)
        page.set_viewport_size({"width": 984, "height": 800})
        drawer.get_by_role("separator", name="詳細の高さを調整する").wait_for()
        self.assertEqual(grip.get_attribute("aria-orientation"), "horizontal")
        self.assertEqual(dimension("width"), 984)
        self.assertEqual(dimension("height"), 680)
        drag(0, -40)
        self.assertEqual(dimension("height"), 720)
        grip.press("ArrowDown")
        self.assertEqual(dimension("height"), 704)
        grip.press("End")
        self.assertEqual(dimension("height"), 768)
        grip.press("Home")
        self.assertEqual(dimension("height"), 480)
        toggle.click()
        self.assertEqual(dimension("height"), 680)
        page.set_viewport_size({"width": 1440, "height": 800})
        drawer.get_by_role("separator", name="詳細の幅を調整する").wait_for()
        self.assertEqual(dimension("width"), 662)
        toggle.click()
        self.assertEqual(dimension("width"), 576)
        toggle.click()
        self.assertEqual(dimension("width"), 720)
        page.mouse.click(45, 120)
        self.assertTrue(drawer.is_hidden())

    def test_today_motion_tracks_direction_without_replaying_on_refresh(self):
        for directory in (WEB, MOCK):
            page = self.board_page(directory)
            for turn, name in (("next", "sb-page-in"), ("prev", "sb-page-in-prev")):
                with self.subTest(directory=directory.name, direction=turn):
                    button = page.locator(".sb-today .sb-page-" + turn)
                    self.assertEqual(button.evaluate("""el => {
                        el.click();
                        return getComputedStyle(document.querySelector('.sb-today .sb-actions')).animationName;
                    }"""), name)
            page.evaluate("SB.render(SB_DATA)")
            rows = page.locator(".sb-today .sb-actions")
            self.assertEqual(rows.evaluate("e=>getComputedStyle(e).animationName"), "none")
            page.evaluate("document.documentElement.dataset.sbMotion = 'reduce'")
            page.locator(".sb-today .sb-page-next").click()
            self.assertEqual(rows.evaluate("e=>getComputedStyle(e).animationName"), "none")

    def test_motion_defaults_on_and_saves_in_this_browser(self):
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(3000)
        page.route("**/*", lambda r: r.fulfill(content_type="text/html", body=self.mock_html))
        page.goto("http://mock.test/?panel=outlook")
        toggle = page.get_by_role("checkbox", name="アニメーションを使う")
        self.assertTrue(toggle.is_checked())
        toggle.uncheck()
        page.locator("#sb-settings-save").click()
        page.wait_for_function("localStorage.getItem('sb-motion-v1') === 'reduce'")
        page.emulate_media(reduced_motion="no-preference")
        page.reload()
        self.assertFalse(toggle.is_checked())
        self.assertEqual(page.locator("html").get_attribute("data-sb-motion"), "reduce")
        toggle.check()
        page.locator("#sb-settings-save").click()
        page.wait_for_function("localStorage.getItem('sb-motion-v1') === 'full'")
        page.reload()
        self.assertTrue(toggle.is_checked())

    def test_live_motion_save_failure_keeps_enabled_and_local_only(self):
        page = self.board_page(WEB)
        page.evaluate("""() => {
            window.SB_LOAD_SETTINGS = () => Promise.resolve({});
            window.SB_SETTINGS = data => { window.sent = data; return Promise.reject(new Error('invalid')); };
            window.SB_OPEN_SETTINGS('connection');
        }""")
        toggle = page.get_by_role("checkbox", name="アニメーションを使う")
        self.assertTrue(toggle.is_checked())
        toggle.uncheck()
        page.locator("#sb-settings-save").click()
        page.wait_for_function("!!window.sent")
        self.assertNotIn('animations', page.evaluate("JSON.stringify(window.sent)"))
        self.assertNotEqual(page.locator("html").get_attribute("data-sb-motion"), "reduce")
        page.evaluate("window.SB_SETTINGS = () => Promise.resolve({})")
        page.locator("#sb-settings-save").click()
        page.wait_for_function("document.documentElement.dataset.sbMotion === 'reduce'")

    def test_drawer_motion_matches_at_both_edges_and_on_close(self):
        for directory in (WEB, MOCK):
            page = self.board_page(directory)
            page.emulate_media(reduced_motion="reduce")
            for width, button in ((985, "仕事一覧"), (390, "使い方を見る")):
                with self.subTest(directory=directory.name, width=width):
                    page.set_viewport_size({"width": width, "height": 900})
                    opener = page.get_by_role("button", name=button).first
                    # 実際の遷移を途中で止めて測る。処理の遅い端末でもフレーム数に依存しない。
                    result = opener.evaluate("""async b => {
                        function sample(d, finish) {
                            const s = getComputedStyle(d);
                            const moves = d.getAnimations();
                            for (const a of moves) {
                                a.pause();
                                a.currentTime = a.effect.getTiming().duration / 2;
                            }
                            const m = new DOMMatrix(s.transform);
                            const row = [m.m41, m.m42, Number(s.opacity), s.transitionDuration.split(',')[0]];
                            if (finish) for (const a of moves) a.finish();
                            return row;
                        }
                        b.focus(); b.click();
                        const d = document.querySelector('dialog[open]');
                        const entry = sample(d, true);
                        const closed = new Promise(resolve => d.addEventListener('close', resolve, {once:true}));
                        d.close();
                        const exit = sample(d, false);
                        await closed;
                        if (!d.isConnected) exit[3] = 'removed';
                        for (const a of d.getAnimations()) a.finish();
                        return [entry, exit, !d.open, document.activeElement === b];
                    }""")
                    page.locator("dialog.sb-work, dialog.sb-job-drawer").first.wait_for(state="hidden")
                    self.assertEqual(result[2:], [True, True])
                    for (x, y, opacity, duration), expected in zip(result[:2], ("0.22s", "0.16s")):
                        self.assertEqual(duration, expected)
                        self.assertGreater(x if width >= 985 else y, 0)
                        self.assertEqual(y if width >= 985 else x, 0)
                        self.assertTrue(0 < opacity < 1, result)
            page.evaluate("document.documentElement.dataset.sbMotion = 'reduce'")
            page.get_by_role("button", name="使い方を見る").first.click()
            drawer = page.locator("dialog[open]")
            self.assertEqual(drawer.evaluate("d => d.getAnimations().length"), 0)
            page.keyboard.press("Escape")
            drawer.wait_for(state="hidden")
            if directory == WEB:
                page.locator("dialog.sb-job-drawer").wait_for(state="detached")

    def test_disclosure_motion_matches_on_board_and_mail(self):
        for directory in (WEB, MOCK):
            page = self.board_page(directory)
            page.emulate_media(reduced_motion="reduce")
            # ::details-content は getAnimations() に含まれないので遅延だけをずらして途中を測る。
            page.add_style_tag(content="details::details-content {transition-delay: -60ms !important}")
            for selector in ("#sb-extra-schedule", "#sb-extra-brief", "#sb-extra-stats", ".sb-col-act .sb-card"):
                with self.subTest(directory=directory.name, selector=selector):
                    panel = page.locator(selector).first
                    # 開閉の両方向で、見出しを残したまま本文が伸縮する。
                    heights, opacity = panel.evaluate("""async el => {
                        const b = el.matches('.sb-board-extra')
                            ? document.getElementById(el.id + '-toggle') : el.querySelector('summary');
                        const s = getComputedStyle(el, '::details-content');
                        const heights = [], opacity = [];
                        const frame = () => new Promise(requestAnimationFrame);
                        for (let i=0; i<30 && Number(s.opacity) < 1 && Number(s.opacity) > 0; i++) await frame();
                        heights.push(el.offsetHeight);
                        for (let n=0; n<2; n++) {
                            b.click();
                            heights.push(el.offsetHeight);
                            opacity.push(Number(s.opacity));
                            for (let i=0; i<30 && Number(s.opacity) > 0 && Number(s.opacity) < 1; i++) await frame();
                            heights.push(el.offsetHeight);
                        }
                        return [heights,opacity];
                    }""")
                    self.assertTrue(heights[0] < heights[1] < heights[2] > heights[3] > heights[4], heights)
                    self.assertTrue(all(0 < o < 1 for o in opacity), opacity)
            page.evaluate("document.documentElement.dataset.sbMotion = 'reduce'")
            toggle = page.locator("#sb-extra-schedule-toggle")
            for opened in (True, False):
                toggle.click()
                self.assertEqual(page.locator("#sb-extra-schedule").evaluate(
                    "el => [el.open, el.getAnimations().length]"), [opened, 0])

    def test_mock_motion_follows_open_state_and_board_preference(self):
        page = self.page(MOCK, animate=True)
        page.set_default_timeout(3000)
        drawer = page.locator("dialog.sb-work")
        page.emulate_media(reduced_motion="reduce")
        for width, direction in ((1127, "X"), (390, "Y")):
            page.set_viewport_size({"width": width, "height": 759})
            page.locator(".sb-w-guide").click()
            self.assertIn("translate" + direction, drawer.evaluate(
                "d => getComputedStyle(d).getPropertyValue('--sb-offscreen')"))
            self.assertEqual(drawer.evaluate("d => getComputedStyle(d).transitionDuration"), "0.22s")
            page.keyboard.press("Escape")
            drawer.wait_for(state="hidden")
            self.assertFalse(page.locator("body").evaluate("b => b.classList.contains('is-ticket-drawer')"))

        for key in ("schedule", "brief", "stats"):
            panel = page.locator("#sb-extra-" + key)
            # 本文の高さと不透明度が変わる。details 全体の display を切ると途中の状態が失われる。
            for opening in (True, False):
                value = panel.evaluate("""(el) => {
                    const style = getComputedStyle(el, '::details-content')
                    const before = style.opacity
                    document.getElementById(el.id + '-toggle').click()
                    return [before, style.opacity, style.transitionDuration, el.open]
                }""")
                self.assertEqual(value[0], value[1])
                self.assertIn("0.18s", value[2])
                self.assertEqual(value[3], opening)
                page.wait_for_function("""([key, end]) =>
                    getComputedStyle(document.getElementById(key), '::details-content').opacity === end""",
                    arg=["sb-extra-" + key, "1" if opening else "0"])

        page.evaluate("document.documentElement.dataset.sbMotion = 'reduce'")
        panel = page.locator("#sb-extra-schedule")
        toggle = page.locator("#sb-extra-schedule-toggle")
        toggle.click()
        self.assertTrue(panel.is_visible())
        self.assertEqual(panel.evaluate("el => getComputedStyle(el, '::details-content').transitionDuration"), "0s")
        toggle.click()
        self.assertTrue(panel.is_hidden())
        page.locator(".sb-w-guide").click()
        self.assertEqual(drawer.evaluate("el => getComputedStyle(el).transitionDuration"), "0s")
        page.keyboard.press("Escape")
        self.assertTrue(drawer.is_hidden())

    def test_mock_work_handoff_from_act_to_wait_and_back(self):
        page = self.page(MOCK)
        page.set_default_timeout(2500)
        drawer = page.locator("dialog.sb-work")
        entry = page.locator(".sb-col-act .sb-w-entry").nth(2)

        def press(name):
            drawer.get_by_role("button", name=name, exact=True).click()

        entry.click()
        press("チームで共有")
        drawer.locator(".sb-w-path").last.click()
        self.assertTrue(drawer.get_by_role("button", name="Redmine の新規作成画面を開く").is_disabled())
        drawer.locator("#ticket-draft-system").select_option("gitlab")
        drawer.get_by_label("登録するプロジェクト").select_option("migration")
        press("GitLab の新規作成画面を開く")
        self.assertIn("基盤移行", drawer.locator(".sb-w-match").inner_text())
        page.keyboard.press("Escape")
        page.locator(".sb-col-act .sb-page-next").click()
        page.locator(".sb-col-act .sb-cards:not(.is-page-in)").wait_for()
        page.locator(".sb-col-act .sb-page-prev").click()
        page.locator(".sb-col-act .sb-cards:not(.is-page-in)").wait_for()
        entry.click()
        self.assertIn("番号待ち", drawer.inner_text())
        press("登録したチケットを確認する")
        press("このチケットに結び付ける")
        self.assertIn("運用担当", drawer.locator(".sb-w-facts").inner_text())
        press("確認予定を決める")
        drawer.locator("select").select_option(index=1)
        press("確認予定を保存")
        press("WAIT の仕事欄に移動する")
        wait = page.locator(".sb-col-wait .sb-w-shortcut")
        ref = wait.get_attribute("data-ref")
        self.assertTrue(ref.startswith("GITLAB-"))
        self.assertIn("17:00", wait.inner_text())
        wait.click()
        press("回答が届いた例を見る")
        press("ACT の仕事欄に移動する")
        act = page.locator(".sb-col-act .sb-w-shortcut")
        self.assertEqual(act.get_attribute("data-ref"), ref)
        act.click()
        self.assertIn("運用担当", drawer.locator(".sb-w-facts").inner_text())
        press("確認済みにする")
        self.assertIn("進行中", drawer.locator(".sb-w-facts").inner_text())

    def test_mock_work_bindings_survive_navigation_without_creating_duplicates(self):
        page = self.page(MOCK)
        page.set_default_timeout(2500)
        drawer = page.locator("dialog.sb-work")
        total = page.locator(".sb-work-strip .all b")
        before = total.inner_text()
        page.locator("#sb-today-next").click()
        page.locator("#sb-today-next").click()
        page.locator('.sb-action-detail[data-ticket-open="mail:thread:007"]').click()
        drawer.get_by_text("チームで共有", exact=True).click()
        drawer.locator(".sb-w-path").first.click()
        drawer.get_by_label("登録するプロジェクト").select_option("operations")
        drawer.get_by_text("Redmine の新規作成画面を開く", exact=True).click()
        page.keyboard.press("Escape")
        page.locator("#sb-today-prev").click()
        page.locator("#sb-today-next").click()
        page.locator('.sb-action-detail[data-ticket-open="mail:thread:007"]').click()
        drawer.get_by_text("登録したチケットを確認する", exact=True).click()
        drawer.get_by_text("このチケットに結び付ける", exact=True).click()
        self.assertIn("自分", drawer.locator(".sb-w-facts").inner_text())
        self.assertEqual(total.inner_text(), before)
        page.keyboard.press("Escape")
        page.locator("#sb-today-prev").click()
        page.locator('.sb-action-detail[data-ticket-open="mail:thread:001"]').click()
        drawer.get_by_text("紐づけを管理する", exact=True).click()
        drawer.get_by_text("紐づけを取り消す", exact=True).click()
        drawer.get_by_text("候補を確認する", exact=True).click()
        query = drawer.locator("#sb-work-query")
        ref = query.input_value()
        for term, hits in (("GITLAB-99999", 0), ("GITLAB-45", 2), ("復旧", 1), (ref, 1)):
            query.fill(term)
            query.press("Enter")
            self.assertEqual(drawer.locator(".sb-w-match").count(), hits)
        drawer.get_by_text("このチケットに結び付ける", exact=True).click()
        drawer.get_by_text("自分の関連メール（2件）", exact=True).click()
        drawer.locator("details[open] .sb-w-note").wait_for()
        self.assertIn("Outlook", drawer.inner_text())
        drawer.get_by_role("button", name="Redmine で履歴を見る").click()
        self.assertIn("チームのコメント", drawer.get_by_role("status").inner_text())
        self.assertEqual(page.locator('.sb-action-detail[data-work-key$="/REDMINE-10001"]').count(), 1)
        self.assertEqual(total.inner_text(), before)
        page.keyboard.press("Escape")
        page.locator(".sb-col-act .sb-w-entry").first.click()
        drawer.get_by_text("紐づけを管理する", exact=True).click()
        drawer.get_by_text("紐づけを取り消す", exact=True).click()
        self.assertIn("候補を確認する", drawer.inner_text())
        self.assertEqual(total.inner_text(), before)

    def test_mock_today_unifies_deadlines_and_drops_review_when_finished(self):
        page = self.page(MOCK)
        page.set_default_timeout(2500)
        actions = []
        while True:
            actions.extend(page.evaluate("() => SB_DATA.actions.map(a => [a.work_key || a.thread_id, a.due])"))
            if page.locator("#sb-today-next").is_disabled():
                break
            page.locator("#sb-today-next").click()
        keys, deadlines = zip(*actions, strict=True)
        self.assertEqual(len(set(keys)), len(keys))
        self.assertEqual(list(deadlines), sorted(deadlines))
        self.assertEqual({key for key in keys if "/" in key},
                         {"基盤移行/GITLAB-45", "基盤移行/REDMINE-10042", "運用改善/REDMINE-10001"})
        page.locator("#sb-today-prev").click()
        page.locator("#sb-today-prev").click()
        review = page.locator('.sb-action-detail[data-work-key="基盤移行/GITLAB-45"]')
        self.assertEqual(page.locator(".sb-action").first.locator(".is-open, .is-jump").count(), 0)
        self.assertNotIn("収まります", page.locator(".sb-today-line").inner_text())
        review.press("Enter")
        drawer = page.locator("dialog.sb-work")
        self.assertIn("確認依頼", drawer.inner_text())
        drawer.get_by_role("button", name="確認済みにする").click()
        page.keyboard.press("Escape")
        self.assertEqual(review.count(), 0)
        self.assertEqual(page.locator(".sb-today-pager .sb-page-label").inner_text(), "1〜3 / 7件")
        page.locator(".sb-work-strip .watch").click()
        self.assertIn("GITLAB-45", drawer.inner_text())

    def test_mock_pending_can_use_existing_ticket_and_restore_personal_work(self):
        page = self.page(MOCK)
        page.set_default_timeout(2500)
        drawer = page.locator("dialog.sb-work")
        total = page.locator(".sb-work-strip .all b")
        page.locator(".sb-w-guide").click()
        drawer.get_by_role("button", name="見本を試す", exact=True).click()
        drawer.locator(".sb-w-path").first.click()

        def press(label):
            drawer.get_by_role("button", name=label, exact=True).click()

        def check_back(label="メールに戻る"):
            back = drawer.get_by_role("button", name=label, exact=True)
            self.assertEqual(back.get_attribute("class"), "sb-btn sb-drawer-action is-back")
            self.assertGreaterEqual(back.bounding_box()["height"], 44)
            self.assertEqual(back.evaluate("b => getComputedStyle(b).borderTopStyle"), "solid")
            icon = back.locator('svg[aria-hidden="true"]')
            self.assertTrue(icon.is_visible())
            self.assertTrue(icon.evaluate("s => getComputedStyle(s).transform").startswith("matrix(-1"))

        press("チームで共有")
        check_back()
        press("チケットを探す")
        check_back("共有に戻る")
        press("共有に戻る")
        drawer.locator(".sb-w-path").first.click()
        check_back()
        self.assertEqual(drawer.locator("input, textarea, form").count(), 0)
        drawer.get_by_label("登録するプロジェクト").select_option("operations")
        press("Redmine の新規作成画面を開く")
        check_back()
        query = drawer.locator("#sb-work-query")
        self.assertTrue(query.input_value().startswith("REDMINE-"))
        self.assertTrue(drawer.get_by_label("検索するプロジェクト").is_disabled())
        query.fill("復旧")
        press("探す")
        self.assertEqual(drawer.locator(".sb-w-match").count(), 0)
        query.fill("10001")
        press("探す")
        press("このチケットに結び付ける")
        self.assertIn("REDMINE-10001", drawer.inner_text())
        self.assertEqual(total.inner_text(), "11")
        drawer.get_by_text("自分の関連メール（3件）").click()
        drawer.locator("details[open] button").filter(has_text="四半期").click()
        drawer.get_by_text("紐づけを管理する").click()
        press("紐づけを取り消す")
        self.assertEqual(total.inner_text(), "12")
        self.assertNotIn("番号待ち", drawer.inner_text())
        press("チームで共有")
        drawer.locator(".sb-w-path").first.click()
        drawer.get_by_label("登録するプロジェクト").select_option("operations")
        press("Redmine の新規作成画面を開く")
        press("メールに戻る")
        press("登録を見送る")
        self.assertIn("個人タスク", drawer.inner_text())
        self.assertEqual(total.inner_text(), "12")

    def test_mock_work_overview_distinguishes_waiting_and_unavailable(self):
        page = self.page(MOCK)
        page.set_default_timeout(2500)
        drawer = page.locator("dialog.sb-work")
        page.locator(".sb-col-wait .sb-w-entry").nth(1).click()
        drawer.get_by_text("あとで見る", exact=True).click()
        self.assertTrue(drawer.get_by_text("保留を取り消す", exact=True).is_visible())
        page.keyboard.press("Escape")
        page.locator(".sb-work-strip .mine").click()
        self.assertIn("期限なし", drawer.inner_text())
        drawer.locator(".sb-w-count.later").click()
        self.assertEqual(drawer.locator(".sb-w-row").count(), 1)
        page.keyboard.press("Escape")
        for status, hint in (("stale", "as of"), ("none", "未取得")):
            page.locator(".sb-w-guide").click()
            drawer.get_by_role("button", name="見本を試す", exact=True).click()
            self.assertEqual(drawer.locator(".sb-w-path").count(), 5)
            drawer.get_by_label("外部課題の取得状態").select_option(status)
            self.assertIn(hint, drawer.inner_text())
            page.keyboard.press("Escape")
        self.assertEqual(page.locator(".sb-work-strip .wait b").inner_text(), "—")

    def test_mock_day_board_uses_the_same_gaps_for_agenda_and_today(self):
        page = self.page(MOCK)
        page.clock.set_fixed_time("2026-11-12T09:00:00Z")
        schedule = self.data["schedule"]
        schedule["workday"] = {"start": "09:00", "end": "12:00"}
        schedule["as_of"] = "2026-11-11T09:00:00+09:00"
        schedule["today"] = {
            "date": "2026-11-11",
            "events": [{
                "id": "1",
                "start_at": "2026-11-11T10:00:00+09:00",
                "end_at": "2026-11-11T11:00:00+09:00",
                "tentative": True,
            }],
        }
        for counted, total, longest, blocks, note in (
            (False, 3, 3, 1, "未回答の予定だけなら空きとして数えます。"),
            (True, 2, 1, 2, "未回答の予定も空き時間から除きます。"),
        ):
            with self.subTest(count_tentative=counted):
                schedule["count_tentative"] = counted
                page.evaluate("data => window.SB_PREVIEW.select(data)", self.data)
                self.assertIn(f"合計{total}時間、最長{longest}時間", page.locator(".sb-today-line").text_content())
                self.assertEqual(page.locator(".sb-day-gap").count(), blocks)
                self.assertIn(f"{longest}時間", page.locator(".sb-day-gap-label").text_content())
                self.assertIn(note, page.locator(".sb-agenda .sb-note").text_content())
                details = page.locator("#sb-extra-schedule")
                self.assertTrue(details.is_hidden())
                page.locator("#sb-extra-schedule-toggle").click()
                self.assertIn(note, details.inner_text())
                page.evaluate("() => window.SB.render(window.SB_DATA)")
                self.assertTrue(details.is_visible())
                page.locator("#sb-extra-brief-toggle").click()
                self.assertTrue(details.is_hidden())
                self.assertTrue(page.locator("#sb-extra-brief").is_visible())

    def test_today_total_and_continuous_time(self):
        self.data.pop("weekly", None)
        threads = self.data["threads"][:2]
        schedule = self.data["schedule"]
        schedule["workday"] = {"start": "09:00", "end": "12:00"}
        schedule["as_of"] = "2026-11-11T09:00:00+09:00"
        # 処理日と切り離し、30分の空きが3回ある状態を作る。
        schedule["today"]["date"] = "2026-11-11"
        schedule["today"]["events"] = [
            {
                "id": str(hour),
                "start_at": f"2026-11-11T{hour:02}:30:00+09:00",
                "end_at": f"2026-11-11T{hour + 1:02}:00:00+09:00",
                "show_as": "busy",
            }
            for hour in (9, 10, 11)
        ]
        for directory in (WEB, MOCK):
            page = self.page(directory)
            page.clock.set_fixed_time("2026-11-12T09:00:00Z")
            for minutes, fit, expected in (
                ([90], "out", "見積りは合計1.5時間です。"),
                ([30], "in", "空きに収まります。"),
                ([15, 15], "in", "空きに収まります。"),
                ([30, 30], "in", "見積りは合計1時間です。"),
                ([120], "out", "0.5時間足りません。"),
                ([None], "unknown", None),
            ):
                with self.subTest(target=directory.name, minutes=minutes):
                    self.data["threads"] = threads[:len(minutes)]
                    self.data["actions"] = []
                    for thread, estimate in zip(self.data["threads"], minutes, strict=True):
                        thread["effort_minutes"] = estimate
                        self.data["actions"].append({"thread_id": thread["id"], "title": "作業を確認する。"})
                    page.evaluate("data => window.SB_PREVIEW ? SB_PREVIEW.select(data) : SB.render(data)", self.data)
                    line = page.locator(".sb-today-line").text_content()
                    self.assertIn("空きは合計1.5時間、最長0.5時間", line)
                    self.assertEqual("収まります" in line, minutes in ([30], [15, 15]))
                    if expected is None:
                        self.assertNotIn("見積り", line)
                    else:
                        self.assertIn(expected, line)
                    self.assertEqual(page.locator(f".sb-today .sb-fit.is-{fit}").count(), len(minutes))

            if directory == WEB:
                # 仕事単位の画面だけで未見積りの件数を示す。空きに入るとは断定しない。
                job = {"key": "job", "title": "確認", "threads": [], "role": "mine", "next": "確認する"}
                work = {"projects": [], "items": [job], "today": ["job"], "candidates": []}
                page.evaluate("data => SB.render(data)", {**self.data, "work": work})
                line = page.locator(".sb-today-line").text_content()
                self.assertIn("見積りのない仕事が1件", line)
                self.assertNotIn("収まります", line)
                self.assertNotIn("見積りは合計", line)

    def test_mock_mail_ticket_states_and_management(self):
        page = self.page(MOCK)
        page.set_default_timeout(2300)
        drawer = page.locator("dialog.sb-work")
        wait = page.locator('.sb-card[data-thread-id="mail:thread:009"] .sb-w-entry')
        for width in (320, 390, 985, 1440, 1920):
            with self.subTest(width=width):
                page.set_viewport_size({"width": width, "height": 917})
                wait.first.click()
                self.assertIn("紐づけ済み", drawer.inner_text())
                self.assertIn("日程の回答確認", drawer.inner_text())
                self.assertIn("REDMINE-10005", drawer.inner_text())
                self.assertNotIn("未処理", drawer.inner_text())
                self.assertNotIn("探す", drawer.inner_text())
                self.assertNotIn("紐づけを取り消す", drawer.inner_text())
                self.assertEqual(drawer.locator(".sb-related-main").count(), 1)
                self.assertTrue(drawer.locator(".sb-related-main").evaluate("""el => {
                    const probe = document.createElement("span");
                    probe.style.color = "var(--sb-cyan)";
                    el.append(probe);
                    const same = getComputedStyle(el).backgroundColor === getComputedStyle(probe).color;
                    probe.remove();
                    return same;
                }"""))
                drawer.get_by_text("Redmine で開く", exact=True).click()
                self.assertIn("見本", drawer.inner_text())
                drawer.get_by_text("紐づけを管理する", exact=True).click()
                self.assertTrue(drawer.get_by_text("別のチケットも結び付ける", exact=True).is_visible())
                self.assertTrue(drawer.evaluate("el => el.scrollWidth <= el.clientWidth + 1"))
                page.keyboard.press("Escape")
        wait.first.click()
        drawer.get_by_text("紐づけを管理する", exact=True).click()
        drawer.get_by_text("紐づけ先を変更する", exact=True).click()
        drawer.get_by_text("メールに戻る", exact=True).click()
        self.assertIn("日程の回答確認", drawer.inner_text())
        drawer.get_by_text("紐づけを管理する", exact=True).click()
        drawer.get_by_text("別のチケットも結び付ける", exact=True).click()
        drawer.get_by_role("searchbox").fill("10042")
        drawer.get_by_role("searchbox").press("Enter")
        drawer.get_by_text("このチケットに結び付ける", exact=True).click()
        page.keyboard.press("Escape")
        wait.first.click()
        self.assertEqual(drawer.locator(".sb-related-card").count(), 2)
        drawer.get_by_text("紐づけを管理する", exact=True).click()
        drawer.get_by_label("操作するチケット").select_option(index=1)
        drawer.get_by_text("紐づけを取り消す", exact=True).click()
        self.assertEqual(drawer.locator(".sb-related-card").count(), 1)
        self.assertIn("REDMINE-10005", drawer.inner_text())
        page.keyboard.press("Escape")
        page.locator(".sb-col-act .sb-page-next").click()
        page.locator('.sb-card[data-thread-id="mail:thread:008"] .sb-w-entry').click()
        self.assertIn("候補が2件", drawer.inner_text())
        drawer.get_by_text("チケットを選ぶ", exact=True).click()
        self.assertEqual(drawer.locator(".sb-w-match").count(), 2)

    def test_mock_ticket_retry_and_email_answer_do_not_post(self):
        page = self.page(MOCK)
        page.set_default_timeout(2600)
        dialog = page.locator("dialog.sb-work")
        wait = page.locator('.sb-col-wait .sb-w-entry').first
        page.locator(".sb-w-guide").click()
        dialog.get_by_role("button", name="見本を試す", exact=True).click()
        dialog.get_by_label("外部課題の取得状態").select_option("stale")
        page.keyboard.press("Escape")
        wait.click()
        self.assertIn("as of", dialog.inner_text())
        self.assertNotIn("紐づけを管理する", dialog.inner_text())
        dialog.get_by_text("再確認する", exact=True).click()
        dialog.get_by_text("日程の回答確認", exact=True).click()
        dialog.get_by_text("回答が届いた例を見る", exact=True).click()
        page.keyboard.press("Escape")
        wait.click()
        dialog.get_by_text("回答と履歴を比較する", exact=True).click()
        self.assertIn("メールの回答", dialog.inner_text())
        self.assertIn("履歴の抜粋", dialog.inner_text())
        self.assertNotIn("投稿する", dialog.inner_text())
        dialog.get_by_text("メールに戻る", exact=True).click()
        self.assertIn("反映は未確認", dialog.inner_text())
        page.keyboard.press("Escape")
        page.locator(".sb-w-guide").click()
        dialog.get_by_role("button", name="見本を試す", exact=True).click()
        dialog.get_by_text("見本を最初に戻す", exact=True).click()
        dialog.get_by_text("仕事の見本をリセット", exact=True).click()
        page.keyboard.press("Escape")
        wait.click()
        self.assertNotIn("回答と履歴を比較する", dialog.inner_text())
        self.assertIn("紐づけ済み", dialog.inner_text())

    def test_mock_multiple_chain_refs_keep_confirmed_and_unconfirmed_separate(self):
        page, drawer = self.task_page()
        page.goto("http://mock.test/?panel=related")
        area = drawer.locator(".sb-w-related")
        self.assertIn("紐づけ済み 1件 · 候補 2件", area.inner_text())
        cards = area.locator(".sb-w-case")
        order = cards.locator(".sb-w-case-title span").all_inner_texts()
        self.assertEqual(len(order), 3)
        migration = cards.filter(has_text="基盤移行")
        migration.locator(".sb-w-case-action").click()
        self.assertIn("紐づけ済み 2件 · 候補 1件", area.inner_text())
        area.get_by_role("button", name="運用改善 / GITLAB-45 に結び付ける").click()
        self.assertIn("紐づけ済み 3件 · 候補 0件", area.inner_text())
        migration.get_by_role("button", name="基盤移行 / GITLAB-45 の紐づけを解除する").click()
        self.assertEqual(area.locator(".sb-w-case.is-linked").count(), 2)
        migration.locator(".sb-w-case-action").click()
        self.assertEqual(cards.locator(".sb-w-case-title span").all_inner_texts(), order)
        self.assertNotIn("コメント案を作る", drawer.inner_text())
        migration.locator(".sb-w-case-title").click()
        drawer.get_by_text("関連案件に戻る", exact=True).click()
        self.assertIn("紐づけ済み 3件", area.inner_text())
        drawer.get_by_text("仕事一覧に戻る", exact=True).click()
        drawer.get_by_role("heading", name="仕事一覧").wait_for()
        page.goto("http://mock.test/?panel=related&example=many")
        available = area.locator(".sb-w-case:not(.is-linked)")
        self.assertEqual(available.count(), 4)
        for count in range(4, 0, -1):
            available.first.locator(".sb-w-case-action").click()
            self.assertEqual(available.count(), count - 1)
        self.assertEqual(area.locator(".sb-w-case.is-linked").count(), 5)
        self.assertNotIn("コメント案を作る", drawer.inner_text())

    def test_mock_reply_comment_review_stops_duplicates_and_shows_uncertain_delivery(self):
        page = self.page(MOCK)
        page.set_default_timeout(3500)
        sent = []
        page.on("request", lambda request: sent.append(request.method) if request.method != "GET" else None)
        dialog = page.locator("dialog.sb-work")
        entry = page.locator(".sb-col-wait .sb-w-entry").first
        entry.click()
        dialog.get_by_text("日程の回答確認", exact=True).click()
        dialog.get_by_text("回答が届いた例を見る", exact=True).click()
        page.keyboard.press("Escape")
        entry.click()
        dialog.get_by_text("コメント案を作る", exact=True).click()

        def click(label):
            dialog.get_by_text(label, exact=True).click()

        def example(mode):
            click("見本の切り替え")
            dialog.get_by_label("確認する場面").select_option(mode)

        area = dialog.locator("textarea")
        area.fill("テストの記録です。")
        click("投稿内容を確認する")
        click("文面を修正する")
        self.assertEqual(area.input_value(), "テストの記録です。")
        example("same")
        self.assertEqual(dialog.get_by_text("コメント案を作る").count(), 0)
        self.assertIn("同じ文面", dialog.inner_text())
        self.assertEqual(dialog.get_by_text("投稿内容を確認する").count(), 0)
        example("similar")
        self.assertIn("試験結果", area.input_value())
        self.assertNotIn("11月16日", area.input_value())
        self.assertIn("送信者：設計担当", dialog.locator(".sb-w-attribution").inner_text())
        review = dialog.get_by_role("button", name="投稿内容を確認する")
        self.assertTrue(review.is_disabled())
        dialog.get_by_role("checkbox", name="送信者のメールアドレスを載せる").check()
        self.assertIn("@example.invalid", dialog.locator(".sb-w-attribution").inner_text())
        dialog.get_by_role("checkbox", name="未記録の内容だけが含まれています").check()
        self.assertTrue(review.is_enabled())
        area.fill("変更後の文面です。")
        self.assertTrue(review.is_disabled())
        for mode, message in (("unknown", "投稿結果を確認できません"), ("conflict", "履歴が変わったため投稿しませんでした"),
                              ("ok", "コメントを追加しました")):
            example(mode)
            click("投稿内容を確認する")
            self.assertIn("送信者：設計担当", dialog.locator(".sb-w-final").inner_text())
            click("この内容で投稿する")
            dialog.get_by_text(message, exact=True).wait_for()
            self.assertEqual(dialog.get_by_text("この内容で投稿する").count(), 0)
        click("メールに戻る")
        self.assertIn("この回答はコメントに追加しました", dialog.inner_text())
        self.assertEqual(dialog.get_by_text("コメント案を作る").count(), 0)
        self.assertEqual(sent, [])

    def test_live_confirmed_unknown_and_ticket_errors(self):
        page = self.page(WEB)
        page.set_default_timeout(2400)
        page.add_style_tag(path=WEB / "sb.css")
        page.evaluate("() => { window.SB_CHANGE_WORK = () => { throw Error('unexpected save'); }; }")
        thread = self.data["threads"][8]
        job = {"key": "issue", "ref": "REDMINE-10005", "number": 10005, "project": "A",
               "title": "日程の確認", "owner": "担当者", "due": "2026-11-12", "state": "進行中",
               "role": "wait", "threads": [thread["id"]], "url": "https://tickets.test/issues/10005",
               "notes": ["回答を待っています。"]}
        project = {"id": 101, "name": "A", "status": "ok"}
        self.data["work"] = {"service": "redmine", "projects": [project], "items": [job],
                             "candidates": [], "today": [], "revision": "1"}
        dialog = page.locator(".sb-job-drawer")

        def show():
            page.evaluate("data => SB.render(data)", self.data)
            page.locator('.sb-col-wait .sb-job-mail').first.click()

        thread.update(mail_reply_key="issue", latest_received_excerpt="日程を確認しました。")
        show()
        self.assertEqual(dialog.locator(".sb-related-main").count(), 1)
        dialog.get_by_text("回答と履歴を比較する", exact=True).click()
        self.assertIn(thread["latest_received_excerpt"], dialog.inner_text())
        self.assertIn(job["notes"][0], dialog.inner_text())
        self.assertEqual(dialog.locator("a").get_attribute("href"), job["url"])
        page.keyboard.press("Escape")
        job["threads"] = []
        thread["ticket_refs"] = []
        show()
        self.assertNotIn("紐づけ済み", dialog.inner_text())
        dialog.get_by_text("ほかの方法", exact=True).click()
        dialog.get_by_role("button", name="チケットを探す", exact=True).click()
        dialog.get_by_role("searchbox").wait_for()
        page.keyboard.press("Escape")
        thread["ticket_refs"] = [job["ref"]]
        project["status"] = "unknown"
        self.data["work"]["items"] = []
        for error, label in (("loading", "チケットを確認中"), ("timeout", "再確認する")):
            project["error"] = error
            show()
            self.assertIn(label, dialog.inner_text())
            self.assertNotIn("紐づけを管理する", dialog.inner_text())
            self.assertNotIn("候補を確認する", dialog.inner_text())
            page.keyboard.press("Escape")
