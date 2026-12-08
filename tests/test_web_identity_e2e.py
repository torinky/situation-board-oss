"""メール詳細から相手を「同チーム」に追加するブラウザ確認。

Windows の Edge か Chrome がある環境だけで動かす。新しい依存は足さない。
設定画面の同チームに、詳細の相手がラベル付きで入ることを確かめる。
WAIT は最後の送信が自分なので、宛先を相手として扱うことも確かめる。
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "src" / "situation_board" / "web"
FIXTURE = ROOT / "fixtures" / "mock" / "normal.json"


def _find_browser() -> Path | None:
    try:
        src = ROOT / "src"
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
        from situation_board import browser

        return browser.find_app_browser()
    except Exception:  # noqa: BLE001 - 未導入は skip に変える
        return None


def _wait_thread(data: dict) -> dict:
    """最後の送信が自分で、受信アドレスの無いスレッドを返す。"""
    for thread in data.get("threads") or []:
        if thread.get("category") == "wait":
            thread.pop("sender_email", None)
            thread.pop("sender_name", None)
            thread["last_from"] = "自分"
            thread["last_to"] = ["匿名の宛先"]
            thread["last_to_emails"] = ["wait@example.invalid"]
            return thread
    raise AssertionError("wait のスレッドが fixture に無い")


def _team_classified(data: dict) -> dict:
    """すでに同チームに分類されているカードを返す。"""
    thread = data["threads"][0]
    thread["counterpart"] = "team"
    thread["last_from"] = "匿名の同僚"
    thread["sender_email"] = "teammate@example.invalid"
    return thread


def _build_page(
    directory: Path, *, column: str = "act", prepare=None, click: bool = True
) -> Path:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    # 古い mock fixture は weekly の report/insights を省いている。
    weekly = data.get("weekly") if isinstance(data.get("weekly"), dict) else None
    if weekly is not None:
        weekly.setdefault("report", [{"text": "匿名の共有"}])
        weekly.setdefault("insights", [{"text": "匿名の気づき"}])
        overview = weekly.get("overview") if isinstance(weekly.get("overview"), dict) else {}
        overview.setdefault("report", "匿名の共有")
        overview.setdefault("insights", "匿名の気づき")
        weekly["overview"] = overview
    if prepare is not None:
        prepare(data)
    else:
        data["threads"][0]["sender_email"] = "member@example.invalid"
        data["threads"][0]["last_from"] = "匿名の同僚"

    settings = {
        "identity": {
            "me": {"addresses": [], "names": []},
            "team": {"addresses": [], "names": []},
            "internal": {"addresses": [], "names": [], "match_mode": "domain"},
            "customer": {"addresses": [], "names": [], "match_mode": "domain"},
            "partner": {"addresses": [], "names": [], "match_mode": "domain"},
        }
    }
    css = (WEB / "sb.css").read_text(encoding="utf-8")
    js = (WEB / "sb.js").read_text(encoding="utf-8").replace("</script", "<\\/script")
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    settings_json = json.dumps(settings, ensure_ascii=False).replace("</", "<\\/")
    auto = """
window.SB_LOAD_SETTINGS = function () { return Promise.resolve(SETTINGS); };
window.onerror = function (message) {
  document.body.setAttribute('data-test-error', String(message));
};
setTimeout(function () {
  var panel = document.querySelector('.sb-col-COLUMN');
  var card = panel ? panel.querySelector('details.sb-card') : null;
  if (!card) { document.body.setAttribute('data-test-result', 'NO_CARD'); return; }
  card.open = true;
  var cls = card.querySelector('details.sb-card-classify');
  if (!cls) { document.body.setAttribute('data-test-result', 'NO_CLASSIFY'); return; }
  cls.open = true;
  var summary = cls.querySelector('summary');
  document.body.setAttribute('data-test-summary', summary ? summary.textContent : '');
  var buttons = Array.prototype.slice.call(cls.querySelectorAll('button'));
  document.body.setAttribute('data-test-buttons', JSON.stringify(buttons.map(function (button) {
    return {
      text: button.textContent,
      disabled: button.disabled,
      title: button.title,
      aria: button.getAttribute('aria-label')
    };
  })));
  if (!CLICK) { document.body.setAttribute('data-test-result', 'NO_CLICK'); return; }
  var target = null;
  buttons.forEach(function (button) {
    if (button.textContent === '同チームに追加') { target = button; }
  });
  if (!target) { document.body.setAttribute('data-test-result', 'NO_TEAM_BUTTON'); return; }
  target.click();
  setTimeout(function () {
    var team = document.querySelector('.sb-settings-identity-card-team');
    document.body.setAttribute('data-test-result', team ? team.innerHTML : 'NO_TEAM_CARD');
  }, 800);
}, 300);
""".replace("COLUMN", column).replace("CLICK", "true" if click else "false")
    html = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><title>identity</title>
<style>{css}</style></head><body><div id="sb-app"></div>
<script>window.SB_DATA = {data_json}; var SETTINGS = {settings_json};</script>
<script>{js}</script>
<script>{auto}</script>
</body></html>"""
    path = directory / "identity-e2e.html"
    path.write_text(html, encoding="utf-8", newline="\n")
    return path


