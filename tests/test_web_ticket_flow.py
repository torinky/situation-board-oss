"""承認した連携の入口から、実サーバー、本体の詳細までを匿名の応答で通す。"""
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.build_mock import build_html

try:
    from playwright.sync_api import Error, sync_playwright
except ImportError:
    sync_playwright = None

from situation_board import config, server, sources, ticket_source, work
from situation_board.models import MailLoadResult, MailMessage, Thread
from situation_board.logging_util import close_logs

ROOT = Path(__file__).resolve().parents[1]

# 実ブラウザで表示された順序、文言、操作、アイコン、配色と高さを比較する。
# 2サービスの有効表示と、候補の取得から許可の設定までを比較する。
SETTINGS_SIGNATURE = """section => {
    const all = selector => Array.from(section.querySelectorAll(selector));
    const text = e => e.innerText.replace(/\\s+/g, ' ').trim();
    const signature = e => {
        const style = getComputedStyle(e);
        return [text(e), e.getAttribute('aria-label'), e.getAttribute('aria-pressed'), e.disabled,
                Array.from(e.querySelectorAll('svg')).map(i => i.outerHTML),
                style.color, style.fontSize, Math.round(e.getBoundingClientRect().height)];
    };
    const tab = document.getElementById('sb-settings-tab-integrations');
    return {
        tab: signature(tab),
        title: text(section.querySelector('h3')),
        buttons: all('button').filter(b => !b.closest('.sb-link-sample') && text(b) !== '候補を取得する').map(signature),
        candidates: all('button').filter(b => text(b) === '候補を取得する').map(signature),
        toggles: all('.sb-settings-toggle').map(e => [text(e), e.querySelector('input').checked]),
        flags: all('.sb-link-outlook .sb-link-header select').map(e => [text(e), e.value]),
        service: all('.sb-link-services').map(e => [e.getAttribute('role'), e.getAttribute('aria-label'),
                  getComputedStyle(e).gridTemplateColumns.split(' ').length]),
        selection: all('.sb-project-count,.sb-project-state,.sb-link-check [role=status]').map(text),
        search: all('input[type=search]').map(e => [e.getAttribute('aria-label'), e.placeholder]),
        projects: all('.sb-project-row').map(e => [text(e), e.querySelector('input').checked,
                  e.querySelector('input').getAttribute('aria-describedby') === e.querySelector('.sb-project-state').id]),
        permissions: all('.sb-comment-permit').map(e => [text(e.querySelector('small') || e),
                     e.querySelector('input').checked, e.querySelector('input').getAttribute('role')]),
        scope: all('.sb-link-fields select:last-of-type').filter(e => e.querySelector('option[value=related]'))
                 .map(e => [text(e.closest('label')), e.value]),
        interval: all('.sb-link-fields input[type=number],.sb-link-fields input[inputmode=numeric]')
                  .map(e => [text(e.closest('label')), e.value]),
        overflow: section.scrollWidth > section.clientWidth + 1 || document.documentElement.scrollWidth > innerWidth + 1,
    };
}"""


def fixture(path, **params):
    projects = [{"id": p, "name": name, "path_with_namespace": f"team/{p}"}
                for p, name in ((101, "運用改善"), (202, "基盤移行"), (303, "品質管理"))]
    if path == "/user":
        return {"id": 9}
    if path == "/version":
        return {"version": "19.0.0"}
    if path == "/projects":
        return projects
    if path.endswith("/members/all"):
        return [{"id": 9, "name": "本人"}]
    if path.endswith("/notes") or path == "/todos":
        return []
    for project in projects:
        pid = project["id"]
        if path == f"/projects/{pid}":
            return project
        if path == f"/projects/{pid}/issues":
            return [{"id": pid * 10 + n, "iid": n, "project_id": pid, "title": f"確認 {pid} {n}",
                     "state": "opened", "assignees": [{"id": 9}], "updated_at": "2026-11-11T09:00:00Z",
                     "due_date": f"2026-11-{n-35}"} for n in (45, 46)][:params.get("per_page", 2)]
    raise AssertionError("unexpected endpoint")


@unittest.skipUnless(sync_playwright, "Playwright 未導入")
class TicketWebFixture(unittest.TestCase):
    def setUp(self):
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        try:
            self.browser = pw.chromium.launch(args=["--disable-logging"])
        except Error as exc:
            if "Executable doesn't exist" in str(exc):
                self.skipTest("Chromium 未導入")
            raise
        self.addCleanup(self.browser.close)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(close_logs)
        root = Path(tmp.name)
        cfg = json.loads((ROOT / "config/config.example.json").read_text(encoding="utf-8"))
        cfg["app"]["data_dir"] = str(root / "data")
        cfg["ai"]["enabled"] = False
        cfg["sources"]["outlook"].update(mode="dummy", folder_setup_done=True)
        cfg["sources"]["outlook_calendar"]["enabled"] = False
        cfg["sources"]["gitlab"].update(base_url="https://tickets.test", api_key_env="MOCK_TICKET_KEY")
        cfg["sources"]["redmine"].update(base_url="https://issues.test", api_key_env="MOCK_TICKET_KEY")
        self.path = root / "config.json"
        self.path.write_text(json.dumps(cfg))
        env = patch.dict(os.environ, MOCK_TICKET_KEY="anonymous")
        env.start()
        self.addCleanup(env.stop)
        api = patch.object(ticket_source.TicketSource, "get", side_effect=fixture)
        api.start()
        self.addCleanup(api.stop)
        self.state = server.ViewState(config.load_config(self.path, root=ROOT), force_dummy=True, skip_ai=True)
        self.addCleanup(self.state.stop_background)
        # 初期のメール断面を使い、外部の実機へは接続しない。
        self.state.force_dummy = False
        self.state.start_refresh = lambda *a, **kw: None
        self.state.start_organizer = lambda *a, **kw: False
        handler = type("FixtureHandler", (server.Handler,), {
            "state": self.state, "web_dir": ROOT / "src/situation_board/web", "auth_token": "test-token",
            "log_message": lambda *a, **kw: None})
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        self.url = f"http://127.0.0.1:{httpd.server_address[1]}/?token=test-token"

    def recorded(self, event):
        return [row for row in map(json.loads, self.state.activity.path.read_text(encoding="utf-8").splitlines())
                if row["event"] == event]


