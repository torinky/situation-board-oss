#!/usr/bin/env python3
"""振り返りの様式を機械で検査する。ファイルは書き換えない。

既定では、`docs/retrospectives/` の最新のファイルを検査する。
最新は front matter の `updated` と `covers_commit` の日時で決める。ファイル名の並び順は使わない。
`--path` で1ファイルを指定できる。
`--names` を付けると、全ファイルの名前を検査する。
`--require-covers` を付けると、`covers_commit` が HEAD を覆い、
未コミットのコード変更がないことも検査する。パッケージ前の門で使う。
"""

from __future__ import annotations

import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETRO_DIR = ROOT / "docs" / "retrospectives"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-([a-z0-9]+(?:[.-][a-z0-9]+)*)\.md$")
SECTIONS = (
    ("1", "事実"),
    ("2", "5問の回答"),
    ("3", "良かったこと"),
    ("4", "手戻り・混乱"),
    ("5", "上書きされた指示"),
    ("6", "AI エージェントの摩擦"),
    ("7", "学びの分類と行き先"),
    ("8", "次の行動"),
    ("9", "未了・申し送り"),
)
CLASSES = {"local", "reusable", "retire"}
PLACEHOLDER_RE = re.compile(r"<[^>\n]{2,}>|YYYY-MM-DD")


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def front_matter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    data: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line and not line.startswith((" ", "\t", "#")):
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip().strip('"')
    return data


def body(text: str) -> str:
    if not text.startswith("---"):
        return text
    parts = text.split("---", 2)
    return parts[2] if len(parts) >= 3 else text


def section(lines: list[str], number: str) -> list[str]:
    start = re.compile(rf"^##\s+{re.escape(number)}\.\s+")
    found = False
    out: list[str] = []
    for line in lines:
        if start.match(line):
            found = True
            continue
        if found and re.match(r"^##\s+\d+\.\s+", line):
            break
        if found:
            out.append(line)
    return out


def rows(lines: list[str], first: str | None = None) -> list[list[str]]:
    out: list[list[str]] = []
    skipped_header = False
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if not cells:
            continue
        if first is not None and not skipped_header and cells[0] == first:
            skipped_header = True
            continue
        if all(set(cell) <= set("-: ") for cell in cells):
            continue
        out.append(cells)
    return out


