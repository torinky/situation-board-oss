"""本人の指示で行うローカルデモ。固定例以外は書き込めない。"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
from urllib import request

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from scripts.check_ticket_containers import LocalDemo  # noqa: E402
from situation_board import ticket_comment as comments, ticket_source as ts, work  # noqa: E402


ANSWER = "お世話になっております。動作確認用の回答です。接続テストが完了しました。再起動は不要です。よろしくお願いします。"
EXPECTED = "動作確認用の回答です。接続テストが完了しました。再起動は不要です。"


RECORDED = "【動作確認】検証用の資料は月曜日に共有します。差分の確認は木曜日に変更しました。"
ADDITION = "検証用の集計結果は金曜日の15時に共有します。"
BROWSER_ANSWER = "お疲れ様です。" + RECORDED + ADDITION + "よろしくお願いします。"
STAMP = datetime.fromisoformat("2026-12-21T09:15:00+09:00")
SENDER = {"sender_name": "検証担当", "sender_email": "test@example.invalid"}
ATTRIBUTION = ("メールで受領｜送信者：検証担当 <test@example.invalid>｜受信：" +
               STAMP.astimezone().strftime("%Y/%m/%d %H:%M %z") + "\n\n")
BROWSER_EXPECTED = ATTRIBUTION + ADDITION


class Demo(LocalDemo):
    def __init__(self, port, git, pid, number, expected):
        super().__init__(port)
        self.path = (f"/api/v4/projects/{pid}/issues/{number}/notes" if git else f"/issues/{number}.json")
        self.method = "POST" if git else "PUT"
        self.data = {"body": expected} if git else {"issue": {"notes": expected}}
        self.writes = 0
        self.approved = False

    def open(self, req, timeout):
        if req.get_method() == "GET":
            return super().open(req, timeout)
        if (not self.approved or self.writes or req.full_url != "https://127.0.0.1" + self.path
                or req.get_method() != self.method or json.loads(req.data) != self.data):
            raise ValueError("test scope")
        self.writes += 1
        local = request.Request(self.base + self.path, method=self.method,
                                data=req.data, headers=dict(req.header_items()))
        return self.client.open(local, timeout=timeout)


def browser_probe(config, feed, client, confirm, interactive, tmp):
    import secrets
    import threading
    from playwright.sync_api import sync_playwright
    from situation_board import config as settings, server
    from situation_board.logging_util import close_logs

    cfg = json.loads((ROOT / "config/config.example.json").read_text(encoding="utf-8"))
    cfg["ai"]["enabled"] = False
    cfg["app"]["data_dir"] = tmp
    cfg["sources"]["outlook"].update(mode="dummy", folder_setup_done=True)
    cfg["sources"]["outlook_calendar"]["enabled"] = False
    path = Path(tmp) / "demo.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    state = server.ViewState(settings.load_config(path, root=ROOT), force_dummy=True, skip_ai=True)
    state.force_dummy = False
    state.start_refresh = lambda *a, **kw: None
    state.start_organizer = lambda *a, **kw: False
    state.config["sources"].update(config["sources"])
    state.config["ai"] = config["ai"]
    row = next(t for t in state.view["threads"] if t["id"] == "mail:thread:006")
    row.update(latest_received_at=STAMP.isoformat(), latest_received_excerpt=BROWSER_ANSWER, **SENDER)
    next(s for s in row["task_flags"] if s["latest"]).update(answer=True, refs=[])
    state.ticket_feed.snapshot = lambda: feed
    job = feed["projects"][0]["items"][0]
    args = {"action": "link", "thread_id": row["id"], "key": job["key"]}
    state.work_board.change(state.config, feed, [row], args)
    target = state.work_board.comment_target(state.config, feed, [row], args)
    _, prior, _ = comments.read_history(target)
    if not any(comments.body(n) == RECORDED for n in prior):
        raise ValueError("fixture")
    count = sum(comments.body(n) == BROWSER_EXPECTED for n in prior)
    auth = secrets.token_urlsafe(24)
    handler = type("DemoHandler", (server.Handler,), {
        "state": state, "web_dir": ROOT / "src/situation_board/web", "auth_token": auth,
        "log_message": lambda *a, **kw: None})
    httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion="reduce")
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base+"/") else r.abort())
            page.set_default_timeout(180000)
            page.goto(base + "/?token=" + auth)
            box = page.locator("dialog.sb-job-drawer")
            page.locator('.sb-col-act [data-thread-id="mail:thread:006"] .sb-job-mail').click()
            create = box.get_by_role("button", name="コメント案を作る")
            create.wait_for()
            create.click()
            area = box.locator("textarea")
            box.locator("textarea, [role=status]").first.wait_for()
            if count:
                if not box.get_by_text("同じ文面が見つかりました", exact=True).count() or client.writes:
                    raise ValueError("duplicate")
                return {"status": "duplicate", "writes": 0, "count": count}
            if not area.count() or area.input_value() != ADDITION or "AI による追記案" not in box.inner_text():
                raise ValueError("draft")
            near = box.get_by_text("チケットに記録済みの内容", exact=True).count() == 1
            if not near or not box.get_by_role("button", name="投稿内容を確認する").is_disabled() or client.writes:
                raise ValueError("review")
            box.get_by_label("未記録の内容だけが含まれています").check()
            box.get_by_text("投稿内容を確認する", exact=True).click()
            submit = box.get_by_text("この内容で投稿する", exact=True)
            submit.wait_for()
            if (client.writes or box.locator(".sb-w-final p").text_content() != BROWSER_EXPECTED
                    or not box.get_by_text(BROWSER_ANSWER, exact=True).count() or job["ref"] not in box.inner_text()):
                raise ValueError("review")
            if interactive:
                print(job["project_id"], job["ref"], BROWSER_ANSWER, BROWSER_EXPECTED)
                confirm = input("この内容で1件追加する場合は POST と入力してください　") == "POST"
            if not confirm:
                return {"status": "review", "near": near, "ai": True, "writes": 0}
            client.approved = True
            submit.click()
            box.get_by_role("status").wait_for()
            _, after, _ = comments.read_history(target)
            count = sum(comments.body(n) == BROWSER_EXPECTED for n in after)
            if (not box.get_by_text("コメントを追加しました", exact=True).count() or client.writes != 1 or count != 1):
                raise ValueError("receipt")
            return {"status": "posted", "near": near, "ai": True, "writes": client.writes, "count": count}
    finally:
        httpd.shutdown()
        httpd.server_close()
        state.stop_background()
        close_logs()


def probe(service, confirm, tmp, interactive=False, browser=False):
    prefix = "SB_TEST_" + service.upper()
    port, pid, number = [ts.positive(os.environ[prefix + key]) for key in ("_PORT", "_PROJECT", "_ISSUE")]
    client = Demo(port, service == "gitlab", pid, number, BROWSER_EXPECTED if browser else ATTRIBUTION + EXPECTED)
    options = {"enabled": True, "base_url": "https://127.0.0.1", "api_key_env": prefix+"_TOKEN",
               "project_ids": [pid], "scope": "related"}
    config = {"app": {"data_dir": tmp}, "sources": {service: options},
              "ai": {"enabled": True, "base_url": "http://127.0.0.1:"+str(ts.positive(os.environ["SB_TEST_LLM_PORT"]))+"/v1",
                     "no_think": True, "reasoning_effort": "none", "chat_template_kwargs": {"enable_thinking": False},
                     "timeout_seconds": 115, "model": os.environ["SB_TEST_LLM_MODEL"]}}
    source = ts.TicketSource(config, service, options)
    source.opener = client
    source.identify()
    source.statuses()
    project, items = source.fetch(pid, {}, "")
    item = next(i for i in items if i["number"] == number and i["closed"] is False)
    options["comment_target"] = {"base_url": source.base, "user_id": source.user_id, "project_ids": [pid]}
    feed = {"service": service, "base_url": source.base, "connection": source.connection, "revision": 1,
            "issue_revision": ts.digest(service, item["key"]), "projects": [{"project": project, "items": [item], "status": "ok"}]}
    if browser:
        original = ts.TicketSource.__init__

        def local(self, *args, **kwargs):
            original(self, *args, **kwargs)
            self.opener = client

        with patch.object(ts.TicketSource, "__init__", local):
            return browser_probe(config, feed, client, confirm, interactive, tmp)
    board = work.WorkBoard()
    row = {"id": "demo", "latest_received_excerpt": ANSWER, "latest_received_at": STAMP.isoformat(), **SENDER,
           "task_flags": [{"answer": True, "latest": True, "refs": [], "key": "sample", "flag": "none"}]}
    target = {"key": item["key"], "thread_id": "demo"}
    board.change(config, feed, [row], {**target, "action": "link"})

    def current():
        return board.comment_target(config, feed, [row], target)

    def run(action, **payload):
        return board.comments.run(action, payload, current)

    def local_source(config, feed, pid):
        source.identify()
        if source.connection != feed["connection"] or pid != project["id"]:
            raise ValueError("identity")
        return source

    with patch.object(comments.ticket_share, "_source", side_effect=local_source):
        _, before, _ = comments.read_history(current())
        existed = sum(comments.content(n) == EXPECTED for n in before)
        draft = run("draft")
        if existed:
            if draft["status"] != "duplicate" or client.writes:
                raise ValueError("duplicate")
            return {"status": "duplicate", "count": existed, "writes": 0}
        if draft["status"] != "draft" or not draft["ai"] or draft["matches"] or draft["text"] != EXPECTED:
            raise ValueError("draft")
        review = run("review", token=draft["token"], text=draft["text"])
        if review["status"] != "review" or review["full_text"] != ATTRIBUTION + EXPECTED or client.writes:
            raise ValueError("review")
        if interactive:
            print(f"{service}  /  {pid}  /  #{number}")
            print("テスト用の回答", ANSWER)
            print("確定するコメント", review["full_text"])
            confirm = input("この内容で1件追加する場合は POST と入力してください　") == "POST"
        if not confirm:
            return {"status": "review", "ai": True, "writes": 0}
        client.approved = True
        outcome = run("send", token=review["token"])
        _, after, _ = comments.read_history(current())
        count = sum(comments.content(n) == EXPECTED for n in after)
        if outcome["status"] != "posted" or count != 1 or client.writes != 1:
            raise ValueError("receipt")
        return {"status": "posted", "ai": True, "writes": client.writes, "count": count}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-demo", required=True, action="store_true")
    parser.add_argument("--browser", action="store_true", help="本体で日程を修正する固定例を確認する")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write-test-comment", action="store_true", help="指定したデモ課題に固定例を1件ずつ追加する")
    mode.add_argument("--interactive", action="store_true", help="固定例を表示し、1件ずつ本人の確認を待つ")
    args = parser.parse_args()
    for name in ("LAN_LLM_API_KEY", "SITUATIONBOARD_AI_API_KEY"):
        os.environ.pop(name, None)
    code = 0
    for service in ("redmine", "gitlab"):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                result = probe(service, args.write_test_comment, tmp, args.interactive, args.browser)
            except Exception as exc:
                result = {"error": type(exc).__name__}
                if type(exc) is ValueError and str(exc) in {"identity", "draft", "duplicate", "review", "receipt", "fixture"}:
                    result["reason"] = str(exc)
                code = 1
            print(json.dumps({"service": service, **result}))
            sys.stdout.flush()
    return code


if __name__ == "__main__":
    sys.exit(main())
