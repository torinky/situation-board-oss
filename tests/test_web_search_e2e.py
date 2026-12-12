"""検索のブラウザ確認。Playwright がある環境だけで動かす。

新しい Node 依存は足さない。Python の Playwright が入っていない CI では skip する。
320px と 985px で、検索語の入力、盤面の絞り込み、完了・非表示の画面外結果、
検索語を消したときの復元、横スクロールが出ないことを確かめる。
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "src" / "situation_board" / "web"
FIXTURE = ROOT / "fixtures" / "mock" / "normal.json"

try:  # 環境によっては Playwright が無い。その場合はテストごと skip する。
    from playwright.sync_api import sync_playwright  # type: ignore
except Exception:  # noqa: BLE001 - 未導入を skip に変える
    sync_playwright = None


def _build_page(directory: Path) -> Path:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    # 古い mock fixture は weekly の report/insights を省いている。
    # 画面の描画に必要な空でない値を匿名で補う。
    weekly = data.get("weekly") if isinstance(data.get("weekly"), dict) else None
    if weekly is not None:
        weekly.setdefault("report", [{"text": "匿名の共有"}])
        weekly.setdefault("insights", [{"text": "匿名の気づき"}])
        overview = weekly.get("overview") if isinstance(weekly.get("overview"), dict) else {}
        overview.setdefault("report", "匿名の共有")
        overview.setdefault("insights", "匿名の気づき")
        weekly["overview"] = overview
    css = (WEB / "sb.css").read_text(encoding="utf-8")
    js = (WEB / "sb.js").read_text(encoding="utf-8").replace("</script", "<\\/script")
    # API の代わりに固定の結果を返す。UI の絞り込みと表示だけを確かめる。
    results = [
        {
            "key": "mail:mail:thread:001",
            "id": "mail:mail:thread:001",
            "kind": "mail",
            "title": "匿名の検収連絡",
            "subject": "匿名の検収連絡",
            "excerpt": "検収の日程を確認したい。",
            "matched": ["subject"],
            "hidden": False,
            "at": "2026-11-10T09:10:00",
            "due": "2026-11-13",
        },
        {
            "key": "mail:mail:thread:999",
            "id": "mail:mail:thread:999",
            "kind": "mail",
            "title": "完了した匿名の検収",
            "subject": "完了した匿名の検収",
            "excerpt": "検収は完了した。",
            "matched": ["subject"],
            "hidden": True,
            "at": "2026-11-09T08:00:00",
            "due": "2026-11-08",
        },
    ]
    payload = {
        "query": "検収",
        "mode": "fts5",
        "state": "ready",
        "sort": "relevance",
        "count": len(results),
        "schema_version": 3,
        "scopes": ["mail", "brief", "weekly", "split", "schedule", "hidden"],
        "fields": ["subject", "excerpt", "sender", "folder", "category", "ticket", "due"],
        "include_hidden": True,
        "results": results,
    }
    script_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>検索 E2E</title><style>{css}</style></head>
<body><div id="sb-app"></div>
<script>
window.SB_DATA = {data_json};
window.fetch = function () {{
  return window.Promise.resolve({{ ok: true, json: function () {{
    return window.Promise.resolve({script_json});
  }} }});
}};
</script>
<script>{js}</script>
</body></html>"""
    path = directory / "search-e2e.html"
    path.write_text(html, encoding="utf-8", newline="\n")
    return path


