#!/usr/bin/env python3
"""コミットメッセージに issue 番号を要求する。

feat / fix / perf / refactor は、subject の `#123`、または body の
`Refs #123` / `Closes #123` / `Fixes #123` のどれかを必要とする。
docs / chore / test / ci / build / style / 型なしは対象外にする。
Merge / Revert / fixup! / squash! / amend! は検査しない。

実行: python3 scripts/check_commit_message.py <commit-msg-file>
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CODE_PREFIXES = {"feat", "fix", "perf", "refactor"}
REF_RE = re.compile(r"(?<![\w/&])#(\d+)\b")
BODY_REF_RE = re.compile(r"(?i)\b(?:refs|closes|fixes)\s*:?\s*#\d+")
SKIP_RE = re.compile(r"^(?:Merge |Revert |fixup!|squash!|amend!)", re.IGNORECASE)


def split_message(text: str) -> tuple[str, str]:
    """subject と body を返す。コメント行は body から除く。"""
    lines = (text or "").splitlines()
    if not lines:
        return "", ""
    subject = lines[0].strip()
    body = "\n".join(line for line in lines[1:] if not line.startswith("#")).strip()
    return subject, body


def is_code_subject(subject: str) -> bool:
    """feat / fix / perf / refactor の Conventional Commit かを返す。"""
    head = subject.split(":", 1)[0].strip().lower()
    if "(" in head:
        head = head.split("(", 1)[0]
    return head.rstrip("!") in CODE_PREFIXES


def check_message(text: str) -> str | None:
    """問題があれば説明を返す。問題がなければ None。"""
    subject, body = split_message(text)
    if not subject:
        return "コミットメッセージが空です。"
    if SKIP_RE.match(subject):
        return None
    if not is_code_subject(subject):
        return None
    if REF_RE.search(subject) or BODY_REF_RE.search(body):
        return None
    return (
        "feat / fix / perf / refactor には issue 番号が必要です。"
        "subject に `(#123)`、または body に `Closes #123` / `Refs #123` を書いてください。"
        "イシューが無ければ先に起票してください。"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="コミットメッセージの issue 参照を検査する")
    parser.add_argument("path", type=Path, help="コミットメッセージのファイル。`-` で標準入力")
    args = parser.parse_args(argv)

    if str(args.path) == "-":
        text = sys.stdin.read()
    else:
        try:
            text = args.path.read_text(encoding="utf-8")
        except OSError as error:
            print(f"コミットメッセージを読めない: {error}", file=sys.stderr)
            return 1

    problem = check_message(text)
    if problem:
        print(problem, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