class WebTicketFlow(TicketWebFixture):
    def test_settings_match_approved_mock(self):
        live, mock = [self.browser.new_page(reduced_motion="reduce") for _ in range(2)]
        errors = []
        for page in (live, mock):
            self.addCleanup(page.close)
            page.set_default_timeout(4500)
            page.on("pageerror", lambda exc: errors.append(type(exc).__name__))
        mock.context.set_offline(True)
        mock.set_content(build_html(ROOT))
        live.goto(self.url)
        # 通信結果だけをモックと同じ匿名の4件にそろえる。画面は本体のものを使う。
        live.evaluate("""() => {
          const read = window.SB_LOAD_SETTINGS;
          window.SB_LOAD_SETTINGS = async () => {
            const saved = await read();
            saved.connection.calendar = true;
            saved.integrations.service = 'both';
            for (const key of ['redmine', 'gitlab']) {
              const paths = ['operations','migration','quality','support'];
              Object.assign(saved.integrations[key], {
                project_ids:[1,2], scope:'related', interval_minutes:30,
                candidates:['運用改善','基盤移行','品質管理','顧客サポート'].map((name, index) =>
                  ({id:index+1, name, path:(key === 'gitlab' ? 'team/' : '') + paths[index]}))
              });
            }
            return saved;
          };
        }""")
        for page in (live, mock):
            page.locator(".sb-settings-open").first.click()
            page.locator("#sb-settings-save:enabled").wait_for()
        for service in ("Outlook", "Redmine", "GitLab"):
            key = "connection" if service == "Outlook" else "integrations"
            sections = []
            for page in (live, mock):
                page.locator("#sb-settings-tab-" + key).click()
                section = page.locator("#sb-" + key + "-section")
                if key == "integrations":
                    section.get_by_role("button", name=service, exact=True).click()
                sections.append(section)
            if key == "integrations":
                for section in sections:
                    self.assertEqual(section.get_by_text("候補を取得する", exact=True).count(), 1)
                    self.assertEqual(section.get_by_label(service + " の接続先 URL").count(), 1)
                    self.assertEqual(section.get_by_label(service + " の画面用 URL（任意）").count(), 1)
                    self.assertTrue(section.get_by_label("認証に使う環境変数").evaluate("n => n.readOnly"))
            for width in (320, 390, 985, 1440, 1920):
                for page in (live, mock):
                    page.set_viewport_size({"width": width, "height": 850})
                actual, approved = [section.evaluate(SETTINGS_SIGNATURE) for section in sections]
                self.assertFalse(approved["overflow"], (service, width))
                for field, expected in approved.items():
                    with self.subTest(service=service, width=width, field=field):
                        self.assertEqual(actual[field], expected)
                self.assertFalse(actual["overflow"], (service, width))
        self.assertFalse(errors)

    def test_redmine_candidates_survive_refresh_and_tab_change(self):
        offsets = []

        def redmine(path, **params):
            if path == "/users/current.json":
                return {"user": {"id": 8}}
            if path == "/projects.json":
                offset = params["offset"]
                offsets.append(offset)
                return {"total_count": 3104, "projects": [
                    {"id": i, "name": f"案件{i:04}", "identifier": f"group-{i}"}
                    for i in range(offset + 1, min(offset + params["limit"], 3104) + 1)
                ]}
            if path.startswith("/projects/"):
                pid = int(path.split("/")[-1].split(".")[0])
                return {"project": {"id": pid, "name": f"案件{pid:04}", "identifier": f"group-{pid}"}}
            if path == "/issues.json":
                return {"issues": [], "total_count": 0}
            raise AssertionError("unexpected endpoint")

        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(7000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(self.url)
        page.locator(".sb-settings-open").click()
        tab = page.locator("#sb-settings-tab-integrations")
        tab.click()
        section = page.locator("#sb-integrations-section")
        section.get_by_role("checkbox", name="このサービスの課題を表示する").check()
        page.evaluate("""() => {
          const call = window.SB_CHECK_TICKETS;
          window.SB_CHECK_TICKETS = options => call(options).then(items =>
            new Promise(resolve => {
              document.documentElement.dataset.response = 'ready';
              window.finishCheck = () => { delete document.documentElement.dataset.response; resolve(items); };
            }));
        }""")
        with patch.object(ticket_source.TicketSource, "get", side_effect=redmine):
            section.get_by_role("button", name="候補を取得する").click()
            page.locator("html[data-response=ready]").wait_for()
            self.assertEqual(offsets, list(range(0, 3104, 100)))
            page.evaluate("SB.render(SB_DATA)")
            self.assertTrue(section.get_by_role("button", name="候補を取得する").is_disabled())
            page.locator("#sb-settings-tab-workday").click()
            page.evaluate("finishCheck()")
            tab.click()
            section.get_by_text("3104件を読み込みました。").wait_for()
            search = section.get_by_role("searchbox")
            for suffix in ("3104", "0001"):
                search.fill("案件" + suffix)
                section.locator(".sb-project-row:visible input").check()
                page.evaluate("SB.render(SB_DATA)")
                self.assertEqual(search.input_value(), "案件" + suffix)
                self.assertTrue(section.locator(".sb-project-row:visible input").is_checked())
            section.get_by_role("button", name="Redmine の接続を確認").click()
            page.locator("html[data-response=ready]").wait_for()
            section.get_by_role("button", name="GitLab", exact=True).click()
            page.evaluate("finishCheck()")
            section.get_by_role("button", name="Redmine", exact=True).click()
            section.get_by_text("2 / 2 件を確認", exact=False).wait_for()
            page.locator("#sb-settings-save").click()
            page.locator(".sb-settings").wait_for(state="hidden")
        saved = json.loads(self.path.read_text(encoding="utf-8"))["sources"]["redmine"]
        self.assertTrue(saved["enabled"])
        self.assertEqual(sorted(saved["project_ids"]), [1, 3104])
        self.assertNotIn("candidates", saved)
        self.assertEqual([r["count"] for r in self.recorded("project_list")], [3104])
        self.assertEqual([r["count"] for r in self.recorded("project_selection")], [1, 2])
        self.assertEqual([r["count"] for r in self.recorded("project_probe")], [2])
        self.assertEqual([r["action"] for r in self.recorded("ticket_check")], ["projects", "probe"])
        self.assertTrue(all("duration_ms" in r for r in self.recorded("ticket_check")))
        self.assertFalse(errors)

    def test_both_services_save_same_project_ids_and_limit_handoff(self):
        def both(path, **params):
            if path == "/users/current.json":
                return {"user":{"id":8}}
            if path == "/issue_statuses.json":
                return {"issue_statuses":[{"id":1,"is_closed":False}]}
            project = {"id":101, "name":"運用改善", "identifier":"ops"}
            if path == "/projects.json":
                return {"total_count":1,"projects":[project]}
            if path == "/projects/101.json":
                return {"project":project}
            if path == "/issues.json":
                return {"issues":[],"total_count":0}
            return fixture(path, **params)

        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(4500)
        with patch.object(ticket_source.TicketSource, "get", side_effect=both):
            page.goto(self.url)
            page.locator(".sb-settings-open").click()
            page.locator("#sb-settings-tab-integrations").click()
            s = page.locator("#sb-integrations-section")
            use = s.get_by_label("このサービスの課題を表示する")
            for name in ("Redmine", "GitLab"):
                s.get_by_role("button", name=name, exact=True).click()
                use.check()
                s.get_by_text("候補を取得する", exact=True).click()
                s.get_by_role("checkbox", name="運用改善").check()
                if name == "Redmine":
                    s.get_by_label("取得する範囲").select_option("assigned")
                else:
                    s.get_by_label("取得する範囲").select_option("related")
                s.get_by_label(name + " の画面用 URL（任意）").fill("https://web.test/" + name.lower() + "/")
                s.get_by_role("button", name=name + " の接続を確認").click()
                s.locator(".sb-link-check[data-tone=ok]").wait_for()
            s.get_by_role("button", name="Redmine", exact=True).click()
            self.assertTrue(use.is_checked())
            self.assertEqual(s.locator(".sb-source-count.is-on").count(), 2)
            page.locator("#sb-settings-save").click()
            s.wait_for(state="hidden")
            stored = json.loads(self.path.read_text(encoding="utf-8"))["sources"]
            for name in ("redmine", "gitlab"):
                self.assertTrue(stored[name]["enabled"])
                self.assertEqual(stored[name]["project_ids"], [101])
                self.assertEqual(stored[name]["web_url"], "https://web.test/" + name)
            # 読み込み中の「—」や未描画の状態で先に進まず、GitLab の担当2件を待つ。
            page.locator(".sb-job-strip .mine").get_by_text("2", exact=True).wait_for()
            page.locator('.sb-col-act [data-thread-id="mail:thread:006"] .sb-job-mail').click()
            drawer = page.locator(".sb-job-drawer[open]")
            drawer.get_by_text("チームで共有", exact=True).click()
            target = drawer.get_by_label("登録先", exact=True)
            self.assertEqual(target.locator("option").count(), 3)
            target.select_option("redmine")
            drawer.get_by_text("ほかの人に引き渡す", exact=True).click()
            self.assertEqual(target.input_value(), "")
            self.assertTrue(target.locator('option[value=redmine]').is_disabled())
            target.select_option("gitlab")
            drawer.get_by_text("GitLab の新規作成画面を開く", exact=True).wait_for()
            self.assertFalse(errors)

    def test_redmine_closed_cancelled_and_reopened_in_dashboard(self):
        state = self.state
        state.config["sources"]["redmine"].update(enabled=True, project_ids=[101], scope="related")
        feed = state.ticket_feed.readers["redmine"]
        feed.service, feed.options = "redmine", ticket_source.settings_view(state.config)["redmine"]
        status = {1: ("進行中", False), 2: ("完了", True), 3: ("キャンセル", True), 4: ("キャンセル", False)}
        project = {"id": 101, "name": "運用", "identifier": "ops"}
        statuses, revision = [1, 1, 1], 0

        def redmine(path, **params):
            if path == "/users/current.json":
                return {"user": {"id": 8}}
            if path == "/issue_statuses.json":
                return {"issue_statuses": [{"id": i, "is_closed": closed} for i, (_, closed) in status.items()]}
            if path == "/projects/101.json":
                return {"project": project}
            if path == "/issues.json" and params.get("author_id"):
                return {"issues": [], "total_count": 0}
            if path == "/issues.json" and params["status_id"] == "*":
                rows = [{"id": 72150 + i, "project": project, "assigned_to": {"id": 8},
                         "subject": f"状態確認用{i}", "updated_on": f"2026-11-11T09:00:0{revision}Z",
                         "status": {"id": k, "name": status[k][0]}, "due_date": "2025-01-01", "journals": []}
                        for i, k in enumerate(statuses)]
                return {"issues": rows, "total_count": len(rows)}
            raise AssertionError("unexpected request")

        def sync():
            with patch.object(ticket_source.TicketSource, "get", side_effect=redmine):
                feed.sync(state.config, feed.service, feed.options, feed.generation)

        sync()
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(4500)
        page.clock.install()
        page.goto(self.url)
        today = page.locator(".sb-today")
        today.get_by_text("状態確認用0", exact=True).wait_for()
        statuses, revision = [2, 3, 4], 1
        sync()
        page.clock.fast_forward(31000)
        today.get_by_text("状態確認用1", exact=True).wait_for(state="detached")
        self.assertNotIn("状態確認用0", today.inner_text())
        self.assertIn("状態確認用2", today.inner_text())
        page.locator(".sb-job-strip .all").click()
        drawer = page.locator(".sb-job-drawer[open]")
        drawer.locator(".sb-job-filters .done").click()
        for index, name in enumerate(("完了", "キャンセル")):
            drawer.locator(".sb-job-row").filter(has_text=f"状態確認用{index}").click()
            self.assertIn("状態 " + name, drawer.inner_text())
            drawer.get_by_role("button", name="一覧に戻る").click()
        drawer.get_by_role("button", name="閉じる", exact=True).click()
        statuses, revision = [2, 1, 4], 2
        sync()
        page.clock.fast_forward(31000)
        today.get_by_text("状態確認用1", exact=True).wait_for()

    def test_redmine_today_id_matches_api_cache_and_opened_history(self):
        state = self.state
        state.config["sources"]["redmine"].update(
            enabled=True, base_url="https://issues.test/team/redmine/", project_ids=[101], scope="assigned")
        state.config["sources"]["redmine"]["web_url"] = "https://web.test/team/redmine/"
        feed = state.ticket_feed.readers["redmine"]
        feed.service, feed.options = "redmine", ticket_source.settings_view(state.config)["redmine"]
        project = {"id": 101, "name": "運用", "identifier": "ops"}
        ids = [73512, 73513, 73514, 73515]
        details = []

        def redmine(path, **params):
            if path == "/users/current.json":
                return {"user": {"id": 8}}
            if path == "/issue_statuses.json":
                return {"issue_statuses": [{"id": 1, "is_closed": False}]}
            if path == "/projects/101.json":
                return {"project": project}
            rows = [{"id": n, "iid": 45, "project": project, "assigned_to": {"id": 8},
                     "subject": f"確認 {k}", "updated_on": "2026-11-11T09:00:00Z",
                     "status": {"id": 1, "name": "進行中"}, "due_date": f"2025-01-0{k}"}
                    for k, n in enumerate(ids, 1)]
            if path == "/issues.json":
                return {"issues": list(reversed(rows)), "total_count": len(rows)}
            for item in rows:
                if path == f"/issues/{item['id']}.json":
                    details.append(item["id"])
                    return {"issue": dict(item, journals=[])}
            raise AssertionError("unexpected request")

        with patch.object(ticket_source.TicketSource, "get", side_effect=redmine):
            for _ in range(2):
                feed.sync(state.config, feed.service, feed.options, feed.generation)
        self.assertCountEqual(details, ids)
        context = self.browser.new_context(reduced_motion="reduce")
        self.addCleanup(context.close)
        calls = []

        def intercept(route):
            calls.append((route.request.method, route.request.url))
            route.fulfill(status=200, content_type="text/html", body="<p>fixture</p>")

        context.route("https://**/*", intercept)
        page = context.new_page()
        page.set_default_timeout(4000)
        page.goto(self.url)
        for rank, number in enumerate(ids, 1):
            if rank == 4:
                page.locator(".sb-today-pager .sb-page-next").click()
            row = page.locator(".sb-today .sb-action").filter(has_text=f"確認 {rank}")
            self.assertIn(f"REDMINE-{number}", row.inner_text())
            row.locator(".sb-action-detail").click()
            drawer = page.locator(".sb-job-drawer[open]")
            self.assertIn(f"運用 / REDMINE-{number}", drawer.inner_text())
            self.assertIn("メール未紐づけ", drawer.inner_text())
            history = drawer.get_by_role("link", name="Redmine で履歴を見る")
            expected = f"https://web.test/team/redmine/issues/{number}"
            self.assertEqual(history.get_attribute("href"), expected)
            with page.expect_popup() as opened:
                history.click()
            popup = opened.value
            popup.wait_for_url(expected)
            popup.close()
            self.assertEqual(calls[-1], ("GET", expected))
            drawer.get_by_role("button", name="閉じる", exact=True).click()

    def test_selection_to_today_and_same_number(self):
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(4500)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.add_init_script("localStorage.setItem('sb-motion-v1', 'reduce')")
        page.goto(self.url)
        page.locator(".sb-settings-open").click()
        page.get_by_role("tab", name="Outlook と画面").click()
        outlook = page.locator("#sb-connection-section .sb-link-outlook")
        self.assertEqual(outlook.get_by_label("期限フラグ").input_value(), "read")
        outlook.get_by_label("期限フラグ").select_option("explicit")
        with patch.object(sources, "_run_worker", return_value=(0, '{"ok":true}', "")) as probe:
            outlook.get_by_role("button", name="Outlook の接続を確認").click()
            outlook.get_by_text("読み取りを確認しました", exact=False).wait_for()
            probe.assert_called_once_with({"mode": "probe"}, timeout=15)
        page.get_by_role("tab", name="連携").click()
        section = page.locator("#sb-integrations-section")
        section.get_by_role("button", name="GitLab").click()
        section.get_by_role("checkbox", name="このサービスの課題を表示する").check()
        section.get_by_role("button", name="候補を取得する").click()
        for name in ("運用改善", "基盤移行"):
            section.get_by_role("checkbox", name=name).check()
        self.assertEqual(section.get_by_role("switch").count(), 2)
        self.assertFalse(section.get_by_role("switch").first.is_checked())
        section.get_by_role("switch", name="運用改善 / team/101 へのコメント投稿を許可").check()
        section.get_by_role("button", name="GitLab の接続を確認").click()
        section.get_by_text("2 / 2 件を確認", exact=False).wait_for()
        page.locator("#sb-settings-save").click()
        page.locator(".sb-settings").wait_for(state="hidden")
        saved = json.loads(self.path.read_text())["sources"]
        self.assertEqual(saved["gitlab"]["project_ids"], [101, 202])
        self.assertEqual(saved["gitlab"]["comment_target"]["project_ids"], [101])
        self.assertEqual(saved["outlook"]["flag_sync"], "explicit")
        self.assertTrue(list(self.path.parent.glob("*.bak")))
        page.reload()
        page.locator(".sb-job-strip .mine b").get_by_text("4", exact=True).wait_for()
        for width in (320, 390, 985, 1440, 1920):
            with self.subTest(width=width):
                page.set_viewport_size({"width": width, "height": 850})
                self.assertTrue(page.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))
                page.locator(".sb-job-strip .all").click()
                drawer = page.locator("dialog.sb-job-drawer")
                self.assertEqual(drawer.locator(".sb-job-row").count(), 4)
                handle = drawer.get_by_role("separator")
                initial_size = handle.get_attribute("aria-valuenow")
                handle.press("Home")
                self.assertNotEqual(initial_size, handle.get_attribute("aria-valuenow"))
                handle.press("End")
                self.assertNotIn("品質管理", drawer.inner_text())
                self.assertEqual(drawer.get_by_text("GITLAB-45", exact=False).count(), 2)
                drawer.get_by_label("プロジェクト").select_option("202")
                self.assertEqual(drawer.locator(".sb-job-row").count(), 2)
                drawer.locator(".sb-job-row").first.click()
                self.assertIn("基盤移行", drawer.inner_text())
                self.assertTrue(drawer.locator("a").get_attribute("href").startswith("https://tickets.test/team/202/"))
                page.keyboard.press("Escape")
        next_page = page.locator(".sb-today-pager .sb-page-next")
        self.assertEqual(page.locator(".sb-action").count(), 3)
        next_page.click()
        self.assertIn("4〜", page.locator(".sb-today-pager").inner_text())
        page.locator(".sb-action-detail").first.press("Enter")
        self.assertTrue(page.locator(".sb-job-drawer").is_visible())
        page.keyboard.press("Escape")
        page.locator(".sb-range-btn").first.click()
        page.wait_for_url("**/?days=1")
        self.assertEqual(page.locator(".sb-job-strip .mine b").inner_text(), "4")
        page.locator(".sb-range-btn").nth(2).click()
        page.wait_for_url("**/?days=7")
        page.locator(".sb-col-act .sb-job-mail").first.click()
        dialog = page.locator(".sb-job-drawer")
        dialog.get_by_text("候補を確認する", exact=True).click()
        dialog.get_by_role("searchbox").fill("45")
        self.assertEqual(dialog.locator(".sb-job-row").count(), 2)
        dialog.get_by_label("プロジェクト").select_option("202")
        dialog.locator(".sb-job-row").click()
        dialog.get_by_text("このチケットに結び付ける", exact=True).click()
        dialog.get_by_text("紐づけ済み", exact=True).wait_for()
        self.assertIn("基盤移行", dialog.inner_text())
        self.assertNotIn("探す", dialog.inner_text())
        self.assertNotIn("紐づけを取り消す", dialog.inner_text())
        self.assertIn("/team/202/-/issues/45", dialog.get_by_role("link", name="GitLab で開く").get_attribute("href"))
        dialog.get_by_text("紐づけを管理する", exact=True).click()
        dialog.get_by_text("紐づけ先を変更する", exact=True).click()
        dialog.get_by_role("searchbox").fill("45")
        self.assertEqual(dialog.locator(".sb-job-row").count(), 1)
        dialog.locator(".sb-job-row").click()
        dialog.get_by_text("このチケットに変更する", exact=True).click()
        dialog.get_by_text("紐づけ済み", exact=True).wait_for()
        self.assertIn("運用改善", dialog.inner_text())
        self.assertNotIn("基盤移行", dialog.inner_text())
        dialog.get_by_text("紐づけを管理する", exact=True).click()
        dialog.get_by_text("紐づけを取り消す", exact=True).click()
        dialog.get_by_text("候補を確認する", exact=True).wait_for()
        self.assertNotIn("紐づけ済み", dialog.inner_text())
        with patch.object(self.state.ticket_feed, "refresh") as wake:
            page.evaluate("() => window.SB_RECHECK_TICKETS()")
            wake.assert_called_once_with()
        self.assertEqual(errors, [])

    def test_shared_form_owner_and_followup_with_local_navigation_only(self):
        history_calls = []
        reply = "納品は12月15日の予定です。"

        def handoff(path, **params):
            if path == "/projects/202/issues/88":
                return {"id": 2500, "project_id": 202, "iid": 88}
            if path == "/projects/202/issues/88/notes" and params.get("per_page") == 100:
                history_calls.append(path)
                return [{"id": i, "body": value, "created_at": "2026-11-11T09:00:00Z"}
                        for i, value in enumerate([reply, reply.replace("15", "16")], 1)]
            if path.endswith("/members/all"):
                return [{"id": 9, "name": "本人"}, {"id": 10, "name": "担当者"}]
            if path == "/projects/202/issues" and params.get("scope") == "created_by_me":
                return [{"id": 2500, "iid": 88, "project_id": 202, "state": "opened", "author": {"id": 9},
                         "title": "確認依頼", "assignees": [{"id": 10, "name": "担当者"}],
                         "updated_at": "2026-11-11T09:00:00Z"}]
            return fixture(path, **params)

        with patch.object(ticket_source.TicketSource, "get", side_effect=handoff):
            state = self.state
            state.config["sources"]["gitlab"].update(enabled=True, project_ids=[101, 202], scope="related")
            feed = state.ticket_feed.readers["gitlab"]
            feed.service, feed.options = "gitlab", ticket_source.settings_view(state.config)["gitlab"]
            feed.sync(state.config, feed.service, feed.options, feed.generation)
            context = self.browser.new_context(reduced_motion="reduce")
            self.addCleanup(context.close)
            requests = []

            def intercept(route):
                requests.append((route.request.method, route.request.url))
                route.fulfill(status=200, content_type="text/html", body="<p>fixture</p>")

            context.route("https://tickets.test/**", intercept)
            page = context.new_page()
            page.set_default_timeout(3300)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.add_init_script("localStorage.setItem('sb-motion-v1', 'reduce')")
            page.goto(self.url)
            dialog = page.locator("dialog.sb-job-drawer")
            entry = page.locator('.sb-col-act [data-thread-id="mail:thread:006"] .sb-job-mail')

            def click(label):
                dialog.get_by_text(label, exact=True).click()

            entry.click()
            click("チームで共有")
            click("ほかの人に引き渡す")
            select = dialog.get_by_label("登録するプロジェクト")
            self.assertEqual(select.input_value(), "")
            select.select_option("101")
            select.select_option("202")
            open_button = dialog.get_by_role("button", name="GitLab の新規作成画面を開く")
            open_button.wait_for()
            self.assertIn("基盤移行", dialog.inner_text())
            self.assertEqual(len(requests), 0)
            with page.expect_popup() as opened:
                open_button.click()
            popup = opened.value
            popup.wait_for_url("https://tickets.test/team/202/-/work_items/new?**")
            self.assertIsNone(popup.evaluate("() => window.opener"))
            popup.close()
            self.assertEqual(len(requests), 1)
            self.assertEqual(requests[0][0], "GET")
            self.assertNotIn("anonymous", requests[0][1])
            self.assertIn("番号待ち", dialog.inner_text())
            page.reload()
            entry.click()
            click("登録したチケットを確認する")
            dialog.get_by_role("searchbox").fill("88")
            dialog.locator(".sb-job-row").click()
            click("このチケットに結び付ける")
            click("確認予定を決める")
            dialog.get_by_label("自分の確認日時").fill("2030-12-20T15:00")
            click("確認予定を保存")
            dialog.get_by_text("確認予定を変更", exact=True).wait_for()
            self.assertIn("15:00", dialog.inner_text())
            page.keyboard.press("Escape")
            page.locator(".sb-job-strip .wait").click()
            self.assertIn("確認依頼", dialog.inner_text())
            page.keyboard.press("Escape")
            row = next(t for t in state.view["threads"] if t["id"] == "mail:thread:006")
            parent = next(s for s in row["task_flags"] if s["latest"])
            parent.update(latest=False, reply_parent=True)
            row["task_flags"].append(dict(parent, key="reply", latest=True, reply_parent=False, answer=True,
                                          refs=[], flag="none"))
            row.update(latest_received_at="2026-11-11T10:00:00Z", latest_received_excerpt=reply)
            feed.revision += 1
            page.reload()
            entry.click()
            dialog.get_by_text("メールで回答が届いています", exact=True).wait_for()
            self.assertEqual(history_calls, [])
            click("回答と履歴を比較する")
            dialog.get_by_text("同じ文面の候補", exact=False).wait_for()
            self.assertIn("数値や条件の違いを確認", dialog.inner_text())
            self.assertEqual(history_calls, ["/projects/202/issues/88/notes"])
            self.assertEqual(dialog.get_by_role("link", name="外部で履歴を見る").get_attribute("href"),
                             "https://tickets.test/team/202/-/issues/88")
            self.assertEqual(len(requests), 1)
            self.assertEqual(errors, [])

    def test_review_comment_edit_compete_send_once(self):
        from situation_board import ticket_comment
        state = self.state
        options = state.config["sources"]["gitlab"]
        options.update(enabled=True, project_ids=[101], scope="related")
        feed = state.ticket_feed.readers["gitlab"]
        feed.service, feed.options = "gitlab", ticket_source.settings_view(state.config)["gitlab"]
        feed.sync(state.config, feed.service, feed.options, feed.generation)
        job = next(i for i in feed.snapshot()["projects"][0]["items"] if i["number"] == 45)
        row = next(t for t in state.view["threads"] if t["id"] == "mail:thread:006")
        row.update(latest_received_at="2026-11-11T10:00:00Z", latest_received_excerpt="日程の変更はありません。",
                   sender_name="設計担当", sender_email="design@example.invalid")
        latest = next(s for s in row["task_flags"] if s["latest"])
        latest.update(answer=True, refs=[])
        state.work_board.change(state.config, feed.snapshot(), [row],
                                {"action": "link", "thread_id": row["id"], "key": job["key"]})
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(4500)
        errors, notes = [], []
        page.on("pageerror", lambda e: errors.append(e.name))
        dialog = page.locator("dialog.sb-job-drawer")

        def click(text):
            dialog.get_by_text(text, exact=True).click()

        def open_comparison():
            page.goto(self.url)
            page.locator('.sb-col-act [data-thread-id="mail:thread:006"] .sb-job-mail').click()
            click("回答と履歴を比較する")
            dialog.get_by_text("件を比較", exact=False).wait_for()

        def read(path, **kw):
            if path == "/projects/101/issues/45":
                return {"id": job["id"], "project_id": 101, "iid": 45, "state": "opened", "title": job["title"]}
            if path.endswith("/notes"):
                return notes
            return fixture(path, **kw)

        def record(source, target, text):
            notes.append({"id": 2, "author": {"id": 9}, "body": text, "created_at": row["latest_received_at"]})
            return 2

        with patch.object(ticket_source.TicketSource, "get", side_effect=read), patch.object(
                ticket_comment, "add_note", side_effect=record) as send:
            open_comparison()
            self.assertFalse(dialog.get_by_text("コメント案を作る").count())
            options["comment_target"] = {"base_url": options["base_url"], "user_id": 9, "project_ids": [101]}
            open_comparison()
            click("コメント案を作る")
            area = dialog.locator("textarea")
            area.wait_for()
            for width in (320, 390, 985, 1440, 1920):
                page.set_viewport_size({"width": width, "height": 850})
                self.assertTrue(dialog.locator(".sb-job-body").evaluate("el=>el.scrollWidth<=el.clientWidth"))
            area.fill("/close")
            self.assertTrue(dialog.get_by_role("button", name="投稿内容を確認する").is_disabled())
            area.fill("日程はそのままです。")
            click("投稿内容を確認する")
            click("文面を修正する")
            self.assertEqual(area.input_value(), "日程はそのままです。")
            click("投稿内容を確認する")
            dialog.get_by_text("この内容で投稿する").wait_for()
            notes.append({"id": 1, "author": {"id": 7}, "body": "日程の変更があります。", "created_at": row["latest_received_at"]})
            click("この内容で投稿する")
            dialog.get_by_text("履歴が変わったため投稿しませんでした").wait_for()
            send.assert_not_called()
            open_comparison()
            page.goto(self.url)
            page.locator('.sb-col-act [data-thread-id="mail:thread:006"] .sb-job-mail').click()
            click("コメント案を作る")
            area.wait_for()
            self.assertIn("design@example.invalid", dialog.locator(".sb-w-attribution").inner_text())
            self.assertTrue(dialog.get_by_role("button", name="投稿内容を確認する").is_disabled())
            dialog.get_by_label("未記録の内容だけが含まれています").check()
            click("投稿内容を確認する")
            dialog.get_by_text("この内容で投稿する").wait_for()
            exact = dialog.locator(".sb-w-final p").text_content()
            send.assert_not_called()
            click("この内容で投稿する")
            dialog.get_by_text("コメントを追加しました").wait_for()
            page.goto(self.url)
            page.locator('.sb-col-act [data-thread-id="mail:thread:006"] .sb-job-mail').click()
            dialog.get_by_text("この回答はコメントに追加しました。", exact=True).wait_for()
            click("回答と履歴を比較する")
            dialog.get_by_text("件を比較", exact=False).wait_for()
            self.assertFalse(dialog.get_by_text("コメント案を作る").count())
            send.assert_called_once()
            self.assertEqual(notes[-1]["body"], exact)
            self.assertIn("設計担当 <design@example.invalid>", exact)
            self.assertTrue(exact.endswith("\n\n" + row["latest_received_excerpt"]))
            self.assertIn("posted", [r.get("status") for r in self.recorded("comment")])
            self.assertTrue(self.recorded("compare"))
            self.assertEqual(errors, [])

    def test_related_cases_stay_in_place_and_toggle_by_project(self):
        state = self.state
        state.config["sources"]["gitlab"].update(enabled=True, project_ids=[101, 202], scope="related")
        feed = state.ticket_feed.readers["gitlab"]
        feed.service, feed.options = "gitlab", ticket_source.settings_view(state.config)["gitlab"]
        feed.sync(state.config, feed.service, feed.options, feed.generation)
        row = next(t for t in state.view["threads"] if t["id"] == "mail:thread:006")
        row["task_flags"][-1]["marked"] = ["GITLAB-45", "GITLAB-46", "GITLAB-45"]
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(3500)
        page.goto(self.url)
        entry = page.locator('.sb-col-act [data-thread-id="mail:thread:006"] .sb-job-mail')
        entry.click()
        d = page.locator("dialog.sb-job-drawer[open]")
        area = d.locator(".sb-w-related")
        area.wait_for()
        self.assertEqual(area.locator(".sb-w-case").count(), 4)
        for width in (320, 390, 985, 1440, 1920):
            page.set_viewport_size({"width":width, "height":855})
            self.assertTrue(area.evaluate("e => e.scrollWidth <= e.clientWidth + 1"))
        page.evaluate("document.querySelector('dialog.sb-job-drawer').dataset.test='same'")
        def toggle(project, expected):
            label = project + " / GITLAB-45"
            button = area.get_by_role("button", name=label)
            button.press("Enter")
            area.get_by_text("紐づけ済み " + str(expected) + "件 ·", exact=False).wait_for()
            area.locator(".sb-w-case-action:focus").wait_for()
            self.assertTrue(button.evaluate("el => el === document.activeElement"))
            self.assertEqual(d.get_attribute("data-test"), "same")
        toggle("運用改善", 1)
        toggle("基盤移行", 2)
        area.locator(".sb-w-case.is-linked .sb-w-case-title").first.click()
        d.locator("summary").filter(has_text="自分の関連メール").click()
        d.get_by_role("button", name=row["subject"]).first.click()
        d.get_by_text("仕事の詳細に戻る", exact=True).click()
        d.get_by_text("関連案件に戻る", exact=True).click()
        area.locator(".sb-w-case-title:focus").wait_for()
        toggle("運用改善", 1)
        page.reload()
        entry.click()
        self.assertIn("基盤移行", area.locator(".sb-w-case.is-linked").inner_text())
        self.assertEqual(area.locator(".sb-w-case.is-linked").count(), 1)
        self.assertFalse(errors)

    def test_continue_from_today_across_widths_cancel_and_resume(self):
        state = self.state
        state.config["sources"]["gitlab"].update(enabled=True, project_ids=[101, 202], scope="assigned")
        feed = state.ticket_feed.readers["gitlab"]
        feed.service, feed.options = "gitlab", ticket_source.settings_view(state.config)["gitlab"]
        feed.sync(state.config, feed.service, feed.options, feed.generation)
        row = next(t for t in state.view["threads"] if t["id"] == "mail:thread:007")
        row.update(due="2026-11-01", due_source="manual")
        state.work_board.change(state.config, feed.snapshot(), [row], {"action": "personal", "thread_id": row["id"]})
        context = self.browser.new_context(reduced_motion="reduce")
        self.addCleanup(context.close)
        context.route("https://tickets.test/**", lambda route: route.fulfill(status=200, body="fixture"))
        page = context.new_page()
        page.set_default_timeout(3500)
        page.goto(self.url)
        dialog = page.locator("dialog.sb-job-drawer")

        def click(text):
            dialog.get_by_text(text, exact=True).click()

        page.locator('.sb-action-detail[data-work-key^="mail-"]').first.click()
        click("チームで共有")
        click("ほかの人に引き渡す")
        self.assertIn("自分の担当のみ", dialog.inner_text())
        click("自分が担当を続ける")
        dialog.get_by_label("登録するプロジェクト").select_option("101")
        link = dialog.get_by_role("button", name="GitLab の新規作成画面を開く")
        link.wait_for()
        for width in (320, 390, 985, 1440, 1920):
            page.set_viewport_size({"width": width, "height": 850})
            self.assertTrue(dialog.evaluate("el => el.scrollWidth <= el.clientWidth + 1"))
            self.assertTrue(dialog.locator(".sb-job-body").evaluate("el => el.scrollWidth <= el.clientWidth + 1"))
            self.assertGreaterEqual(link.bounding_box()["height"], 44)
        with page.expect_popup() as opening:
            link.click()
        opening.value.close()
        click("登録を見送る")
        click("チームで共有")
        click("自分が担当を続ける")
        dialog.get_by_label("登録するプロジェクト").select_option("202")
        with page.expect_popup() as opening:
            link.click()
        opening.value.close()
        click("登録したチケットを確認する")
        dialog.get_by_role("searchbox").fill("45")
        self.assertEqual(dialog.locator(".sb-job-row").count(), 1)
        dialog.locator(".sb-job-row").click()
        click("このチケットに結び付ける")
        dialog.locator("summary").filter(has_text="自分の関連メール").wait_for()
        self.assertIn("基盤移行", dialog.inner_text())
        self.assertEqual(page.locator(".sb-job-strip .mine b").inner_text(), "4")

    def test_help_reference_roundtrip_and_retained_work(self):
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(3500)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(self.url)
        before = self.state.work_board.version
        opener = page.locator(".sb-job-strip .sb-help-open")
        guide = page.get_by_role("dialog", name="総合ヘルプ")
        for width in (320, 390, 985, 1440, 1920):
            page.set_viewport_size({"width": width, "height": 810})
            opener.press("Enter")
            self.assertTrue(guide.is_visible())
            self.assertNotIn("見本を試す", guide.inner_text())
            self.assertTrue(guide.locator(".sb-job-body").evaluate("e => e.scrollWidth <= e.clientWidth"))
            rows = guide.locator(".sb-help-row")
            self.assertEqual(rows.count(), 21)
            if width == 985:
                for n in range(21):
                    rows.nth(n).press("Enter")
                    guide.locator(".sb-help-nav button").first.press("Enter")
                    self.assertTrue(rows.nth(n).evaluate("e => document.activeElement === e"))
                guide.locator('[data-topic="how"]').press("Enter")
                self.assertEqual(rows.count(), 15)
                for n in range(15):
                    rows.nth(n).press("Enter")
                    self.assertTrue(guide.locator(".sb-help-proof").is_visible())
                    guide.locator(".sb-help-nav button").first.press("Enter")
                guide.locator(".sb-help-nav button").last.press("Enter")
            query = guide.get_by_role("searchbox")
            for term, topic, expected in (
                ("競合", "steps6", "Outlook に未反映"),
                ("チケットを探す", "steps8", "ほかの方法"),
                ("候補を取得する", "steps12", "接続を確認"),
                ("未記録", "steps15", "この内容で投稿する"),
            ):
                query.fill(term)
                guide.locator(f'[data-topic="{topic}"]:visible').first.press("Enter")
                self.assertIn(expected, guide.inner_text())
                self.assertTrue(guide.locator(".sb-job-body").evaluate("e => e.scrollWidth <= e.clientWidth + 1"))
                guide.locator(".sb-help-nav button").first.press("Enter")
            query.fill("期限フラグ")
            guide.locator('[data-topic="personal"]:visible').first.press("Enter")
            guide.locator(".sb-help-nav button").first.press("Enter")
            self.assertEqual(query.input_value(), "期限フラグ")
            guide.get_by_role("separator").press("Home")
            guide.get_by_role("separator").press("End")
            page.keyboard.press("Escape")
            guide.wait_for(state="hidden")
            self.assertTrue(opener.evaluate("e => document.activeElement === e"))
        page.locator(".sb-job-strip .all").click()
        overview = page.get_by_role("dialog", name="仕事一覧")
        overview.locator(".sb-help-open").click()
        guide.get_by_text("仕事に戻る", exact=True).click()
        self.assertTrue(overview.is_visible())
        self.assertEqual(before, self.state.work_board.version)
        self.assertEqual(errors, [])

    def test_todo_view_merges_57_rows_and_completes_only_the_one_child(self):
        state = self.state
        state.config["sources"]["gitlab"].update(enabled=True, project_ids=[101], scope="related")
        feed = state.ticket_feed.readers["gitlab"]
        feed.service, feed.options = "gitlab", ticket_source.settings_view(state.config)["gitlab"]
        feed.sync(state.config, feed.service, feed.options, feed.generation)
        msg = MailMessage(id="flag", subject="対象の確認", sender_name="", store_id="store", entry_id="entry",
                          received_at=state.view["as_of"], task_flag="flagged")
        thread = state.view["threads"][0]
        thread.update(subject=msg.subject, ticket_refs=[], task_flags=work.describe(
            Thread(id=thread["id"], subject=msg.subject, messages=[msg])))
        state.work_board.cached = None
        state.last_mail_result = MailLoadResult([msg], state.view["as_of"], None, None)
        state.config["sources"]["outlook"].update(enabled=True, mode="auto", flag_sync="explicit")
        job = feed.snapshot()["projects"][0]["items"][0]
        state.work_board.change(state.config, feed.snapshot(), [thread], {
            "action":"link", "thread_id":thread["id"], "key":job["key"]})
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(4500)
        calls = []

        def simulate(payload, timeout):
            calls.append(payload["mode"])
            if payload["mode"] == "todo_view":
                rows = [{"key":work.digest("other", i), "kind":"task", "title":f"個人の作業{i}"} for i in range(56)]
                rows.append({"key":thread["task_flags"][0]["key"], "kind":"mail", "title":msg.subject})
                return 0, json.dumps({"status":"ok", "count":len(rows), "items":rows}), ""
            self.assertEqual(payload["mode"], "set_task_flag")
            self.assertEqual(payload["desired"]["flag"], "none")
            return 0, json.dumps({"status":"ok", "actual":payload["desired"]}), ""

        with patch.object(sources, "_run_worker", side_effect=simulate):
            page.goto(self.url)
            page.locator(".sb-job-strip .all").click()
            d = page.locator("dialog.sb-job-drawer[open]")
            d.get_by_text("Outlook To Do 57件", exact=True).wait_for()
            pager = d.get_by_role("navigation", name="仕事一覧のページ送り")
            self.assertIn("1〜10", pager.inner_text())
            pager.get_by_label("表示件数").select_option("5")
            pager.get_by_role("button", name="次のページ").click()
            self.assertIn("6〜10", pager.inner_text())
            d.locator(".sb-job-list > .sb-job-row").first.click()
            d.get_by_text("一覧に戻る", exact=True).click()
            self.assertIn("6〜10", pager.inner_text())
            d.get_by_label("種類", exact=True).select_option("todo")
            d.get_by_label("仕事一覧内を検索").fill("個人の作業")
            self.assertIn("1〜5 / 56件", pager.inner_text())
            d.get_by_label("仕事一覧内を検索").fill("個人の作業55")
            self.assertIn("1〜1 / 1件", pager.inner_text())
            d.get_by_label("仕事一覧内を検索").fill("absent")
            self.assertIn("0件", pager.inner_text())
            d.get_by_role("button", name="条件を戻す").click()
            self.assertEqual(d.get_by_label("仕事一覧内を検索").input_value(), "")
            self.assertEqual(calls, ["todo_view"])
            self.assertEqual(d.locator(".sb-job-row").filter(has_text=msg.subject).count(), 1)
            d.locator(".sb-job-todos summary").click()
            d.locator(".sb-job-todos .sb-job-row").click()
            d.get_by_text("一覧に戻る", exact=True).click()
            d.locator(".sb-job-todos .sb-job-row").click()
            d.get_by_text("完了してフラグを外す", exact=True).click()
            d.get_by_text("完了を取り消す", exact=True).wait_for()
            self.assertEqual(calls, ["todo_view","set_task_flag"])
            self.assertEqual(feed.snapshot()["projects"][0]["items"][0]["role"], "mine")
            self.assertNotIn("個人の作業55", json.dumps(state.view, ensure_ascii=False))

    def test_finish_two_flags_in_background_can_leave_and_show_conflict(self):
        state = self.state
        messages = []
        for index, thread in enumerate(state.view["threads"][:2]):
            msg = MailMessage(id=str(index), subject=f"確認用作業{index}", sender_name="", store_id="store",
                              entry_id=f"entry{index}", received_at=state.view["as_of"], task_flag="flagged")
            messages.append(msg)
            thread.update(subject=msg.subject, ticket_refs=[], task_flags=work.describe(
                Thread(id=thread["id"], subject=msg.subject, messages=[msg])))
        state.last_mail_result = MailLoadResult(messages, state.view["as_of"], None, None)
        state.config["sources"]["outlook"].update(enabled=True, mode="auto", flag_sync="explicit")
        state.work_board.cached = None
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(4200)
        running, release = threading.Event(), threading.Event()
        requests = []

        def delayed(payload, timeout):
            if payload["mode"] == "todo_view":
                return 0, json.dumps({"status": "ok", "count": 0, "items": []}), ""
            requests.append(payload)
            running.set()
            if not release.wait(6):
                raise sources.SourceError("com_timeout")
            return 0, json.dumps({"results": [{"status": "ok", "actual": {"flag": "none", "due": None}},
                {"status": "conflict", "actual": {"flag": "flagged", "due": "2026-12-25"}}]}), ""

        with patch.object(sources, "_run_worker", side_effect=delayed):
            page.goto(self.url)
            page.locator(".sb-job-strip .all").click()
            drawer = page.locator("dialog.sb-job-drawer[open]")
            drawer.get_by_text("Outlook To Do 0件", exact=True).wait_for()
            # まとめる時間を固定し、端末の速度に依存せず連続操作を確認する。
            page.clock.install()
            page.clock.pause_at(page.evaluate("Date.now() + 1000"))
            try:
                for msg in messages:
                    drawer.locator(".sb-job-row").filter(has_text=msg.subject).click()
                    complete = drawer.get_by_role("button", name="完了してフラグを外す")
                    complete.click()
                    self.assertTrue(drawer.get_by_role("button", name="Outlook に反映中…").is_disabled())
                    drawer.get_by_role("button", name="一覧に戻る").click()
                page.clock.run_for(650)
                self.assertTrue(running.wait(2))
                drawer.locator(".sb-job-row").filter(has_text=messages[1].subject).click()
                self.assertEqual(drawer.get_by_text("完了してフラグを外す", exact=True).count(), 0)
                drawer.get_by_role("button", name="一覧に戻る").click()
            finally:
                release.set()
                page.clock.resume()
            drawer.locator(".sb-flag-toast").filter(has_text="競合 1件").wait_for()
            self.assertIn("仕事一覧", drawer.inner_text())
            self.assertEqual([r["mode"] for r in requests], ["complete_flags"])
            self.assertEqual(len(requests[0]["items"]), 2)
            self.assertEqual([r["status"] for r in self.recorded("flag")], ["ok", "conflict"])
            drawer.locator(".sb-job-filters .pending").click()
            self.assertEqual(drawer.locator(".sb-job-row").count(), 1)

    def test_original_flag_actions_unknown_retry_and_undo(self):
        message = MailMessage(id="local-flag", subject="個人の確認", sender_name="", store_id="store", entry_id="entry",
                              received_at=self.state.view["as_of"], task_flag="flagged")
        thread = self.state.view["threads"][0]
        thread.update(subject=message.subject, ticket_refs=[], task_flags=work.describe(
            Thread(id=thread["id"], subject=message.subject, messages=[message])))
        self.state.work_board.cached = None
        self.state.last_mail_result = MailLoadResult([message], self.state.view["as_of"], None, None)
        self.state.config["sources"]["outlook"].update(enabled=True, mode="auto", flag_sync="explicit")
        page = self.browser.new_page()
        self.addCleanup(page.close)
        page.set_default_timeout(4000)
        observed = []
        actual = {"flag": "flagged", "due": None}

        def simulate(payload, timeout):
            if payload["mode"] == "todo_view":
                return 0, json.dumps({"status":"ok", "count":0, "items":[]}), ""
            observed.append(payload["mode"])
            if payload["mode"] == "set_task_flag":
                self.assertEqual(payload["expected"], actual)
                actual.update(payload["desired"])
                if len(observed) == 1:
                    raise sources.SourceError("com_timeout")
            return 0, json.dumps({"status": "ok", "actual": actual}), ""

        with patch.object(sources, "_run_worker", side_effect=simulate):
            page.goto(self.url)
            page.locator(".sb-job-strip .all").click()
            page.locator(".sb-job-row").filter(has_text=message.subject).first.click()
            flag = page.locator("dialog[open] .sb-task-flag").first
            flag.locator("summary").click()
            flag.get_by_label("期限", exact=True).fill("2026-12-25")
            save = flag.get_by_role("button", name="Outlook に期限を設定する")
            self.assertEqual(save.get_attribute("title"), "Outlook に期限を設定する")
            page.evaluate("() => { const d = document.querySelector('dialog[open]'); d.dataset.testWidth = d.style.width; d.style.width = '24rem'; }")
            self.assertEqual(save.locator("span").evaluate("node => getComputedStyle(node).display"), "none")
            box = save.bounding_box()
            self.assertAlmostEqual(box["width"], 44, delta=1)
            self.assertAlmostEqual(box["height"], 44, delta=1)
            self.assertTrue(flag.get_by_label("期限", exact=True).is_visible())
            page.evaluate("() => { const d = document.querySelector('dialog[open]'); d.style.width = d.dataset.testWidth || ''; delete d.dataset.testWidth; }")
            save.click()
            page.get_by_text("Outlook に未反映 1件").wait_for()
            self.assertEqual(flag.get_by_text("ボードの内容を反映する").count(), 0)
            flag.get_by_text("Outlook の状態を再確認する").click()
            flag.locator("summary").filter(has_text="2026-12-25").wait_for()
            page.locator("dialog[open]").get_by_text("完了してフラグを外す", exact=True).click()
            flag.get_by_text("完了を取り消す", exact=True).wait_for()
            self.assertEqual(actual["flag"], "none")
            flag.get_by_text("完了を取り消す", exact=True).click()
            flag.locator("summary").filter(has_text="2026-12-25").wait_for()
        self.assertEqual(observed, ["set_task_flag", "read_task_flag", "set_task_flag", "set_task_flag"])
        flags = self.recorded("flag")
        self.assertEqual([(r["action"], r["status"]) for r in flags], [
            ("set_due", "unknown"), ("check", "ok"), ("complete", "ok"), ("undo", "ok")])
        self.assertEqual(len({r["ref"] for r in flags}), 1)
        self.assertEqual(flags[0]["reason"], "com_timeout")
        self.assertTrue(flags[2]["done"])
        self.assertEqual(flags[3]["confirmed"], "dated")
        self.assertNotIn("2026-12-25", str(flags))

    def test_search_only_issue_opens_external_web_url_and_does_not_join_my_tasks(self):
        from test_issue_search import source
        feed = source(1)
        self.addCleanup(feed.close, 1)
        self.state.ticket_feed.close(1)
        self.state.ticket_feed = feed
        feed.options["web_url"] = "https://browser.test/root"
        extra = dict(feed.results[1]["items"][0], key="other", number=987, owner="Other",
                     title="external-project", ref="GITLAB-987", role="done", closed=True)
        feed.catalogs[1] = {"other":extra}
        feed.catalog_revisions[1] = "ready"
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(4000)
        page.add_init_script("window.open = (...args) => {window.opened = args}")
        page.goto(self.url)
        page.locator("#sb-search-input").fill("external-project")
        page.locator(".sb-search-hit").get_by_role("button", name="GitLab で開く").click()
        self.assertIn("完了", page.locator(".sb-search-hit").inner_text())
        self.assertEqual(page.evaluate("window.opened"), ["https://browser.test/root/team1/-/issues/987", "_blank", "noopener"])
        page.locator(".sb-job-strip .all").click()
        d = page.locator("dialog.sb-job-drawer[open]")
        d.get_by_label("仕事一覧内を検索").fill("external-project")
        self.assertIn("該当する仕事はありません", d.inner_text())

    def test_search_reuses_results_and_removes_revoked_project(self):
        from test_issue_search import source
        from situation_board import ticket_feed
        feed = source(2)
        self.addCleanup(feed.close, 1)
        self.state.ticket_feed.close(1)
        self.state.ticket_feed = feed
        page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(3600)
        errors, requests = [], []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("request", lambda req: requests.append(1) if "/api/search?" in req.url else None)
        page.goto(self.url)
        render = """async () => window.SB.render(await (await fetch('/api/view?days=7')).json())"""
        with patch.object(ticket_source.TicketSource, "get", side_effect=AssertionError("remote")) as external:
            page.locator("#sb-search-input").fill("manual.pdf")
            hits = page.locator(".sb-search-hit")
            hits.first.wait_for()
            for _ in range(10):
                page.evaluate(render)
            page.locator(".sb-job-strip .sb-help-open").click()
            page.keyboard.press("Escape")
            self.assertEqual(len(requests), 1)
            updated = dict(feed.results[1])
            updated["items"] = [dict(item, attachments=["revised.pdf"]) for item in updated["items"]]
            feed._publish(1, updated)
            with page.expect_response("**/api/search?*"):
                page.evaluate(render)
            hits.first.filter(has_text="team2").wait_for()
            self.assertEqual(len(requests), 2)
            hits.first.get_by_role("button", name="仕事の詳細を見る").click()
            page.get_by_role("dialog", name="仕事の詳細").wait_for()
            feed._publish(2, ticket_feed.failed(2, "forbidden", feed.results[2]))
            with page.expect_response("**/api/search?*"):
                page.evaluate(render)
            page.locator("#sb-search-status").filter(has_text="未取得").wait_for()
            self.assertEqual(hits.count(), 0)
            self.assertEqual(page.locator(".sb-job-drawer[open]").count(), 0)
            self.assertNotIn("team2", page.locator(".sb-job-strip").inner_text())
            self.assertGreaterEqual(len(self.recorded("search_reuse")), 10)
            searches = self.recorded("search")
            self.assertEqual(searches[0]["index"], "full")
            self.assertEqual(searches[1]["index"], "issues")
            self.assertNotIn("manual.pdf", str(searches))
            external.assert_not_called()
        self.assertEqual(errors, [])
