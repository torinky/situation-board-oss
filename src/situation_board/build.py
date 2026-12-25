"""表示用データの組み立て。

v0.1 の契約は docs/reference/view-schema.md（schema_version 20）。
AI が使えるときは分類、1日要約、1週間要約、分割候補を差し替える。
AI が使えないときは決定的な処理へ戻す。
"""

from __future__ import annotations

import json
import time
from copy import deepcopy
from contextlib import nullcontext
from pathlib import Path
from typing import Any, Callable

from . import calendar_cache, change_baseline as baseline_store, digest_store, mail_cache, outlook_diag, schedule, triage
from .categories import category_defs
from .classify import build_threads, counts_of
from .config import app_data_dir
from .work import describe as describe_work
from .digest import build_brief, build_weekly
from .llm import LLMClient
from .llm_tasks import (
    apply_classification_cache,
    assist_split_chain,
    classification_context_fingerprint,
    classification_entry,
    classify_threads,
    daily_brief,
    judge_split_actions,
    weekly_summary,
)
from .metrics import feature_flags, quality
from .models import MailLoadResult, Thread, calendar_start, now_local, parse_dt, thread_time, to_iso
from .sources import display_workers, load_dummy_view, load_mail
from .split import build_splits
from .view_range import RANGE_OPTIONS


def _apply_changes(threads: list[Thread], change_baseline: dict[str, Any] | None) -> None:
    """前回の起動時の基準と比べ、新着と更新を付ける。"""
    previous: dict[str, dict[str, Any]] = {}
    if isinstance(change_baseline, dict):
        for item in change_baseline.get("threads") or []:
            if isinstance(item, dict) and item.get("id"):
                previous[str(item["id"])] = item
    for thread in threads:
        old = previous.get(thread.id)
        if old is None:
            thread.is_new = True
            thread.is_updated = False
            thread.changed = True
            continue
        old_at = parse_dt(old.get("last_at"))
        new_at = parse_dt(thread.last_at)
        updated = bool(new_at and old_at and new_at > old_at)
        if thread.message_count > int(old.get("message_count") or 0):
            updated = True
        thread.is_new = False
        thread.is_updated = updated
        thread.changed = updated


def _sources(result: Any, ai_status: str) -> list[dict[str, Any]]:
    return [
        {
            "name": "mail",
            "status": result.source_status if result.source_status in {"go", "nogo", "na"} else "nogo",
            "as_of": result.as_of or None,
            "error_code": result.error_code,
            "detail": (result.detail or "")[:300] if result.detail else None,
            # 抽出の監査。フォルダ名とパスは表示用で、ログには残さない。
            "audit": getattr(result, "audit", None),
        },
        {"name": "ai", "status": ai_status, "as_of": result.as_of if ai_status == "go" else None, "error_code": None},
        {"name": "embed", "status": "na", "as_of": None, "error_code": None},
        {"name": "ticket", "status": "na", "as_of": None, "error_code": None},
    ]


def _classify_error_text(reason: str) -> str:
    """分類の失敗理由を、利用者に見せる短い文にする。"""
    return {
        "schema": "応答の形が違う（必要な項目がない）",
        "invalid_json": "応答を JSON として読めない",
        "truncated": "出力が上限で切れた",
        "prompt_too_long": "入力が長すぎた",
        "reasoning_only": "本文が返らず思考だけだった",
        "timeout": "時間切れ",
        "http_5xx": "サーバが応答しなかった",
    }.get(reason, reason)


def _stale_summary(panel: dict[str, Any] | None) -> dict[str, Any] | None:
    """前回の要約を再利用するとき、様式を stale に変える。"""
    if not isinstance(panel, dict):
        return None
    stale = deepcopy(panel)
    stale["status"] = "stale"
    stale["notice"] = None
    return stale


def _ai_status(client: LLMClient, used: bool) -> str:
    if not client.enabled():
        return "na"
    if used:
        return "go"
    stats = client.stats()
    if stats.get("calls", 0) > 0:
        return "nogo"
    return "na"


def _merge_mail_cache(config: dict[str, Any], result: MailLoadResult, days: int) -> bool:
    """取得結果を併合する。前回の断面を表示するときだけ True を返す。"""
    restored = False
    if result.source_status == "go":
        result.messages = mail_cache.update(config, result.messages, as_of=result.as_of, days=days,
                                            flag_changes=result.flag_changes)
    else:
        saved_at, cached = mail_cache.load_snapshot(config, days=days)
        result.messages = cached
        restored = bool(cached and saved_at)
        result.as_of = saved_at if restored else None
    result.period_start, result.period_end = mail_cache.span(result.messages, result.as_of or "")
    return restored


