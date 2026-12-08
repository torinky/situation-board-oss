"""モックアップを、外部参照のない1つの HTML にまとめる（WP-M6）。

使い方:
    python scripts/build_mock.py [--root <リポジトリのルート>]

出力:
    mock/dist/situation-board-mock.html

標準ライブラリだけを使う。入力は mock/index.html、mock/sb.css、mock/sb.js と、
fixtures/mock/ の状態ごとの JSON である。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

# 選択に出す順序と、表示名。ファイルがなければ飛ばす。
STATES = [
    ("normal", "正常"),
    ("ai_down", "AI に届かない"),
    ("embed_down", "埋め込みに届かない"),
    ("mail_down", "Outlook が落ちている"),
    ("calendar_down", "予定が取れない"),
    ("calendar_empty", "予定なし"),
    ("empty", "新着なし"),
    ("low_confidence", "確信度が低い"),
]

SWITCHER_CSS = """
.sb-demo-switch { position: fixed; right: 8px; bottom: 8px; z-index: 10;
  padding: 6px 8px; background: var(--sb-panel); border: 1px solid var(--sb-line);
  color: var(--sb-dim); font-size: 12px; }
.sb-demo-switch select { background: var(--sb-bg); color: var(--sb-text);
  border: 1px solid var(--sb-line); font: inherit; }
"""

SWITCHER_JS = """
(function () {
  var names = window.SB_FIXTURE_NAMES || [];
  var box = document.createElement('label');
  box.className = 'sb-demo-switch';
  box.appendChild(document.createTextNode('モックアップの状態 '));
  var sel = document.createElement('select');
  names.forEach(function (pair) {
    var o = document.createElement('option');
    o.value = pair[0];
    o.textContent = pair[1];
    sel.appendChild(o);
  });
  sel.addEventListener('change', function () {
    window.SB.render(window.SB_FIXTURES[sel.value]);
  });
  box.appendChild(sel);
  document.body.appendChild(box);
})();
"""


def _script_json(value: object) -> str:
    """<script> の中に安全に置ける JSON にする。"""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def build(root: Path) -> Path:
    mock = root / "mock"
    fixtures_dir = root / "fixtures" / "mock"
    html = (mock / "index.html").read_text(encoding="utf-8")
    css = (mock / "sb.css").read_text(encoding="utf-8")
    js = (mock / "sb.js").read_text(encoding="utf-8")

    fixtures: dict[str, object] = {}
    names: list[list[str]] = []
    for key, label in STATES:
        path = fixtures_dir / f"{key}.json"
        if path.is_file():
            fixtures[key] = json.loads(path.read_text(encoding="utf-8"))
            names.append([key, label])
    if "normal" not in fixtures:
        raise SystemExit("fixtures/mock/normal.json がない")

    link = '<link rel="stylesheet" href="sb.css">'
    data_tag = '<script src="data.sample.js"></script>'
    code_tag = '<script src="sb.js"></script>'
    for needle in (link, data_tag, code_tag):
        if needle not in html:
            raise SystemExit(f"mock/index.html に想定の行がない: {needle}")

    init_text = (root / "src" / "situation_board" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*"([^"]+)"', init_text)
    version = match.group(1) if match else "mock"
    data_js = (
        "window.SB_FIXTURES = " + _script_json(fixtures) + ";\n"
        "window.SB_FIXTURE_NAMES = " + _script_json(names) + ";\n"
        "window.SB_DATA = window.SB_FIXTURES.normal;\n"
        "window.SB_META = " + _script_json({"version": version}) + ";\n"
    )
    html = html.replace(link, "<style>\n" + css + SWITCHER_CSS + "</style>")
    html = html.replace(data_tag, "<script>\n" + data_js + "</script>")
    html = html.replace(
        code_tag,
        "<script>\n" + js.replace("</script", "<\\/script") + "\n</script>\n"
        "<script>" + SWITCHER_JS + "</script>",
    )

    out_dir = mock / "dist"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "situation-board-mock.html"
    out.write_text(html, encoding="utf-8", newline="\n")
    favicon = mock / "favicon.ico"
    if favicon.is_file():
        shutil.copy2(favicon, out_dir / "favicon.ico")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="モックアップを1つの HTML にまとめる。")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    out = build(Path(args.root))
    print(f"wrote {out.relative_to(Path(args.root))} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