@unittest.skipUnless(sys.platform == "win32", "Windows のブラウザが必要")
class IdentityBrowserTest(unittest.TestCase):
    def _run(self, page: Path, tmp: str) -> str:
        executable = _find_browser()
        if executable is None:
            self.skipTest("Edge または Chrome が見つからない")
        profile = Path(tmp) / "profile"
        try:
            result = subprocess.run(
                [
                    str(executable),
                    "--headless=new",
                    "--disable-gpu",
                    f"--user-data-dir={profile}",
                    "--virtual-time-budget=5000",
                    "--dump-dom",
                    page.as_uri(),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            self.skipTest(f"ブラウザを起動できない: {exc}")
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        return result.stdout

    def _team_html(self, dom: str) -> str:
        error = re.search(r'data-test-error="([^"]*)"', dom, re.S)
        self.assertFalse(error and error.group(1), error.group(1) if error else "")
        match = re.search(r'data-test-result="([^"]*)"', dom, re.S)
        self.assertIsNotNone(match)
        team = match.group(1)
        self.assertNotIn("NO_TEAM", team)
        return team

    def _assert_no_error(self, dom: str) -> None:
        error = re.search(r'data-test-error="([^"]*)"', dom, re.S)
        self.assertFalse(error and error.group(1), error.group(1) if error else "")

    def _buttons(self, dom: str) -> list[dict]:
        self._assert_no_error(dom)
        match = re.search(r'data-test-buttons="([^"]*)"', dom, re.S)
        self.assertIsNotNone(match)
        raw = match.group(1).replace("&quot;", '"').replace("&amp;", "&")
        return json.loads(raw)

    def test_team_add_from_mail_detail_appears_in_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = _build_page(Path(tmp))
            dom = self._run(page, tmp)
        team = self._team_html(dom)
        self.assertIn("member@example.invalid", team)
        self.assertIn("匿名の同僚", team)
        self.assertNotIn("未設定です。", team)

    def test_team_add_from_wait_card_uses_recipient(self):
        """受信が無い WAIT は、カード2行目に出ている宛先を相手にする。"""
        with tempfile.TemporaryDirectory() as tmp:
            page = _build_page(Path(tmp), column="wait", prepare=_wait_thread)
            dom = self._run(page, tmp)
        team = self._team_html(dom)
        self.assertIn("匿名の宛先", team)
        self.assertIn("wait@example.invalid", team)
        self.assertNotIn("自分", team)
        self.assertNotIn("未設定です。", team)

    def test_current_group_button_is_disabled(self):
        """すでに同チームの相手は、同じボタンを押せない。"""
        with tempfile.TemporaryDirectory() as tmp:
            page = _build_page(Path(tmp), prepare=_team_classified, click=False)
            dom = self._run(page, tmp)
        buttons = {item["text"]: item for item in self._buttons(dom)}
        self.assertEqual(buttons["同チーム"]["disabled"], True)
        self.assertEqual(buttons["同チーム"]["aria"], "同チーム（いまの分類）")
        self.assertEqual(buttons["同チーム"]["title"], "すでに同チームに分類されています")
        for label in ("社内に追加", "顧客に追加", "パートナーに追加"):
            self.assertEqual(buttons[label]["disabled"], False, label)
        summary = re.search(r'data-test-summary="([^"]*)"', dom, re.S)
        self.assertIsNotNone(summary)
        self.assertIn("相手を分類", summary.group(1))
        self.assertIn("匿名の同僚", summary.group(1))


if __name__ == "__main__":
    unittest.main()
