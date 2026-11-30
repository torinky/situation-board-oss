"""実装の妥当性と今後の計画に使う集計。

ここには本文、件名、宛先、下書きを入れない。
スレッド数、分類、期限、チケット参照、AI の使用状況だけを残す。
"""

from __future__ import annotations

from typing import Any

from .models import Thread


def quality(threads: list[Thread], counts: dict[str, int]) -> dict[str, Any]:
    total = max(1, len(threads))
    messages = sum(max(1, t.message_count) for t in threads)
    high = sum(1 for t in threads if t.importance == "high")
    due = sum(1 for t in threads if t.due)
    tickets = sum(1 for t in threads if t.ticket_refs)
    unread = sum(1 for t in threads if t.unread)
    multi = sum(1 for t in threads if t.message_count > 1)
    unknown = counts.get("unknown", 0)
    return {
        "threads": len(threads),
        "messages": messages,
        "threads_multi_message": multi,
        "unread": unread,
        "due": due,
        "ticket_refs": tickets,
        "high_importance": high,
        "unknown": unknown,
        "unknown_rate": round(unknown / total, 3),
        "act_ratio": round(counts.get("act", 0) / total, 3),
        "wait_ratio": round(counts.get("wait", 0) / total, 3),
        "read_ratio": round(counts.get("read", 0) / total, 3),
        "avg_messages_per_thread": round(messages / total, 2),
        "max_messages_per_thread": max((t.message_count for t in threads), default=0),
        "decided_by_llm": sum(1 for t in threads if t.decided_by == "llm"),
        "decided_by_rule": sum(1 for t in threads if t.decided_by != "llm"),
    }


def feature_flags(config: dict[str, Any]) -> dict[str, bool]:
    sources = config.get("sources", {}) if isinstance(config.get("sources"), dict) else {}
    workflow = config.get("workflow", {}) if isinstance(config.get("workflow"), dict) else {}
    ai = config.get("ai", {}) if isinstance(config.get("ai"), dict) else {}
    calendar = sources.get("outlook_calendar", {}) if isinstance(sources.get("outlook_calendar"), dict) else {}
    return {
        "ticket_source": bool(sources.get("redmine", {}).get("enabled") or sources.get("gitlab", {}).get("enabled")),
        "calendar": bool(calendar.get("enabled")),
        "draft": bool(workflow.get("draft_enabled")),
        "embedding": bool(ai.get("embed_model") and ai.get("embed_model") != "your-embedding-model"),
        "ai": bool(ai.get("enabled")),
        "ai_enabled": bool(ai.get("enabled")),
    }
