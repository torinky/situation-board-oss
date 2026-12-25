"""LLM に渡す仕事と、返ってきた JSON の検証。"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any, Callable

from . import ai_fit
from .categories import category_defs, category_ids, category_order
from .classify import (

    completion_evidence,
    completion_names,
    enforce_direction_guard,
    extract_due,
    latest_body_text,
    reply_text,
    rule_counterpart,
    strip_quoted,
)
from .digest import note_importance, overview_from_notes
from .display_text import reason_fallback, sanitize_display_text
from .llm import LLMClient
from .models import Thread, parse_dt
from .schedule import (
    default_effort_model_id,
    effort_model_options,
    valid_effort_model,
)

COUNTERPARTS = {"team", "customer", "internal", "unknown"}
IMPORTANCE = {"high", "normal"}
BRIEF_KINDS = {"decision", "change", "waiting", "risk"}
WEEKLY_KINDS = {"risk", "waiting", "change", "done"}
SPLIT_KINDS = {"request", "question", "decision", "schedule", "fyi"}
# ルールの判定を変えたら上げる。分類キャッシュはこの版と identity の指紋で無効になる。
CLASSIFY_RULES_VERSION = "2026-12-24.1"
# スレッドのまとめ方を変えたら上げる。分類キャッシュはこの版でも無効になる。
THREAD_GROUPING_VERSION = "2026-12-05.2"
KIND_ALIASES = {
    "waiting": ("wait", "waiting", "follow_up", "followup", "hold", "pending", "stalled"),
    "risk": ("risk", "action", "todo", "blocker", "problem", "issue", "request", "question"),
    "change": ("change", "changed", "update", "decision", "decide", "schedule", "approval"),
    "done": ("done", "complete", "completed", "completion", "closed", "resolved"),
    "count": ("count", "trend", "summary", "total"),
    "decision": ("decision", "decide", "approval", "approve"),
}


def _normalize_kind(raw: str, kinds: set[str]) -> str:
    value = raw.strip().lower()
    if value in kinds:
        return value
    for target, aliases in KIND_ALIASES.items():
        if target in kinds and value in aliases:
            return target
    return ""


def _display_reason(value: Any, fallback: str) -> str:
    """画面に出す判断理由を日本語に保つ。

    AI や分類キャッシュは `act`、`wait`、`read` などの分類 ID を
    そのまま reason に入れることがある。文中、括弧の中、矢印の後ろに
    あるキーも除き、日本語が残らないときはルールの理由へ戻す。
    """
    return sanitize_display_text(value, fallback=fallback)[:120]


def _reason_fallback(thread: Thread) -> str:
    current = sanitize_display_text(getattr(thread, "reason", ""), fallback="")
    return current or reason_fallback(thread.category)


def _cfg(config: dict[str, Any]) -> dict[str, Any]:
    value = config.get("ai", {})
    return value if isinstance(value, dict) else {}


def _date_literal_in_text(value: str, text: str) -> bool:
    """AI が返した日付が、入力の本文に書かれた日付かどうか。"""
    parsed = parse_dt(value)
    if parsed is None or not text:
        return False
    day = parsed.date()
    year, month, date_ = day.year, day.month, day.day
    patterns = (
        rf"(?<!\d){year:04d}\s*[-/年]\s*0?{month}\s*[-/月]\s*0?{date_}\s*日?",
        rf"(?<!\d)0?{month}\s*月\s*0?{date_}\s*日",
        rf"(?<!\d)0?{month}\s*/\s*0?{date_}(?!\d)",
    )
    return any(re.search(pattern, text) for pattern in patterns)


def _valid_ai_due(due: Any, basis: Any, text: str, anchor: Any) -> str | None:
    """AI の期限が、本文の引用とメッセージ日付から再現できるか確かめる。

    `basis` は入力の部分文字列でなければならない。絶対日付は本文に書かれた
    日付であること、相対日付はメッセージ日付から計算し直して一致することを
    条件にする。入力にない日付は返さない。
    """
    if not isinstance(due, str) or not isinstance(basis, str):
        return None
    parsed = parse_dt(due.strip())
    if parsed is None:
        return None
    due_iso = parsed.date().isoformat()
    quote = basis.strip()
    if len(quote) < 2 or not text or quote not in text:
        return None
    anchor_dt = parse_dt(str(anchor or ""))
    if anchor_dt is None:
        return None
    # 相対の表現は、そのメッセージの日付を基準に戻したときだけ採用する。
    if extract_due(quote, anchor_dt.date()) == due_iso:
        return due_iso
    # 日付だけの引用は、期限の語を補って再解析する。
    if extract_due(f"期限 {quote}", anchor_dt.date()) == due_iso:
        return due_iso
    return None


def _identity(config: dict[str, Any]) -> dict[str, Any]:
    value = config.get("identity", {})
    return value if isinstance(value, dict) else {}


def _short(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= limit else text[: max(0, limit - 1)] + "…"


def _normalize_ai_quote(value: str) -> str:
    """AI の引用を比べるための正規化。全角半角と、改行を含む空白の差を消す。"""
    text = unicodedata.normalize("NFKC", value or "")
    return re.sub(r"\s+", "", text)


def _ai_completed(value: Any) -> bool:
    """AI の完了の真偽。真偽値と、文字列の小文字 true だけを受ける。"""
    if value is True:
        return True
    if isinstance(value, str) and value.strip() == "true":
        return True
    return False


def _message_when(message: Any) -> str:
    return str(getattr(message, "when", "") or "")


def _thread_payload(
    thread: Thread,
    *,
    with_subject: bool,
    with_excerpt: bool,
    max_excerpt: int = 1200,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    excerpt_cap = max(80, int(max_excerpt))
    sent = [m for m in thread.messages if getattr(m, "is_from_me", False)]
    received = [m for m in thread.messages if not getattr(m, "is_from_me", False)]
    sent_sorted = sorted(sent, key=_message_when)
    received_sorted = sorted(received, key=_message_when)
    last = thread.last_message
    item: dict[str, Any] = {
        "id": thread.id,
        "category_rule": thread.category,
        "counterpart_rule": thread.counterpart,
        "from_me": bool(getattr(last, "is_from_me", False)) if last is not None else thread.last_from == "自分",
        "addressed": thread.addressed,
        "unread": thread.unread,
        "message_count": thread.message_count,
        "importance_rule": thread.importance,
        "due_hint": thread.due,
        "ticket_refs": list(thread.ticket_refs),
        "my_sent_count": len(sent),
        "their_message_count": len(received),
        "my_last_sent_at": sent_sorted[-1].sent_at or sent_sorted[-1].received_at if sent_sorted else None,
        "my_recent_sent": [
            {"at": m.sent_at or m.received_at, "excerpt": _short(m.body, min(300, excerpt_cap))}
            for m in sent_sorted[-2:][::-1]
        ],
    }
    if received_sorted:
        latest = received_sorted[-1]
        item["latest_received"] = {
            "at": latest.received_at,
            "from": latest.sender_name,
            "excerpt": _short(latest.body, min(300, excerpt_cap)),
        }
    else:
        item["latest_received"] = None
    if sent_sorted:
        latest_sent = sent_sorted[-1]
        item["latest_outbound"] = {
            "at": latest_sent.sent_at or latest_sent.received_at,
            "excerpt": _short(latest_sent.body, min(300, excerpt_cap)),
            "closed": bool(getattr(thread, "latest_outbound_closed", False)),
            "intent": getattr(thread, "sent_last_intent", None),
        }
    else:
        item["latest_outbound"] = None
    item["open_items"] = {
        "owner": str(getattr(thread, "unresolved_owner", "none") or "none"),
        "inbound_requests": int(getattr(thread, "open_inbound_requests", 0) or 0),
        "outbound_promises": int(getattr(thread, "open_outbound_promises", 0) or 0),
        "outbound_requests": int(getattr(thread, "open_outbound_requests", 0) or 0),
    }
    if last is not None and getattr(last, "notice_source", None):
        item["notice"] = {
            "source": last.notice_source,
            "role": last.notice_role or "unknown",
            "reason": last.notice_reason or "unknown",
        }
    else:
        item["notice"] = None
    if last is not None:
        reply = reply_text(last, thread)
        me_names, other_names = completion_names(last, config or {})
        item["completion_rule"] = completion_evidence(
            last.body,
            me_names=me_names,
            other_names=other_names,
            from_me=last.is_from_me,
            reply=reply,
        )
    else:
        item["completion_rule"] = {"closed": False, "matched": [], "blockers": []}
    if with_subject:
        item["subject"] = thread.subject
    if with_excerpt:
        item["excerpt"] = thread.excerpt[:excerpt_cap]
    return item


def _counterpart_name(config: dict[str, Any], kind: str, current: str) -> str:
    if current and current != "unknown":
        return current
    ident = _identity(config)
    keys = {"team": "team_names", "customer": "customer_names", "internal": "internal_names"}
    names = ident.get(keys.get(kind, ""), [])
    if isinstance(names, list) and names:
        return str(names[0])
    return {"team": "チーム", "customer": "顧客", "internal": "社内"}.get(kind, "unknown")


def _apply_counterpart(thread: Thread, value: str, config: dict[str, Any]) -> str:
    """送信者ルールが決まっていれば、AI の値より優先する。"""
    last = thread.last_message
    rule = rule_counterpart(last, config) if last is not None else ""
    if rule:
        return rule
    return value if value in COUNTERPARTS else "unknown"


def _confidence_label(value: float) -> str:
    if value >= 0.75:
        return "high"
    if value >= 0.5:
        return "mid"
    return "low"


def _retag_after_direction_guard(thread: Thread) -> None:
    """向きの補正で分類が変わったとき、タグだけを分類に合わせ直す。"""
    remove = {"要返信", "返信待ち", "共有"}
    if thread.category != "read":
        # 完了の印は READ のときだけ残す。
        remove.add("完了")
    notice = bool(getattr(thread.last_message, "notice_source", None))
    thread.tags = [tag for tag in thread.tags if tag not in remove]
    if thread.category == "act":
        thread.tags.append("要返信")
    elif thread.category == "wait":
        thread.tags.append("返信待ち")
    elif thread.category == "read" and not notice:
        thread.tags.append("共有")
    if notice:
        thread.tags.append("通知")
    thread.tags = list(dict.fromkeys(thread.tags))[:6]


def _apply_classification(
    client: LLMClient, items: list[Any], threads: list[Thread], config: dict[str, Any]
) -> list[str]:
    by_id = {t.id: t for t in threads}
    applied: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        thread = by_id.get(str(item.get("id")))
        if thread is None:
            continue
        category = str(item.get("category") or "")
        if category not in category_ids(config):
            continue
        last = thread.last_message
        body = reply_text(last, thread) if last is not None else ""
        if last is not None:
            me_names, other_names = completion_names(last, config)
            rule = completion_evidence(
                last.body,
                me_names=me_names,
                other_names=other_names,
                from_me=last.is_from_me,
                reply=body,
            )
        else:
            rule = {"closed": False, "matched": [], "blockers": []}
        basis = item.get("completion_basis")
        ai_completed = _ai_completed(item.get("completed"))
        normalized_basis = _normalize_ai_quote(basis) if isinstance(basis, str) else ""
        valid_basis = (
            bool(normalized_basis)
            and len(normalized_basis) >= 2
            and normalized_basis in _normalize_ai_quote(body)
            and not rule["blockers"]
        )
        if ai_completed and valid_basis:
            if thread.closed_by_reply:
                thread.completion_source = "rule+ai"
                thread.completion_basis = basis.strip()[:120]
            else:
                thread.closed_by_reply = True
                thread.completion_source = "ai"
                thread.completion_basis = basis.strip()[:120]
                thread.completion_direction = (
                    "outbound" if last is not None and last.is_from_me else "inbound"
                )
                thread.evidence = basis.strip()[:120]
        # 完了したスレッドは、AI が act / wait と言っても read を維持する。
        # 回答が届いたスレッドは、AI が read / wait と言っても ACT に戻す。
        if thread.closed_by_reply:
            category = "read"
        elif thread.answered_by_reply:
            category = "act"
        kind = str(item.get("counterpart_type") or "unknown")
        if kind not in COUNTERPARTS:
            kind = "unknown"
        importance = str(item.get("importance") or "normal")
        if importance not in IMPORTANCE:
            importance = "normal"
        try:
            confidence = max(0.0, min(1.0, float(item.get("confidence") or 0.0)))
        except (TypeError, ValueError):
            confidence = 0.0
        evidence = item.get("evidence")
        if isinstance(evidence, str) and evidence and evidence not in thread.excerpt:
            evidence = None
        if evidence is not None and not isinstance(evidence, str):
            evidence = None
        due = item.get("due")
        due_basis = item.get("due_basis")
        source = f"{last.subject}\n{body}" if last is not None else ""
        anchor = last.when if last is not None else None
        ai_due = _valid_ai_due(due, due_basis, source, anchor)
        if ai_due and not thread.due:
            thread.due = ai_due
            thread.due_source = "ai"
            thread.due_basis = str(due_basis).strip()[:120]
        elif ai_due and ai_due == thread.due:
            thread.due_source = "rule+ai"
            thread.due_basis = str(due_basis).strip()[:120]
        tags = item.get("tags")
        if not isinstance(tags, list):
            tags = []
        tags = [str(x)[:16] for x in tags if str(x).strip()][:3]
        if thread.category == category:
            client.agreement += 1
        client.classified += 1
        client.confidence_total += confidence
        thread.category = category
        thread.counterpart = _counterpart_name(config, kind, str(item.get("counterpart") or ""))
        thread.importance = importance
        merged = list(dict.fromkeys([*thread.tags, *tags]))
        if thread.closed_by_reply:
            merged = [tag for tag in merged if tag not in {"要返信", "返信待ち"}]
            if "完了" not in merged:
                merged.append("完了")
        thread.tags = merged[:6]
        thread.decided_by = "llm"
        thread.confidence = _confidence_label(confidence)
        thread.reason = (
            (
                "AI 推定の完了。返信は不要。"
                if thread.completion_source == "ai"
                else "完了・感謝の返信。返信は不要。"
            )
            if thread.closed_by_reply
            else _display_reason(item.get("reason"), _reason_fallback(thread))
        )
        thread.evidence = evidence if evidence is not None else thread.evidence
        thread.effort_model = valid_effort_model(config, item.get("effort_model"))
        enforce_direction_guard(thread, config)
        _retag_after_direction_guard(thread)
        applied.append(thread.id)
    return applied


def _thread_output_estimate(item: dict[str, Any]) -> int:
    """1件を分類したときの出力トークンの見積り。

    期限や完了の根拠を引用する項目があるほど長くなる。
    実測が溜まるまでは、この値でバッチを分ける。
    """
    tokens = 80
    if item.get("due_hint"):
        tokens += 26
    rule = item.get("completion_rule")
    if isinstance(rule, dict) and rule.get("closed"):
        tokens += 36
    if item.get("latest_received"):
        tokens += 8
    return max(60, min(180, tokens))


def _batch_max_tokens(cap: int, output_need: int) -> int:
    """その件数を返すのに必要な出力枠。余裕を2割足し、設定の上限で切る。"""
    need = int(output_need * 1.2) + 64
    return max(128, min(max(128, cap), need))


def _payload_budget_for(
    client: LLMClient, config: dict[str, Any], task: str, max_tokens: int, *, reserve: int = 64
) -> int | None:
    """LLMClient が使えるなら、入力 JSON の上限を返す。偽クライアントでは None。"""
    method = getattr(client, "payload_budget", None)
    if callable(method):
        try:
            return method(task, max_tokens, reserve=reserve)
        except TypeError:
            return method(task, max_tokens)
    return None


def _prompt_version_for(client: LLMClient, config: dict[str, Any], task: str) -> str:
    method = getattr(client, "prompt_version", None)
    if callable(method):
        try:
            return str(method(task))
        except Exception:  # noqa: BLE001 - 見積り用の版が取れなくても処理を止めない
            pass
    return str(_cfg(config).get(f"{task}_prompt_version") or "")


def _pack_classify(
    client: LLMClient, threads: list[Thread], config: dict[str, Any], as_of: str
) -> list[dict[str, Any]]:
    """窓に収まる範囲で、1回に送るスレッドを詰める。

    件数だけで決めない。1件ずつの入力と必要な出力を見積り、
    入力 + 出力 + 余白がコンテキストに収まる最大の組を作る。
    入らないときは抜粋を短くし、それでも入らなければ1件だけ送る。
    """
    cfg = _cfg(config)
    cap = int(cfg.get("max_tokens_classify") or 1600)
    # 窓が不明なときは 8192 と仮定して詰めすぎない。実測は起動後の検査で行う。
    window = int(getattr(client, "context_window", 0) or 0) or 8192
    margin = int(getattr(client, "margin", 0) or 0)
    hint = ai_fit.classify_hint(config, client.prompt_version("classify"))
    output_hint = int(hint.get("out_per_item") or 0)
    max_items = int(cfg.get("classify_batch_size") or 0) or 50
    if int(hint.get("items_ceiling") or 0) > 1:
        max_items = min(max_items, int(hint["items_ceiling"]) - 1)
    max_items = max(1, max_items)
    base_excerpt = int(cfg.get("max_excerpt_chars") or 1200)
    subject = bool(cfg.get("send_subject", True))
    excerpt = bool(cfg.get("send_excerpt", True))
    input_cap = None
    cap_method = getattr(client, "input_token_cap", None)
    if callable(cap_method):
        try:
            input_cap = cap_method("classify")
        except Exception:  # noqa: BLE001
            input_cap = None

    plans: list[dict[str, Any]] = []
    chunk: list[Thread] = []
    # system プロンプトの分を先に確保する。ここを忘れると、窓が小さいときに必ず溢れる。
    base_in = 20 + int(client.system_tokens("classify") or 0)
    chunk_in = base_in
    chunk_out = 0

    def fits(prompt_tokens: int, output_tokens: int) -> bool:
        if len(chunk) >= max_items:
            return False
        if input_cap is not None and prompt_tokens > input_cap:
            return False
        return prompt_tokens + _batch_max_tokens(cap, output_tokens) + margin <= window

    def flush() -> None:
        nonlocal chunk, chunk_in, chunk_out
        if not chunk:
            return
        plans.append(
            {
                "threads": chunk,
                "estimate": chunk_in,
                "max_tokens": _batch_max_tokens(cap, chunk_out),
            }
        )
        chunk = []
        chunk_in = base_in
        chunk_out = 0

    for thread in threads:
        excerpt_cap = base_excerpt
        item = _thread_payload(
            thread,
            with_subject=subject,
            with_excerpt=excerpt,
            max_excerpt=excerpt_cap,
            config=config,
        )
        estimate = client.estimate_json(item)
        output = output_hint or _thread_output_estimate(item)
        if not fits(chunk_in + estimate, chunk_out + output):
            flush()
            # 1件でも入らないときは、抜粋を段階的に短くする。
            while excerpt_cap > 160 and not fits(chunk_in + estimate, chunk_out + output):
                excerpt_cap = max(160, excerpt_cap // 2)
                item = _thread_payload(
                    thread,
                    with_subject=subject,
                    with_excerpt=excerpt,
                    max_excerpt=excerpt_cap,
                    config=config,
                )
                estimate = client.estimate_json(item)
                output = output_hint or _thread_output_estimate(item)
        chunk.append(thread)
        chunk_in += estimate
        chunk_out += output
    flush()
    return plans


def _classify_batch(
    client: LLMClient,
    batch: list[Thread],
    config: dict[str, Any],
    *,
    as_of: str,
    max_tokens: int | None = None,
    depth: int = 0,
) -> tuple[list[str], str | None]:
    cfg = _cfg(config)
    max_excerpt = int(cfg.get("max_excerpt_chars") or 1200)
    payload = {
        "as_of": as_of,
        "categories": category_defs(config),
        "effort_models": effort_model_options(config),
        "default_effort_model": default_effort_model_id(config),
        "threads": [
            _thread_payload(
                t,
                with_subject=bool(cfg.get("send_subject", True)),
                with_excerpt=bool(cfg.get("send_excerpt", True)),
                max_excerpt=max_excerpt,
                config=config,
            )
            for t in batch
        ],
    }
    cap = int(max_tokens or cfg.get("max_tokens_classify") or 1600)
    call = client.chat_json("classify", payload, max_tokens=cap)
    usage = call.usage if isinstance(call.usage, dict) else {}
    try:
        prompt_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
        completion_tokens = int(usage.get("completion_tokens") or 0)
    except (TypeError, ValueError):
        prompt_tokens = completion_tokens = 0
    version = client.prompt_version("classify")
    cached = getattr(call, "cached", False)
    if call.ok and isinstance(call.data, dict):
        items = call.data.get("threads")
        if isinstance(items, list) and items:
            applied = _apply_classification(client, items, batch, config)
            if not cached:
                ai_fit.record_classify(
                    config,
                    version,
                    batch=len(batch),
                    applied=len(applied),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    ok=True,
                    truncated=bool(call.truncated),
                )
            # 途中で切れても、読めた分は残す。読めなかった分だけ半分にして拾う。
            if call.truncated and len(applied) < len(batch) and depth < 2:
                done = set(applied)
                rest = [t for t in batch if t.id not in done]
                middle = max(1, len(rest) // 2)
                left, left_error = _classify_batch(
                    client, rest[:middle], config, as_of=as_of, max_tokens=max_tokens, depth=depth + 1
                )
                right, right_error = _classify_batch(
                    client, rest[middle:], config, as_of=as_of, max_tokens=max_tokens, depth=depth + 1
                )
                return applied + left + right, left_error or right_error
            return applied, None
        client.fallback("classify_schema")
        reason = "schema"
    else:
        reason = call.error or "classify"
    if not cached:
        ai_fit.record_classify(
            config,
            version,
            batch=len(batch),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            ok=False,
            truncated=reason == "truncated",
            overflow=reason == "prompt_too_long",
        )
    # 入力が長すぎる・途中で切れた・形が違うときは、バッチを半分にして再試行する。
    if reason in {"prompt_too_long", "truncated", "invalid_json", "schema"} and len(batch) > 1 and depth < 2:
        middle = len(batch) // 2
        left, left_error = _classify_batch(
            client, batch[:middle], config, as_of=as_of, max_tokens=max_tokens, depth=depth + 1
        )
        right, right_error = _classify_batch(
            client, batch[middle:], config, as_of=as_of, max_tokens=max_tokens, depth=depth + 1
        )
        return left + right, left_error or right_error
    client.fallback(reason)
    return [], reason


def classify_threads(
    client: LLMClient,
    threads: list[Thread],
    config: dict[str, Any],
    *,
    as_of: str,
    progress: Callable[[int, int, str], None] | None = None,
    exclude_ids: set[str] | None = None,
    max_threads: int | None = None,
) -> dict[str, Any]:
    if not client.enabled() or not threads:
        return {"applied": 0, "ids": []}
    cfg = _cfg(config)
    limit = max(1, int(max_threads or cfg.get("max_threads_per_run") or 15))
    skip = exclude_ids or set()
    candidates = [t for t in threads if t.id not in skip]
    order = category_order(config)
    ordered = sorted(
        candidates,
        key=lambda t: (
            order.get(t.category, len(order)),
            -(t.elapsed_days or 0),
        ),
    )[:limit]
    applied: list[str] = []
    errors: list[str] = []
    plans = _pack_classify(client, ordered, config, as_of)
    for plan in plans:
        if progress:
            progress(len(applied), len(ordered), "分類")
        ids, error = _classify_batch(
            client,
            plan["threads"],
            config,
            as_of=as_of,
            max_tokens=int(plan.get("max_tokens") or 0) or None,
        )
        applied.extend(ids)
        if error:
            errors.append(error)
    if progress:
        progress(len(ordered), len(ordered), "分類")
    result: dict[str, Any] = {"applied": len(applied), "ids": applied}
    if errors and not applied:
        result["error"] = errors[0]
    elif errors:
        # 一部だけ適用できた。表示側が失敗を隠さないように理由を残す。
        result["partial_error"] = errors[0]
    return result


def _context_value(value: Any) -> Any:
    """指紋を作るための安定した値。順序の違いを無視する。"""
    if isinstance(value, dict):
        return {str(key): _context_value(item) for key, item in sorted(value.items())}
    if isinstance(value, (list, tuple, set)):
        return sorted(str(_context_value(item)) for item in value)
    return str(value)


def classification_context_fingerprint(config: dict[str, Any]) -> str:
    """identity、ルール版、スレッドのまとめ方の版から作る分類キャッシュの文脈指紋。"""
    identity = config.get("identity", {}) if isinstance(config.get("identity"), dict) else {}
    payload = {
        "rules": CLASSIFY_RULES_VERSION,
        "thread_grouping": THREAD_GROUPING_VERSION,
        "identity": _context_value(identity),
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _classification_signature(
    context: str,
    thread_id: str,
    subject: str,
    message_count: int,
    excerpt: str,
    *,
    addressed: str | None,
    last_from_me: bool,
    has_outbound: bool,
    request_body: bool,
) -> str:
    """分類に影響する向き・所有権の入力も含めた署名。"""
    payload = [
        context,
        thread_id,
        subject,
        str(message_count),
        excerpt,
        addressed or "",
        "1" if last_from_me else "0",
        "1" if has_outbound else "0",
        "1" if request_body else "0",
    ]
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def thread_signature(
    thread: Thread,
    config: dict[str, Any] | None = None,
    *,
    fingerprint: str | None = None,
) -> str:
    """分類を再利用してよいかの目印。文脈、件名、本文、通数と向きが変われば変わる。"""
    context = fingerprint if fingerprint is not None else classification_context_fingerprint(config or {})
    last = thread.last_message
    return _classification_signature(
        context,
        thread.id,
        thread.subject,
        thread.message_count,
        thread.excerpt,
        addressed=thread.addressed,
        last_from_me=bool(last is not None and last.is_from_me),
        has_outbound=any(message.is_from_me for message in thread.messages),
        request_body=bool(thread.request_body),
    )


def _view_signature(
    item: dict[str, Any],
    config: dict[str, Any] | None = None,
    *,
    fingerprint: str | None = None,
) -> str:
    context = fingerprint if fingerprint is not None else classification_context_fingerprint(config or {})
    messages = item.get("messages") if isinstance(item.get("messages"), list) else []
    if messages and isinstance(messages[-1], dict):
        last_from_me = bool(messages[-1].get("from_me"))
    else:
        last_from_me = item.get("last_from") == "自分"
    has_outbound = any(
        isinstance(message, dict) and bool(message.get("from_me"))
        for message in messages
    )
    return _classification_signature(
        context,
        str(item.get("id") or ""),
        str(item.get("subject") or ""),
        int(item.get("message_count") or 0),
        str(item.get("excerpt") or ""),
        addressed=str(item.get("addressed") or "") or None,
        last_from_me=last_from_me,
        has_outbound=has_outbound,
        request_body=bool(item.get("request_body")),
    )


def classification_entry(
    thread: Thread, prompt_version: str = "", config: dict[str, Any] | None = None
) -> dict[str, Any]:
    fingerprint = classification_context_fingerprint(config or {})
    return {
        "signature": thread_signature(thread, config, fingerprint=fingerprint),
        "context_fingerprint": fingerprint,
        "prompt_version": prompt_version,
        "category": thread.category,
        "counterpart": thread.counterpart,
        "importance": thread.importance,
        "due": thread.due,
        "due_source": thread.due_source,
        "due_basis": thread.due_basis,
        "completion_source": thread.completion_source,
        "completion_basis": thread.completion_basis,
        "tags": list(thread.tags),
        "decided_by": thread.decided_by,
        "confidence": thread.confidence,
        "reason": thread.reason,
        "evidence": thread.evidence,
        "effort_model": thread.effort_model,
    }


def load_classification_cache(
    view: dict[str, Any] | None, config: dict[str, Any] | None = None
) -> dict[str, Any]:
    """前回の view.json から、AI 分類の再利用分を取り出す。"""
    if not isinstance(view, dict):
        return {}
    threads = view.get("threads")
    if not isinstance(threads, list):
        return {}
    meta = view.get("meta") if isinstance(view.get("meta"), dict) else {}
    versions = meta.get("prompt_versions") if isinstance(meta.get("prompt_versions"), dict) else {}
    version = str(versions.get("classify") or meta.get("prompt_version") or "")
    fingerprint = str(meta.get("classification_context") or "")
    if not fingerprint:
        # 文脈指紋を持たない古い view は、identity が変わったかを判定できない。
        # 古い分類を戻さず、一度だけ作り直す。
        fingerprint = "legacy"
    cache: dict[str, Any] = {}
    for item in threads:
        if not isinstance(item, dict) or item.get("decided_by") != "llm":
            continue
        thread_id = str(item.get("id") or "")
        if not thread_id:
            continue
        cache[thread_id] = {
            "signature": _view_signature(item, fingerprint=fingerprint),
            "context_fingerprint": fingerprint,
            "prompt_version": version,
            "category": item.get("category"),
            "counterpart": item.get("counterpart"),
            "importance": item.get("importance"),
            "due": item.get("due"),
            "due_source": item.get("due_source"),
            "due_basis": item.get("due_basis"),
            "completion_source": item.get("completion_source"),
            "completion_basis": item.get("completion_basis"),
            "tags": item.get("tags") if isinstance(item.get("tags"), list) else [],
            "decided_by": "llm",
            "confidence": item.get("confidence"),
            "reason": item.get("reason"),
            "evidence": item.get("evidence"),
            "effort_model": item.get("effort_model"),
        }
    return cache


def apply_classification_cache(
    threads: list[Thread], cache: dict[str, Any] | None, config: dict[str, Any] | None = None
) -> list[str]:
    """view.json に残した AI 分類を、内容が同じスレッドへ戻す。

    戻り値は実際に戻せたスレッド ID。内容が変わったスレッドは含めない。
    """
    if not isinstance(cache, dict):
        return []
    try:
        current_version = LLMClient(config or {}).prompt_version("classify")
    except Exception:  # noqa: BLE001 - 版を読めないときは再利用しない
        current_version = ""
    current_context = classification_context_fingerprint(config or {})
    applied: list[str] = []
    for thread in threads:
        entry = cache.get(thread.id)
        if not isinstance(entry, dict):
            continue
        saved_version = str(entry.get("prompt_version") or "")
        if not current_version or saved_version != current_version:
            continue
        saved_context = entry.get("context_fingerprint")
        if not saved_context or str(saved_context) != current_context:
            continue
        if entry.get("signature") != thread_signature(thread, config):
            continue
        category = str(entry.get("category") or "")
        if category not in category_ids(config):
            continue
        last = thread.last_message
        body = reply_text(last, thread) if last is not None else ""
        if last is not None:
            me_names, other_names = completion_names(last, config or {})
            rule = completion_evidence(
                last.body,
                me_names=me_names,
                other_names=other_names,
                from_me=last.is_from_me,
                reply=body,
            )
        else:
            rule = {"closed": False, "matched": [], "blockers": []}
        completion_source = str(entry.get("completion_source") or "")
        completion_basis = entry.get("completion_basis")
        normalized_basis = (
            _normalize_ai_quote(completion_basis)
            if isinstance(completion_basis, str)
            else ""
        )
        if (
            completion_source == "ai"
            and len(normalized_basis) >= 2
            and normalized_basis in _normalize_ai_quote(body)
            and not rule["blockers"]
        ):
            was_closed = thread.closed_by_reply
            thread.closed_by_reply = True
            thread.completion_source = "ai"
            thread.completion_basis = completion_basis.strip()[:120]
            if not was_closed:
                thread.completion_direction = (
                    "outbound" if last is not None and last.is_from_me else "inbound"
                )
        elif thread.closed_by_reply and completion_source == "rule+ai":
            if (
                len(normalized_basis) >= 2
                and normalized_basis in _normalize_ai_quote(body)
            ):
                thread.completion_source = "rule+ai"
                thread.completion_basis = completion_basis.strip()[:120]
        if thread.closed_by_reply:
            category = "read"
        elif thread.answered_by_reply:
            category = "act"
        thread.category = category
        counterpart = str(entry.get("counterpart") or "unknown")
        thread.counterpart = _apply_counterpart(thread, counterpart, config or {})
        importance = str(entry.get("importance") or "normal")
        thread.importance = importance if importance in IMPORTANCE else "normal"
        due = entry.get("due")
        due_source = entry.get("due_source")
        due_basis = entry.get("due_basis")
        if isinstance(due, str) and due.strip():
            due = due.strip()
            last = thread.last_message
            source = f"{last.subject}\n{latest_body_text(last.body)}" if last is not None else ""
            anchor = last.when if last is not None else None
            if due_source == "ai":
                # AI だけが推定した期限は、引用とメッセージ日付から再現できるときだけ戻す。
                if not thread.due and _valid_ai_due(due, due_basis, source, anchor):
                    thread.due = due
                    thread.due_source = "ai"
                    thread.due_basis = str(due_basis).strip()[:120]
            elif due == thread.due:
                thread.due_source = (
                    due_source if due_source in {"rule", "rule+ai"} else thread.due_source
                )
                if isinstance(due_basis, str) and due_basis.strip():
                    thread.due_basis = due_basis.strip()[:120]
        tags = entry.get("tags")
        thread.tags = [str(x) for x in tags][:6] if isinstance(tags, list) else thread.tags
        if thread.closed_by_reply:
            thread.tags = [tag for tag in thread.tags if tag not in {"要返信", "返信待ち"}]
            if "完了" not in thread.tags:
                thread.tags.append("完了")
        thread.decided_by = "llm"
        confidence = str(entry.get("confidence") or "")
        thread.confidence = confidence if confidence in {"high", "mid", "low"} else None
        thread.reason = (
            (
                "AI 推定の完了。返信は不要。"
                if thread.completion_source == "ai"
                else "完了・感謝の返信。返信は不要。"
            )
            if thread.closed_by_reply
            else _display_reason(entry.get("reason"), _reason_fallback(thread))
        )
        evidence = entry.get("evidence")
        if isinstance(evidence, str) and evidence and evidence in thread.excerpt:
            thread.evidence = evidence
        thread.effort_model = valid_effort_model(config, entry.get("effort_model"))
        enforce_direction_guard(thread, config)
        _retag_after_direction_guard(thread)
        applied.append(thread.id)
    return applied


def _day_note_texts(value: Any, limit: int, text_limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value[:limit]:
        text = item.get("text") if isinstance(item, dict) else item
        if not isinstance(text, str):
            continue
        text = _short(text, text_limit)
        if text:
            out.append(text)
    return out


def _compact_days(
    days: list[dict[str, Any]] | None,
    *,
    note_limit: int = 5,
    text_limit: int = 100,
) -> list[dict[str, Any]]:
    """週次要約に渡す日次データを、判断に必要な文字だけへ削る。

    日次パネルをそのまま7日分渡すと、スレッドを削っても入力が窓に収まらず、
    週次だけが失敗する。overview と4状態の短文に限定する。
    """
    out: list[dict[str, Any]] = []
    for day in days or []:
        if not isinstance(day, dict):
            continue
        overview = day.get("overview") if isinstance(day.get("overview"), dict) else {}
        work = day.get("work") if isinstance(day.get("work"), dict) else {}
        overview_work = overview.get("work") if isinstance(overview.get("work"), dict) else {}
        item: dict[str, Any] = {
            "date": day.get("date"),
            "headline": _short(str(day.get("headline") or ""), text_limit),
            "counts": day.get("counts") if isinstance(day.get("counts"), dict) else {},
            "overview": {
                key: _short(str(overview.get(key) or ""), text_limit)
                for key in ("activity", "report", "insights")
            },
            "work": {
                key: _day_note_texts(work.get(key), note_limit, text_limit)
                for key in ("done", "received", "doing", "blocked")
            },
        }
        item["overview"]["work"] = {
            key: _short(str(overview_work.get(key) or ""), text_limit)
            for key in ("done", "received", "doing", "blocked")
        }
        out.append(item)
    return out


def _stable_days(days: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """キャッシュキーを揺らす生成時刻だけを除いた日次要約を返す。"""
    volatile = {"generated_at", "updated_at", "saved_at", "built_at"}
    out: list[dict[str, Any]] = []
    for day in days or []:
        if not isinstance(day, dict):
            continue
        out.append({key: value for key, value in day.items() if key not in volatile})
    return out


def _summary_plans(
    total: int,
    base_excerpt: int,
    *,
    has_days: bool,
) -> list[dict[str, Any]]:
    """大きい入力から小さい入力への候補。

    最初から小さくしない。成功した大きさを覚え、その少し上から試す。
    失敗したときだけ、この候補を下へたどる。
    """
    counts = list(
        dict.fromkeys(
            [
                total,
                max(1, total * 3 // 4),
                max(1, total // 2),
                max(1, total // 3),
                max(1, total // 4),
                max(1, total // 6),
                max(1, total // 8),
                1,
            ]
        )
    )
    excerpt_caps = [base_excerpt, 800, 600, 450, 300, 220, 160, 120]
    day_modes: list[Any] = [None, None, None, (5, 120), (5, 100), (3, 80), (2, 60), (1, 45)]
    if not has_days:
        day_modes = [None] * len(counts)
    out: list[dict[str, Any]] = []
    seen: set[tuple[int, int, str]] = set()
    for index, count in enumerate(counts):
        excerpt = min(base_excerpt, excerpt_caps[min(index, len(excerpt_caps) - 1)])
        day_mode = day_modes[min(index, len(day_modes) - 1)]
        key = (count, excerpt, repr(day_mode))
        if key in seen:
            continue
        seen.add(key)
        out.append({"count": count, "excerpt": excerpt, "day_mode": day_mode})
    return out


def _summary_cases(
    groups: list[dict[str, Any]] | None,
    selected: list[Thread],
    case_limit: int | None = None,
) -> list[dict[str, Any]]:
    """選んだスレッドに対応する案件の束だけを返す。

    案件の束は全スレッド分をそのまま入れると、件数を減らしても入力上限を超える。
    対応する thread_id があるものへ絞り、残りは候補の順に件数で抑える。
    """
    if not groups:
        return []
    selected_ids = {str(thread.id) for thread in selected}
    matched: list[dict[str, Any]] = []
    generic: list[dict[str, Any]] = []
    for group in groups:
        if not isinstance(group, dict):
            continue
        ids = group.get("thread_ids")
        if isinstance(ids, list) and ids:
            if any(str(item) in selected_ids for item in ids):
                matched.append(group)
        else:
            generic.append(group)
    if matched:
        out = matched + generic[: max(1, len(selected))]
    elif generic:
        out = generic[: max(1, len(selected))]
    else:
        out = []
    if case_limit is not None:
        out = out[: max(0, int(case_limit))]
    return out


def _summary_call(
    client: LLMClient,
    task: str,
    threads: list[Thread],
    counts: dict[str, int],
    config: dict[str, Any],
    *,
    limit: int,
    max_tokens: int,
    days: list[dict[str, Any]] | None = None,
    groups: list[dict[str, Any]] | None = None,
    schedule: dict[str, Any] | None = None,
) -> Any:
    cfg = _cfg(config)
    base_excerpt = int(cfg.get("max_excerpt_chars") or 1200)
    subject = bool(cfg.get("send_subject", True))
    excerpt = bool(cfg.get("send_excerpt", True))
    total = min(limit, len(threads))
    days = _stable_days(days)

    def payload_of(plan: dict[str, Any]) -> dict[str, Any]:
        day_mode = plan.get("day_mode")
        day_source = days or []
        days_keep = plan.get("days_keep")
        if days_keep is not None:
            keep = max(0, int(days_keep))
            day_source = day_source[-keep:] if keep > 0 else []
        if day_mode is None:
            day_payload = day_source
        elif isinstance(day_mode, tuple):
            day_payload = _compact_days(day_source, note_limit=day_mode[0], text_limit=day_mode[1])
        else:
            day_payload = []
        selected = threads[: int(plan["count"])]
        payload = {
            "counts": counts,
            "cases": _summary_cases(
                groups, selected, case_limit=plan.get("case_limit")
            ),
            "days": day_payload,
            "threads": [
                _thread_payload(
                    t,
                    with_subject=subject,
                    with_excerpt=excerpt,
                    max_excerpt=int(plan["excerpt"]),
                )
                for t in selected
            ],
        }
        if schedule is not None and plan.get("schedule", True):
            payload["schedule"] = schedule
        return payload

    base_plans = _summary_plans(total, base_excerpt, has_days=bool(days))
    specs: list[dict[str, Any]] = []
    for plan in base_plans:
        specs.append({**plan, "schedule": True})
        if schedule is not None:
            # 予定の情報が入力上限を圧迫するときは、予定を外した候補も試す。
            specs.append({**plan, "schedule": False})
    if days and base_plans:
        # 日次要約の量だけで入力上限を超えるときは、直近の日だけに減らし、
        # 最後は日次要約を外してスレッドだけで作る候補も試す。
        smallest = {
            "count": 1,
            "excerpt": min(base_excerpt, 120),
            "day_mode": (1, 45),
        }
        for keep in (3, 1, 0):
            if keep > 0 and keep >= len(days):
                continue
            specs.append({**smallest, "schedule": True, "days_keep": keep})
            if schedule is not None:
                specs.append({**smallest, "schedule": False, "days_keep": keep})
    plans: list[dict[str, Any]] = []
    for plan in specs:
        payload = payload_of(plan)
        plans.append({**plan, "payload": payload, "estimate": client.estimate_json(payload)})
    if not plans:
        return None
    plans.sort(key=lambda item: int(item["estimate"]), reverse=True)

    prompt_version = client.prompt_version(task)
    full = int(plans[0]["estimate"])
    target = ai_fit.target(config, task, prompt_version, full)
    budget = _payload_budget_for(client, config, task, max_tokens, reserve=64)
    if budget is not None:
        target = min(target, budget)
    start = 0
    while start + 1 < len(plans) and int(plans[start]["estimate"]) > target:
        start += 1

    def attempt(index: int) -> Any:
        plan = plans[index]
        call = client.chat_json(task, plan["payload"], max_tokens=max_tokens)
        usage = call.usage if isinstance(call.usage, dict) else {}
        try:
            actual = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
            completion = int(usage.get("completion_tokens") or 0)
        except (TypeError, ValueError):
            actual = 0
            completion = 0
        note = getattr(client, "note_summary_plan", None)
        if callable(note):
            payload = plan["payload"]
            try:
                note(
                    task,
                    plan_index=index,
                    plan_count=len(plans),
                    thread_count=len(payload.get("threads") or []),
                    case_count=len(payload.get("cases") or []),
                    day_count=len(payload.get("days") or []),
                    excerpt_chars=int(plan["excerpt"]),
                    day_mode=plan.get("day_mode"),
                    days_keep=plan.get("days_keep"),
                    has_schedule="schedule" in payload,
                    estimate=int(plan["estimate"]),
                    target=int(target),
                    budget=int(budget) if budget is not None else None,
                    max_tokens=int(max_tokens),
                    ok=bool(call.ok),
                    error=call.error,
                    prompt_tokens=actual,
                    completion_tokens=completion,
                )
            except Exception:  # noqa: BLE001 - 診断で要約を止めない
                pass
        if call.ok and not getattr(call, "cached", False):
            ai_fit.record(
                config,
                task,
                prompt_version,
                estimate=int(plan["estimate"]),
                actual=actual,
                ok=True,
            )
        elif call.error == "prompt_too_long":
            ai_fit.record(
                config,
                task,
                prompt_version,
                estimate=int(plan["estimate"]),
                ok=False,
                overflow=True,
            )
        return call

    call = attempt(start)
    if call.ok:
        return call
    if call.error == "reasoning_only":
        # thinking が出力を食い切る場合は、入力を削らず出力枠を広げて同じ大きさを試す。
        max_tokens = max(max_tokens, min(4096, int((client.context_window or 4096) * 0.6)))
        call = attempt(start)
        if call.ok:
            return call
    if call.error not in {"prompt_too_long", "truncated", "invalid_json"}:
        return call

    # 失敗したら、小さい候補の中央から試す。成功したら、その一つ上も1回だけ試す。
    low = start + 1
    high = len(plans) - 1
    while low <= high:
        index = (low + high) // 2
        trial = attempt(index)
        if trial.ok:
            if index - 1 > start:
                bigger = attempt(index - 1)
                if bigger.ok:
                    return bigger
            return trial
        if trial.error in {"prompt_too_long", "truncated", "invalid_json"}:
            low = index + 1
        else:
            return trial
    return call


def _valid_notes(value: Any, threads: list[Thread], limit: int) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    by_id = {t.id: t for t in threads}
    out: list[dict[str, Any]] = []
    for item in value[:limit]:
        if not isinstance(item, dict):
            continue
        text = sanitize_display_text(item.get("text"), fallback="")
        if not text:
            continue
        thread_id = item.get("thread_id")
        thread = by_id.get(str(thread_id)) if thread_id else None
        evidence = item.get("evidence")
        if thread is None:
            evidence = None
        elif isinstance(evidence, str) and evidence and evidence not in thread.excerpt:
            evidence = None
        if evidence is not None and not isinstance(evidence, str):
            evidence = None
        confidence = str(item.get("confidence") or "")
        out.append(
            {
                "text": text[:180],
                "thread_id": thread.id if thread else None,
                "evidence": evidence,
                "confidence": confidence if confidence in {"high", "mid", "low"} else None,
                "importance": note_importance(thread),
            }
        )
    return out


def _valid_work(value: Any, threads: list[Thread]) -> dict[str, list[dict[str, Any]]]:
    """週次・日次の仕事の4状態。入力にない ID と根拠は捨てる。"""
    out: dict[str, list[dict[str, Any]]] = {"done": [], "received": [], "doing": [], "blocked": []}
    if not isinstance(value, dict):
        return out
    for key in out:
        out[key] = _valid_notes(value.get(key), threads, 5)
    return out


def _valid_overview(
    value: Any,
    activity: list[dict[str, Any]],
    report: list[dict[str, Any]],
    insights: list[dict[str, Any]],
    work: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    fallback = overview_from_notes(activity, report, insights, work)
    if not isinstance(value, dict):
        return fallback
    out: dict[str, Any] = {}
    for key in ("activity", "report", "insights"):
        text = sanitize_display_text(value.get(key), fallback="")
        out[key] = text[:120] if text else fallback[key]
    raw_work = value.get("work")
    work_out: dict[str, str | None] = {}
    for key in ("done", "received", "doing", "blocked"):
        text = sanitize_display_text(
            raw_work.get(key) if isinstance(raw_work, dict) else None, fallback=""
        )
        work_out[key] = text[:120] if text else fallback["work"][key]
    out["work"] = work_out
    return out


def _brief_result(call: Any, threads: list[Thread], kinds: set[str], limit: int) -> dict[str, Any] | None:
    if call is None or not call.ok or not isinstance(call.data, dict):
        return None
    headline = sanitize_display_text(call.data.get("headline"), fallback="")
    bullets = _valid_bullets(call.data.get("bullets"), threads, kinds, limit)
    activity = _valid_notes(call.data.get("activity"), threads, 5)
    report = _valid_notes(call.data.get("report"), threads, 3)
    insights = _valid_notes(call.data.get("insights"), threads, 4)
    work = _valid_work(call.data.get("work"), threads)
    has_work = any(work.values())
    if not bullets and not activity and not report and not insights and not has_work:
        return None
    if not headline:
        # 見出しだけ空のときは、先頭の文から作る。
        candidates = bullets or activity or report or insights or work["done"] or work["received"] or work["doing"] or work["blocked"]
        first = candidates[0]["text"] if candidates else "今日の整理"
        headline = first[:80]
    unknowns = call.data.get("unknowns")
    unknown_texts = (
        [
            text
            for text in (
                sanitize_display_text(x, fallback="")[:120] for x in unknowns[:5]
            )
            if text
        ]
        if isinstance(unknowns, list)
        else []
    )
    return {
        "status": "ok",
        "headline": headline[:160],
        "overview": _valid_overview(call.data.get("overview"), activity, report, insights, work),
        "activity": activity,
        "report": report,
        "insights": insights,
        "work": work,
        "bullets": bullets,
        "unknowns": unknown_texts,
        "notice": None,
    }


def daily_brief(
    client: LLMClient,
    threads: list[Thread],
    counts: dict[str, int],
    config: dict[str, Any],
    *,
    groups: list[dict[str, Any]] | None = None,
    schedule: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    if not client.enabled() or not threads:
        return None
    cfg = _cfg(config)
    order = category_order(config)
    ordered = sorted(
        threads,
        key=lambda t: (
            t.elapsed_days if t.elapsed_days is not None else 99,
            order.get(t.category, len(order)),
        ),
    )
    call = _summary_call(
        client,
        "daily",
        ordered,
        counts,
        config,
        limit=30,
        max_tokens=int(cfg.get("max_tokens_daily") or 2600),
        groups=groups,
        schedule=schedule,
    )
    result = _brief_result(call, threads, BRIEF_KINDS, 7)
    if result is None and len(ordered) > 8:
        call = _summary_call(
            client,
            "daily",
            ordered,
            counts,
            config,
            limit=8,
            max_tokens=int(cfg.get("max_tokens_daily") or 2600),
            groups=groups,
            schedule=schedule,
        )
        result = _brief_result(call, threads, BRIEF_KINDS, 7)
    if result is None:
        client.fallback("daily_schema")
        return None
    return result


def weekly_summary(
    client: LLMClient,
    threads: list[Thread],
    counts: dict[str, int],
    config: dict[str, Any],
    *,
    days: list[dict[str, Any]] | None = None,
    groups: list[dict[str, Any]] | None = None,
    schedule: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    if not client.enabled() or not threads:
        return None
    cfg = _cfg(config)
    order = category_order(config)
    ordered = sorted(
        threads,
        key=lambda t: (order.get(t.category, len(order)), -(t.elapsed_days or 0)),
    )
    call = _summary_call(
        client,
        "weekly",
        ordered,
        counts,
        config,
        limit=50,
        max_tokens=int(cfg.get("max_tokens_weekly") or 3200),
        days=days,
        groups=groups,
        schedule=schedule,
    )
    result = _brief_result(call, threads, WEEKLY_KINDS, 8)
    if result is None and len(ordered) > 10:
        call = _summary_call(
            client,
            "weekly",
            ordered,
            counts,
            config,
            limit=10,
            max_tokens=int(cfg.get("max_tokens_weekly") or 3200),
            days=days,
            groups=groups,
            schedule=schedule,
        )
        result = _brief_result(call, threads, WEEKLY_KINDS, 8)
    if result is None:
        client.fallback("weekly_schema")
        return None
    if days is not None and len(days) < 7:
        note = f"日次が{len(days)}/7日分。足りない日はメールから補っていない。"
        unknowns = result.get("unknowns") if isinstance(result.get("unknowns"), list) else []
        result["unknowns"] = (unknowns + [note])[:5]
    return result


def _valid_bullets(value: Any, threads: list[Thread], kinds: set[str], limit: int) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    by_id = {t.id: t for t in threads}
    out: list[dict[str, Any]] = []
    for item in value[:limit]:
        if not isinstance(item, dict):
            continue
        kind = _normalize_kind(str(item.get("kind") or ""), kinds)
        text = sanitize_display_text(item.get("text"), fallback="")
        if not kind or not text:
            continue
        thread_id = item.get("thread_id")
        thread = by_id.get(str(thread_id)) if thread_id else None
        evidence = item.get("evidence")
        if thread and isinstance(evidence, str) and evidence and evidence not in thread.excerpt:
            evidence = None
        if evidence is not None and not isinstance(evidence, str):
            evidence = None
        out.append(
            {
                "kind": kind,
                "text": text[:180],
                "thread_id": thread.id if thread else None,
                "evidence": evidence,
                "confidence": None,
                "importance": note_importance(thread),
            }
        )
    return out


def _split_call(client: LLMClient, candidates: list[Thread], config: dict[str, Any]) -> Any:
    cfg = _cfg(config)
    base_excerpt = int(cfg.get("max_excerpt_chars") or 1200)
    subject = bool(cfg.get("send_subject", True))
    attempts = [
        (candidates, base_excerpt),
        (candidates[:2], min(base_excerpt, 500)),
        (candidates[:1], min(base_excerpt, 300)),
    ]
    last = None
    for group, max_excerpt in attempts:
        if not group:
            continue
        payload = {
            "threads": [
                _thread_payload(t, with_subject=subject, with_excerpt=True, max_excerpt=max_excerpt)
                for t in group
            ]
        }
        last = client.chat_json("split", payload, max_tokens=int(cfg.get("max_tokens_split") or 1600))
        if last.ok:
            return last
        if last.error not in {"prompt_too_long", "truncated", "invalid_json"}:
            break
    return last


def _apply_split_action(topic: dict[str, Any], data: dict[str, Any], text: str) -> None:
    kind = str(data.get("kind") or "")
    if kind not in SPLIT_KINDS:
        kind = str(topic.get("kind") or "fyi")
    who = str(data.get("who_acts") or "")
    if who not in {"me", "other", "unknown"}:
        who = str(topic.get("who_acts") or "unknown")
    action = data.get("action_needed")
    if not isinstance(action, bool):
        action = who == "me" or kind in {"request", "question", "decision"}
    due = data.get("due_hint")
    due_iso = None
    if isinstance(due, str) and due.strip():
        parsed = parse_dt(due.strip())
        due_iso = parsed.date().isoformat() if parsed else None
    if due_iso and due_iso != topic.get("due_hint") and not _date_literal_in_text(due_iso, text):
        due_iso = None
    evidence = data.get("evidence")
    if not isinstance(evidence, str) or not evidence or evidence not in text:
        evidence = None
    try:
        confidence = max(0.0, min(1.0, float(data.get("confidence") or 0.0)))
    except (TypeError, ValueError):
        confidence = 0.0
    reason = sanitize_display_text(data.get("reason"), fallback="")[:120]
    previous_reason = sanitize_display_text(topic.get("action_reason"), fallback="")
    topic.update(
        {
            "kind": kind,
            "who_acts": who,
            "action_needed": action,
            "action_reason": reason or previous_reason or None,
            "action_confidence": confidence,
            "evidence": evidence,
            "decided_by": "llm",
        }
    )
    if due_iso:
        topic["due_hint"] = due_iso


def _summarize_split(split: dict[str, Any]) -> None:
    topics = split.get("topics")
    if not isinstance(topics, list):
        return
    action_count = sum(1 for topic in topics if isinstance(topic, dict) and topic.get("action_needed"))
    split["action_count"] = action_count
    split["summary"] = f"要処置 {action_count} / 話題 {len(topics)}"
    split["decided_by"] = (
        "llm" if any(isinstance(topic, dict) and topic.get("decided_by") == "llm" for topic in topics) else "rule"
    )
    split["note"] = (
        f"要処置 {action_count} 件。1通ずつ確認した候補。"
        if action_count
        else "要処置は見つからない。共有・参考の候補。"
    )


def _split_chain_payload(
    split: dict[str, Any],
    thread: Thread,
    config: dict[str, Any],
    *,
    max_units: int,
    topics: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """split_chain に渡す、件名・アドレス・添付を含まない入力。"""
    head = thread.last_message
    if head is None:
        return {}
    head_text = _short(latest_body_text(head.body) or head.body or "", 800)
    me_names, other_names = completion_names(head, config)
    rule = completion_evidence(
        head.body,
        me_names=me_names,
        other_names=other_names,
        from_me=head.is_from_me,
    )
    units: list[dict[str, Any]] = []
    source_topics = topics if topics is not None else (split.get("topics") or [])
    for topic in source_topics[:max_units]:
        if not isinstance(topic, dict):
            continue
        unit_id = str(topic.get("id") or "")
        if not unit_id:
            continue
        units.append(
            {
                "unit_id": unit_id,
                "text": _short(str(topic.get("excerpt") or ""), 300),
                "quoted": bool(topic.get("quoted")),
                "sender": str(topic.get("sender") or "")[:80] or None,
                "date": topic.get("received_at"),
                "from_me": bool(topic.get("from_me")),
                "rule_kind": topic.get("kind"),
                "rule_who_acts": topic.get("who_acts"),
                "rule_action_needed": bool(topic.get("action_needed")),
                "due_hint": topic.get("due_hint"),
                "ticket_refs": list(topic.get("ticket_candidates") or [])[:5],
            }
        )
    if not units:
        return {}
    return {
        "head": head_text,
        "head_from_me": bool(head.is_from_me),
        "head_sender": (head.sender_name or "")[:80] or None,
        "head_received_at": head.when,
        "completion_rule": rule,
        "units": units,
    }


def _chain_confidence(value: Any) -> str | None:
    text = str(value or "")
    return text if text in {"high", "mid", "low"} else None


def _apply_split_chain_result(
    split: dict[str, Any],
    thread: Thread,
    data: dict[str, Any],
    payload: dict[str, Any],
    config: dict[str, Any],
    *,
    max_units: int,
) -> bool:
    """検証済みの split_chain 応答を、決定的な単位にだけ反映する。"""
    head_text = str(payload.get("head") or "")
    rule = payload.get("completion_rule") if isinstance(payload.get("completion_rule"), dict) else {}
    blockers = rule.get("blockers") if isinstance(rule.get("blockers"), list) else []

    basis = data.get("completion_basis")
    valid_basis = (
        isinstance(basis, str)
        and len(basis.strip()) >= 2
        and basis.strip() in head_text
    )
    chain_completed = data.get("chain_completed") is True and valid_basis and not blockers
    split["chain_completed"] = bool(chain_completed)
    split["chain_completion_basis"] = basis.strip()[:160] if chain_completed and isinstance(basis, str) else None
    split["chain_completion_confidence"] = _chain_confidence(data.get("completion_confidence"))
    if data.get("chain_completed") is True and not chain_completed:
        split["chain_rejected"] = "basis" if not valid_basis else "blockers"

    by_id = {
        str(topic.get("id")): topic
        for topic in split.get("topics") or []
        if isinstance(topic, dict) and topic.get("id")
    }
    unit_texts = {
        str(unit.get("unit_id")): str(unit.get("text") or "")
        for unit in payload.get("units") or []
        if isinstance(unit, dict) and unit.get("unit_id")
    }
    returned = data.get("units")
    if not isinstance(returned, list):
        returned = []
    suppress_actions = bool(_cfg(config).get("split_chain_suppress_actions", False))
    applied = 0
    for item in returned[:max_units]:
        if not isinstance(item, dict):
            continue
        unit_id = str(item.get("unit_id") or "")
        topic = by_id.get(unit_id)
        if topic is None or unit_id not in unit_texts:
            # 入力にない話題は作らない。
            continue
        state = str(item.get("state") or "")
        if state not in {"done", "open", "unknown"}:
            continue
        text = unit_texts[unit_id]
        evidence = item.get("evidence")
        if not isinstance(evidence, str) or not evidence.strip() or evidence.strip() not in text:
            evidence = None
        if state in {"done", "open"} and evidence is None:
            # 根拠のない状態は採用しない。
            state = "unknown"
        reason = sanitize_display_text(item.get("reason"), fallback="")[:120]
        topic["chain_state"] = state
        topic["chain_evidence"] = evidence
        topic["chain_reason"] = reason or None
        topic["chain_confidence"] = _chain_confidence(item.get("confidence"))
        topic["chain_decided_by"] = "llm"
        applied += 1
        if thread.closed_by_reply:
            # 決定的な完了抑止が常に優先する。AI は理由も要処置も変えない。
            if topic.get("deterministic_suppressed"):
                topic["ai_action_locked"] = True
            continue
        if suppress_actions and chain_completed and state == "done":
            topic["action_needed"] = False
            topic["action_reason"] = "完了したチェーンとしてAIが補助。引用内の依頼は残っていない。"
            topic["ai_action_locked"] = True
    return bool(applied or chain_completed)


def assist_split_chain(
    client: LLMClient,
    splits: list[dict[str, Any]],
    threads: list[Thread],
    config: dict[str, Any],
    *,
    progress: Callable[[int, int, str], None] | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    """チェーン全体の完了と各単位の状態を、境界を限定して AI に補助させる。

    AI は単位を作らない、消さない。決定的な分割と要処置の判定が失敗時の正本である。
    """
    if not getattr(client, "enabled", lambda: True)() or not splits:
        return splits, False
    cfg = _cfg(config)
    if not cfg.get("send_excerpt", True):
        # 本文の抜粋を送らない設定では、チェーン完了の補助も行わない。
        return splits, False
    max_threads = max(1, int(cfg.get("split_chain_max_threads") or 3))
    max_units = max(1, int(cfg.get("split_chain_max_units") or 8))
    max_tokens = int(cfg.get("max_tokens_split_chain") or 1200)
    by_thread = {thread.id: thread for thread in threads}
    eligible = splits[:max_threads]
    total = min(
        max_units,
        sum(
            len([topic for topic in (split.get("topics") or []) if isinstance(topic, dict)])
            for split in eligible
        ),
    )
    version = _prompt_version_for(client, config, "split_chain")
    can_estimate = callable(getattr(client, "estimate_json", None))
    budget = _payload_budget_for(client, config, "split_chain", max_tokens, reserve=64)
    target = ai_fit.target(config, "split_chain", version, budget) if budget is not None else None
    used = False
    count = 0
    for split in eligible:
        thread = by_thread.get(str(split.get("thread_id") or ""))
        if thread is None:
            continue
        topics = [topic for topic in (split.get("topics") or []) if isinstance(topic, dict)]
        if not topics:
            continue

        chunks: list[list[dict[str, Any]]] = []
        if target is None or not can_estimate:
            chunks = [topics]
        else:
            current: list[dict[str, Any]] = []
            current_estimate = 0
            for topic in topics:
                trial = current + [topic]
                trial_payload = _split_chain_payload(
                    split, thread, config, max_units=max_units, topics=trial
                )
                estimate = client.estimate_json(trial_payload) if trial_payload else 0
                if current and estimate > target:
                    chunks.append(current)
                    current = [topic]
                    single_payload = _split_chain_payload(
                        split, thread, config, max_units=max_units, topics=current
                    )
                    current_estimate = client.estimate_json(single_payload) if single_payload else 0
                else:
                    current = trial
                    current_estimate = estimate
            if current:
                chunks.append(current)

        def send_chunk(chunk: list[dict[str, Any]], depth: int = 0) -> bool:
            payload = _split_chain_payload(
                split, thread, config, max_units=max_units, topics=chunk
            )
            if not payload:
                return False
            estimate = client.estimate_json(payload) if can_estimate else 0
            try:
                call = client.chat_json("split_chain", payload, max_tokens=max_tokens)
            except Exception as exc:  # noqa: BLE001 - AI の失敗で決定的な分割を止めない
                fallback = getattr(client, "fallback", None)
                if fallback:
                    fallback(type(exc).__name__)
                return False
            usage = call.usage if isinstance(call.usage, dict) else {}
            try:
                actual = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
            except (TypeError, ValueError):
                actual = 0
            if call.ok and isinstance(call.data, dict):
                if can_estimate and not getattr(call, "cached", False):
                    ai_fit.record(
                        config,
                        "split_chain",
                        version,
                        estimate=max(1, int(estimate)),
                        actual=actual,
                        ok=True,
                    )
                return _apply_split_chain_result(
                    split,
                    thread,
                    call.data,
                    payload,
                    config,
                    max_units=max_units,
                )
            reason = call.error or "split_chain"
            if can_estimate and reason == "prompt_too_long":
                ai_fit.record(
                    config,
                    "split_chain",
                    version,
                    estimate=max(1, int(estimate)),
                    ok=False,
                    overflow=True,
                )
            if (
                reason in {"prompt_too_long", "truncated", "invalid_json", "schema"}
                and len(chunk) > 1
                and depth < 4
            ):
                middle = max(1, len(chunk) // 2)
                left = send_chunk(chunk[:middle], depth + 1)
                right = send_chunk(chunk[middle:], depth + 1)
                return left or right
            fallback = getattr(client, "fallback", None)
            if fallback:
                fallback(reason)
            return False

        for chunk in chunks:
            if progress:
                progress(count, total, "チェーン完了")
            count = min(max_units, count + len(chunk))
            if send_chunk(chunk):
                used = True
    if progress:
        progress(total, total, "チェーン完了")
    return splits, used


_SPLIT_ACTION_OUTPUT_PER_ITEM = 140


def _split_action_fields(split: dict[str, Any], topic: dict[str, Any], text: str) -> dict[str, Any]:
    return {
        "thread_id": split.get("thread_id"),
        "message_id": topic.get("message_id"),
        "from_me": bool(topic.get("from_me")),
        "sender": topic.get("sender"),
        "received_at": topic.get("received_at"),
        "text": text,
        "rule_kind": topic.get("kind"),
        "rule_who_acts": topic.get("who_acts"),
        "rule_action_needed": bool(topic.get("action_needed")),
        "due_hint": topic.get("due_hint"),
        "ticket_refs": topic.get("ticket_candidates") or [],
    }


def _trim_split_action_text(entry: dict[str, Any], target: int, can_estimate: bool) -> None:
    """1件だけで上限を超えるとき、本文の末尾を落として収める。"""
    if not can_estimate or target <= 0:
        return
    text = entry["text"]
    while len(text) > 120:
        payload = {"items": [{"item_id": entry["item_id"], **_split_action_fields(
            entry["split"], entry["topic"], text
        )}]}
        estimate = entry["client"].estimate_json(payload)
        if estimate <= target:
            break
        text = text[: max(120, int(len(text) * 2 // 3))]
    entry["text"] = text


def judge_split_actions(
    client: LLMClient,
    splits: list[dict[str, Any]],
    config: dict[str, Any],
    *,
    progress: Callable[[int, int, str], None] | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    """分割済みの話題を AI に渡し、要処置かを判定する。

    複数の話題を1回にまとめて送れるときはまとめ、入力上限やコンテキスト窓に
    収まらないときは分ける。失敗した話題はルールの判定を残し、全体を失敗にしない。
    """
    if not client.enabled() or not splits:
        return splits, False
    cfg = _cfg(config)
    max_threads = max(1, int(cfg.get("split_action_max_threads") or 3))
    max_units = max(1, int(cfg.get("split_action_max_units") or 8))
    max_tokens = int(cfg.get("max_tokens_split_action") or 1600)
    version = _prompt_version_for(client, config, "split_action")
    batched = not version.startswith("split-action-v1")
    can_estimate = callable(getattr(client, "estimate_json", None))

    entries: list[dict[str, Any]] = []
    eligible = splits[:max_threads]
    for split in eligible:
        topics = split.get("topics")
        if not isinstance(topics, list):
            continue
        for topic in topics:
            if len(entries) >= max_units:
                break
            if not isinstance(topic, dict):
                continue
            if (
                topic.get("ai_action_locked")
                or topic.get("deterministic_suppressed")
                or (
                    split.get("closed_by_reply")
                    and topic.get("quoted")
                    and not topic.get("from_me")
                )
            ):
                # 決定的な完了抑止を AI で戻さない。
                continue
            text = str(topic.get("excerpt") or "")
            if not text:
                continue
            entries.append(
                {
                    "item_id": f"item-{len(entries) + 1}",
                    "split": split,
                    "topic": topic,
                    "text": text,
                }
            )
    total = len(entries)
    used = False
    done = 0

    if entries and not batched:
        # 旧 split-action-v1 を明示している設定は、従来どおり1話題ずつ送る。
        for entry in entries:
            if progress:
                progress(done, total, "要処置")
            payload = _split_action_fields(entry["split"], entry["topic"], entry["text"])
            call = client.chat_json("split_action", payload, max_tokens=max_tokens)
            done += 1
            if not call.ok or not isinstance(call.data, dict):
                client.fallback(call.error or "split_action")
                continue
            _apply_split_action(entry["topic"], call.data, entry["text"])
            used = True
    elif entries:
        budget = _payload_budget_for(
            client, config, "split_action", max_tokens, reserve=64
        )
        fit_entry = ai_fit.load(config, "split_action", version)
        ceiling = int(fit_entry.get("ceiling") or 0)
        target: int | None = budget
        if budget is not None and ceiling:
            target = min(budget, max(256, int(ceiling * 0.98)))
        for entry in entries:
            entry["client"] = client
            if target is not None and can_estimate:
                _trim_split_action_text(entry, target, can_estimate)

        batches: list[list[dict[str, Any]]] = []
        if target is None or not can_estimate:
            batches = [entries]
        else:
            current: list[dict[str, Any]] = []
            for entry in entries:
                trial = current + [entry]
                payload = {
                    "items": [
                        {
                            "item_id": item["item_id"],
                            **_split_action_fields(item["split"], item["topic"], item["text"]),
                        }
                        for item in trial
                    ]
                }
                estimate = client.estimate_json(payload)
                if current and estimate > target:
                    batches.append(current)
                    current = [entry]
                else:
                    current = trial
            if current:
                batches.append(current)

        def run_batch(batch: list[dict[str, Any]], depth: int = 0) -> None:
            nonlocal used, done
            if progress:
                progress(done, total, "要処置")
            payload = {
                "items": [
                    {
                        "item_id": entry["item_id"],
                        **_split_action_fields(entry["split"], entry["topic"], entry["text"]),
                    }
                    for entry in batch
                ]
            }
            estimate = client.estimate_json(payload) if can_estimate else 0
            batch_tokens = _batch_max_tokens(
                max_tokens, len(batch) * _SPLIT_ACTION_OUTPUT_PER_ITEM
            )
            call = client.chat_json("split_action", payload, max_tokens=batch_tokens)
            usage = call.usage if isinstance(call.usage, dict) else {}
            try:
                actual = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
            except (TypeError, ValueError):
                actual = 0
            reason: str | None = None
            if call.ok and isinstance(call.data, dict):
                results = call.data.get("results")
                if isinstance(results, list):
                    by_id = {entry["item_id"]: entry for entry in batch}
                    applied_ids: set[str] = set()
                    for result in results:
                        if not isinstance(result, dict):
                            continue
                        item_id = str(result.get("item_id") or "")
                        entry = by_id.get(item_id)
                        if entry is None or item_id in applied_ids:
                            continue
                        _apply_split_action(entry["topic"], result, entry["text"])
                        applied_ids.add(item_id)
                    if can_estimate and not getattr(call, "cached", False):
                        ai_fit.record(
                            config,
                            "split_action",
                            version,
                            estimate=max(1, int(estimate)),
                            actual=actual,
                            ok=True,
                        )
                    if applied_ids:
                        used = True
                        done += len(applied_ids)
                    if call.truncated and len(applied_ids) < len(batch):
                        remaining = [
                            entry for entry in batch if entry["item_id"] not in applied_ids
                        ]
                        if remaining and len(batch) > 1 and depth < 4:
                            middle = max(1, len(remaining) // 2)
                            run_batch(remaining[:middle], depth + 1)
                            run_batch(remaining[middle:], depth + 1)
                            return
                    return
                reason = "schema"
            else:
                reason = call.error or "split_action"
            if can_estimate and reason == "prompt_too_long":
                ai_fit.record(
                    config,
                    "split_action",
                    version,
                    estimate=max(1, int(estimate)),
                    ok=False,
                    overflow=True,
                )
            if (
                reason in {"prompt_too_long", "truncated", "invalid_json", "schema"}
                and len(batch) > 1
                and depth < 4
            ):
                middle = max(1, len(batch) // 2)
                run_batch(batch[:middle], depth + 1)
                run_batch(batch[middle:], depth + 1)
                return
            client.fallback("split_action_schema" if reason == "schema" else reason)

        for batch in batches:
            run_batch(batch)
    for split in eligible:
        _summarize_split(split)
    if progress:
        progress(total, total, "要処置")
    return splits, used


def split_suggestions(client: LLMClient, threads: list[Thread], config: dict[str, Any]) -> list[dict[str, Any]] | None:
    if not client.enabled() or not threads:
        return None
    cfg = _cfg(config)
    candidates = [t for t in threads if t.message_count > 1 or len(t.excerpt) > 280]
    candidates = sorted(candidates, key=lambda t: len(t.excerpt), reverse=True)[:3]
    if not candidates:
        return None
    call = _split_call(client, candidates, config)
    if call is None or not call.ok or not isinstance(call.data, dict):
        return None
    raw = call.data.get("splits")
    if not isinstance(raw, list):
        client.fallback("split_schema")
        return None
    by_id = {t.id: t for t in threads}
    out: list[dict[str, Any]] = []
    for item in raw[:3]:
        if not isinstance(item, dict):
            continue
        thread = by_id.get(str(item.get("thread_id")))
        topics = item.get("topics")
        if thread is None or not isinstance(topics, list):
            continue
        valid_topics: list[dict[str, Any]] = []
        for topic in topics[:4]:
            if not isinstance(topic, dict):
                continue
            excerpt = str(topic.get("excerpt") or "").strip()
            if not excerpt or excerpt not in thread.excerpt:
                continue
            kind = str(topic.get("kind") or "fyi")
            if kind not in SPLIT_KINDS:
                kind = "fyi"
            who = str(topic.get("who_acts") or "unknown")
            if who not in {"me", "other", "unknown"}:
                who = "unknown"
            try:
                confidence = max(0.0, min(1.0, float(topic.get("confidence") or 0.0)))
            except (TypeError, ValueError):
                confidence = 0.0
            tickets = topic.get("ticket_candidates")
            if not isinstance(tickets, list):
                tickets = list(thread.ticket_refs)
            valid_topics.append(
                {
                    "title": str(topic.get("title") or excerpt[:28])[:40],
                    "excerpt": excerpt[:200],
                    "kind": kind,
                    "who_acts": who,
                    "due_hint": str(topic.get("due_hint") or "") or None,
                    "ticket_candidates": [str(x)[:24] for x in tickets][:5],
                    "confidence": confidence,
                }
            )
        if len(valid_topics) >= 2:
            out.append(
                {
                    "thread_id": thread.id,
                    "topics": valid_topics,
                    "note": "話題が複数ある。チケットを分けるか確認する。",
                }
            )
    return out or None