@unittest.skipUnless(sync_playwright is not None, "Playwright (Python) が無いため skip")
class SearchBrowserTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.page_path = _build_page(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_search_filters_and_restores_at_320_and_985(self):
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch()
            except Exception as exc:  # noqa: BLE001 - ブラウザ未導入は skip
                self.skipTest(f"Chromium を起動できないため skip: {exc}")
            try:
                for width in (320, 985):
                    with self.subTest(width=width):
                        page = browser.new_page(viewport={"width": width, "height": 900})
                        page.goto(self.page_path.as_uri())
                        page.fill("#sb-search-input", "検収")
                        page.wait_for_selector(
                            "#sb-search-offscreen:not([hidden])", timeout=5000
                        )
                        self.assertFalse(
                            page.locator(
                                '[data-search-key="mail:mail:thread:001"]'
                            ).first.is_hidden()
                        )
                        self.assertTrue(
                            page.locator(
                                '[data-search-key="mail:mail:thread:002"]'
                            ).first.is_hidden()
                        )
                        text = page.locator("#sb-search-offscreen").inner_text()
                        self.assertIn("検索結果", text)
                        self.assertIn("完了・非表示", text)
                        self.assertTrue(
                            page.evaluate(
                                "document.documentElement.scrollWidth <= window.innerWidth + 1"
                            )
                        )
                        page.click(".sb-search-clear")
                        page.wait_for_function(
                            "document.querySelector('#sb-search-offscreen').hidden === true"
                        )
                        self.assertFalse(
                            page.locator(
                                '[data-search-key="mail:mail:thread:002"]'
                            ).first.is_hidden()
                        )
                        page.close()
            finally:
                browser.close()


    def test_sort_menu_shows_labels(self):
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch()
            except Exception as exc:  # noqa: BLE001 - ブラウザ未導入は skip
                self.skipTest(f"Chromium を起動できないため skip: {exc}")
            try:
                page = browser.new_page(viewport={"width": 985, "height": 900})
                page.goto(self.page_path.as_uri())
                page.fill("#sb-search-input", "検収")
                page.wait_for_selector(
                    "#sb-search-offscreen:not([hidden])", timeout=5000
                )
                page.click(".sb-search-sort-btn")
                menu = page.locator(".sb-search-sort-menu")
                menu.wait_for(state="visible", timeout=5000)
                text = menu.inner_text()
                self.assertIn("関連度", text)
                self.assertIn("一致度が高い順", text)
                self.assertIn("新しい順", text)
                self.assertNotIn("[object", text)
                page.click('[data-sort-key="newest"]')
                self.assertEqual(
                    page.locator(".sb-search-sort-value").inner_text(), "新しい順"
                )
            finally:
                browser.close()

    def test_ime_composition_does_not_search_until_commit(self):
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch()
            except Exception as exc:  # noqa: BLE001 - ブラウザ未導入は skip
                self.skipTest(f"Chromium を起動できないため skip: {exc}")
            try:
                page = browser.new_page(viewport={"width": 985, "height": 900})
                page.goto(self.page_path.as_uri())
                page.wait_for_selector("#sb-search-input")
                page.evaluate(
                    """() => {
                        const input = document.querySelector('#sb-search-input');
                        input.__keep = true;
                        input.focus();
                        input.value = '検収';
                        input.dispatchEvent(new CompositionEvent('compositionstart', { bubbles: true }));
                        input.dispatchEvent(new InputEvent('input', {
                            bubbles: true, data: '検収', isComposing: true
                        }));
                    }"""
                )
                page.wait_for_timeout(300)
                self.assertTrue(
                    page.evaluate(
                        "document.querySelector('#sb-search-input').__keep === true"
                    )
                )
                self.assertFalse(
                    page.locator(
                        '[data-search-key="mail:mail:thread:002"]'
                    ).first.is_hidden()
                )
                page.evaluate(
                    """() => {
                        const input = document.querySelector('#sb-search-input');
                        input.dispatchEvent(new CompositionEvent('compositionend', {
                            bubbles: true, data: '検収'
                        }));
                    }"""
                )
                page.wait_for_selector(
                    '[data-search-key="mail:mail:thread:002"][hidden]',
                    state="attached",
                    timeout=5000,
                )
                self.assertFalse(
                    page.locator(
                        '[data-search-key="mail:mail:thread:001"]'
                    ).first.is_hidden()
                )
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