def build_view(
    config: dict[str, Any],
    *,
    force_dummy: bool = False,
    llm_client: LLMClient | None = None,
    progress: Callable[[str, str, str], None] | None = None,
    skip_ai: bool = False,
    ai_cache: dict[str, Any] | None = None,
    classify_limit: int | None = None,
    summaries: bool = True,
    previous_view: dict[str, Any] | None = None,
    change_baseline: dict[str, Any] | None = None,
    organize_days: int | None = None,
    mail_result: MailLoadResult | None = None,
    reuse_calendar: bool = False,
    mail_result_holder: dict[str, Any] | None = None,
    mail_guard=None,
    preserve_summaries: bool = False,
    preserve_summaries_on_failure: bool = False,
) -> dict[str, Any]:
    def report(stage: str, detail: str, status: str = "running") -> None:
        if progress:
            try:
                progress(stage, detail, status)
            except Exception:  # noqa: BLE001 - 進捗表示で本体を止めない
                pass

    stages: dict[str, int] = {}
    started = time.perf_counter()
    generated = to_iso(now_local())
    report("load", "メールを読み込み中")
    calendar_data: dict[str, Any] = {}
    cache_days = _cache_days(config)
    paired = not force_dummy and mail_result is None and not reuse_calendar
    with _stage(stages, "load"), (mail_guard or nullcontext()), display_workers(config, paired=paired) as wait_ms:
        if wait_ms is not None:
            stages["load_wait"] = wait_ms
        cached_used = False
        if mail_result is not None:
            # 保存時の作り直しでは、最後に成功した断面を使い、Outlook を読み直さない。
            result = mail_result
            cached_used = bool(result.source_status != "go" and result.messages)
        else:
            with _stage(stages, "load_mail"):
                result = load_mail(config, force_dummy=force_dummy, overlap_days=organize_days)
            if not result.is_dummy:
                with _stage(stages, "load_mail_cache"):
                    cached_used = _merge_mail_cache(config, result, cache_days)
        if mail_result_holder is not None:
            mail_result_holder["result"] = result
        # 予定は読むだけで、作成も変更もしない。
        # 取得に失敗しても、前回の予定と as of を残す。
        try:
            with _stage(stages, "load_calendar"):
                if reuse_calendar:
                    calendar_data = calendar_cache.load(config)
                else:
                    calendar_data = calendar_cache.refresh(config, force_dummy=force_dummy)
        except Exception:  # noqa: BLE001 - 予定の失敗でメールの表示を止めない
            calendar_data = {}
    report("load", f"{len(result.messages)}通", "done")
    report("thread", "スレッドを組み立て中")
    triage_state = triage.load(config)
    thread_cpu = time.thread_time_ns()
    with _stage(stages, "thread"):
        threads = build_threads(
            result.messages,
            config,
            result.as_of,
            message_threads=triage.message_thread_map(triage_state),
        )
        _apply_changes(
            threads,
            baseline_store.apply_aliases(
                deepcopy(change_baseline), triage.thread_aliases(triage_state)
            ),
        )
    stages["thread_cpu_ms"] = (time.thread_time_ns() - thread_cpu) // 1_000_000
    report("thread", f"{len(threads)}スレッド", "done")
    counts = counts_of(threads, config)

    dummy_splits = None
    if result.is_dummy:
        try:
            dummy_splits = load_dummy_view(config).get("splits")
        except Exception:
            dummy_splits = None

    # 非表示のスレッドは、AI 分類にも使わない。
    # 完了・スパムの状態を先に読み、表示対象だけを AI に渡す。
    triage.apply_thread_rules(threads, triage_state)
    triage_preview = {
        "threads": [thread.to_view() for thread in threads],
        "as_of": result.as_of,
        "splits": [],
    }
    triage.decorate(triage_preview, triage_state)
    hidden_ids = {
        str(item.get("id"))
        for item in triage_preview.get("threads") or []
        if isinstance(item, dict) and item.get("hidden")
    }
    visible_threads = [thread for thread in threads if thread.id not in hidden_ids]
    counts = counts_of(visible_threads, config)

    client = llm_client or LLMClient(config)
    cache = ai_cache if isinstance(ai_cache, dict) else {}
    cached_ids: list[str] = []
    # 保存時の再構築では AI を呼ばないが、前回の AI 分類はキャッシュから戻す。
    if client.enabled() and (not skip_ai or preserve_summaries):
        cached_ids = apply_classification_cache(visible_threads, cache, config)
    counts = counts_of(visible_threads, config)

    classified_ids: list[str] = []
    classify_error = ""
    if client.enabled() and not skip_ai:
        report(
            "classify",
            f"AI整理 {len(cached_ids)}/{len(visible_threads)}（残り{max(0, len(visible_threads) - len(cached_ids))}）",
        )
        with _stage(stages, "classify"):
            outcome = classify_threads(
                client,
                visible_threads,
                config,
                as_of=result.as_of,
                exclude_ids=set(cached_ids),
                max_threads=classify_limit,
                progress=lambda done, total, detail: report(
                    "classify", f"{detail} {done}/{total}"
                ),
            )
            classified_ids = [str(x) for x in outcome.get("ids", []) if isinstance(x, str)]
            # 一部だけ適用できた場合も、失敗した理由を表示に残す。
            classify_error = str(outcome.get("error") or outcome.get("partial_error") or "")
        by_id = {t.id: t for t in visible_threads}
        for thread_id in classified_ids:
            thread = by_id.get(thread_id)
            if thread is not None:
                cache[thread_id] = classification_entry(
                    thread, client.prompt_version("classify"), config
                )
        processed = len(set(cached_ids) | set(classified_ids))
        remaining = max(0, len(visible_threads) - processed)
        parts: list[str] = []
        if classified_ids:
            parts.append(f"今回 {len(classified_ids)} 件")
        if cached_ids:
            parts.append(f"前回 {len(cached_ids)} 件")
        detail = f"AI整理 {processed}/{len(visible_threads)}"
        if parts:
            detail += "（" + "・".join(parts) + "）"
        if classify_error:
            # AI が失敗したのに「処理できた」と見せない。
            report(
                "classify",
                f"{detail}。AI分類に失敗: {_classify_error_text(classify_error)}",
                "warn",
            )
        elif classified_ids or cached_ids:
            report("classify", detail, "done")
        else:
            report("classify", "分類はルールで表示", "skip")
        counts = counts_of(visible_threads, config)
        # AI が counterpart を上書きしても、送信者ルールを優先する。
        triage.apply_thread_rules(threads, triage_state)
    else:
        report("classify", "起動時はルールで表示" if skip_ai else "AIは無効", "skip")

    days = int(organize_days or _cfg_days(config) or 7)
    # 分類の判断材料を、内容を残さずに診断ログへ出す。表示対象だけを最大50件。
    try:
        salt = outlook_diag.get_salt(config)
        cache_hit_ids = set(cached_ids)
        ai_applied_ids = set(classified_ids)
        prompt_version = client.prompt_version("classify")
        emitted = 0
        for thread in visible_threads[:50]:
            thread_id = thread.id
            if not client.enabled():
                skip_reason = "disabled"
            elif skip_ai:
                skip_reason = "skip_ai"
            elif thread_id in cache_hit_ids or thread_id in ai_applied_ids:
                skip_reason = None
            elif classify_error:
                skip_reason = "error"
            else:
                skip_reason = "not_selected"
            outlook_diag.append(
                config,
                "thread_decision",
                outlook_diag.thread_decision_diag(
                    thread,
                    config,
                    salt,
                    as_of=result.as_of,
                    ai_enabled=bool(client.enabled() and not skip_ai),
                    ai_applied=thread_id in ai_applied_ids,
                    ai_skip_reason=skip_reason,
                    cache_hit=thread_id in cache_hit_ids,
                    window_days=days,
                    source_status=result.source_status,
                    source_error_code=result.error_code,
                    prompt_version=prompt_version,
                ),
            )
            emitted += 1
        outlook_diag.append(
            config,
            "thread_decisions_summary",
            outlook_diag.thread_decisions_summary(
                visible_threads,
                ai_enabled=bool(client.enabled() and not skip_ai),
                cache_hits=len(cache_hit_ids),
                ai_applied=len(ai_applied_ids),
                emitted=emitted,
                window_days=days,
                source_status=result.source_status,
                source_error_code=result.error_code,
                prompt_version=prompt_version,
            ),
        )
        # 非表示スレッドは thread_decision に出ない。新着が来ても隠れたままかを
        # 件数と理由コードだけで記録する。
        preview_by_id = {
            str(item.get("id")): item
            for item in triage_preview.get("threads") or []
            if isinstance(item, dict) and item.get("id")
        }
        hidden_items: list[dict[str, Any]] = []
        hidden_emitted = 0
        for thread in threads[:50]:
            if thread.id not in hidden_ids:
                continue
            preview = preview_by_id.get(thread.id) or {}
            item = outlook_diag.hidden_thread_diag(
                thread, preview, salt, as_of=result.as_of
            )
            hidden_items.append(item)
            outlook_diag.append(config, "thread_hidden", item)
            hidden_emitted += 1
        outlook_diag.append(
            config,
            "thread_hidden_summary",
            outlook_diag.hidden_threads_summary(hidden_items, emitted=hidden_emitted),
        )
    except Exception:  # noqa: BLE001 - 診断で表示を止めない
        pass

    llm_brief = None
    llm_weekly = None
    split_ai = False
    summary_threads = _recent_threads(visible_threads, result.as_of, days)
    summary_counts = counts_of(summary_threads, config)
    brief_threads = _recent_threads(visible_threads, result.as_of, 1)
    brief_counts = counts_of(brief_threads, config)
    digest_days: list[dict[str, Any]] = []
    splits = build_splits(visible_threads, result.as_of, dummy_splits=dummy_splits, config=config)
    # SPLIT が最新の受信を含むか、同じ話題のスレッドが別々に残っていないかを
    # 件名、本文、宛先なしで記録する。
    try:
        salt = outlook_diag.get_salt(config)
        threads_by_id = {thread.id: thread for thread in threads}
        split_items: list[dict[str, Any]] = []
        for split in splits[:50]:
            thread = threads_by_id.get(str(split.get("thread_id") or ""))
            item = outlook_diag.split_diag(split, thread, result.as_of)
            split_items.append(item)
            outlook_diag.append(config, "split_diag", item)
        outlook_diag.append(
            config, "split_summary", outlook_diag.split_summary(split_items)
        )
        links = outlook_diag.thread_link_diags(
            threads, set(hidden_ids), salt, as_of=result.as_of
        )
        for link in links:
            outlook_diag.append(config, "thread_link", link)
        reasons: dict[str, int] = {}
        for link in links:
            reason = str(link.get("reason") or "unknown")
            reasons[reason] = reasons.get(reason, 0) + 1
        outlook_diag.append(
            config,
            "thread_link_summary",
            {
                "pairs": len(links),
                "scanned_threads": len(threads),
                "capped": len(links) >= 50,
                "reasons": {key: reasons[key] for key in sorted(reasons)},
            },
        )
        reply_links = outlook_diag.reply_link_diags(
            threads, set(hidden_ids), as_of=result.as_of
        )
        for link in reply_links:
            outlook_diag.append(config, "reply_link", link)
        outlook_diag.append(
            config, "reply_link_summary", outlook_diag.reply_link_summary(reply_links)
        )
    except Exception:  # noqa: BLE001 - 診断で表示を止めない
        pass
    previous = previous_view if isinstance(previous_view, dict) else {}
    preserved_summaries: dict[str, Any] = {}
    if (preserve_summaries or preserve_summaries_on_failure) and previous:
        # 後段の decorate が前回の dict を書き換える前に、残す要約を控える。
        for key in ("brief", "weekly", "range_summaries", "report_lines"):
            if key in previous and previous[key] is not None:
                preserved_summaries[key] = deepcopy(previous[key])
    if client.enabled() and not skip_ai:
        if summaries:
            with _stage(stages, "digest"):
                report("brief", "日次要約を生成中")
                digest_days = _update_daily_digests(
                    client,
                    visible_threads,
                    config,
                    generated,
                    result.as_of,
                    days,
                    triage_state,
                    schedule=schedule.ai_input(schedule.build(config, calendar_data)),
                )
                today = digest_store.day_key(result.as_of) or digest_store.day_key(generated)
                latest = digest_days[-1] if digest_days else None
                llm_brief = _panel_of(latest) if latest and latest.get("date") == today and latest.get("source") == "ai" else None
                report(
                    "brief",
                    f"日次要約を{len(digest_days)}日分保存" if digest_days else "1日要約はルールで表示",
                    "done" if digest_days else "warn",
                )
                report("weekly", "日次要約から週間要約を生成中")
                weekly_groups = triage.group_threads(
                    [thread.to_view() for thread in summary_threads], triage_state
                )
                weekly_schedule = None
                workflow_cfg = config.get("workflow")
                if isinstance(workflow_cfg, dict) and workflow_cfg.get("calendar_compare"):
                    weekly_schedule = schedule.ai_week_input(
                        schedule.build(
                            config,
                            calendar_data,
                            threads=[thread.to_view() for thread in visible_threads],
                        )
                    )
                llm_weekly = weekly_summary(
                    client,
                    summary_threads,
                    summary_counts,
                    config,
                    days=digest_days,
                    groups=weekly_groups,
                    schedule=weekly_schedule,
                )
                if llm_weekly:
                    store = digest_store.load(config)
                    digest_store.put_weekly(
                        store,
                        {
                            **llm_weekly,
                            "generated_at": generated,
                            "prompt_version": client.prompt_version("weekly"),
                        },
                    )
                    digest_store.save(config, store)
                report(
                    "weekly",
                    "週間要約を作成" if llm_weekly else "週間要約はルールで表示",
                    "done" if llm_weekly else "warn",
                )
            if splits:
                report("split", "分割の要処置を判定中")
                with _stage(stages, "split"):
                    splits, split_chain_ai = assist_split_chain(
                        client,
                        splits,
                        visible_threads,
                        config,
                        progress=lambda done, total, detail: report(
                            "split", f"{detail} {done}/{total}"
                        ),
                    )
                    splits, split_action_ai = judge_split_actions(
                        client,
                        splits,
                        config,
                        progress=lambda done, total, detail: report(
                            "split", f"{detail} {done}/{total}"
                        ),
                    )
                    split_ai = bool(split_chain_ai or split_action_ai)
                report(
                    "split",
                    f"{sum(int(s.get('action_count') or 0) for s in splits)}件を要処置と判定"
                    if split_ai
                    else "要処置はルールで表示",
                    "done" if split_ai else "warn",
                )
            else:
                report("split", "分割候補なし", "skip")
        else:
            old_meta = previous.get("meta") if isinstance(previous.get("meta"), dict) else {}
            old_versions = old_meta.get("prompt_versions") if isinstance(old_meta.get("prompt_versions"), dict) else {}
            old_brief = previous.get("brief")
            old_weekly = previous.get("weekly")
            llm_brief = _stale_summary(old_brief) if (
                isinstance(old_brief, dict)
                and old_brief.get("headline")
                and old_versions.get("daily") == client.prompt_version("daily")
            ) else None
            llm_weekly = _stale_summary(old_weekly) if (
                isinstance(old_weekly, dict)
                and old_weekly.get("headline")
                and old_versions.get("weekly") == client.prompt_version("weekly")
            ) else None
            old_splits = previous.get("splits")
            if (
                isinstance(old_splits, list)
                and old_splits
                and old_versions.get("split_chain") == client.prompt_version("split_chain")
                and old_versions.get("split_action") == client.prompt_version("split_action")
            ):
                splits = old_splits
            report("brief", "前回の要約を維持", "skip")
            report("weekly", "前回の要約を維持", "skip")
            report("split", "前回の判定を維持", "skip")
    else:
        if skip_ai:
            # 起動時は AI を呼ばない。前回の AI 要約があれば消さない。
            old_meta = previous.get("meta") if isinstance(previous.get("meta"), dict) else {}
            old_versions = old_meta.get("prompt_versions") if isinstance(old_meta.get("prompt_versions"), dict) else {}
            old_brief = previous.get("brief")
            old_weekly = previous.get("weekly")
            if (
                isinstance(old_brief, dict)
                and old_brief.get("headline")
                and old_versions.get("daily") == client.prompt_version("daily")
            ):
                llm_brief = _stale_summary(old_brief)
            if (
                isinstance(old_weekly, dict)
                and old_weekly.get("headline")
                and old_versions.get("weekly") == client.prompt_version("weekly")
            ):
                llm_weekly = _stale_summary(old_weekly)
            old_splits = previous.get("splits")
            if (
                isinstance(old_splits, list)
                and old_splits
                and old_versions.get("split_chain") == client.prompt_version("split_chain")
                and old_versions.get("split_action") == client.prompt_version("split_action")
            ):
                splits = old_splits
            report("brief", "前回の要約を維持", "skip")
            report("weekly", "前回の要約を維持", "skip")
            report("split", "前回の判定を維持", "skip")
        else:
            report("brief", "AIは無効", "skip")
            report("weekly", "AIは無効", "skip")
            report("split", "AIは無効", "skip")

    # 非表示のスレッドは、前回の SPLIT が残っていても表示しない。
    visible_ids = {thread.id for thread in visible_threads}
    splits = [
        split for split in splits
        if str(split.get("thread_id") or "") in visible_ids
    ]

    try:
        salt = outlook_diag.get_salt(config)
        by_id = {thread.id: thread for thread in threads}
        for split in splits[:10]:
            thread = by_id.get(str(split.get("thread_id") or ""))
            if thread is not None:
                outlook_diag.append(
                    config,
                    "thread",
                    outlook_diag.thread_diag(thread, split.get("topics") or [], salt),
                )
    except Exception:  # noqa: BLE001 - 診断で表示を止めない
        pass

    organized = sum(1 for t in visible_threads if t.decided_by == "llm")
    remaining = max(0, len(visible_threads) - organized)
    ai_available = bool(organized or llm_brief or llm_weekly or split_ai)
    if skip_ai:
        fallback_cause = "startup"
    elif not client.enabled():
        fallback_cause = "disabled"
    else:
        fallback_cause = "unavailable"
    report("fallback", "表示を組み立て中")
    with _stage(stages, "digest_fallback"):
        brief = llm_brief or build_brief(
            brief_threads,
            brief_counts,
            ai_available=llm_brief is not None,
            fallback_cause=fallback_cause,
        )
        fallback_schedule = schedule.build(
            config,
            calendar_data,
            threads=[thread.to_view() for thread in visible_threads],
        )
        weekly = llm_weekly or build_weekly(
            summary_threads,
            summary_counts,
            ai_available=llm_weekly is not None,
            fallback_cause=fallback_cause,
            schedule=fallback_schedule,
        )
    report("fallback", "表示を組み立てた", "done")

    period_start = result.period_start or generated
    period_end = result.period_end or result.as_of
    ai_status = _ai_status(client, ai_available)
    partial = client.enabled() and not skip_ai and organized < len(visible_threads)

    coverage = "デモデータ（fixture）。実メールは Outlook 接続後に読む。" if result.is_dummy else "Outlook のメタデータと本文の抜粋。添付は未取得。"
    if result.source_status == "nogo":
        if cached_used:
            coverage = f"前回の内容。{result.error_code or 'mail nogo'}"
        else:
            coverage = f"メールを取得できませんでした。{result.error_code or 'mail nogo'}"
    if ai_available:
        coverage += " AI の分類・要約を一部使用。"
    elif skip_ai:
        coverage += " 起動時はルールで表示。AI は後から更新する。"
    elif client.enabled():
        coverage += " AI は失敗したためルールで表示。"
    if classify_error and ai_available:
        coverage += f" 今回の AI 分類は失敗した（{_classify_error_text(classify_error)}）。"
    coverage += f" AI整理 {organized}/{len(visible_threads)} スレッド（{cache_days}日分、残り{remaining}）。"

    app_cfg = config.get("app")
    app_cfg = app_cfg if isinstance(app_cfg, dict) else {}
    try:
        display_days = max(1, min(90, int(app_cfg.get("display_days") or 7)))
    except (TypeError, ValueError):
        display_days = 7
    start_dt, end_dt = parse_dt(period_start), parse_dt(period_end)
    available_days = max(0, (end_dt.date() - start_dt.date()).days + 1) if start_dt and end_dt else 0

    ai_stats = client.stats()
    produced_ai = bool(classified_ids or llm_brief or llm_weekly or split_ai)
    metrics = {
        "stages": {**stages, "total": int((time.perf_counter() - started) * 1000)},
        "quality": quality(visible_threads, counts),
        "ai": ai_stats,
        "features": {
            **feature_flags(config),
            "ai_used": bool(ai_available),
            # 今回の実行で AI の出力を作れたか。キャッシュだけのときは false。
            "ai_fallback": bool(client.enabled() and not skip_ai and not produced_ai),
            "ai_classify_applied": len(classified_ids),
            "ai_classify_cached": len(cached_ids),
            "ai_classify_error": classify_error or None,
        },
        "privacy": {"content_logged": False},
    }

    report("done", "完了（AI分類は失敗）" if classify_error else "完了", "done")
    view = {
        "schema_version": 20,
        "generated_at": generated,
        "as_of": result.as_of,
        "period": {"start": period_start, "end": period_end},
        "scope": {
            "days": display_days,
            "label": _scope_label(display_days),
            "start": period_start,
            "end": period_end,
            "options": list(RANGE_OPTIONS),
            "summaries_days": display_days,
        },
        "sources": _sources(result, ai_status),
        "brief": brief,
        "weekly": weekly,
        "counts": counts,
        "categories": category_defs(config),
        "threads": [{**t.to_view(), "task_flags": describe_work(t)} for t in threads],
        "splits": splits,
        "cases": [],
        "actions": [],
        "report_lines": [],
        "hidden": {"count": 0, "cases": [], "threads": [], "updated_at": None},
        "meta": {
            "model": client.model if ai_available and client.model else None,
            "embed_model": None,
            "prompt_version": _prompt_label(client) if ai_available else "rules-v1",
            "prompt_versions": _prompt_versions(client),
            "classification_context": classification_context_fingerprint(config),
            "classify_mode": "llm" if organized else "rule",
            "coverage_note": coverage,
            "organized": {
                "threads": organized,
                "total": len(visible_threads),
                "remaining": remaining,
                "days": cache_days,
                "partial": partial,
                "oldest": period_start,
            },
            "digest_days": (
                len(digest_days)
                if digest_days
                else int(
                    (
                        previous.get("meta")
                        if isinstance(previous.get("meta"), dict)
                        else {}
                    ).get("digest_days") or 0
                )
            ),
            "display": {
                "days": display_days,
                "available_days": available_days,
                "oldest": period_start,
                "range_options": list(RANGE_OPTIONS),
                "summaries_days": display_days,
            },
            "source": "dummy" if result.is_dummy else "outlook",
            "ai": ai_stats,
            "metrics": metrics,
        },
    }
    triage.decorate(view, triage_state)
    calendar_view = schedule.build(
        config, calendar_data, threads=view.get("threads") or []
    )
    schedule.decorate(view, calendar_view, config)
    view["effort_models"] = schedule.effort_model_options(config)
    view["default_effort_model"] = schedule.default_effort_model_id(config)
    triage.apply_effort(view, triage_state, config)
    view["range_summaries"] = triage.range_summaries(
        view.get("threads") or [], view, list(RANGE_OPTIONS)
    )
    # AI の入力は非表示を除いた visible_threads から作っている。
    # 非表示があるという理由だけで AI 要約を捨てない。
    visible_ids = {
        str(item.get("id")) for item in view.get("threads") or []
        if isinstance(item, dict) and not item.get("hidden")
    }
    visible_threads = [thread for thread in threads if thread.id in visible_ids]
    view["meta"]["metrics"]["quality"] = {
        **quality(visible_threads, view.get("counts") or counts),
        "act_zero": int((view.get("counts") or {}).get("act") or 0) == 0,
        "act_candidates": len(view.get("actions") or []),
    }
    view["meta"]["triage"] = {
        "hidden_threads": int((view.get("hidden") or {}).get("count") or 0),
        "hidden_cases": len((view.get("hidden") or {}).get("cases") or []),
        "visible_cases": len(view.get("cases") or []),
    }
    if preserve_summaries and preserved_summaries:
        # 設定保存の作り直しでは、AI の要約をAI を使わずに作った要約で置き換えない。
        # 分類と相手だけを更新し、要約は一時的に古いままにする。
        view.update(preserved_summaries)
    elif preserve_summaries_on_failure and preserved_summaries:
        # AI の要約を作れなかったときは、前回の要約を残す。
        if not llm_brief and "brief" in preserved_summaries:
            view["brief"] = preserved_summaries["brief"]
        if not llm_weekly and "weekly" in preserved_summaries:
            view["weekly"] = preserved_summaries["weekly"]
        if not llm_brief and not llm_weekly:
            for key in ("range_summaries", "report_lines"):
                if key in preserved_summaries:
                    view[key] = preserved_summaries[key]
    return view


