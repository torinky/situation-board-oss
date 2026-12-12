#!/usr/bin/env python3
"""日本語 UI テキストの機械検査。

外部の規則を、このリポジトリで使える小さな検査に写したものである。

- SmartHR Design System の UI テキスト（ボタンは動詞、説明は敬体、エラーは事象・原因・対処）
- YakuCheck の JA101〜JA107（短い UI 語、文体の混在、全角半角、ボタン、トースト、エラー）
- textlint-rule-preset-ja-technical-writing（冗長表現、二重否定、感嘆符、長文）

Node やネットワークを使わない。配布先でも同じ検査を実行できる。
対象は画面の文字だけで、AI プロンプト、ログ、API の内部エラー、文書は対象外とする。

実行: python3 scripts/check_ui_text.py
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TARGET_GLOBS = (
    "src/situation_board/web/*.js",
    "src/situation_board/web/*.html",
    "mock/*.js",
    "mock/*.html",
)
EXCLUDE_NAMES = {"data.sample.js"}
PROMPT_MARKERS = (
    "TASK:",
    "## 分類",
    "## 出力",
    "JSON だけを返す",
    "入力にない事実",
)
UI_TEXT_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fffＡ-Ｚａ-ｚ０-９ｦ-ﾟ]")
SKIP_RE = re.compile(
    r"https?://|/api/|\.(?:json|js|css|html)\b|var\(|data-|class=|<[a-z]",
    re.IGNORECASE,
)

# code, pattern, message, severity
RULES: tuple[tuple[str, re.Pattern[str], str, str], ...] = (
    (
        "UI001",
        re.compile(r"[Ａ-Ｚａ-ｚ０-９]"),
        "英数字は半角にする",
        "error",
    ),
    (
        "UI002",
        re.compile(r"[ｦ-ﾟ]"),
        "カタカナは全角にする",
        "error",
    ),
    (
        "UI003",
        re.compile(r"[!！]"),
        "感嘆符を使わない",
        "error",
    ),
    (
        "UI004",
        re.compile(
            r"することができ|することが可能|を行う|を実行|を実施|"
            r"を利用して|を活用|に基づいて|を元に|の際|"
            r"させていただ|いたします|のほど|となります|となっています|"
            r"が可能です"
        ),
        "冗長な言い方を動詞にする",
        "error",
    ),
    (
        "UI005",
        re.compile(r"エラーが発生|問題が発生|失敗しました|正常に完了"),
        "何が起きたかと次の行動を書く",
        "error",
    ),
    (
        "UI006",
        re.compile(r"(?:保存|更新|完了|送信|削除|追加)済み"),
        "「〜しました」にする",
        "error",
    ),
    (
        "UI007",
        re.compile(r"下さい|出来る|出来ません|全て|更に|但し|頂く|致します|御座います|宜しく"),
        "ひらがなか常用漢字に揃える",
        "error",
    ),
    (
        "UI008",
        re.compile(r"あなた|私たち|をクリック|をタップ"),
        "利用者を主語にしない。操作は「開く」「選ぶ」と書く",
        "error",
    ),
    (
        "UI009",
        re.compile(r"ないことはない|ないわけではない|ないとは限らない|できないことはない|なくはない"),
        "二重否定を避ける",
        "error",
    ),
    (
        "UI010",
        re.compile(r"\u3000"),
        "全角空白を使わない",
        "warning",
    ),
    (
        "UI013",
        re.compile(r"版"),
        "アプリの版は「バージョン」と書く",
        "error",
    ),
)

RAW_ERROR_RE = re.compile(
    r"['\"](?:保存できません|設定を読み込めません|読み込めません)[^'\"]*:\s*['\"]\s*\+"
)
RAW_ERROR_CODE_RE = re.compile(
    r"(?:settingsError\s*=\s*|settingsFail\(\s*)['\"]"
    r"(?:unknown|network|timeout|PermissionError|FileNotFoundError|OSError|"
    r"IOError|TimeoutError|ConnectionError)['\"]"
)
BUTTON_RE = re.compile(r"el\(\s*['\"]button['\"]\s*,(?P<body>[^\n]*)")
STRING_RE = re.compile(r"(['\"])(.*?)\1")
BUTTON_PERIOD = "。"
BUTTON_NG = {"はい", "いいえ", "OK", "ok", "ＯＫ"}


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    rule: str
    message: str
    text: str
    severity: str


def short(text: str, limit: int = 72) -> str:
    value = " ".join(text.split())
    return value if len(value) <= limit else value[: limit - 1] + "…"


def is_ui_text(text: str) -> bool:
    """画面に出る日本語だけを対象にする。"""
    if not UI_TEXT_RE.search(text):
        return False
    if len(text) > 320 or text.count("\n") > 3:
        return False
    if any(marker in text for marker in PROMPT_MARKERS):
        return False
    if "${" in text or SKIP_RE.search(text):
        return False
    return True


def check_string(text: str, path: str = "", line: int = 1) -> list[Finding]:
    """1つの文字列に規則を当てる。"""
    if not is_ui_text(text):
        return []
    found: list[Finding] = []
    for code, pattern, message, severity in RULES:
        if pattern.search(text):
            found.append(Finding(path, line, code, message, text, severity))
    if text.count("してください") > 2:
        found.append(
            Finding(
                path,
                line,
                "UI011",
                "「してください」を重ねない",
                text,
                "error",
            )
        )
    if len(text) > 140 and "。" in text:
        found.append(
            Finding(
                path,
                line,
                "UI012",
                "一文を短くする",
                text,
                "warning",
            )
        )
    return found


def _js_strings(text: str) -> list[tuple[int, str]]:
    """JS の文字列リテラルを、コメントを除いて取り出す。"""
    found: list[tuple[int, str]] = []
    index = 0
    line = 1
    length = len(text)
    while index < length:
        char = text[index]
        if char == "/" and index + 1 < length and text[index + 1] == "/":
            end = text.find("\n", index)
            if end < 0:
                break
            index = end
            continue
        if char == "/" and index + 1 < length and text[index + 1] == "*":
            end = text.find("*/", index + 2)
            if end < 0:
                break
            line += text.count("\n", index, end)
            index = end + 2
            continue
        if char in "'\"`":
            quote = char
            start_line = line
            index += 1
            buffer: list[str] = []
            while index < length:
                value = text[index]
                if value == "\\" and index + 1 < length:
                    buffer.append(value)
                    buffer.append(text[index + 1])
                    if text[index + 1] == "\n":
                        line += 1
                    index += 2
                    continue
                if value == quote:
                    index += 1
                    break
                if value == "\n":
                    line += 1
                buffer.append(value)
                index += 1
            found.append((start_line, "".join(buffer)))
            continue
        if char == "\n":
            line += 1
        index += 1
    return found


class _HtmlText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[tuple[int, str]] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self._skip += 1
        for name, value in attrs:
            if name in {"aria-label", "title", "placeholder", "alt"} and value:
                self.items.append((self.getpos()[0], value))

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        value = " ".join(data.split())
        if value:
            self.items.append((self.getpos()[0], value))


def _html_strings(text: str) -> list[tuple[int, str]]:
    parser = _HtmlText()
    parser.feed(text)
    parser.close()
    return parser.items


def _button_labels(text: str) -> list[tuple[int, str]]:
    labels: list[tuple[int, str]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        match = BUTTON_RE.search(line)
        if not match:
            continue
        values = [value for _, value in STRING_RE.findall(match.group("body"))]
        labels_in_line = [value for value in values if is_ui_text(value)]
        if labels_in_line:
            labels.append((line_no, labels_in_line[-1]))
    return labels


def check_buttons(text: str, path: str = "") -> list[Finding]:
    found: list[Finding] = []
    for line, label in _button_labels(text):
        if label.endswith(BUTTON_PERIOD):
            found.append(
                Finding(path, line, "UI020", "ボタンに句点を付けない", label, "error")
            )
        if label in BUTTON_NG:
            found.append(
                Finding(
                    path,
                    line,
                    "UI021",
                    "「はい」「いいえ」ではなく動詞のラベルにする",
                    label,
                    "error",
                )
            )
        if len(label) <= 12 and label.endswith("する"):
            found.append(
                Finding(
                    path,
                    line,
                    "UI022",
                    "サ変名詞の「する」を省く",
                    label,
                    "error",
                )
            )
    return found


def check_raw_error_codes(text: str, path: str = "") -> list[Finding]:
    """エラーコードをそのまま連結して画面に出していないかを見る。"""
    found: list[Finding] = []
    lines = text.splitlines()
    for line_no, line in enumerate(lines, start=1):
        if _ignored(lines, line_no):
            continue
        if RAW_ERROR_RE.search(line) or RAW_ERROR_CODE_RE.search(line):
            found.append(
                Finding(
                    path,
                    line_no,
                    "UI030",
                    "エラーコードをそのまま画面に出さず、日本語の文に対応付ける",
                    line.strip(),
                    "error",
                )
            )
    return found


def _ignored(lines: list[str], line: int) -> bool:
    first = max(1, line - 1)
    last = min(len(lines), line + 1)
    for number in range(first, last + 1):
        if "ui-text: ignore" in lines[number - 1]:
            return True
    return False


def check_repository(root: Path = ROOT) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    checked = 0
    for pattern in TARGET_GLOBS:
        for path in sorted(root.glob(pattern)):
            if not path.is_file() or path.name in EXCLUDE_NAMES:
                continue
            text = path.read_text(encoding="utf-8")
            lines = text.splitlines()
            relative = path.relative_to(root).as_posix()
            if path.suffix == ".html":
                strings = _html_strings(text)
            else:
                strings = _js_strings(text)
            for line, value in strings:
                if _ignored(lines, line) or not is_ui_text(value):
                    continue
                checked += 1
                findings.extend(check_string(value, relative, line))
            if path.suffix == ".js":
                findings.extend(check_buttons(text, relative))
                findings.extend(check_raw_error_codes(text, relative))
    return findings, checked


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="日本語 UI テキストを検査する")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--strict", action="store_true", help="警告も失敗にする")
    args = parser.parse_args(argv)
    findings, checked = check_repository(args.root.resolve())
    errors = [item for item in findings if item.severity == "error"]
    warnings = [item for item in findings if item.severity != "error"]
    for item in errors:
        print(f"NG: {item.path}:{item.line} [{item.rule}] {item.message}: {short(item.text)}")
    for item in warnings:
        print(f"WARN: {item.path}:{item.line} [{item.rule}] {item.message}: {short(item.text)}")
    if errors or (args.strict and warnings):
        print(
            f"NG: UI text checks ({len(errors)} errors, {len(warnings)} warnings, {checked} strings)"
        )
        return 1
    print(f"OK: UI text checks ({checked} strings, {len(warnings)} warnings)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
