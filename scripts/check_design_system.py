#!/usr/bin/env python3
"""Check the ticket drawer and form against the design system."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "mock" / "ticket.css"
JS = ROOT / "mock" / "sb.js"
WORK_JS = ROOT / "mock" / "work.js"
LIVE_JS = ROOT / "src" / "situation_board" / "web" / "sb.js"
WORK_CSS = ROOT / "mock" / "work.css"
SAMPLE = ROOT / "mock" / "theme-sample.html"
MOTION = LIVE_JS.with_name("motion.css")
DRAWER = ROOT / "mock" / "drawer.js"
PREVIEW_CSS = ROOT / "mock" / "preview.css"


def block(text: str, selector: str) -> str | None:
    pattern = re.escape(selector) + r"\s*\{([^}]*)\}"
    found = re.search(pattern, text, re.S)
    return found.group(1) if found else None


def check_drawer_actions(js: str, css: str, work: str, work_css: str, sample: str) -> list[str]:
    """Check both the shared definition and its callers in the active work drawer."""
    errors = []
    base = ".sb-btn.sb-drawer-action"
    action = block(css, base) or ""
    for prop, expected in (
        ("min-inline-size", "var(--sb-hit)"),
        ("min-block-size", "var(--sb-hit)"),
        ("border-radius", "var(--sb-radius-md)"),
        ("background", "var(--sb-surface)"),
    ):
        if not re.search(rf"\b{prop}:\s*{re.escape(expected)}\s*;", action):
            errors.append(f"共通ボタンの {prop} に {expected} がない")
    if not re.search(r"border:\s*1px solid [^;]*var\(--sb-line-strong\)", action):
        errors.append("副操作の枠がない")
    if "var(--sb-focus-ring)" not in (block(css, base + ":focus-visible") or ""):
        errors.append("共通ボタンの焦点の線がない")
    if "rotate(180deg)" not in (block(css, base + ".is-back .sb-ico") or ""):
        errors.append("戻るアイコンが左向きでない")
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css + "\n" + work_css):
        if ".is-back" in selector or ".sb-drawer-action" in selector:
            if re.search(r"border(?:-color)?:\s*(?:none|0|[^;]*transparent)|display:\s*none", body):
                errors.append("戻る操作または共通ボタンの枠やアイコンを隠している")

    if "sb-btn sb-drawer-action" not in js or "action: drawerAction, backButton: backButton" not in js:
        errors.append("共通ボタンが仕事の画面に渡されていない")
    if "drawerAction(label || '戻る', 'is-back', 'chevron', handler)" not in js:
        errors.append("戻る操作に共通の山形アイコンと文字がない")
    if "kit.action(" not in work or "kit.backButton(" not in work:
        errors.append("仕事の詳細が共通ボタンを使っていない")
    if re.search(r"""(?:button|ticketAction|doneButton|kit\.action)\([^\n]*['"][^'"\n]*戻る['"]""", work + "\n" + js):
        errors.append("戻る操作は backButton を使う")
    for source, names in ((work, ("reminder", "chooseOwner", "lookup")),
                          (js, ("ticketDraftPanel", "ticketLinkPanel", "ticketDonePanel"))):
        for name in names:
            area = re.search(rf"(?ms)^( +)function {name}\(.*?^\1\}}", source)
            if not area or "backButton(" not in area.group(0):
                errors.append(f"{name} に共通の戻る操作がない")
    panels = js.partition("function ticketMailDetail")[2].partition("function ticketMailWorkspace")[0]
    if "ticketAction(" in panels or "'quiet'" in work or "is-ghost" in work:
        errors.append("詳細の操作が共通ボタンを使っていない")
    if 'href="ticket.css"' not in sample or not re.search(
        r'class="sb-btn sb-drawer-action is-back"><svg [^>]*aria-hidden="true".*?<span>戻る</span>', sample
    ):
        errors.append("デザイン見本にアイコン付きの戻る操作がない")
    return errors


def check_motion(motion: str, preview: str, drawer: str) -> list[str]:
    errors = []
    for token, value in (("fold-time", "180ms"), ("drawer-enter", "220ms"), ("drawer-exit", "160ms")):
        if f"--sb-{token}: {value}" not in motion or f"var(--sb-{token})" not in motion:
            errors.append(f"開閉の時間 --sb-{token} を定義して使う")
    if ":is(.sb-ticket-drawer, .sb-job-drawer)" not in motion:
        errors.append("見本と本体のドロワーの動きが共通でない")
    if "translateX" not in motion or "translateY" not in motion or "@starting-style" not in motion:
        errors.append("右と下からのドロワーの動きがない")
    if "block-size var(--sb-fold-time)" not in (block(motion, "details::details-content") or ""):
        errors.append("パネル本文の高さが開閉に連動していない")
    if "display: none" in (block(preview, ".sb-board-extra:not([open])") or ""):
        errors.append("補助パネル全体を非表示にすると折り畳みの動きが止まる")
    reduced = motion.partition(':root[data-sb-motion="reduce"]')[2]
    if not all(rule in reduced for rule in ("details::details-content", "::backdrop", "transition: none")):
        errors.append("動きを減らす設定が疑似要素と背景に適用されていない")
    if not all(part in drawer for part in ("'separator'", "aria-valuenow", "setPointerCapture", "ArrowLeft", "ArrowUp")):
        errors.append("つまみの読み上げ、ドラッグ、矢印キーのいずれかがない")
    return errors


def check_ticket_state(live: str, work: str) -> list[str]:
    """確定済みの画面で検索を要求せず、状態と管理操作を本体と見本で共有する。"""
    errors = []
    status = live.partition("function ticketStatus(")[2].partition("function ticketPanel(")[0]
    panel = live.partition("function ticketPanel(")[2].partition("function ticketComparison(")[0]
    for word in ("紐づけ済み", "候補を確認する", "チケットを選ぶ", "チケットを探す", "チケットを確認できません"):
        if word not in status:
            errors.append("チケットの状態表示がない: " + word)
    if "window.SB.ticketPanel(" not in work or "ticketPanel(body, ctx)" not in live:
        errors.append("メール詳細のチケット表示を本体とモックで共有する")
    if "紐づけを管理する" not in panel or "再確認する" not in panel:
        errors.append("関連するチケットに管理または再確認の操作がない")
    for word in ("別のチケットも結び付ける", "紐づけ先を変更する", "紐づけを取り消す"):
        if "action(manage, '" + word + "'" not in panel:
            errors.append("紐づけの管理に操作をまとめる: " + word)
    if "チケットを探して結び付ける" in work + live:
        errors.append("番号の検出と紐づけ確定を区別する")
    return errors


def main() -> int:
    css = CSS.read_text(encoding="utf-8")
    js = JS.read_text(encoding="utf-8")
    work = WORK_JS.read_text(encoding="utf-8")
    errors = check_drawer_actions(
        js, css, work, WORK_CSS.read_text(encoding="utf-8"), SAMPLE.read_text(encoding="utf-8")
    )

    live = LIVE_JS.read_text(encoding="utf-8")
    app = LIVE_JS.with_name("app.js").read_text(encoding="utf-8")
    styles = LIVE_JS.with_suffix(".css").read_text(encoding="utf-8")
    for name in ("controls", "kind", "matches", "page"):
        if "window.SB.list." + name not in work:
            errors.append(f"仕事一覧の共通部品を使っていない: {name}")
    for mark in ("sb-list-query", "sb-list-clear", "sb-list-pager", "表示件数", "条件を戻す"):
        if mark not in live or ("'" + mark + "'") in work:
            errors.append(f"仕事一覧の共通部品に欠落か重複がある: {mark}")
    if (app.count("el('div', 'sb-bg-status')") != 1 or "showBackground('auto'," not in app
            or "showBackground('archive'," not in app or ".sb-progress.is-active) .sb-bg-status" not in styles):
        errors.append("背景の進捗は共通枠で切り替え、手動更新や操作通知に重ねない")
    errors.extend(check_ticket_state(LIVE_JS.read_text(encoding="utf-8"), work))
    errors.extend(check_motion(
        MOTION.read_text(encoding="utf-8"),
        LIVE_JS.with_suffix(".css").read_text(encoding="utf-8") + PREVIEW_CSS.read_text(encoding="utf-8"),
        DRAWER.read_text(encoding="utf-8")
    ))

    def require(condition: bool, message: str) -> None:
        if not condition:
            errors.append(message)

    require(
        re.search(r"--sb-drawer-width\s*:\s*clamp\(", css) is not None,
        "トークン --sb-drawer-width が clamp() で定義されていない",
    )

    drawer = block(css, ".sb-ticket-drawer")
    require(drawer is not None, ".sb-ticket-drawer の CSS がない")
    if drawer:
        require("position: fixed" in drawer, "ドロワーが fixed でない")
        require(
            "inline-size: var(--sb-drawer-width)" in drawer,
            "ドロワーの幅が --sb-drawer-width を使っていない",
        )
        require(
            "max-inline-size: 50vw" in drawer,
            "ドロワーが画面幅の50%を超えうる",
        )

    mobile = re.search(
        r"@media\s*\(max-width:\s*984px\)\s*\{(.*?)\n\}",
        css,
        re.S,
    )
    require(mobile is not None, "985px 未満のドロワー指定がない")
    if mobile:
        mobile_drawer = block(mobile.group(1), ".sb-ticket-drawer")
        require(mobile_drawer is not None, "985px 未満の .sb-ticket-drawer がない")
        if mobile_drawer:
            require("inline-size: 100%" in mobile_drawer, "985px 未満で全幅でない")
            require("block-size: var(--sb-drawer-height)" in mobile_drawer and "--sb-drawer-height: 85dvh" in css,
                    "985px 未満の標準の高さが 85dvh でない")
            require("max-inline-size: none" in mobile_drawer, "985px 未満で最大幅の制限が残っている")

    require("window.SB_DRAWER(" in work and "window.SB_DRAWER(" in js and "window.SB_DRAWER(" in SAMPLE.read_text(encoding="utf-8"),
            "仕事、仕分け、部品見本のドロワーが共通でない")

    detail = re.search(
        r"\.sb-ticket-drawer\s+\.sb-ticket-mail-detail[^{]*\{([^}]*)\}", css, re.S
    )
    panel = re.search(
        r"\.sb-ticket-drawer\s+\.sb-ticket-mail-panel[^{]*\{([^}]*)\}", css, re.S
    )
    require(detail is not None and "grid-area: auto" in detail.group(1),
            "ドロワー内の詳細が grid-area を継承している")
    require(panel is not None and "grid-area: auto" in panel.group(1),
            "ドロワー内のパネルが grid-area を継承している")

    header = block(css, ".sb-ticket-drawer-head")
    require(header is not None and "position: sticky" in header,
            "ドロワーのヘッダーが固定されていない")
    body_lock = block(css, "body.is-ticket-drawer")
    require(body_lock is not None and "overflow: hidden" in body_lock,
            "ドロワー表示中に背景のスクロールを止めていない")
    drawer_body = block(css, ".sb-ticket-drawer-body")
    require(drawer_body is not None and "overscroll-behavior: contain" in drawer_body,
            "ドロワー本文のスクロールが背景へ伝わる")

    draft = block(css, ".sb-ticket-draft-form")
    require(draft is not None and "container-type: inline-size" in draft,
            "起草フォームがコンテナ幅で切り替わらない")
    row = block(css, ".sb-ticket-form-row")
    require(row is not None and "repeat(2, minmax(0, 1fr))" in row,
            "フォームの2列指定がない")
    require(
        re.search(r"@container\s*\(max-width:\s*30rem\)", css) is not None,
        "狭い容器で1列にする @container がない",
    )
    require(
        re.search(
            r"\.sb-ticket-draft-form\s+\.sb-input[^{]*\{[^}]*min-block-size:\s*var\(--sb-hit\)",
            css,
            re.S,
        )
        is not None,
        "起草フォームの入力欄が44pxを保証していない",
    )
    require(
        re.search(
            r"\.sb-ticket-draft-form\s+\.sb-field\s*\{[^}]*display:\s*grid[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)",
            css,
            re.S,
        )
        is not None,
        "起草フォームのラベルが入力欄の上にない",
    )
    require(
        re.search(
            r"\.sb-ticket-draft-form\s+\.sb-field\s*>\s*label[^{]*\{[^}]*display:\s*block",
            css,
            re.S,
        )
        is not None,
        "起草フォームのラベルがブロックでない",
    )
    require(
        re.search(
            r"\.sb-ticket-draft-form\s+\.sb-(?:input|select|textarea)[^{]*\{[^}]*inline-size:\s*100%",
            css,
            re.S,
        )
        is not None,
        "起草フォームの入力欄が全幅でない",
    )
    require(
        re.search(
            r"\.sb-ticket-draft[^{]*\.sb-ticket-form-actions[^{]*\{[^}]*position:\s*sticky",
            css,
            re.S,
        )
        is not None,
        "起草フォームの操作が固定フッターでない",
    )
    require(
        re.search(
            r"\.sb-ticket-choice\s+\.sb-btn[^{]*\{[^}]*inline-size:\s*100%",
            css,
            re.S,
        )
        is not None,
        "仕分けの選択肢が全幅でない",
    )

    for found in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        selector, body = found.group(1), found.group(2)
        if ".sb-ticket-" in selector and re.search(r"#[0-9a-fA-F]{3,8}\b", body):
            errors.append(f"チケット部品に色の直書きがある: {selector.strip()[:60]}")

    legacy = js.partition("function ticketMailPanel")[2].partition("if (mail.number) {")[2].partition("} else")[0]
    require("候補を確認する" in legacy and "onDraft" not in legacy, "番号ありのメールに新規作成を出さない")
    numbered = work.partition("if (mail.number) {")[2].partition("} else")[0]
    require("showRelations" in numbered and "share" not in numbered, "番号があるときは照合状態に応じた操作を出す")
    require("新規作成画面に渡す内容" in js, "外部へ渡す内容の見出しがない")
    require("まだチケット番号はありません" in js, "追加画面に番号がない注記がない")
    require("mail-number" not in js, "追加画面に番号の入力欄がある")
    require("thread.counterpart === 'customer'" in js, "顧客の仕分けがない")
    require("thread.counterpart === 'team'" in js, "チームの仕分けがない")
    require("追加画面に自動で入る内容" in js, "追加画面に自動で入る内容の案内がない")
    require("追加画面で入力する内容" in js, "追加画面で入力する内容の案内がない")
    require("追加画面を開いたときに入力済みになります" in js, "自動で入る内容の説明がない")
    require("「コピー」を押して、追加画面に貼り付けます" in js, "コピーの使い方の案内がない")
    require("コピー" in js, "コピーの操作がない")
    require("ctx.onOpened(source)" in js, "追加画面を開く処理がない")
    require("onOpened" in work and "番号待ち" in work, "番号待ちの状態がない")
    require("sb-ticket-link-label" in js and ".sb-ticket-link-label" in css, "チケット検索にラベルがない")
    require("チケットの番号または件名" in work and "このチケットに結び付ける" in work,
            "番号と件名を使う共通のチケット検索がない")

    visible_parts = [work]
    for start, end in (
        ("function ticketMailDetail", "function ticketDraftPanel"),
        ("function ticketDraftPanel", "function ticketLinkPanel"),
        ("function ticketLinkPanel", "function ticketDonePanel"),
        ("function ticketDonePanel", "function ticketMailPanel"),
        ("function ticketMailPanel", "function ticketMailWorkspace"),
    ):
        a, b = js.find(start), js.find(end)
        if a < 0 or b <= a:
            errors.append(f"画面の範囲を特定できない: {start}")
        else:
            visible_parts.append(js[a:b])
    visible = "\n".join(visible_parts)
    for word, label in (("正本", "正本"), ("起草", "起草"), ("プリフィル", "プリフィル"), ("未結び", "未結び")):
        require(word not in visible, f"画面の文言に分かりにくい語が残っている: {label}")

    require(re.search(r"\bcopy\s*:\s*'", js) is not None, "コピーのアイコン定義がない")
    draft_start = js.find("function ticketDraftPanel")
    draft_end = js.find("function ticketLinkPanel")
    require(draft_start >= 0 and draft_end > draft_start, "提案パネルの範囲を特定できない")
    if draft_start >= 0 and draft_end > draft_start:
        draft_fn = js[draft_start:draft_end]
        require("sb-ticket-proposal-hero" in draft_fn, "提案パネルの見出しにアイコン枠がない")
        require("sb-ticket-proposal-source-icon" in draft_fn, "元メールのカードにアイコンがない")
        require("destination + ' の新規作成画面を開く', 'is-primary', 'external'" in draft_fn,
                "外部画面を開く主操作に登録先かアイコンがない")
        require("drawerAction('コピー', 'sb-ticket-copy-btn', 'copy'" in draft_fn, "コピーにアイコンがない")
        require("sb-ticket-copy-btn" in draft_fn, "コピーの部品クラスがない")
        require("aria-label" in draft_fn and "をコピー" in draft_fn, "コピーに読み上げ名がない")

    proposal = block(css, ".sb-ticket-proposal")
    require(proposal is not None and "border:" in proposal and "padding:" in proposal,
            "提案の節がカードになっていない")
    mark = block(css, ".sb-ticket-proposal-mark")
    require(mark is not None and "inline-size:" in mark and "color:" in mark,
            "提案の見出しアイコン枠がない")
    copy_button = block(css, ".sb-ticket-proposal .sb-ticket-copy-btn")
    require(copy_button is not None and "min-inline-size: var(--sb-hit)" in copy_button,
            "コピーの操作が44pxに足りない")
    primary = block(css, ".sb-ticket-drawer .sb-btn.is-primary")
    require(primary is not None and "background: var(--sb-cyan)" in primary,
            "主操作が塗りのボタンでない")
    require(
        re.search(r"\.sb-ticket-proposal-hero\s+h3\s*\{[^}]*font-size:\s*var\(--sb-fs-lg\)", css, re.S) is not None,
        "提案の見出しが他の見出しと揃っていない",
    )

    if errors:
        for error in errors:
            print(f"ERROR {error}")
        print(f"checked {CSS.name}, {JS.name}, {WORK_JS.name}, {WORK_CSS.name}, {SAMPLE.name}, {MOTION.name}, {DRAWER.name}, {PREVIEW_CSS.name}: {len(errors)} error(s)")
        return 1
    print(f"OK: design system ({CSS.name}, {JS.name}, {WORK_JS.name}, {WORK_CSS.name}, {SAMPLE.name}, {MOTION.name}, {DRAWER.name}, {PREVIEW_CSS.name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
