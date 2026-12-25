"""アニメーションの回帰テスト。

再描画のたびに焦点パネルの入場が再生されないこと、拡大表示でも移動先が点滅すること、
退出が reduced motion でフェードになること、再描画で結果バーの残り時間が戻らないことを確かめる。
"""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "src" / "situation_board" / "web"
CSS = WEB / "sb.css"
JS = WEB / "sb.js"
FIXTURE = ROOT / "fixtures" / "mock" / "normal.json"

try:  # 環境によっては Playwright が無い。その場合はブラウザ確認だけ skip する。
    from playwright.sync_api import sync_playwright  # type: ignore
except Exception:  # noqa: BLE001 - 未導入を skip に変える
    sync_playwright = None


def _build_page(directory: Path) -> Path:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    css = CSS.read_text(encoding="utf-8")
    js = JS.read_text(encoding="utf-8").replace("</script", "<\\/script")
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>アニメーション E2E</title><style>{css}</style></head>
<body><div id="sb-app"></div>
<script>
window.SB_DATA = {data_json};
window.fetch = function () {{
  return window.Promise.resolve({{ ok: true, json: function () {{
    return window.Promise.resolve({{ results: [], count: 0 }});
  }} }});
}};
</script>
<script>{js}</script>
</body></html>"""
    path = directory / "animations-e2e.html"
    path.write_text(html, encoding="utf-8", newline="\n")
    return path


class AnimationContractTest(unittest.TestCase):
    def test_focus_panel_enter_is_explicit_not_on_every_render(self):
        css = CSS.read_text(encoding="utf-8")
        js = JS.read_text(encoding="utf-8")
        base = re.search(r"\.sb-focus-panel\s*\{([^}]*)\}", css)
        self.assertIsNotNone(base)
        self.assertNotIn("animation:", base.group(1))
        self.assertRegex(css, r"\.sb-focus-panel\.is-enter\s*\{[^}]*animation:\s*sb-focus-enter")
        self.assertIn("FOCUS_ENTER = true", js)
        self.assertIn("panel.classList.add('is-enter')", js)

    def test_focus_row_flashes_when_revealed(self):
        css = CSS.read_text(encoding="utf-8")
        self.assertRegex(css, r"\.sb-focus-row\.is-flash[^{]*\{[^}]*animation:\s*sb-flash")
        self.assertRegex(css, r"\.sb-card\.is-flash[^{]*\{[^}]*animation:\s*sb-flash")

    def test_reduced_motion_exit_is_a_fade(self):
        css = CSS.read_text(encoding="utf-8")
        self.assertIn("@keyframes sb-exit-fade", css)
        self.assertRegex(css, r":root\[data-sb-motion=\"reduce\"\]\s*\{[^}]*is-leaving-done[^}]*animation:\s*sb-exit-fade 120ms")

    def test_split_done_uses_exit_animation(self):
        js = JS.read_text(encoding="utf-8")
        self.assertIn("item.setAttribute('data-thread-id', s.thread_id)", js)
        self.assertIn("var splitExit = markExit([thread.id], 'done');", js)
        self.assertIn("prepare: function () { return splitExit; }", js)
        self.assertIn("fail: function () { cancelExit([thread.id], 'done'); }", js)

    def test_result_progress_resumes_after_render(self):
        js = JS.read_text(encoding="utf-8")
        self.assertIn("RESULT_STARTED", js)
        self.assertIn("progress.style.animationDelay = '-' + elapsed + 'ms'", js)

    def test_update_pulse_keeps_phase_across_render(self):
        css = CSS.read_text(encoding="utf-8")
        js = JS.read_text(encoding="utf-8")
        self.assertIn("animation-delay: var(--sb-update-pulse-delay, 0ms)", css)
        self.assertIn("--sb-update-pulse-delay", js)


@unittest.skipUnless(sync_playwright is not None, "Playwright (Python) が無いため skip")
class AnimationBrowserTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.page_path = _build_page(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_focus_enter_does_not_replay_on_selection_or_render(self):
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch()
            except Exception as exc:  # noqa: BLE001 - ブラウザ未導入は skip
                self.skipTest(f"Chromium を起動できないため skip: {exc}")
            try:
                page = browser.new_page(viewport={"width": 985, "height": 900})
                page.goto(self.page_path.as_uri())
                page.locator('[data-search-panel="act"] .sb-panel-action').first.click()
                page.wait_for_selector(".sb-focus-panel")
                self.assertIn("is-enter", page.locator(".sb-focus-panel").get_attribute("class"))

                page.evaluate("window.SB.render(window.SB_DATA)")
                panel = page.locator(".sb-focus-panel")
                self.assertNotIn("is-enter", panel.get_attribute("class"))
                self.assertEqual(
                    panel.evaluate("node => getComputedStyle(node).animationName"),
                    "none",
                )

                page.locator(".sb-focus-row .sb-select-check").first.check()
                panel = page.locator(".sb-focus-panel")
                self.assertNotIn("is-enter", panel.get_attribute("class"))
                self.assertEqual(
                    panel.evaluate("node => getComputedStyle(node).animationName"),
                    "none",
                )

                flashing = page.locator(".sb-focus-row").first
                flashing.evaluate("node => node.classList.add('is-flash')")
                self.assertEqual(
                    flashing.evaluate("node => getComputedStyle(node).animationName"),
                    "sb-flash",
                )
            finally:
                browser.close()

    def test_exit_animation_is_fade_under_reduced_motion(self):
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch()
            except Exception as exc:  # noqa: BLE001 - ブラウザ未導入は skip
                self.skipTest(f"Chromium を起動できないため skip: {exc}")
            try:
                page = browser.new_page(viewport={"width": 985, "height": 900})
                page.emulate_media(reduced_motion="no-preference")
                page.goto(self.page_path.as_uri())
                page.evaluate("document.documentElement.dataset.sbMotion = 'reduce'")
                card = page.locator(".sb-card").first
                card.evaluate("node => node.classList.add('is-leaving-done')")
                self.assertEqual(
                    card.evaluate("node => getComputedStyle(node).animationName"),
                    "sb-exit-fade",
                )
                self.assertEqual(
                    card.evaluate("node => getComputedStyle(node).animationDuration"),
                    "0.12s",
                )
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
