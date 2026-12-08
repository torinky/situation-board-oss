"""公開同期に使うバージョンタグを検査する。

タグは ``v<__version__>`` の形にする。
タグの push で公開リポジトリへ同期する前に、版数とタグのずれを止める。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
VERSION = re.compile(r'^__version__\s*=\s*["\']([^"\']+)["\']', re.MULTILINE)


def read_version(root: Path) -> str:
    path = root / "src" / "situation_board" / "__init__.py"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"版数のファイルを読めない: {path}") from exc
    match = VERSION.search(text)
    if not match:
        raise ValueError("__version__ が見つからない")
    return match.group(1)


def expected_tag(version: str) -> str:
    return f"v{version}"


def check_tag(root: Path, tag: str) -> str:
    version = read_version(root)
    expected = expected_tag(version)
    if tag != expected:
        raise ValueError(f"タグ {tag} が版数 {version} と一致しない。{expected} を使う")
    return version


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="公開同期のバージョンタグを検査する")
    parser.add_argument("--tag", required=True, help="push するタグ。例: v0.1.50")
    parser.add_argument("--root", default=str(DEFAULT_ROOT), help="私有リポジトリのルート")
    args = parser.parse_args(argv)

    try:
        version = check_tag(Path(args.root).resolve(), args.tag)
    except (OSError, ValueError) as exc:
        print(f"NG タグ: {exc}", file=sys.stderr)
        return 2
    print(f"OK タグ {args.tag} / 版数 {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