def git(root: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    output = proc.stdout if proc.stdout else proc.stderr
    return proc.returncode, output.rstrip("\n")


def changed_after(root: Path, commit: str, target: str) -> list[str]:
    code, output = git(root, "diff", "--name-only", f"{commit}..{target}")
    return output.splitlines() if code == 0 and output else []


def dirty_paths(root: Path) -> list[str]:
    code, output = git(root, "status", "--porcelain")
    if code != 0 or not output:
        return []
    paths: list[str] = []
    for line in output.splitlines():
        value = line[3:].strip()
        if " -> " in value:
            value = value.split(" -> ", 1)[1]
        paths.append(value.strip('"'))
    return paths


def check_name(path: Path) -> list[str]:
    """ファイル名と front matter の日付だけを検査する。"""
    match = NAME_RE.match(path.name)
    if match is None:
        return [f"ファイル名が YYYY-MM-DD-<topic>.md ではない: {path.name}"]
    date_text, topic = match.groups()
    errors: list[str] = []
    try:
        datetime.date.fromisoformat(date_text)
    except ValueError:
        errors.append(f"ファイル名の日付が実在しない: {path.name}")
    if re.search(r"z{2,}", topic):
        errors.append("ファイル名の topic に並び順のための z の連続を使わない")
    updated = front_matter(read(path)).get("updated", "")
    if updated and updated != date_text:
        errors.append("ファイル名の日付と front matter の updated が違う")
    return errors


def check_names(folder: Path) -> tuple[list[str], int]:
    """フォルダ内の全振り返りのファイル名を検査する。"""
    errors: list[str] = []
    count = 0
    for path in sorted(folder.glob("*.md")):
        if path.name == "README.md":
            continue
        count += 1
        errors.extend(f"{path.name}: {error}" for error in check_name(path))
    return errors, count


def check_file(
    path: Path,
    *,
    root: Path = ROOT,
    readme: bool = True,
    require_covers: str | None = None,
) -> list[str]:
    errors: list[str] = check_name(path)
    text = read(path)
    if not text:
        return errors + [f"{path.name}: 読めない"]
    meta = front_matter(text)
    if meta.get("type") != "retrospective":
        errors.append("front matter の type が retrospective ではない")
    if meta.get("status") not in {"active", "draft", "accepted"}:
        errors.append("front matter の status が active/draft/accepted ではない")
    updated = meta.get("updated", "")
    if not DATE_RE.match(updated):
        errors.append("front matter の updated が YYYY-MM-DD ではない")
    if re.match(r"^\d{4}-\d{2}-\d{2}-", path.name) and updated != path.name[:10]:
        errors.append("ファイル名の日付と updated が違う")

    if require_covers:
        covers = meta.get("covers_commit", "")
        if not re.fullmatch(r"[0-9a-f]{7,40}", covers):
            errors.append("front matter の covers_commit がない、または commit の形ではない")
        else:
            code, _ = git(root, "merge-base", "--is-ancestor", covers, require_covers)
            if code != 0:
                errors.append(f"covers_commit {covers} が {require_covers} の祖先ではない")
            else:
                bad = [item for item in changed_after(root, covers, require_covers) if not item.startswith("docs/")]
                if bad:
                    errors.append("covers_commit 以降にコード変更がある: " + ", ".join(bad[:5]))
                dirty = [item for item in dirty_paths(root) if not item.startswith("docs/")]
                if dirty:
                    errors.append("未コミットのコード変更がある: " + ", ".join(dirty[:5]))

    lines = body(text).splitlines()
    for number, title in SECTIONS:
        if not any(re.match(rf"^##\s+{number}\.\s+{re.escape(title)}", line) for line in lines):
            errors.append(f"見出しがない: ## {number}. {title}")
    if errors:
        return errors

    answers = rows(section(lines, "2"), first="#")
    answered = {cell[0] for cell in answers if cell and cell[0].isdigit()}
    if answered != {str(i) for i in range(1, 6)}:
        errors.append("5問の回答が1から5まで揃っていない")

    friction = rows(section(lines, "6"), first="#")
    if len(friction) < 4:
        errors.append("AI エージェントの摩擦が4件未満")

    learnings = rows(section(lines, "7"), first="学び")
    if not learnings:
        errors.append("学びの表がない")
    else:
        classes = {cell[1] for cell in learnings if len(cell) >= 2}
        if not classes & CLASSES:
            errors.append("学びが local/reusable/retire に分かれていない")
        for cell in learnings:
            if len(cell) < 4 or cell[1] not in CLASSES:
                errors.append(f"学びの行が不正: {' | '.join(cell)}")
                continue
            if cell[1] != "reusable":
                continue
            destination = cell[2]
            if not destination or destination == "本文":
                errors.append("reusable の行き先がない")
                continue
            paths = re.findall(r"`([^`]+)`", destination)
            if not paths:
                errors.append(f"reusable の行き先がパスではない: {destination}")
            elif not any((root / item).exists() for item in paths):
                errors.append(f"reusable の行き先が実在しない: {destination}")

    actions = rows(section(lines, "8"), first="行動")
    if len(actions) > 3:
        errors.append(f"次の行動が3件を超えている: {len(actions)}")
    for cell in actions:
        if len(cell) < 4:
            errors.append(f"行動の行が不正: {' | '.join(cell)}")
            continue
        if not cell[1]:
            errors.append(f"行動の完了条件がない: {cell[0]}")
        if not DATE_RE.match(cell[2]) and "期限" not in cell[2]:
            errors.append(f"行動の期限がない: {cell[0]}")

    if PLACEHOLDER_RE.search(body(text)):
        errors.append("未記入のプレースホルダが残っている")

    if readme:
        index = path.parent / "README.md"
        if not index.is_file() or path.name not in read(index):
            errors.append("docs/retrospectives/README.md に記録がない")
    return errors


def commit_time(root: Path, sha: str) -> int:
    if not re.fullmatch(r"[0-9a-f]{7,40}", sha or ""):
        return 0
    code, output = git(root, "show", "-s", "--format=%ct", sha)
    if code != 0:
        return 0
    try:
        return int(output.strip())
    except ValueError:
        return 0


def latest(root: Path = ROOT) -> Path | None:
    folder = root / "docs" / "retrospectives"
    if not folder.is_dir():
        return None
    files = [path for path in folder.glob("*.md") if path.name != "README.md"]

    def order(path: Path) -> tuple[str, int, str]:
        meta = front_matter(read(path))
        return (
            meta.get("updated", ""),
            commit_time(root, meta.get("covers_commit", "")),
            path.name,
        )

    return max(files, key=order) if files else None


def main() -> int:
    parser = argparse.ArgumentParser(description="振り返りの様式を検査する")
    parser.add_argument("--path", type=Path, help="検査するファイル")
    parser.add_argument("--latest", action="store_true", help="最新の振り返りを検査する")
    parser.add_argument("--names", action="store_true", help="全ファイルの名前を検査する")
    parser.add_argument(
        "--require-covers",
        action="store_true",
        help="最新の振り返りが HEAD までの変更を覆っているか検査する",
    )
    args = parser.parse_args()

    errors: list[str] = []
    name_count = 0
    if args.names:
        name_errors, name_count = check_names(RETRO_DIR)
        errors.extend(name_errors)

    needs_path = bool(args.path or args.latest or args.require_covers or not args.names)
    path = args.path or (latest() if needs_path else None)
    if path is None and needs_path:
        if args.require_covers:
            print("ERROR: パッケージ前に振り返りが必要です")
            return 1
        print("OK: retrospective はない")
        return 0
    if path is not None:
        for message in check_file(path, require_covers="HEAD" if args.require_covers else None):
            errors.append(f"{path.name}: {message}")

    if errors:
        for message in errors:
            print(f"ERROR {message}")
        print(f"\nchecked {len(errors)} error(s)")
        return 1
    if path is not None:
        print(f"OK: {path}")
    else:
        print(f"OK: retrospective names ({name_count} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
