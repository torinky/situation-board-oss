"""モックと本体の仕事操作を、匿名データで同じ順番にたどる。"""
import json
import os
from unittest.mock import patch

from test_web_ticket_flow import ROOT, TicketWebFixture, build_html

from situation_board import sources, ticket_source, work
from situation_board.models import MailLoadResult, MailMessage, Thread

WIDTHS = (320, 390, 985, 1440, 1920)

# 件名、番号、日付、件数に依存させない。折り畳んだ中の操作は開いてから比較する。
CONTROLS = r"""(dialog, subjects) => {
    const result = {};
    const visible = n => n.getBoundingClientRect().width > 0 &&
        (!n.closest('details:not([open])') || n.matches('summary'));
    for (const n of dialog.querySelectorAll('button,summary,select,input,a.sb-job-btn')) {
        if (!visible(n) || n.matches('.sb-w-row,.sb-job-row')) continue;
        let key = n.innerText.trim().split('\n')[0].replace(/\s+\d+$/, '');
        if (n.matches('input')) key = n.type;
        if (n.matches('select')) key = n.id === 'ticket-draft-system' ? 'サービス選択' :
            (n.getAttribute('aria-label') || 'プロジェクト選択');
        if (n.matches('summary') && key.startsWith('Outlook')) key = '期限と完了';
        if (n.matches('summary')) key = key.replace(/（\d+件）/, '');
        if (!key) key = n.getAttribute('aria-label') || n.textContent.trim() || n.type;
        if (/^詳細の(高さ|幅)を広げる$/.test(key)) key = '広げる';
        if (/^確認 \d+$/.test(key)) key = '紐づけ先の件名';
        if (subjects.includes(n.innerText.trim())) key = '関連メールの件名';
        const icons = Array.from(n.querySelectorAll('svg path'), s => s.getAttribute('d')).join(' ');
        const count = (result[key]?.count || 0) + 1;
        result[key] = {icons, count, primary:n.matches('.is-primary,.sb-share-main'), disabled:!!n.disabled};
    }
    return {title: dialog.querySelector('h2').innerText, controls:result,
        width:dialog.getBoundingClientRect().width,
        overflow:dialog.scrollWidth > dialog.clientWidth + 1 ||
          dialog.getBoundingClientRect().width > innerWidth + 1 ||
          document.documentElement.scrollWidth > innerWidth + 1};
}"""


def differences(mock, live):
    left, right = mock["controls"], live["controls"]
    result = {}
    if mock["title"] != live["title"]:
        result["見出し"] = [mock["title"], live["title"]]
    for key, names in (("モックのみ", left.keys() - right.keys()), ("本体のみ", right.keys() - left.keys())):
        if names:
            result[key] = sorted(names)
    for key, field in (("主操作", "primary"), ("アイコン", "icons"), ("無効", "disabled"), ("個数", "count")):
        delta = sorted(n for n in left.keys() & right.keys() if left[n][field] != right[n][field])
        if delta:
            result[key] = delta
    return result


