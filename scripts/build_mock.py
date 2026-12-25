"""モックアップを、外部参照のない1つの HTML にまとめる（WP-M6）。

使い方:
    python scripts/build_mock.py [--root <リポジトリのルート>]

出力:
    mock/dist/situation-board-mock.html

本体の画面とモックの差分を index.html の順で連結する。
表示するデータは fixtures/mock/ の匿名 JSON から作る。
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
    ("overlap_proposal", "予定の重なり"),
    ("empty", "新着なし"),
    ("low_confidence", "確信度が低い"),
]

SWITCHER_CSS = """
.sb-demo-switch { position: fixed; right: 8px; bottom: 8px; z-index: 10;
  padding: 6px 8px; background: var(--sb-panel); border: 1px solid var(--sb-line);
  color: var(--sb-dim); font-size: 12px; }
.sb-demo-switch select { background: var(--sb-bg); color: var(--sb-text);
  border: 1px solid var(--sb-line); font: inherit; }
body.sb-ticket-mode .sb-demo-switch { position: static; margin: 12px 8px 24px; }
body.sb-ticket-mode .sb-moment-demo { display: none; }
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
  sel.value = window.SB_INITIAL_STATE || 'normal';
  sel.addEventListener('change', function () {
    window.SB_PREVIEW.select(window.SB_FIXTURES[sel.value]);
  });
  box.appendChild(sel);
  document.body.appendChild(box);
})();
"""


def _script_json(value: object) -> str:
    """<script> の中に安全に置ける JSON にする。"""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def build_html(root: Path) -> str:
    mock = root / "mock"
    fixtures_dir = root / "fixtures" / "mock"
    html = (mock / "index.html").read_text(encoding="utf-8")
    if str(root / "src") not in sys.path:
        sys.path.insert(0, str(root / "src"))
    from situation_board.view_range import RANGE_OPTIONS, filter_view

    fixtures: dict[str, object] = {}
    names: list[list[str]] = []
    for key, label in STATES:
        path = fixtures_dir / f"{key}.json"
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            # 同じ匿名 fixture から本体の絞り込みと優先順位を作る。
            # スレッドと本文は期間ごとに複製せず、表示する ID だけを持つ。
            ranges = {}
            for days in RANGE_OPTIONS:
                view = filter_view(data, days)
                ranges[days] = {
                    "ids": [thread["id"] for thread in view["threads"]],
                    "period": view["period"],
                    "counts": view["counts"],
                    "actions": view["actions"],
                    "report_lines": view["report_lines"],
                }
            data["mock_ranges"] = ranges
            fixtures[key] = data
            names.append([key, label])
    if "normal" not in fixtures:
        raise SystemExit("fixtures/mock/normal.json がない")

    # チケット連携は独立した状態にせず、通常のダッシュボードに重ねる。
    ticket_path = fixtures_dir / "ticket.json"
    if ticket_path.is_file() and isinstance(fixtures.get("normal"), dict):
        ticket = json.loads(ticket_path.read_text(encoding="utf-8"))
        if isinstance(ticket, dict) and isinstance(ticket.get("ticket_demo"), dict):
            fixtures["normal"]["ticket_demo"] = ticket["ticket_demo"]

    data_tag = '<script src="data.sample.js"></script>'
    if data_tag not in html:
        raise SystemExit(f"mock/index.html に想定の行がない: {data_tag}")

    init_text = (root / "src" / "situation_board" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*"([^"]+)"', init_text)
    version = match.group(1) if match else "mock"
    data_js = (
        "window.SB_FIXTURES = " + _script_json(fixtures) + ";\n"
        "window.SB_FIXTURE_NAMES = " + _script_json(names) + ";\n"
        "window.SB_INITIAL_STATE = (function () {\n"
        "  var m = /[?&]state=([^&]+)/.exec(window.location.search);\n"
        "  var key = m ? decodeURIComponent(m[1]) : 'normal';\n"
        "  return window.SB_FIXTURES[key] ? key : 'normal';\n"
        "})();\n"
        "window.SB_DATA = window.SB_FIXTURES[window.SB_INITIAL_STATE];\n"
        "window.SB_META = " + _script_json({"version": version}) + ";\n"
    )
    # 本体の描画、操作、CSS はコピーを管理せず、毎回同じファイルを読む。
    web = "../src/situation_board/web/"
    assets = (web + "sb.css", "ticket.css", "preview.css", "work.css", "reference.css", web + "motion.css",
              "drawer.js", web + "help.js", "help.js", "connections.js", "work.js", "preview.js", "sb.js", web + "sb.js", web + "app.js")
    for name in assets:
        source = (mock / name).read_text(encoding="utf-8")
        if name.endswith(".css"):
            tag = f'<link rel="stylesheet" href="{name}">'
            inline = "<style>\n" + source + "</style>"
        else:
            tag = f'<script src="{name}"></script>'
            inline = "<script>\n" + source.replace("</script", "<\\/script") + "\n</script>"
        if html.count(tag) != 1:
            raise SystemExit(f"mock/index.html に1つだけ必要です: {tag}")
        html = html.replace(tag, inline)
    html = html.replace("</head>", "<style>" + SWITCHER_CSS + "</style>\n</head>")
    html = html.replace(data_tag, "<script>\n" + data_js + "</script>")
    html = html.replace("</body>", "<script>" + SWITCHER_JS + "</script>\n</body>")
    return html


def build(root: Path) -> Path:
    html = build_html(root)
    mock = root / "mock"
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
