#!/usr/bin/env python3
"""issue と実装のずれを点検する。

GitHub の issue と git log を突き合わせ、進捗の反映漏れを一覧にする。
issue の本文やログは保存しない。表示するのは issue 番号、題名、コミットの subject だけ。
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REF_RE = re.compile(r"(?<![\w&])#(\d+)\b")
BOX_RE = re.compile(r"^\s*[-*]\s*\[([ xX])\]", re.MULTILINE)
TEXT_BOX_RE = re.compile(r"^\s*[-*]\s*\[([ xX])\]\s*(.*)$", re.MULTILINE)
CODE_PREFIXES = {"feat", "fix", "perf"}
ISSUE_FIELDS = "number,title,state,milestone,labels,updatedAt,body,comments"
REVIEW_MARKER = "issue-sync:"


@dataclass(frozen=True)
class Commit:
    hash: str
    date: str
    subject: str
    body: str

    @property
    def refs(self) -> set[int]:
        return parse_refs(f"{self.subject}\n{self.body}")


def parse_refs(text: str) -> set[int]:
    """`#123` 形式の issue 番号を取り出す。"""
    return {int(value) for value in REF_RE.findall(text or "")}


def is_code_commit(subject: str) -> bool:
    """feat / fix / perf の Conventional Commit だけをコード変更とみなす。"""
    head = subject.split(":", 1)[0].strip().lower()
    if "(" in head:
        head = head.split("(", 1)[0]
    return head.rstrip("!") in CODE_PREFIXES


def has_acceptance(body: str) -> bool:
    return bool(BOX_RE.search(body or ""))


def is_fully_checked(body: str) -> bool:
    boxes = BOX_RE.findall(body or "")
    return bool(boxes) and all(box.strip().lower() == "x" for box in boxes)


def checkbox_counts(body: str) -> tuple[int, int]:
    """(チェック済み, 全体) を返す。"""
    boxes = TEXT_BOX_RE.findall(body or "")
    return sum(1 for checked, _ in boxes if checked.strip().lower() == "x"), len(boxes)


def _comment_date(comment: dict) -> date | None:
    value = comment.get("createdAt")
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
    except ValueError:
        return None


def last_review_date(issue: dict) -> date | None:
    """issue-sync マーカーを含む最後のコメントの日付。"""
    dates = [
        value
        for comment in issue.get("comments") or []
        if isinstance(comment, dict) and REVIEW_MARKER in str(comment.get("body") or "")
        for value in [_comment_date(comment)]
        if value is not None
    ]
    return max(dates) if dates else None


def _label_names(issue: dict) -> list[str]:
    names: list[str] = []
    for label in issue.get("labels") or []:
        if isinstance(label, str):
            names.append(label)
        else:
            names.append(str(label.get("name", "")))
    return [name for name in names if name]


def _milestone(issue: dict) -> str:
    value = issue.get("milestone")
    if isinstance(value, dict):
        return str(value.get("title", ""))
    return str(value or "")


def _updated_date(issue: dict) -> date | None:
    value = issue.get("updatedAt")
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
    except ValueError:
        return None


def parse_git_log(raw: str) -> list[Commit]:
    commits: list[Commit] = []
    for record in raw.split("\x1e"):
        record = record.strip("\r\n ")
        if not record:
            continue
        parts = record.split("\x1f")
        if len(parts) < 4:
            continue
        commit_hash, commit_date, subject = parts[0], parts[1], parts[2]
        body = "\x1f".join(parts[3:])
        commits.append(Commit(commit_hash, commit_date, subject, body))
    return commits


def audit(
    issues: list[dict],
    commits: list[Commit],
    today: date,
    stale_days: int = 30,
    review_days: int = 30,
    *,
    recent_commits: list[Commit] | None = None,
    unpushed_commits: list[Commit] | None = None,
    ref: str = "HEAD",
    ahead: int = 0,
    behind: int = 0,
) -> dict:
    """issue とコミットを分類する。件数だけでなく、対象の番号も返す。

    ``commits`` は正本の ref にある全履歴、``recent_commits`` は
    参照のないコード変更を探す直近の履歴、``unpushed_commits`` は
    正本より先にあるコミットにする。未 push のコミットは進捗の証拠に数えない。
    """
    open_issues = [
        issue for issue in issues if str(issue.get("state", "OPEN")).upper() == "OPEN"
    ]
    open_numbers = {int(issue["number"]) for issue in open_issues}
    recent = commits if recent_commits is None else recent_commits
    unpushed = unpushed_commits or []

    no_milestone: list[int] = []
    no_area: list[int] = []
    no_acceptance: list[int] = []
    fully_checked: list[int] = []
    all_unchecked: list[int] = []
    unreviewed: list[int] = []
    checkboxes: list[dict] = []
    stale: list[dict] = []
    stale_before = today - timedelta(days=stale_days)
    review_before = today - timedelta(days=review_days)

    for issue in sorted(open_issues, key=lambda item: int(item["number"])):
        number = int(issue["number"])
        body = str(issue.get("body") or "")
        if not _milestone(issue):
            no_milestone.append(number)
        if not any(name.startswith("area:") for name in _label_names(issue)):
            no_area.append(number)
        if not has_acceptance(body):
            no_acceptance.append(number)
        if is_fully_checked(body):
            fully_checked.append(number)
        checked, total = checkbox_counts(body)
        if total:
            checkboxes.append({"number": number, "checked": checked, "total": total})
            if checked == 0:
                all_unchecked.append(number)
        reviewed = last_review_date(issue)
        if reviewed is None or reviewed < review_before:
            unreviewed.append(number)
        updated = _updated_date(issue)
        if updated is not None and updated < stale_before:
            stale.append({"number": number, "updatedAt": issue.get("updatedAt")})

    refs_to_open: dict[int, list[str]] = {}
    commits_without_issue: list[dict] = []
    for commit in commits:
        refs = commit.refs & open_numbers
        for number in sorted(refs):
            refs_to_open.setdefault(number, []).append(commit.hash[:12])
    for commit in recent:
        if is_code_commit(commit.subject) and not commit.refs:
            commits_without_issue.append(
                {"hash": commit.hash[:12], "subject": commit.subject}
            )

    checked_without_commits = [
        item["number"]
        for item in checkboxes
        if item["checked"] > 0 and item["number"] not in refs_to_open
    ]

    unpushed_refs: dict[int, list[str]] = {}
    for commit in unpushed:
        for number in sorted(commit.refs & open_numbers):
            unpushed_refs.setdefault(number, []).append(commit.hash[:12])

    return {
        "open_count": len(open_issues),
        "ref": ref,
        "ahead": ahead,
        "behind": behind,
        "review_days": review_days,
        "no_milestone": no_milestone,
        "no_area": no_area,
        "no_acceptance": no_acceptance,
        "fully_checked": fully_checked,
        "checkboxes": checkboxes,
        "all_unchecked": all_unchecked,
        "unreviewed": unreviewed,
        "open_with_commits": [
            {"number": number, "commits": hashes}
            for number, hashes in sorted(refs_to_open.items())
        ],
        "checked_without_commits": checked_without_commits,
        "unpushed_with_refs": [
            {"number": number, "commits": hashes}
            for number, hashes in sorted(unpushed_refs.items())
        ],
        "commits_without_issue": commits_without_issue,
        "stale": stale,
    }


def _format_numbers(numbers: list[int]) -> str:
    if not numbers:
        return "なし"
    return ", ".join(f"#{number}" for number in numbers)


def render(report: dict) -> str:
    ref = report.get("ref", "HEAD")
    ahead = report.get("ahead", 0)
    behind = report.get("behind", 0)
    checked_without = report.get("checked_without_commits", [])
    unpushed = report.get("unpushed_with_refs", [])
    lines = [
        f"## issue 点検 (open {report['open_count']} 件, 正本: {ref}, 未push {ahead}, 遅れ {behind})",
        "",
        "| 項目 | 件数 | 対象 |",
        "|---|---|---|",
        f"| マイルストーンなし | {len(report['no_milestone'])} | {_format_numbers(report['no_milestone'])} |",
        f"| area ラベルなし | {len(report['no_area'])} | {_format_numbers(report['no_area'])} |",
        f"| 受け入れ条件なし | {len(report['no_acceptance'])} | {_format_numbers(report['no_acceptance'])} |",
        f"| 全チェック済みで open | {len(report['fully_checked'])} | {_format_numbers(report['fully_checked'])} |",
        f"| チェック済みで正本にコミットなし | {len(checked_without)} | {_format_numbers(checked_without)} |",
        f"| 未pushの参照コミット | {len(unpushed)} | {_format_numbers([item['number'] for item in unpushed])} |",
        f"| チェックが 0 件 | {len(report['all_unchecked'])} | {_format_numbers(report['all_unchecked'])} |",
        f"| {report['review_days']} 日以内の点検コメントなし | {len(report['unreviewed'])} | {_format_numbers(report['unreviewed'])} |",
        f"| issue 参照のない feat/fix | {len(report['commits_without_issue'])} | - |",
        f"| 30 日以上更新なし | {len(report['stale'])} | - |",
        "",
    ]

    if report["checkboxes"]:
        lines.append("### チェックボックスの状態")
        for item in report["checkboxes"]:
            lines.append(
                f"- #{item['number']}: {item['checked']}/{item['total']}"
            )
        lines.append("")

    if checked_without:
        lines.append("### チェック済みだが、正本にコミットがない issue")
        lines.append(f"- {_format_numbers(checked_without)}")
        lines.append("")

    if unpushed:
        lines.append("### 未pushの参照コミット (進捗に数えない)")
        for item in unpushed:
            lines.append(f"- #{item['number']}: {', '.join(item['commits'])}")
        lines.append("")

    if report["open_with_commits"]:
        lines.append("### コード変更がある open issue")
        for item in report["open_with_commits"]:
            lines.append(f"- #{item['number']}: {', '.join(item['commits'])}")
        lines.append("")

    if report["commits_without_issue"]:
        lines.append("### issue を参照しない feat/fix")
        for item in report["commits_without_issue"]:
            lines.append(f"- `{item['hash']}` {item['subject']}")
        lines.append("")

    if report["stale"]:
        lines.append("### 30 日以上更新のない issue")
        for item in report["stale"]:
            lines.append(f"- #{item['number']} ({item['updatedAt']})")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _run(command: list[str]) -> str:
    result = subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout


def fetch_issues(repo: str | None = None) -> list[dict]:
    command = ["gh", "issue", "list", "--state", "open", "--limit", "500", "--json", ISSUE_FIELDS]
    if repo:
        command.extend(["--repo", repo])
    return json.loads(_run(command))


def _git_log(args: list[str], days: int) -> list[Commit]:
    command = ["git", "log", *args]
    if days > 0:
        command.append(f"--since={days} days ago")
    command.extend(
        ["--date=short", "--pretty=format:%H%x1f%ad%x1f%s%x1f%b%x1e"]
    )
    return parse_git_log(_run(command))


def fetch_commits(days: int, ref: str = "HEAD") -> list[Commit]:
    """ref から辿れるコミットを読む。days が 0 なら全履歴にする。"""
    return _git_log([ref], days)


def fetch_commits_between(ref: str, head: str = "HEAD") -> list[Commit]:
    """ref より先にある head のコミットを読む。"""
    return _git_log([f"{ref}..{head}"], 0)


def resolve_ref(ref: str | None, local: bool) -> tuple[str, str] | None:
    """正本の ref と表示名を返す。見つからなければ None。"""
    candidate = "HEAD" if local else (ref or "@{upstream}")
    probe = subprocess.run(
        ["git", "rev-parse", "--verify", f"{candidate}^{{commit}}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if probe.returncode != 0:
        return None
    name_result = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", candidate],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    name = name_result.stdout.strip()
    if not name or (name == "HEAD" and candidate != "HEAD"):
        name = candidate
    return candidate, name


def divergence(ref: str) -> tuple[int, int]:
    """(未push, 遅れ) を返す。ref は正本、HEAD は作業中の先端。"""
    raw = _run(["git", "rev-list", "--left-right", "--count", f"{ref}...HEAD"]).strip()
    parts = raw.split()
    if len(parts) != 2:
        raise ValueError(f"rev-list の出力を読めない: {raw!r}")
    behind, ahead = int(parts[0]), int(parts[1])
    return ahead, behind


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="issue と実装のずれを点検する")
    parser.add_argument("--issues", type=Path, help="gh issue list の JSON。省略時は gh から取得する")
    parser.add_argument("--repo", help="gh に渡す owner/name")
    parser.add_argument("--days", type=int, default=30, help="参照のない feat/fix を探す日数 (既定 30)")
    parser.add_argument("--stale-days", type=int, default=30, help="更新なしとみなす日数 (既定 30)")
    parser.add_argument("--review-days", type=int, default=30, help="点検コメントの有効日数 (既定 30)")
    parser.add_argument("--today", help="基準日 YYYY-MM-DD (既定は今日)")
    parser.add_argument("--json", action="store_true", help="JSON で出す")
    parser.add_argument("--strict", action="store_true", help="issue の作業漏れがあれば終了コード 1")
    ref_group = parser.add_mutually_exclusive_group()
    ref_group.add_argument(
        "--ref",
        help="正本にする ref。省略時は @{upstream}。push 済みのブランチを指定する",
    )
    ref_group.add_argument(
        "--local",
        action="store_true",
        help="ローカルの HEAD を正本にする。確認用で、正本にはしない",
    )
    parser.add_argument(
        "--require-pushed",
        action="store_true",
        help="未 push のコミットがあれば失敗にする。push 後に実行する",
    )
    parser.add_argument(
        "--fail-on-unbacked-checks",
        action="store_true",
        help="チェック済みなのに正本にコミットがない issue を失敗にする",
    )
    parser.add_argument(
        "--require-review",
        action="store_true",
        help="全 open issue に review-days 以内の issue-sync コメントがなければ失敗にする",
    )
    parser.add_argument(
        "--fail-on-commits",
        action="store_true",
        help="issue を参照しない feat/fix も失敗にする。履歴全体では多くなるため、期間を絞って使う",
    )
    args = parser.parse_args(argv)

    resolved = resolve_ref(args.ref, args.local)
    if resolved is None:
        if args.local or args.ref:
            print(
                f"issue 点検: 正本の ref が見つからない: {args.ref or 'HEAD'}",
                file=sys.stderr,
            )
        else:
            print(
                "issue 点検: 上流ブランチがない。push するか --ref で指定する。",
                file=sys.stderr,
            )
        return 1
    ref, ref_name = resolved
    if args.local:
        print(
            "issue 点検: ローカルの HEAD を正本にしている。push 済みのブランチを正本にしてください。",
            file=sys.stderr,
        )
    if args.local and args.require_pushed:
        print(
            "issue 点検: --local と --require-pushed は同時に使えない。",
            file=sys.stderr,
        )
        return 1

    if args.issues:
        issues = json.loads(args.issues.read_text(encoding="utf-8"))
    else:
        issues = fetch_issues(args.repo)

    ahead, behind = divergence(ref)
    commits = fetch_commits(0, ref)
    recent = fetch_commits(args.days, ref) if args.days > 0 else commits
    unpushed = fetch_commits_between(ref) if ahead else []
    today = date.fromisoformat(args.today) if args.today else datetime.now(timezone.utc).date()
    report = audit(
        issues,
        commits,
        today,
        args.stale_days,
        args.review_days,
        recent_commits=recent,
        unpushed_commits=unpushed,
        ref=ref_name,
        ahead=ahead,
        behind=behind,
    )

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render(report), end="")

    failures = (
        len(report["no_milestone"])
        + len(report["no_area"])
        + len(report["no_acceptance"])
        + len(report["fully_checked"])
    )
    if args.fail_on_unbacked_checks:
        failures += len(report["checked_without_commits"])
    if args.fail_on_commits:
        failures += len(report["commits_without_issue"])
    if args.strict and failures:
        print(f"作業漏れ {failures} 件。issue を直してから再実行する。", file=sys.stderr)
        return 1
    if args.require_pushed and ahead:
        print(
            f"issue 点検: 未pushのコミットが {ahead} 件ある。push してから再実行する。",
            file=sys.stderr,
        )
        return 1
    if args.require_review and report["unreviewed"]:
        print(
            f"点検コメントのない issue が {len(report['unreviewed'])} 件ある。issue を見直してから再実行する。",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