class TaskParityTest(TicketWebFixture):
    def setUp(self):
        super().setUp()
        state = self.state
        state.config["sources"]["gitlab"].update(enabled=True, project_ids=[101, 202], scope="related")
        feed = state.ticket_feed.readers["gitlab"]
        feed.service, feed.options = "gitlab", ticket_source.settings_view(state.config)["gitlab"]
        feed.sync(state.config, feed.service, feed.options, feed.generation)
        # 分類に応じた移動先を比較する。ダミー再分類による READ とモックの ACT をそろえる。
        candidate = next(t for t in state.view["threads"] if t["id"] == "mail:thread:008")
        self.assertIn("GITLAB-45", candidate["ticket_refs"])
        candidate["category"] = "act"
        row = next(t for t in state.view["threads"] if t["id"] == "mail:thread:007")
        msg = MailMessage(id="local", subject=row["subject"], sender_name="", store_id="store", entry_id="entry",
                          received_at=state.view["as_of"], task_flag="flagged", due_hint="2026-11-01")
        row.update(due=msg.due_hint, due_source="manual", task_flags=work.describe(
            Thread(id=row["id"], subject=msg.subject, messages=[msg])))
        state.work_board.change(state.config, feed.snapshot(), [row], {"action": "personal", "thread_id": row["id"]})
        wait_row = next(t for t in state.view["threads"] if t["id"] == "mail:thread:010")
        wait_msg = MailMessage(id="local-wait", subject=wait_row["subject"], sender_name="",
                               store_id="store", entry_id="entry-wait", received_at=state.view["as_of"],
                               task_flag="none")
        wait_row["task_flags"] = work.describe(
            Thread(id=wait_row["id"], subject=wait_msg.subject, messages=[wait_msg]))
        state.last_mail_result = MailLoadResult([msg], state.view["as_of"], None, None)
        state.config["sources"]["outlook"].update(enabled=True, mode="auto", flag_sync="explicit")
        def worker(payload, timeout):
            if payload["mode"] == "todo_view":
                return 0, json.dumps({"status":"ok", "count":0, "items":[]}), ""
            return 0, json.dumps({"status": "ok", "actual": {"flag": "none", "due": None}}), ""
        self.worker = patch.object(sources, "_run_worker", side_effect=worker)
        self.calls = self.worker.start()
        self.addCleanup(self.worker.stop)
        self.errors = []
        self.mock, self.live = [self.browser.new_page(reduced_motion="reduce") for _ in range(2)]
        for page in (self.mock, self.live):
            self.addCleanup(page.close)
            page.set_default_timeout(4500)
            page.on("pageerror", lambda e: self.errors.append(type(e).__name__))
            page.route("https://**", lambda route: route.abort())
        self.mock.context.set_offline(True)
        self.mock.set_content(build_html(ROOT))
        # 各幅で停止位置を比較する。開閉の途中は test_web_dashboard で測る。
        self.mock.evaluate("document.documentElement.dataset.sbMotion = 'reduce'")
        self.live.add_init_script("localStorage.setItem('sb-motion-v1', 'reduce')")
        self.live.goto(self.url)
        self.left = self.mock.locator("dialog.sb-work[open]")
        self.right = self.live.locator("dialog.sb-job-drawer[open]")
        self.report = {}
        self.subjects = [t["subject"] for t in state.view["threads"] if t.get("subject")]

    def compare(self, step, *shared):
        for width in WIDTHS:
            for page in (self.mock, self.live):
                page.set_viewport_size({"width": width, "height": 850})
            left, right = [drawer.evaluate(CONTROLS, self.subjects) for drawer in (self.left, self.right)]
            self.assertAlmostEqual(left["width"], right["width"], delta=1, msg=(step, width))
            for side, shot in (("モック", left), ("本体", right)):
                self.assertFalse(shot["overflow"], (step, side, width))
                self.assertTrue(set(shared) <= shot["controls"].keys(), (step, side, width, shot["controls"].keys()))
            delta = differences(left, right)
            if self.report.setdefault(step, delta) != delta:
                self.report[f"{step} ({width}px)"] = delta

    def both(self, text):
        for drawer in (self.left, self.right):
            drawer.locator("button").filter(has_text=text).first.click()

    def close(self):
        for drawer in (self.left, self.right):
            drawer.get_by_role("button", name="閉じる", exact=True).click()
            drawer.wait_for(state="hidden")

    def today(self):
        self.live.locator('.sb-action-detail[data-work-key^="mail-"]').first.click()
        for _ in range(5):
            personal = self.mock.locator(".sb-today .sb-action-detail").filter(has_text="四半期")
            if personal.count():
                personal.first.click()
                return
            self.mock.locator(".sb-today .sb-page-next").click()
        self.fail("TODAY に対象の個人タスクがない")

    def act(self):
        # 両方で、未登録かつチームへの依頼がある ACT を選ぶ。
        self.mock.locator('.sb-col-act [data-thread-id="mail:thread:003"] .sb-w-entry').click()
        self.live.locator('.sb-col-act [data-thread-id="mail:thread:006"] .sb-job-mail').click()

    def proposal(self, owner):
        self.both(owner)
        self.left.locator("#ticket-draft-system").select_option("gitlab")
        for drawer, project in ((self.left, "operations"), (self.right, "101")):
            drawer.get_by_label("登録するプロジェクト").select_option(project)
            drawer.get_by_role("button", name="GitLab の新規作成画面を開く").wait_for()
        self.left.get_by_role("button", name="メールに戻る", exact=True).wait_for()
        self.right.get_by_role("button", name="メールに戻る", exact=True).wait_for()
        self.compare(owner, "GitLab の新規作成画面を開く")
        self.close()

    def test_same_reply_delta_and_review_in_mock_and_live(self):
        from situation_board import ticket_comment, ticket_share
        from test_web_ticket_flow import fixture

        state = self.state
        options = state.config["sources"]["gitlab"]
        options["comment_target"] = {"base_url": options["base_url"], "user_id": 9, "project_ids": [101]}
        feed = state.ticket_feed.snapshot()
        job = next(j for j in work._external(feed)[1].values() if j["project_id"] == 101 and j["number"] == 45)
        row = next(t for t in state.view["threads"] if t["id"] == "mail:thread:006")
        row.update(sender_name="設計担当", sender_email="design@example.invalid",
                   latest_received_at="2026-11-11T10:15:00+09:00",
                   latest_received_excerpt="検収は11月16日で確定です。前日の15時までに試験結果の一覧を送ってください。よろしくお願いします。")
        next(s for s in row["task_flags"] if s["latest"]).update(answer=True, refs=[])
        state.work_board.change(state.config, feed, [row], {"action":"link", "thread_id":row["id"], "key":job["key"]})
        notes = [{"id":1, "created_at":"2026-11-11T10:00:00+09:00", "body":"11月16日に検収することが決まりました。"}]

        def read(path, **kw):
            if path == "/projects/101/issues/45":
                return {"id":job["id"], "project_id":101, "iid":45, "state":"opened", "title":job["title"]}
            if path.endswith("/notes"):
                return notes
            return fixture(path, **kw)

        def ai(config, task, payload):
            if task == "ticket_delta":
                return {"covered":[[0, 0]]}
            self.assertEqual(task, "ticket_comment")
            self.assertNotIn("11月16日", str(payload))
            return {"keep":[0]}

        def record(source, target, text):
            notes.append({"id":2, "created_at":row["latest_received_at"], "author":{"id":9}, "body":text})
            return 2

        with patch.object(ticket_source.TicketSource, "get", side_effect=read), patch.object(
                ticket_share, "_ask", side_effect=ai), patch.object(ticket_comment, "add_note", side_effect=record) as send:
            self.live.reload()
            self.live.locator('.sb-col-act [data-thread-id="mail:thread:006"] .sb-job-mail').click()
            entry = self.mock.locator(".sb-col-wait .sb-w-entry").first
            entry.click()
            self.left.get_by_text("日程の回答確認", exact=True).click()
            self.left.get_by_text("回答が届いた例を見る", exact=True).click()
            self.mock.keyboard.press("Escape")
            entry.click()
            self.both("コメント案を作る")
            self.left.get_by_text("見本の切り替え", exact=True).click()
            self.left.get_by_label("確認する場面").select_option("similar")
            for drawer in (self.left, self.right):
                area = drawer.locator("textarea")
                self.assertIn("試験結果", area.input_value())
                self.assertNotIn("11月16日", area.input_value())
                self.assertIn("11月16日", drawer.inner_text())
                self.assertIn("設計担当 <design@example.invalid>", drawer.locator(".sb-w-attribution").inner_text())
                self.assertTrue(drawer.get_by_role("button", name="投稿内容を確認する").is_disabled())
                check = drawer.get_by_label("未記録の内容だけが含まれています")
                check.check()
                area.fill("前日15時までに試験結果の一覧を送付してください。")
                self.assertFalse(check.is_checked())
                check.check()
            self.compare("追記案", "投稿内容を確認する", "送信者への通知を確認する")
            for drawer, service in ((self.left, "Redmine"), (self.right, "GitLab")):
                toggle = drawer.get_by_text("送信者への通知を確認する", exact=True)
                toggle.click()
                toggle.locator("..").get_by_text("購読者を変更しません").wait_for()
                guide = toggle.locator("..").inner_text()
                self.assertIn(service, guide)
                self.assertIn("購読者を変更しません", guide)
                toggle.click()
            for width in WIDTHS:
                for page, drawer in ((self.mock,self.left), (self.live,self.right)):
                    page.set_viewport_size({"width":width,"height":850})
                    self.assertTrue(drawer.locator("textarea").evaluate(
                        "el=>el.getBoundingClientRect().right<=el.closest('dialog').getBoundingClientRect().right+1"))
            self.live.keyboard.press("Escape")
            self.right.get_by_text("編集を続ける", exact=True).click()
            self.both("投稿内容を確認する")
            for drawer in (self.left, self.right):
                drawer.get_by_role("button", name="この内容で投稿する", exact=True).wait_for()
            self.compare("最終確認", "文面を修正する", "この内容で投稿する", "送信者への通知を確認する")
            self.assertEqual(self.report, {
                "追記案": {"モックのみ": ["見本の切り替え"]},
                "最終確認": {"モックのみ": ["見本の切り替え"]},
            })
            self.both("文面を修正する")
            for drawer in (self.left, self.right):
                self.assertEqual(drawer.locator("textarea").input_value(), "前日15時までに試験結果の一覧を送付してください。")
            self.both("投稿内容を確認する")
            for drawer in (self.left, self.right):
                preview = drawer.locator(".sb-w-final").inner_text()
                self.assertIn("設計担当 <design@example.invalid>", preview)
                self.assertIn("前日15時まで", preview)
                self.assertNotIn("11月16日", preview)
            send.assert_not_called()
            self.both("この内容で投稿する")
            for drawer in (self.left, self.right):
                drawer.get_by_text("コメントを追加しました", exact=True).wait_for()
            send.assert_called_once()
            self.assertEqual(len(notes), 2)
            self.assertFalse(self.errors)

    def test_task_flows(self):
        self.mock.locator(".sb-work-strip .all").click()
        self.live.locator(".sb-job-strip .all").click()
        # 見本と本体の件数が異なるので、両方が一ページに収まる条件で操作を照合する。
        for drawer in (self.left, self.right):
            drawer.get_by_role("navigation", name="仕事一覧のページ送り").get_by_label("表示件数").select_option("50")
            self.assertTrue(drawer.get_by_role("button", name="次のページ", exact=True).is_disabled())
            drawer.get_by_label("仕事一覧内を検索").fill("GITLAB-45")
            self.assertTrue(drawer.get_by_text("GITLAB-45", exact=False).first.is_visible())
            drawer.get_by_role("button", name="条件を戻す", exact=True).click()
        self.compare("仕事一覧", "回答待ち", "確認依頼", "参照のみ", "条件を戻す", "前のページ", "次のページ")
        for name, sample in (("一覧から個人タスクを開く", "四半期"), ("一覧から外部課題を開く", "GITLAB-45")):
            self.left.locator(".sb-w-row").filter(has_text=sample).first.click()
            self.right.locator(".sb-job-row").filter(has_text=sample).first.click()
            self.compare(name, "閉じる", *(("メール本文を見る", "ACT で見る") if "外部" in name else ()))
            if "個人" in name:
                for drawer in (self.left, self.right):
                    for action in ("チケットを探す", "チームで共有", "完了してフラグを外す"):
                        self.assertTrue(drawer.get_by_text(action, exact=True).is_visible(), action)
            self.left.get_by_role("button", name="一覧に戻る", exact=True).click()
            self.right.get_by_role("button", name="一覧に戻る", exact=True).click()
        self.close()
        self.today()
        self.compare("TODAY", "期限と完了", "チームで共有", "完了してフラグを外す")
        self.both("チームで共有")
        self.compare("共有方法", "自分が担当を続ける", "ほかの人に引き渡す", "チケットを探す")
        self.proposal("自分が担当を続ける")
        self.act()
        self.compare("ACT", "チームで共有", "ほかの方法")
        self.both("チームで共有")
        self.proposal("ほかの人に引き渡す")
        self.mock.locator('.sb-col-wait [data-thread-id="mail:thread:010"] .sb-w-entry').click()
        self.live.locator('.sb-col-wait [data-thread-id="mail:thread:010"] .sb-job-mail').click()
        self.compare("WAIT", "ほかの方法", "個人タスクにする", "チームで共有", "あとで見る", "対象外にする")
        for drawer in (self.left, self.right):
            drawer.get_by_text("ほかの方法", exact=True).click()
        self.compare("WAIT の選択肢", "個人タスクにする", "チームで共有", "チケットを探す")
        self.both("個人タスクにする")
        self.right.get_by_text("個人タスクの登録を取り消す").wait_for()
        for drawer in (self.left, self.right):
            self.assertTrue(drawer.locator("summary").filter(has_text="期限と完了").first.evaluate(
                "summary => summary.parentElement.open"))
        self.compare("個人タスク登録後", "期限と完了", "date", "Outlook に期限を設定する")
        self.close()
        self.act()
        self.both("チームで共有")
        self.both("チケットを探す")
        for drawer in (self.left, self.right):
            drawer.get_by_role("searchbox").fill("45")
        self.left.get_by_text("探す", exact=True).click()
        self.assertEqual(self.left.locator(".sb-w-results button").count(), 2)
        self.assertEqual(self.right.locator(".sb-job-row").count(), 2)
        self.left.get_by_role("button", name="共有に戻る", exact=True).wait_for()
        self.right.get_by_role("button", name="共有に戻る", exact=True).wait_for()
        self.compare("既存チケットの検索", "プロジェクト選択", "search", "探す", "このチケットに結び付ける")
        for drawer in (self.left, self.right):
            self.assertEqual(drawer.get_by_role("button", name="このチケットに結び付ける", exact=True).count(), 2)
        self.both("このチケットに結び付ける")
        self.right.get_by_text("検索結果に戻る", exact=True).wait_for()
        self.compare("紐づけ後", "検索結果に戻る", "自分の関連メール", "GitLab で履歴を見る", "閉じる")
        self.both("検索結果に戻る")
        for drawer in (self.left, self.right):
            self.assertEqual(drawer.get_by_role("searchbox").input_value(), "45")
            self.assertEqual(drawer.get_by_text("このチケットに結び付ける", exact=True).count(), 1)
        self.close()
        self.today()
        for drawer in (self.left, self.right):
            drawer.locator("summary").filter(has_text="期限と完了").click()
            drawer.locator("input[type=date]").wait_for()
        self.compare("期限と完了", "date", "Outlook に期限を設定する")
        self.left.get_by_text("完了してフラグを外す", exact=True).click()
        self.right.get_by_text("完了してフラグを外す", exact=True).click()
        self.right.get_by_text("完了を取り消す", exact=True).wait_for()
        self.compare("完了後", "完了を取り消す")
        self.assertEqual([call.args[0]["mode"] for call in self.calls.call_args_list], ["todo_view", "set_task_flag"])
        self.assertFalse(self.errors)
        self.maxDiff = None
        # 通常の検査は記録済みの差の増減も検出する。自動で基準を上書きしない。
        mode = os.environ.get("SB_TASK_PARITY")
        actual = {k: v for k, v in self.report.items() if v}
        if mode in ("report", "strict"):
            print(json.dumps(actual, ensure_ascii=False, indent=2))
        path = ROOT / "tests/task-parity.json"
        expected = {} if mode == "strict" else json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(actual, expected)