def _scope_label(days: int) -> str:
    return "今日" if days == 1 else f"{days}日"


def _prompt_versions(client: LLMClient) -> dict[str, str]:
    return {
        "classify": client.prompt_version("classify"),
        "daily": client.prompt_version("daily"),
        "weekly": client.prompt_version("weekly"),
        "split": client.prompt_version("split"),
        "split_action": client.prompt_version("split_action"),
        "split_chain": client.prompt_version("split_chain"),
    }


def _panel_of(digest: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(digest, dict):
        return None
    keys = ("status", "headline", "overview", "activity", "report", "insights", "work", "bullets", "unknowns", "notice")
    return {key: digest.get(key) for key in keys}


def _thread_on_day(thread: Thread, day: str) -> bool:
    if thread.messages:
        return any(str(message.when or "")[:10] == day for message in thread.messages)
    return str(thread.last_at or "")[:10] == day


def _daily_digest(
    client: LLMClient,
    threads: list[Thread],
    config: dict[str, Any],
    day: str,
    generated: str,
    state: dict[str, Any] | None = None,
    schedule: dict[str, Any] | None = None,
) -> dict[str, Any]:
    day_threads = [thread for thread in threads if _thread_on_day(thread, day)]
    counts = counts_of(day_threads, config)
    if not day_threads:
        return {
            "date": day,
            "generated_at": generated,
            "source": "rule",
            "prompt_version": client.prompt_version("daily"),
            "status": "fallback",
            "headline": "この日はメール上の動きがない。",
            "activity": [],
            "report": [],
            "insights": [],
            "work": {"done": [], "received": [], "doing": [], "blocked": []},
            "bullets": [],
            "unknowns": ["会議や口頭の動きは含まれない。"],
            "notice": "メール記録なし",
            "counts": counts,
            "thread_ids": [],
        }
    groups = triage.group_threads([thread.to_view() for thread in day_threads], state)
    result = daily_brief(client, day_threads, counts, config, groups=groups, schedule=schedule)
    source = "ai"
    if result is None:
        result = build_brief(day_threads, counts, ai_available=False)
        source = "rule"
    return {
        **result,
        "date": day,
        "generated_at": generated,
        "source": source,
        "prompt_version": client.prompt_version("daily"),
        "counts": counts,
        "thread_ids": [thread.id for thread in day_threads[:50]],
    }


def _update_daily_digests(
    client: LLMClient,
    threads: list[Thread],
    config: dict[str, Any],
    generated: str,
    end: str,
    days: int,
    state: dict[str, Any] | None = None,
    schedule: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """メールの as_of を終点に、今日の日次を作り、足りない過去日を1日だけ補う。"""
    store = digest_store.load(config)
    today = digest_store.day_key(end) or digest_store.day_key(generated)
    version = client.prompt_version("daily")
    # 保持日数より前の不足日を数えると、作っては削除する繰り返しになる。
    window = min(max(1, int(days)), digest_store.KEEP_DAYS)
    if today:
        current = _daily_digest(client, threads, config, today, generated, state, schedule=schedule)
        old = (store.get("days") or {}).get(today) if isinstance(store.get("days"), dict) else None
        if (
            isinstance(old, dict)
            and old.get("source") == "ai"
            and old.get("prompt_version") == version
            and current.get("source") != "ai"
        ):
            current = old
        digest_store.put_day(store, today, current)
    missing = digest_store.missing_key(store, end or generated, window, prompt_version=version)
    if missing and missing != today:
        digest_store.put_day(
            store, missing, _daily_digest(client, threads, config, missing, generated, state)
        )
    digest_store.save(config, store)
    return digest_store.current_week(store, end or generated, window, prompt_version=version)


def _cfg_days(config: dict[str, Any]) -> int:
    ai = config.get("ai")
    ai_cfg = ai if isinstance(ai, dict) else {}
    sources = config.get("sources")
    source_cfg = sources if isinstance(sources, dict) else {}
    outlook = source_cfg.get("outlook")
    outlook_cfg = outlook if isinstance(outlook, dict) else {}
    try:
        return max(1, min(30, int(ai_cfg.get("organize_days") or outlook_cfg.get("overlap_days") or 7)))
    except (TypeError, ValueError):
        return 7


def _recent_threads(threads: list[Thread], end: str, days: int) -> list[Thread]:
    """要約に使うスレッドを直近 days 日に絞る。表示期間とは分ける。"""
    end_dt = parse_dt(end)
    if end_dt is None:
        return threads
    cutoff = calendar_start(end_dt, days)
    out: list[Thread] = []
    for thread in threads:
        when = thread_time(thread.last_at, thread.elapsed_days, end_dt)
        if when is None or cutoff <= when <= end_dt:
            out.append(thread)
    return out


def _cache_days(config: dict[str, Any]) -> int:
    sources = config.get("sources")
    source_cfg = sources if isinstance(sources, dict) else {}
    outlook = source_cfg.get("outlook")
    outlook_cfg = outlook if isinstance(outlook, dict) else {}
    try:
        return max(1, min(90, int(outlook_cfg.get("cache_days") or 30)))
    except (TypeError, ValueError):
        return 30


def _prompt_label(client: LLMClient) -> str:
    return f"{client.prompt_version('classify')}+{client.prompt_version('daily')}+{client.prompt_version('weekly')}+{client.prompt_version('split')}"


class _stage:
    def __init__(self, stages: dict[str, int], name: str):
        self.stages = stages
        self.name = name
        self.start = 0.0

    def __enter__(self) -> None:
        self.start = time.perf_counter()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.stages[self.name] = int((time.perf_counter() - self.start) * 1000)


def write_view(config: dict[str, Any], view: dict[str, Any]) -> Path:
    data_dir = app_data_dir(config)
    data_dir.mkdir(parents=True, exist_ok=True)
    from .search import revision
    from tempfile import NamedTemporaryFile

    path = data_dir / "view.json"
    view["search_revision"] = revision(view)
    content = json.dumps(view, ensure_ascii=False, indent=2)
    # 書き込み途中の断面を検索へ渡さない。
    stream = NamedTemporaryFile(dir=data_dir, delete=False, suffix=".tmp", mode="w", encoding="utf-8")
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(content)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return path


def load_view(config: dict[str, Any]) -> dict[str, Any] | None:
    path = app_data_dir(config) / "view.json"
    if not path.is_file():
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None
