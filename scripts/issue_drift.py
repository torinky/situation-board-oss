#!/usr/bin/env python3
"""コミットとイシューのずれを一覧にする。

前回の照合から正本のブランチに入ったコミットと、open のイシューを突き合わせ、
次の5つを Markdown で出す。

1. no-ref         番号の無い feat / fix / perf / refactor（commit-msg を --no-verify で越えたもの）
2. stale-body     コミットが参照したのに、イシューの更新がコミットより古い
3. all-checked    チェックがすべて付いているのに open
4. stale-progress status:in-progress のまま30日以上動いていない
5. criteria-doc   計画書、ADR、リファレンスの追加行が #N を参照したのに、イシューの更新がそれより古い

判定だけを行う。本文の書き換え、閉じる、起票するは、読み手（週次の定期作業か人）が決める。
GitHub Actions には載せない。手元で週に1回動かす。

使い方:
  python3 scripts/issue_drift.py                 # 前回からの分（初回は1日分）
  python3 scripts/issue_drift.py --since 2026-12-01
  python3 scripts/issue_drift.py --update-state  # 出力のあと、今回の時刻を前回として残す

試験用: --issues-json / --commits-file / --docs-file で、gh と git の代わりにファイルを読む。
終了コード: 0 = ずれ無し、1 = ずれあり、2 = 集められない（gh や git の失敗）。
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys

REPO = "torinky/situation-board"
ISSUE_LIMIT = 1000
NEEDS_REF = ("feat", "fix", "perf", "refactor")
REF_RE = re.compile(r"(?:^|[^A-Za-z0-9_/&])#([0-9]+)(?=[^A-Za-z0-9_]|$)")
TYPE_RE = re.compile(r"^([a-z]+)(?:\([^)]*\))?!?:")
SKIP_PREFIX = ("Merge ", "Revert ", "fixup!", "squash!", "amend!")
DOC_PATHS = ("docs/plans", "docs/decisions", "docs/reference")
# 番号に触れただけの記録（振り返り、調査、引き継ぎ、モック、計測）は基準ではないので数えない
DOC_EXCLUDE = re.compile(r"/(retrospectives|research|mockups|ai-assets|harnesses)/|handoff")
KEYWORD_LINE = re.compile(r"^\s*(close[sd]?|fix(e[sd])?|resolve[sd]?|refs?|part of)\b", re.I)
STALE_DAYS = 30
SEP_FIELD = "\x1f"
SEP_RECORD = "\x1e"


def fail(msg: str) -> None:
    print(f"[issue-drift] BLOCKED — {msg}", file=sys.stderr)
    sys.exit(2)


def run(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        err = getattr(e, "stderr", "") or str(e)
        fail(f"{' '.join(cmd[:3])} failed: {err.strip()[:200]}")
    return ""


def read_file(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as e:
        fail(f"cannot read {path}: {e}")
    return ""


def parse_time(s: str) -> dt.datetime:
    try:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        fail(f"not an ISO time: {s!r}")
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def refs(text: str) -> set[int]:
    return {int(n) for n in REF_RE.findall(text)}


def state_file() -> str:
    common = run(["git", "rev-parse", "--git-common-dir"]).strip()
    return os.path.join(os.path.abspath(common), "issue-drift.last")


def resolve_ref(explicit: str | None) -> str:
    """正本の ref を返す。既定は現在のブランチの upstream。"""
    if explicit:
        return explicit
    probe = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if probe.returncode != 0 or not probe.stdout.strip():
        fail("upstream がありません。push するか --ref を指定してください。")
    return probe.stdout.strip()


# ---- 集める ----


def load_issues(path: str | None) -> list[dict]:
    raw = read_file(path) if path else run(
        ["gh", "issue", "list", "-R", REPO, "--state", "open", "--limit", str(ISSUE_LIMIT),
         "--json", "number,title,body,updatedAt,labels"])
    try:
        issues = json.loads(raw)
    except json.JSONDecodeError as e:
        fail(f"issue list is not JSON: {e}")
    if not path and len(issues) >= ISSUE_LIMIT:
        # 上限で切れた一覧は照合の前提を欠く
        fail(f"{len(issues)} open issues reached --limit {ISSUE_LIMIT}; raise ISSUE_LIMIT")
    return issues


def load_commits(path: str | None, ref: str, since: str) -> list[dict]:
    raw = read_file(path) if path else run(
        ["git", "log", ref, f"--since={since}", "--no-merges",
         f"--format=%h{SEP_FIELD}%cI{SEP_FIELD}%s{SEP_FIELD}%b{SEP_RECORD}"])
    commits = []
    for rec in raw.split(SEP_RECORD):
        rec = rec.strip("\n")
        if not rec:
            continue
        parts = rec.split(SEP_FIELD)
        if len(parts) < 4:
            fail(f"unparsable commit record: {rec[:80]!r}")
        h, date, subject, body = parts[0], parts[1], parts[2], SEP_FIELD.join(parts[3:])
        commits.append({"hash": h, "date": parse_time(date), "subject": subject, "body": body})
    return commits


def load_doc_refs(path: str | None, ref: str, since: str) -> list[dict]:
    """計画書、ADR、リファレンスの追加行に出た #N。1行1件: hash, date, file, issue。"""
    raw = read_file(path) if path else run(
        ["git", "-c", "core.quotepath=false", "log", ref, f"--since={since}", "--no-merges", "-p", "--unified=0",
         f"--format=COMMIT{SEP_FIELD}%h{SEP_FIELD}%cI", "--", *DOC_PATHS])
    out, h, date, file = [], None, None, None
    for line in raw.splitlines():
        if line.startswith("COMMIT" + SEP_FIELD):
            _, h, d = line.split(SEP_FIELD)
            date = parse_time(d)
            file = None
        elif line.startswith("+++ "):
            # 削除（+++ /dev/null）や読めない見出しで前のファイルを引きずらない
            file = line[6:] if line.startswith("+++ b/") else None
            if file and (not file.endswith(".md") or DOC_EXCLUDE.search(file)):
                file = None
        elif line.startswith("+") and not line.startswith("+++") and h and file:
            for n in refs(line[1:]):
                out.append({"hash": h, "date": date, "file": file, "issue": n})
    return out


