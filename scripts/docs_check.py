#!/usr/bin/env python3
"""Documentation checks for SituationBoard.

No third-party dependencies. Python 3.11+.

Errors make the script exit 1. Warnings do not.
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

STATUS_VALUES = {"draft", "active", "superseded", "archived", "accepted"}
TYPE_VALUES = {
    "overview",
    "architecture",
    "reference",
    "guide",
    "decision",
    "research",
    "plan",
    "retrospective",
    "release",
}
REQUIRED_KEYS = (
    "status",
    "type",
    "owner",
    "updated",
    "applies_to",
    "supersedes",
    "superseded_by",
)
LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)>\s]+)>?(?:\s+\"[^\"]*\")?\s*\)")
H1_RE = re.compile(r"^#\s+(.+?)\s*$")
ADR_FILE_RE = re.compile(r"^(\d{4})-[a-z0-9][a-z0-9-]*\.md$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, path: Path, message: str) -> None:
        self.errors.append(f"{display(path)}: {message}")

    def warn(self, path: Path, message: str) -> None:
        self.warnings.append(f"{display(path)}: {message}")


def display(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def markdown_files() -> list[Path]:
    files = [ROOT / "README.md"]
    if DOCS.exists():
        files.extend(sorted(DOCS.rglob("*.md")))
    return [p for p in files if p.is_file()]


def is_archived(path: Path) -> bool:
    try:
        path.relative_to(DOCS / "archive")
        return True
    except ValueError:
        return False


def parse_front_matter(path: Path) -> tuple[dict[str, object], list[str]]:
    """Return a small YAML subset and the body lines.

    This intentionally supports only the key/value forms used by the docs:
    scalars, null, and empty inline lists.
    """
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, lines
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, lines
    meta: dict[str, object] = {}
    for raw in lines[1:end]:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if ":" not in raw:
            continue
        key, value = raw.split(":", 1)
        key = key.strip()
        value = value.strip()
        if value in ("", "null", "~"):
            meta[key] = None
        elif value == "[]":
            meta[key] = []
        elif value.startswith("[") and value.endswith("]"):
            meta[key] = [v.strip().strip("'\"") for v in value[1:-1].split(",") if v.strip()]
        else:
            meta[key] = value.strip("'\"")
    return meta, lines[end + 1 :]


def outside_fences(lines: list[str]):
    in_fence = False
    for number, line in enumerate(lines, start=1):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield number, line


def first_h1(body: list[str]) -> str | None:
    for _, line in outside_fences(body):
        match = H1_RE.match(line)
        if match:
            return match.group(1).strip()
    return None


def links_in(path: Path, body: list[str]) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for number, line in outside_fences(body):
        # Ignore links written inside inline code spans.
        cleaned = re.sub(r"`[^`]*`", "", line)
        for target in LINK_RE.findall(cleaned):
            found.append((number, target))
    return found


def resolve_link(source: Path, target: str) -> Path | None:
    target = target.strip()
    if not target or target.startswith("#"):
        return None
    lowered = target.lower()
    if lowered.startswith(("http://", "https://", "mailto:", "tel:", "data:", "//")):
        return None
    target = target.split("#", 1)[0].split("?", 1)[0]
    if not target:
        return None
    target = unquote(target)
    if target.startswith("/"):
        return (ROOT / target.lstrip("/")).resolve()
    return (source.parent / target).resolve()


def check_front_matter(path: Path, meta: dict[str, object], body: list[str], report: Report) -> None:
    # The repository root README is the public entry point and has no front matter.
    if path == ROOT / "README.md":
        return
    archived = is_archived(path)
    if archived:
        if meta.get("status") != "archived":
            report.error(path, "archive の文書は status: archived が必要です")
        return
    if not meta:
        report.error(path, "front matter がありません")
        return
    missing = [key for key in REQUIRED_KEYS if key not in meta]
    if missing:
        report.error(path, f"front matter の必須キーがありません: {', '.join(missing)}")
        return

    status = str(meta.get("status"))
    if status not in STATUS_VALUES:
        report.error(path, f"status が許可値にありません: {status}")
    doc_type = str(meta.get("type"))
    if doc_type not in TYPE_VALUES:
        report.error(path, f"type が許可値にありません: {doc_type}")

    updated = meta.get("updated")
    try:
        updated_date = date.fromisoformat(str(updated))
    except ValueError:
        report.error(path, f"updated が YYYY-MM-DD ではありません: {updated}")
        updated_date = None

    if status in {"active", "accepted", "draft"} and updated_date is not None:
        age = (date.today() - updated_date).days
        if age > 180:
            report.warn(path, f"updated が {age} 日前です。内容を確認してください")
    if status in {"active", "accepted", "draft"}:
        line_count = len(path.read_text(encoding="utf-8").splitlines())
        if line_count > 400:
            report.warn(path, f"{line_count} 行あります。分割を検討してください")

    if not first_h1(body):
        report.error(path, "H1 タイトルがありません")


def main() -> int:
    report = Report()
    files = markdown_files()
    h1_titles: dict[str, list[Path]] = defaultdict(list)
    link_cache: dict[Path, set[Path]] = {}

    for path in files:
        meta, body = parse_front_matter(path)
        check_front_matter(path, meta, body, report)

        title = first_h1(body)
        if title:
            h1_titles[title].append(path)

        resolved: set[Path] = set()
        for number, target in links_in(path, body):
            resolved_path = resolve_link(path, target)
            if resolved_path is None:
                continue
            if not resolved_path.exists():
                report.error(path, f"{number} 行目のリンク先がありません: {target}")
                continue
            resolved.add(resolved_path)
        link_cache[path] = resolved

    for title, paths in sorted(h1_titles.items()):
        if len(paths) > 1:
            names = ", ".join(display(p) for p in paths)
            report.error(paths[0], f"H1 タイトルが重複しています: {title} ({names})")

    # ADR file names and numbers.
    decisions_dir = DOCS / "decisions"
    if decisions_dir.exists():
        numbers: dict[str, Path] = {}
        for path in sorted(decisions_dir.glob("*.md")):
            if path.name == "README.md":
                continue
            match = ADR_FILE_RE.match(path.name)
            if not match:
                report.error(path, "ADR のファイル名は NNNN-slug.md にしてください")
                continue
            number = match.group(1)
            if number in numbers:
                report.error(path, f"ADR 番号が重複しています: {number} ({display(numbers[number])})")
            numbers[number] = path

    # docs/README.md must link every active document that is published.
    # 公開しない文書は config/public-scope.json の exclude に合わせて除外する。
    private_prefixes = (
        "docs/decisions/",
        "docs/plans/",
        "docs/retrospectives/",
        "docs/research/",
        "docs/archive/",
    )
    private_docs = {
        "docs/guides/oss-preflight.md",
        "docs/guides/public-repo-setup.md",
        "docs/reference/ownership.md",
    }
    docs_readme = DOCS / "README.md"
    if docs_readme.exists():
        linked = link_cache.get(docs_readme, set())
        for path in files:
            if path == docs_readme or is_archived(path) or path == ROOT / "README.md":
                continue
            rel = path.relative_to(ROOT).as_posix()
            if rel.startswith(private_prefixes) or rel in private_docs:
                continue
            if path.resolve() not in linked:
                report.error(docs_readme, f"アクティブ文書へのリンクがありません: {display(path)}")
    else:
        report.error(DOCS, "docs/README.md がありません")

    for message in report.errors:
        print(f"ERROR {message}")
    for message in report.warnings:
        print(f"WARN  {message}")
    print(
        f"\nchecked {len(files)} markdown files: "
        f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)"
    )
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
