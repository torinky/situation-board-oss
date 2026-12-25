"""明示したローカルデモ専用の疎通試験。結果は件数と成否だけを返す。"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from urllib import error, parse, request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from situation_board import ticket_share, ticket_source  # noqa: E402


class LocalDemo:
    """本体の HTTPS 制約は維持する。検査時だけ専用の経路をループバックに固定する。"""

    def __init__(self, port):
        self.base = "http://127.0.0.1:" + str(port)
        self.client = request.build_opener(request.ProxyHandler({}), ticket_source._NoRedirect())
        self.requests = 0

    def open(self, req, timeout):
        if req.get_method() != "GET" or not req.full_url.startswith("https://127.0.0.1/"):
            raise ValueError("destination")
        self.requests += 1
        target = self.base + req.full_url.removeprefix("https://127.0.0.1")
        return self.client.open(request.Request(target, headers=dict(req.header_items())), timeout=timeout)

    def form(self, url):
        # フォームには API 認証を送らない。認証画面への転送先も自動でたどらない。
        if not url.startswith("https://127.0.0.1/"):
            raise ValueError("form")
        try:
            with self.client.open(self.base + url.removeprefix("https://127.0.0.1"), timeout=10) as result:
                return result.status
        except error.HTTPError as exc:
            exc.close()
            if exc.code in (301, 302, 303, 307, 308):
                if parse.urlsplit(exc.headers.get("Location", "")).path.endswith(("/login", "/users/sign_in")):
                    return "login"
                return "redirect"
            raise


def browser_probe(service, base, url, offer):
    """一時プロファイルでログインし、匿名の件名と本文を確認して閉じる。登録操作はしない。"""
    from playwright.sync_api import sync_playwright

    redmine = service == "redmine"
    route = "/login" if redmine else "/users/sign_in"
    prefix = "SB_TEST_" + service.upper()
    login = os.environ[prefix + "_LOGIN"]
    password = os.environ[prefix + "_PASSWORD"]
    auth = True
    if not login or not password or not url.startswith("https://127.0.0.1/"):
        raise ValueError("login")
    posted = 0

    def allow(intercept):
        nonlocal posted
        req = intercept.request
        parsed = parse.urlsplit(req.url)
        if not req.url.startswith(base + "/"):
            intercept.abort()
            return
        if req.method == "POST" and auth and parsed.path == route and posted == 0:
            posted += 1
            intercept.continue_()
        elif req.method in {"GET", "HEAD"}:
            intercept.continue_()
        elif req.method == "POST" and parsed.path == "/api/graphql" and req.post_data:
            data = json.loads(req.post_data)
            batch = data if isinstance(data, list) else [data]
            if all(isinstance(x, dict) and str(x.get("query", "")).strip().startswith("query ") for x in batch):
                intercept.continue_()
            else:
                intercept.abort()
        else:
            intercept.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--disable-logging", "--no-proxy-server"])
        try:
            context = browser.new_context(service_workers="block")
            context.route("**/*", allow)
            page = context.new_page()
            page.set_default_timeout(25000)
            page.goto(base + route, wait_until="domcontentloaded")
            page.locator("#username" if redmine else "#user_login").fill(login)
            page.locator("#password" if redmine else "#user_password").fill(password)
            with page.expect_navigation(wait_until="domcontentloaded"):
                page.locator("#password" if redmine else "#user_password").press("Enter")
            auth = False
            if posted != 1 or parse.urlsplit(page.url).path == route:
                return {"login": False, "prefill": False}
            response = page.goto(base + url.removeprefix("https://127.0.0.1"), wait_until="domcontentloaded")
            if not response or response.status != 200 or parse.urlsplit(page.url).path == route:
                return {"login": False, "prefill": False, "form_status": response.status if response else 0}
            expected = [f["value"] for f in offer["prefill"] if f["label"] in ("件名", "本文")]
            check = """values => {
              const fields = [...document.querySelectorAll('input:not([type="hidden"]),textarea,[contenteditable="true"]')];
              return values.map(value => fields.some(el => (el.value || el.innerText || '').includes(value)));
            }"""
            for _ in range(24):
                present = page.evaluate(check, expected)
                if all(present):
                    break
                page.wait_for_timeout(250)
            return {"login": True, "prefill": len(expected) == 2 and all(present), "fields": sum(present)}
        finally:
            browser.close()


def probe(service, forms=False):
    prefix = "SB_TEST_" + service.upper()
    port = ticket_source.positive(os.environ[prefix + "_PORT"])
    if port > 65535 or not os.getenv(prefix + "_TOKEN"):
        raise ValueError("configuration")
    client = LocalDemo(port)
    opts = {"enabled": True, "base_url": "https://127.0.0.1", "api_key_env": prefix + "_TOKEN",
            "scope": "related", "project_ids": []}
    config = {"sources": {service: opts}, "ai": {"enabled": False}}
    stats = {"service": service}
    with patch.object(request, "build_opener", return_value=client):
        source = ticket_source.TicketSource(config, service, opts)
        source.identify()
        projects = source.projects()
        stats["projects"] = len(projects)
        if not projects:
            raise ValueError("no_projects")
        pid = projects[0]["id"]
        opts["project_ids"] = [pid]
        source.statuses()
        stats["probe"] = source.probe(pid)["status"]
        project, items = source.fetch(pid, {}, "")
        stats["items"] = len(items)
        if any(item["project_id"] != pid for item in items):
            raise ValueError("mixed_projects")
        feed = {"service": service, "connection": source.connection, "base_url": source.base}
        if items:
            item = max(items, key=lambda i: (bool(i.get("notes")), i["stamp"]))
            received = datetime.fromtimestamp(item["stamp"], timezone.utc).isoformat()
            result = ticket_share.compare_history(config, feed, item, {
                "latest_received_excerpt": "動作確認用の返信です。", "latest_received_at": received,
            })
            stats["history"] = result["count"]
            stats["complete"] = result["complete"]
        meta = ticket_share.project_data(config, feed, project)
        stats["members"] = len(meta["members"])
        stats["trackers"] = len(meta["trackers"])
        offer = ticket_share.build_offer(config, feed, project, {"subject": "動作確認", "excerpt": "入力例"}, "self", meta)
        stats["form"] = client.form(offer["url"])
        stats["form_route"] = parse.urlsplit(offer["url"]).path.split("/")[-2]
        stats["reads"] = client.requests
    if forms:
        stats.update(browser_probe(service, client.base, offer["url"], offer))
    return stats


def main():
    if sys.argv[1:] not in (["--local-demo"], ["--local-demo", "--forms"]):
        print("検証用の環境変数を指定して --local-demo を付けてください。")
        return 2
    code = 0
    for service in ("redmine", "gitlab"):
        try:
            stats = probe(service, "--forms" in sys.argv)
            if stats.get("prefill") is False:
                code = 1
        except Exception as exc:
            stats = {"service": service, "error": exc.code if isinstance(exc, ticket_source.TicketError)
                     else type(exc).__name__}
            code = 1
        print(json.dumps(stats))
    return code


if __name__ == "__main__":
    sys.exit(main())
