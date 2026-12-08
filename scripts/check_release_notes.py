"""リリースノートの版と用語を検査する。

対象は `docs/releases/v<版>.md`。機械で見るのは次の4点。

- ファイル名と front matter の `version` が同じ
- 版が `CHANGELOG.md` に出ている
- 決めた用語に反する語を使っていない
- 先頭に BOM を付けていない

`--body` を付けると、front matter と先頭の見出し（`# <版>`）を除いた本文を出す。
見出しは Release のタイトルと重なるため、本文には入れない。
`--output` を付けると、その本文を UTF-8（BOM なし）で書き出す。
`gh release create --notes-file` に渡す本文は、この書き出しを使う。
シェルのリダイレクトは使わない。Windows PowerShell 5.1 は UTF-16 で書き、本文が壊れる。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELEASES = ROOT / "docs" / "releases"
CHANGELOG = ROOT / "CHANGELOG.md"

FILE_RE = re.compile(r"^v(\d+\.\d+\.\d+)\.md$")
KEY_RE = re.compile(r"^([a-z_]+):\s*(.*)$")

# 用語は1つに決める。増やすときは、置き換え先も書く。
BANNED_TERMS = {
    "状況盤": "「状況把握ダッシュボード」と書く",
}


def split_front_matter(text: str) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for index in range(1, len(lines)):
        if lines[index].strip() != "---":
            continue
        meta: dict[str, str] = {}
        for line in lines[1:index]:
            match = KEY_RE.match(line)
            if match:
                meta[match.group(1)] = match.group(2).strip().strip('"')
        return meta, "\n".join(lines[index + 1 :]).lstrip("\n")
    return {}, text


def check_file(path: Path, changelog: str) -> list[str]:
    errors: list[str] = []
    name = path.name
    match = FILE_RE.match(name)
    if not match:
        return [f"{name}: ファイル名は v<版>.md にする"]
    version = match.group(1)

    text = path.read_text(encoding="utf-8")
    if text.startswith("\ufeff"):
        errors.append(f"{name}: 先頭の BOM を外す")

    meta, body = split_front_matter(text)
    if not meta:
        errors.append(f"{name}: front matter がない")
    if meta.get("type") != "release":
        errors.append(f"{name}: type は release にする")
    if meta.get("version") != version:
        errors.append(f"{name}: version がファイル名と違う（{meta.get('version') or 'なし'}）")

    heading = next((line for line in body.splitlines() if line.startswith("# ")), "")
    if heading.strip() != f"# {version}":
        errors.append(f"{name}: 見出しは # {version} にする")

    if version not in changelog:
        errors.append(f"{name}: CHANGELOG.md に {version} が出ていない")

    for term, advice in BANNED_TERMS.items():
        if term in body:
            errors.append(f"{name}: 「{term}」は使わない。{advice}")

    if not body.strip():
        errors.append(f"{name}: 本文が空")
    return errors


def check_repository(root: Path = ROOT) -> list[str]:
    releases = root / "docs" / "releases"
    changelog_path = root / "CHANGELOG.md"
    changelog = changelog_path.read_text(encoding="utf-8") if changelog_path.exists() else ""
    errors: list[str] = []
    files = sorted(releases.glob("v*.md")) if releases.exists() else []
    if not files:
        errors.append("docs/releases/v<版>.md がない")
    for path in files:
        errors.extend(check_file(path, changelog))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="リリースノートの版と用語を検査する")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--body",
        type=Path,
        default=None,
        help="front matter を除いた本文を出す。Release の notes-file 用",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="--body の出力を UTF-8（BOM なし）で書く",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()

    if args.body is not None:
        path = args.body if args.body.is_absolute() else root / args.body
        changelog_path = root / "CHANGELOG.md"
        changelog = changelog_path.read_text(encoding="utf-8") if changelog_path.exists() else ""
        errors = check_file(path, changelog)
        if errors:
            for error in errors:
                print(f"NG: {error}", file=sys.stderr)
            return 1
        _, body = split_front_matter(path.read_text(encoding="utf-8"))
        lines = body.splitlines()
        if lines and lines[0].startswith("# "):
            lines = lines[1:]
            while lines and not lines[0].strip():
                lines = lines[1:]
        text = "\n".join(lines).rstrip() + "\n"
        if args.output is not None:
            args.output.write_text(text, encoding="utf-8", newline="\n")
            print(f"OK: 本文を書き出した: {args.output}", file=sys.stderr)
        else:
            print(text)
        return 0

    errors = check_repository(root)
    for error in errors:
        print(f"NG: {error}")
    if errors:
        print(f"NG: リリースノート検査（{len(errors)} 件）")
        return 1
    print("OK: リリースノート検査")
    return 0


if __name__ == "__main__":
    sys.exit(main())
