#!/usr/bin/env python3
"""振り返りの事実を集める。ファイルは書き換えない。

使い方:
    python3 scripts/retro_evidence.py
    python3 scripts/retro_evidence.py --since 3872c08
    python3 scripts/retro_evidence.py --since HEAD~5

出力は Markdown。実パス、件名、本文、宛先は出さない。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def source_version() -> str | None:
    text = read(ROOT / "src" / "situation_board" / "__init__.py")
    match = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    return match.group(1) if match else None


def project_version() -> str | None:
    text = read(ROOT / "pyproject.toml")
    section = ""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped
            continue
        if section != "[project]":
            continue
        match = re.match(r'version\s*=\s*"([^"]+)"', stripped)
        if match:
            return match.group(1)
    return None


def current_schema() -> int | None:
    text = read(ROOT / "docs" / "reference" / "view-schema.md")
    match = re.search(r"schema_version\s+(\d+)", text)
    return int(match.group(1)) if match else None


def schema_mentions() -> list[str]:
    current = current_schema()
    paths = [
        ROOT / "docs" / "architecture.md",
        ROOT / "docs" / "README.md",
        ROOT / "docs" / "overview.md",
        ROOT / "docs" / "workflow.md",
        *sorted((ROOT / "docs" / "reference").glob("*.md")),
    ]
    found: list[str] = []
    pattern = re.compile(r"schema_version\s+(\d+)")
    for path in paths:
        if not path.is_file():
            continue
        for number, line in enumerate(read(path).splitlines(), start=1):
            if "旧案" in line or "data.json" in line:
                continue
            for match in pattern.finditer(line):
                value = int(match.group(1))
                if current is None or value != current:
                    rel = path.relative_to(ROOT).as_posix()
                    found.append(f"{rel}:{number}: schema_version {value}")
    return found


def git(*args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def valid_revision(ref: str) -> bool:
    return bool(git("rev-parse", "--verify", "--quiet", ref))


def main() -> int:
    parser = argparse.ArgumentParser(description="振り返りの事実を Markdown で出す")
    parser.add_argument("--since", help="開始点。省略時は直近10コミット")
    args = parser.parse_args()

    since = args.since
    if since and not valid_revision(since):
        print(f"開始点が見つからない: {since}", file=sys.stderr)
        return 2

    log_args = ["log", "--oneline", f"{since}..HEAD"] if since else ["log", "--oneline", "-10"]
    diff_args = (
        ["diff", "--stat", f"{since}..HEAD"]
        if since
        else ["show", "--stat", "--oneline", "HEAD"]
    )

    print("# 振り返りの証拠")
    print()
    print(f"- 生成: {datetime.now().astimezone().replace(microsecond=0).isoformat()}")
    print(f"- ブランチ: {git('branch', '--show-current') or '不明'}")
    print(f"- HEAD: {git('rev-parse', '--short', 'HEAD') or '不明'}")
    print()

    print("## コミット")
    print()
    commits = git(*log_args)
    print(commits if commits else "なし")
    print()

    print("## 変更量")
    print()
    diff = git(*diff_args)
    print(diff if diff else "なし")
    print()

    print("## 作業ツリー")
    print()
    status = git("status", "--short")
    print(status if status else "clean")
    print()

    source = source_version()
    project = project_version()
    print("## 版数")
    print()
    print(f"- `src/situation_board/__init__.py`: {source or '不明'}")
    print(f"- `pyproject.toml`: {project or '不明'}")
    print(f"- 一致: {'はい' if source and project and source == project else 'いいえ'}")
    print()

    schema = current_schema()
    mentions = schema_mentions()
    print("## 表示契約")
    print()
    print(f"- 現在の `schema_version`: {schema if schema is not None else '不明'}")
    if mentions:
        print("- 確認する候補:")
        for item in mentions[:30]:
            print(f"  - {item}")
        if len(mentions) > 30:
            print(f"  - ほか {len(mentions) - 30} 件")
    else:
        print("- ずれの候補: なし")
    print()

    print("## 次に確認すること")
    print()
    print("- 失敗した試行と、利用者に直された前提を会話から拾う。")
    print("- 実データ、件名、本文、宛先、実パスを書かない。")
    print("- 学びを local / reusable / retire に分ける。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
