#!/usr/bin/env python3
"""Windows でだけ壊れる書き方を、macOS や Linux でも検査する。

製品は Windows でだけ動く。しかし開発は macOS でも行う。
Windows 実機でしか出ない失敗を、差分の時点で見つけるための検査である。
詳細は docs/reference/windows-dev.md を読む。

検査するもの:
- .cmd が CRLF、ASCII、BOM なしであること
- .ps1 が UTF-8 BOM 付きであること
- ソースが ZoneInfo、shell=True、環境変数の書き込み、実パスを使っていないこと
- 実行時のコードが pip を呼んでいないこと
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {
    ".git",
    ".venv",
    "__pycache__",
    "backups",
    "build",
    "data",
    "dist",
    "logs",
    "node_modules",
    "releases",
    "site",
    "update",
}

TEXT_RULES = (
    (
        re.compile(r"ZoneInfo\(|from zoneinfo|import zoneinfo"),
        "IANA の tzdata は Windows にない。ローカル時刻と固定のオフセットを使う。",
    ),
    (
        re.compile(r"shell\s*=\s*True"),
        "シェル経由の実行は配布先で動かない。引数の配列で渡す。",
    ),
    (
        re.compile(r"SetEnvironmentVariable|setx\s"),
        "ユーザー環境変数とマシン環境変数を書かない。プロセス内の set だけにする。",
    ),
    (
        re.compile(r"C:\\\\Users\\\\|/Users/"),
        "実パスを書かない。会社固有の値も同じ扱いにする。",
    ),
)
PIP_RULE = re.compile(r"pip\s+install")


def iter_files(suffixes: tuple[str, ...]) -> list[Path]:
    found: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path == Path(__file__).resolve():
            continue
        if path.suffix.lower() in suffixes:
            found.append(path)
    return sorted(found)


def check_cmd(path: Path) -> list[str]:
    data = path.read_bytes()
    problems: list[str] = []
    if data.startswith(b"\xef\xbb\xbf"):
        problems.append("BOM がある")
    if any(byte > 127 for byte in data):
        problems.append("非 ASCII がある")
    if b"\r\n" not in data:
        problems.append("CRLF が無い")
    elif re.search(rb"(?<!\r)\n", data):
        problems.append("CRLF でない改行がある")
    return problems


def check_ps1(path: Path) -> list[str]:
    data = path.read_bytes()
    if not data.startswith(b"\xef\xbb\xbf"):
        return ["UTF-8 BOM が無い"]
    return []


def check_text(path: Path, *, runtime: bool) -> list[str]:
    problems: list[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return ["UTF-8 として読めない"]
    for number, line in enumerate(text.splitlines(), start=1):
        for pattern, message in TEXT_RULES:
            if pattern.search(line):
                problems.append(f"{number} 行目: {message}")
        if runtime and PIP_RULE.search(line):
            problems.append(f"{number} 行目: 実行時に pip を呼ばない。依存は同梱する。")
    return problems


def main() -> int:
    problems: list[str] = []
    checked = 0

    for path in iter_files((".cmd",)):
        checked += 1
        rel = path.relative_to(ROOT).as_posix()
        problems.extend(f"{rel}: {item}" for item in check_cmd(path))

    for path in iter_files((".ps1",)):
        checked += 1
        rel = path.relative_to(ROOT).as_posix()
        problems.extend(f"{rel}: {item}" for item in check_ps1(path))

    runtime_roots = (ROOT / "src", ROOT / "packaging")
    for path in iter_files((".py",)):
        checked += 1
        runtime = any(path.is_relative_to(root) for root in runtime_roots)
        rel = path.relative_to(ROOT).as_posix()
        problems.extend(f"{rel}: {item}" for item in check_text(path, runtime=runtime))

    if problems:
        for item in problems:
            print(f"NG: {item}")
        print(f"checked {checked} files: {len(problems)} problem(s)")
        return 1
    print(f"OK: checked {checked} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