# ---- 判定 ----


def analyse(issues: list[dict], commits: list[dict], doc_refs: list[dict], now: dt.datetime) -> dict:
    by_num = {i["number"]: i for i in issues}
    findings: dict[str, list[str]] = {k: [] for k in
                                      ("no-ref", "stale-body", "all-checked", "stale-progress", "criteria-doc")}

    latest_commit: dict[int, dict] = {}
    for c in commits:
        if c["subject"].startswith(SKIP_PREFIX):
            continue
        m = TYPE_RE.match(c["subject"])
        found = refs(c["subject"] + "\n" + c["body"])
        if m and m.group(1) in NEEDS_REF and not found:
            findings["no-ref"].append(f"`{c['hash']}` {c['subject']}")
        # 本文が古いかは、そのコミットの主題のイシューで見る。題の番号と、Closes / Refs の行だけ
        own = refs(c["subject"]) | {n for ln in c["body"].splitlines() if KEYWORD_LINE.match(ln) for n in refs(ln)}
        for n in own:
            if n not in latest_commit or c["date"] > latest_commit[n]["date"]:
                latest_commit[n] = c

    for n, c in sorted(latest_commit.items()):
        issue = by_num.get(n)
        if issue and parse_time(issue["updatedAt"]) < c["date"]:
            findings["stale-body"].append(
                f"#{n} {issue['title']} — `{c['hash']}` {c['subject']}（イシューの更新 {issue['updatedAt'][:10]}）")

    latest_doc: dict[int, dict] = {}
    for d in doc_refs:
        if d["issue"] not in latest_doc or d["date"] > latest_doc[d["issue"]]["date"]:
            latest_doc[d["issue"]] = d
    for n, d in sorted(latest_doc.items()):
        issue = by_num.get(n)
        if issue and parse_time(issue["updatedAt"]) < d["date"]:
            findings["criteria-doc"].append(
                f"#{n} {issue['title']} — `{d['hash']}` {d['file']}（イシューの更新 {issue['updatedAt'][:10]}）")

    for i in sorted(issues, key=lambda x: x["number"]):
        body = i.get("body") or ""
        done = len(re.findall(r"^\s*- \[[xX]\]", body, re.M))
        todo = len(re.findall(r"^\s*- \[ \]", body, re.M))
        if done and not todo:
            findings["all-checked"].append(f"#{i['number']} {i['title']}（{done}/{done}）")
        labels = {lab.get("name") for lab in (i.get("labels") or [])}
        first = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
        age = (now - parse_time(i["updatedAt"])).days
        if (first.startswith("進行中") or "status:in-progress" in labels) and age >= STALE_DAYS:
            findings["stale-progress"].append(f"#{i['number']} {i['title']}（{age} 日）")

    return findings


TITLES = {
    "no-ref": "番号の無い修正（イシューを作るか、既存のイシューに結ぶ）",
    "stale-body": "コミットのあとに本文が更新されていない",
    "criteria-doc": "計画書、ADR、リファレンスが変わったのに本文が更新されていない（基準の変化）",
    "all-checked": "チェックがすべて付いているのに open（閉じるかは人が決める）",
    "stale-progress": f"「進行中」のまま {STALE_DAYS} 日以上動いていない",
}


def report(findings: dict, since: str, ref: str, n_issues: int, n_commits: int) -> str:
    lines = [f"# イシューのずれの照合（{ref}、{since} 以降）", "",
             f"open のイシュー {n_issues} 件と、コミット {n_commits} 件を照合した。", ""]
    for key, title in TITLES.items():
        items = findings[key]
        lines.append(f"## {title}（{len(items)} 件）")
        if items:
            lines.extend(f"- {x}" for x in items)
        else:
            lines.append("- なし")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", help="ISO 日付か git の --since の書式。省略すると前回の照合から（初回は1日前）")
    ap.add_argument("--ref", help="正本のブランチ。省略時は現在のブランチの upstream")
    ap.add_argument("--update-state", action="store_true")
    ap.add_argument("--now", help="試験用の現在時刻（ISO）")
    ap.add_argument("--issues-json")
    ap.add_argument("--commits-file")
    ap.add_argument("--docs-file")
    a = ap.parse_args()

    ref = resolve_ref(a.ref)
    now = parse_time(a.now) if a.now else dt.datetime.now(dt.timezone.utc)
    since = a.since
    if not since:
        sf = state_file()
        since = read_file(sf).strip() if os.path.exists(sf) else (now - dt.timedelta(days=1)).isoformat()

    issues = load_issues(a.issues_json)
    commits = load_commits(a.commits_file, ref, since)
    doc_refs = load_doc_refs(a.docs_file, ref, since)
    findings = analyse(issues, commits, doc_refs, now)
    print(report(findings, since, ref, len(issues), len(commits)))

    if a.update_state:
        with open(state_file(), "w") as f:
            f.write(now.isoformat())

    sys.exit(1 if any(findings.values()) else 0)


if __name__ == "__main__":
    main()
