#!/usr/bin/env python3
"""匿名のメールシナリオで、取得から表示データ・診断ログまでを E2E で確認する。

実メール、実アドレス、実件名、実本文は使わない。
`fixtures/mail_scenarios/` の匿名データだけを dummy 源として読み、
`build_view` と同じ経路でスレッド分類と回答候補の判定を通す。

使い方:
    python scripts/e2e_mail_scenarios.py
    python scripts/e2e_mail_scenarios.py --keep

確認済みと未確認を分ける。このスクリプトが通っても、実際の Outlook、
返信ヘッダの取得、エアギャップ機での動作は未確認のままである。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board.build import build_view, write_view  # noqa: E402
from situation_board.classify import reply_text  # noqa: E402
from situation_board.config import load_config  # noqa: E402
from situation_board.logging_util import ensure_logs  # noqa: E402
from situation_board.models import Thread  # noqa: E402
from situation_board.sources import _dummy_messages  # noqa: E402
from situation_board import triage  # noqa: E402

SCENARIOS = (
    {
        "name": "same_day_answer",
        "fixture": "same_day_answer.json",
        "expect_category": "read",
        "expect_candidate": True,
        "expect_reason": "closing",
        "note": "同日の依頼と回答。完了候補になるが、回答候補ではない。",
    },
    {
        "name": "same_day_cc_reply",
        "fixture": "same_day_cc_reply.json",
        "expect_category": "read",
        "expect_candidate": True,
        "expect_reason": "cc",
        "note": "自分が CC の回答。完了候補にはなるが、回答候補にはならない。",
    },
    {
        "name": "same_day_confirm_request",
        "fixture": "same_day_confirm_request.json",
        "expect_category": "act",
        "expect_candidate": False,
        "expect_reason": "request_body",
        "note": "回答に確認依頼が続く。新しい ACT として扱う。",
    },
    {
        "name": "parent_outside",
        "fixture": "reply_parent_outside.json",
        "expect_category": "read",
        "expect_candidate": True,
        "expect_reason": "no_outbound",
        "note": "親の依頼が取得窓の外。単独の完了メールとして候補になる（要改善）。",
    },
    {
        "name": "same_day_no_conversation_id",
        "fixture": "same_day_no_conversation_id.json",
        "expect_category": "read",
        "expect_candidate": True,
        "expect_reason": "closing",
        "note": "ConversationID がなくても In-Reply-To で親につながる。",
    },
    {
        "name": "hidden_then_reply",
        "fixture": "same_day_answer.json",
        "expect_category": "read",
        "expect_candidate": True,
        "expect_reason": "closing",
        "hide_before_reply": True,
        "note": "完了にして隠したスレッドに新着が来たら、表示に戻る。",
    },
    {
        "name": "raw_top_post",
        "fixture": "raw_top_post.json",
        "expect_category": "read",
        "expect_candidate": True,
        "expect_reason": "closing",
        "expect_reply_text": "金額は問題ありません。ありがとうございます。",
        "note": "生本文の上部に回答、下部に英語ヘッダ付きの引用。",
    },
    {
        "name": "raw_bottom_post",
        "fixture": "raw_bottom_post.json",
        "expect_category": "read",
        "expect_candidate": True,
        "expect_reason": "closing",
        "expect_reply_text": "対応しました。ありがとうございます。",
        "note": "生本文の上部に引用、下部に回答。Outlook Classic の bottom-post。",
    },
    {
        "name": "raw_japanese_headers",
        "fixture": "raw_japanese_headers.json",
        "expect_category": "read",
        "expect_candidate": True,
        "expect_reason": "closing",
        "expect_reply_text": "金額は問題ありません。",
        "note": "日本語の差出人・送信日時・宛先・件名ヘッダ付きの引用。",
    },
    {
        "name": "outlook_classic_top_post",
        "fixture": "raw_outlook_classic.json",
        "expect_category": "act",
        "expect_candidate": True,
        "expect_reason": None,
        "expect_reply_text": "test",
        "note": "Outlook Classic の From: Sent: To: Subject: 形式。短い回答 test を切り出す。",
    },
    {
        "name": "raw_quoted_subject_only",
        "fixture": "raw_quoted_subject_only.json",
        "expect_category": "act",
        "expect_candidate": False,
        "expect_reason": "empty",
        "expect_reply_text": "",
        "note": "本文が引用だけで、Subject: test だけが回答に見える形。ヘッダを回答に使わない。",
    },
    {
        "name": "latest_quote_only",
        "fixture": "latest_quote_only.json",
        "expect_category": "act",
        "expect_candidate": False,
        "expect_reason": "no_outbound",
        "expect_split_latest_first": True,
        "note": "最新メールが引用だけでも、SPLIT の先頭に残す。",
    },
    {
        "name": "raw_bottom_quote",
        "fixture": "raw_bottom_quote.json",
        "expect_category": "read",
        "expect_candidate": True,
        "expect_reason": "closing",
        "expect_reply_text": "対応しました。ありがとうございます。",
        "known_gap": True,
        "note": "引用を > で始め、その下に回答。現状は回答を切り出せない既知の不足。",
    },
    {
        "name": "raw_no_blank",
        "fixture": "raw_no_blank.json",
        "expect_category": "read",
        "expect_candidate": True,
        "expect_reason": "closing",
        "expect_reply_text": "対応しました。ありがとうございます。",
        "known_gap": True,
        "note": "引用本文と回答の間に空行がない。現状は回答を切り出せない既知の不足。",
    },
)


def _config(tmp: Path, fixture: Path) -> dict:
    config_path = tmp / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "app": {
                    "data_dir": str(tmp / "data"),
                    "display_days": 7,
                },
                "sources": {
                    "outlook": {
                        "enabled": True,
                        "mode": "dummy",
                        "dummy_fixture": str(fixture),
                        "cache_days": 30,
                    }
                },
                "ai": {"enabled": False, "organize_days": 7},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return load_config(config_path)


def _last_event(log_path: Path, event: str) -> dict:
    if not log_path.is_file():
        return {}
    for line in reversed(log_path.read_text(encoding="utf-8").splitlines()):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get("event") == event:
            return record
    return {}


def _last_decision(log_path: Path) -> dict:
    return _last_event(log_path, "thread_decision")


def _summary(log_path: Path) -> dict:
    if not log_path.is_file():
        return {}
    for line in reversed(log_path.read_text(encoding="utf-8").splitlines()):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get("event") == "thread_decisions_summary":
            return record
    return {}


def _fixture_reply_text(fixture: Path) -> str:
    data = json.loads(fixture.read_text(encoding="utf-8"))
    messages = _dummy_messages(data)
    if not messages:
        return ""
    thread = Thread(id="fixture", subject="", messages=messages)
    last = next((message for message in reversed(messages) if not message.is_from_me), messages[-1])
    return reply_text(last, thread)


def _check(checks: list[dict], name: str, ok: bool, value: object = None) -> None:
    entry = {"name": name, "ok": bool(ok)}
    if value is not None:
        entry["value"] = value
    checks.append(entry)


def run_scenario(root: Path, case: dict, keep: bool) -> tuple[list[dict], dict]:
    tmp = root / case["name"]
    tmp.mkdir(parents=True, exist_ok=True)
    fixture = ROOT / "fixtures" / "mail_scenarios" / case["fixture"]
    extracted_reply = (
        _fixture_reply_text(fixture) if "expect_reply_text" in case else None
    )
    config = _config(tmp, fixture)
    ensure_logs(config)
    view = build_view(config, force_dummy=True, skip_ai=True)
    write_view(config, view)
    threads = list(view.get("threads") or [])
    log_path = Path(str(config["app"]["data_dir"])) / "logs" / "outlook-diagnostics.jsonl"
    decision = _last_decision(log_path)
    summary = _summary(log_path)
    checks: list[dict] = []
    hidden_event: dict = {}
    if case.get("hide_before_reply"):
        thread_id = str(threads[0].get("id") or "") if threads else ""
        state = triage.load(config)
        state.setdefault("threads", {})[thread_id] = {
            "status": "done",
            "updated_at": "2026-12-09T09:30:00+09:00",
        }
        triage.save(config, state)
        view = build_view(config, force_dummy=True, skip_ai=True)
        write_view(config, view)
        threads = list(view.get("threads") or [])
        visible = [t for t in threads if not t.get("hidden")]
        item = visible[0] if visible else {}
        _check(
            checks,
            "完了後に新着が来たスレッドは表示に戻る",
            len(visible) == 1,
            len(visible),
        )
        _check(
            checks,
            "完了後の新着を記録する",
            item.get("new_inbound_after_hidden") is True,
            item.get("new_inbound_after_hidden"),
        )
        _check(
            checks,
            "表示に戻した理由を持つ",
            item.get("returned_from_hidden") == "new_inbound",
            item.get("returned_from_hidden"),
        )
    else:
        _check(checks, "1スレッドにまとまる", len(threads) == 1, len(threads))
        thread = threads[0] if threads else {}
        _check(
            checks,
            "分類",
            thread.get("category") == case["expect_category"],
            thread.get("category"),
        )
        _check(
            checks,
            "回答・完了の候補",
            bool(thread.get("answered_by_reply") or thread.get("closed_by_reply"))
            is case["expect_candidate"],
            {
                "answered_by_reply": thread.get("answered_by_reply"),
                "closed_by_reply": thread.get("closed_by_reply"),
            },
        )
        _check(
            checks,
            "回答を止めた理由",
            decision.get("answer_block_reason") == case["expect_reason"],
            decision.get("answer_block_reason"),
        )
        _check(
            checks,
            "診断の理由コード",
            isinstance(summary.get("answer_block_reasons"), dict),
            summary.get("answer_block_reasons"),
        )
        if extracted_reply is not None:
            _check(
                checks,
                "生本文から回答を切り出す",
                extracted_reply == case["expect_reply_text"],
                extracted_reply,
            )
        if case.get("expect_split_latest_first"):
            splits = view.get("splits") if isinstance(view, dict) else []
            target = next(
                (
                    split
                    for split in (splits or [])
                    if split.get("thread_id") == thread.get("id")
                ),
                {},
            )
            topics = target.get("topics") or []
            first_id = topics[0].get("message_id") if topics else None
            _check(
                checks,
                "SPLIT の先頭が最新メール",
                bool(topics) and first_id == target.get("latest_message_id"),
                {"first": first_id, "latest": target.get("latest_message_id")},
            )
    for check in checks:
        check["known_gap"] = bool(case.get("known_gap"))
    thread = threads[0] if threads else {}
    result = {
        "scenario": case["name"],
        "note": case["note"],
        "thread_count": len(threads),
        "category": thread.get("category"),
        "addressed": thread.get("addressed"),
        "message_count": thread.get("message_count"),
        "answered_by_reply": bool(thread.get("answered_by_reply")),
        "closed_by_reply": bool(thread.get("closed_by_reply")),
        "answer_block_reason": decision.get("answer_block_reason"),
        "ui_completion_candidate": bool(decision.get("ui_completion_candidate")),
        "hidden_event": hidden_event,
        "extracted_reply": extracted_reply,
        "known_gap": bool(case.get("known_gap")),
        "checks": checks,
    }
    if not keep:
        shutil.rmtree(tmp, ignore_errors=True)
    return checks, result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep", action="store_true", help="一時領域を残す")
    parser.add_argument("--json", action="store_true", help="結果を JSON で出す")
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="sb-mail-e2e-"))
    all_checks: list[dict] = []
    results: list[dict] = []
    try:
        for case in SCENARIOS:
            checks, result = run_scenario(root, case, keep=args.keep)
            all_checks.extend(checks)
            results.append(result)
    finally:
        if not args.keep:
            shutil.rmtree(root, ignore_errors=True)
    ok = all(item["ok"] or item.get("known_gap") for item in all_checks)
    payload = {"ok": ok, "results": results, "checks": all_checks}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for result in results:
            print(f"[{result['scenario']}] {result['note']}")
            print(
                "  category={category} addressed={addressed} messages={message_count} "
                "answered={answered_by_reply} closed={closed_by_reply} "
                "block={answer_block_reason} candidate={ui_completion_candidate}".format(
                    **result
                )
            )
            for check in result["checks"]:
                if check["ok"]:
                    mark = "OK"
                elif check.get("known_gap"):
                    mark = "NG (known gap)"
                else:
                    mark = "NG"
                print(f"  {mark} {check['name']}: {check.get('value')}")
        known_gaps = sum(1 for item in all_checks if not item["ok"] and item.get("known_gap"))
        print(f"\n{'OK' if ok else 'NG'}: {len(all_checks)} checks, {known_gaps} known gaps")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
