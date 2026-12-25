"""画面と処理の間で使うデータ。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from .display_text import reason_fallback, sanitize_display_text


def now_local() -> datetime:
    return datetime.now().astimezone().replace(microsecond=0)


def to_iso(value: datetime | date | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    return value.isoformat()


def parse_dt(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def calendar_start(end: datetime, days: int) -> datetime:
    """取得基準日の0時を含めて暦日を数える。"""
    return end.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=max(1, days) - 1)


def thread_time(last_at: Any, elapsed: Any, end: datetime) -> datetime | None:
    """時差のない値は取得元と同じ時差とし、古い形式は経過日数で補う。"""
    when = parse_dt(last_at)
    if when is None:
        if type(elapsed) is not int:
            return None
        return end - timedelta(days=max(0, min(elapsed, end.toordinal() - 1)))
    if when.tzinfo is None:
        return when.replace(tzinfo=end.tzinfo)
    return when.astimezone(end.tzinfo) if end.tzinfo else when.replace(tzinfo=None)


def iso_or_none(value: Any) -> str | None:
    dt = parse_dt(value)
    return to_iso(dt) if dt else None


def days_between(from_value: Any, to_value: Any) -> int | None:
    a = parse_dt(from_value)
    b = parse_dt(to_value)
    if a is None or b is None:
        return None
    return max(0, (b.date() - a.date()).days)


@dataclass
class MailMessage:
    id: str
    subject: str
    sender_name: str
    sender_email: str = ""
    # SMTP アドレスを解決できたか。表示用の raw 値と区別する。
    sender_smtp_resolved: bool = False
    to: list[str] = field(default_factory=list)
    cc: list[str] = field(default_factory=list)
    received_at: str | None = None
    sent_at: str | None = None
    unread: bool = False
    importance: int = 1
    conversation_id: str | None = None
    conversation_topic: str | None = None
    body: str = ""
    entry_id: str | None = None
    store_id: str | None = None
    folder: str = "inbox"
    folder_path: str | None = None
    folder_name: str | None = None
    is_from_me: bool = False
    due_hint: str | None = None
    task_flag: str = "unknown"
    internet_message_id_hash: str | None = None
    in_reply_to_hash: str | None = None
    references_hashes: list[str] = field(default_factory=list)
    conversation_index_hash: str | None = None
    list_id_hash: str | None = None
    auto_submitted: bool = False
    precedence_bulk: bool = False
    forwarded: bool = False
    # チケット管理ツールの通知だけを表す。生のログインやヘッダは持たない。
    notice_source: str | None = None
    notice_role: str | None = None
    notice_reason: str | None = None
    last_modified_at: str | None = None
    ticket_refs: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    counterpart_hint: str | None = None

    @property
    def when(self) -> str | None:
        # 受信メールの SentOn は相手側の時計で決まる。並び順は受信時刻を優先する。
        if self.is_from_me:
            return self.sent_at or self.received_at
        return self.received_at or self.sent_at


@dataclass
class Thread:
    id: str
    subject: str
    messages: list[MailMessage] = field(default_factory=list)
    category: str = "unknown"
    counterpart: str = "unknown"
    addressed: str | None = None
    last_from: str | None = None
    last_to: list[str] = field(default_factory=list)
    last_cc: list[str] = field(default_factory=list)
    # 宛先のアドレス。last_to / last_cc と同じ並びで持つ。取れなければ空文字。
    last_to_emails: list[str] = field(default_factory=list)
    last_cc_emails: list[str] = field(default_factory=list)
    latest_received_at: str | None = None
    latest_received_from: str | None = None
    latest_received_excerpt: str | None = None
    message_count: int = 0
    unread: bool = False
    changed: bool = False
    is_new: bool = False
    is_updated: bool = False
    elapsed_days: int | None = None
    due: str | None = None
    due_source: str | None = None
    due_basis: str | None = None
    closed_by_reply: bool = False
    completion_source: str | None = None
    completion_basis: str | None = None
    answered_by_reply: bool = False
    answer_source: str | None = None
    answer_basis: str | None = None
    # 回答候補にしなかった理由コード。診断ログだけに出す。
    answer_block_reason: str | None = None
    ticket_refs: list[str] = field(default_factory=list)
    decided_by: str = "rule"
    confidence: str | None = None
    reason: str | None = None
    evidence: str | None = None
    excerpt: str = ""
    importance: str = "normal"
    tags: list[str] = field(default_factory=list)
    local_action: dict[str, Any] | None = None
    last_at: str | None = None
    counterpart_base: str | None = None
    counterpart_rule: str | None = None
    rule_status: str | None = None
    rule_reason: str | None = None
    # ルール分類の判断材料。AI やキャッシュの適用後も残し、診断に使う。
    rule_category: str | None = None
    rule_closed: bool = False
    rule_answered: bool = False
    reason_code: str | None = None
    rule_reason_code: str | None = None
    completion_direction: str = "none"
    latest_inbound_closed: bool = False
    latest_outbound_closed: bool = False
    request_subject: bool = False
    request_body: bool = False
    # 送信内容の意図と、スレッド全体で残っている開いた項目。
    open_inbound_requests: int = 0
    open_outbound_promises: int = 0
    open_outbound_requests: int = 0
    unresolved_owner: str = "none"
    sent_last_intent: str | None = None
    direction_guard_applied: bool = False
    conversation_key_kind: str | None = None
    thread_key_kind: str | None = None
    conversation_topic: str | None = None
    merge_guard: str | None = None
    merged_from_count: int = 1
    has_conversation_id: bool = False
    conversation_id_distinct_count: int = 0
    reply_empty: bool = False
    excerpt_from_me: bool = False
    identity_me_configured: bool = False
    identity_me_email_count: int = 0
    identity_me_name_count: int = 0
    effort_model: str | None = None
    # 最新メールの Outlook フォルダ。表示の補助で、ログには出さない。
    folder_path: str | None = None
    folder_name: str | None = None

    @property
    def last_message(self) -> MailMessage | None:
        if not self.messages:
            return None
        # 同時刻なら後ろのメッセージを優先する。取得順の最後を最新とみなす。
        return max(
            enumerate(self.messages),
            key=lambda pair: (parse_dt(pair[1].when) or datetime.min, pair[0]),
        )[1]

    @property
    def latest_received(self) -> MailMessage | None:
        received = [m for m in self.messages if not m.is_from_me]
        if not received:
            return None
        return max(
            enumerate(received),
            key=lambda pair: (parse_dt(pair[1].when) or datetime.min, pair[0]),
        )[1]

    @property
    def sender_email(self) -> str:
        message = self.latest_received
        return (message.sender_email or "").strip().lower() if message else ""

    @property
    def sender_name(self) -> str:
        message = self.latest_received
        return (message.sender_name or "") if message else ""

    @property
    def first_message(self) -> MailMessage | None:
        if not self.messages:
            return None
        return min(self.messages, key=lambda m: parse_dt(m.when) or datetime.max)

    def to_view(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "counterpart": self.counterpart,
            "addressed": self.addressed,
            "subject": self.subject,
            "last_from": self.last_from,
            "last_to": list(self.last_to),
            "last_cc": list(self.last_cc),
            "last_to_emails": list(self.last_to_emails),
            "last_cc_emails": list(self.last_cc_emails),
            "latest_received_at": self.latest_received_at,
            "latest_received_from": self.latest_received_from,
            "latest_received_excerpt": self.latest_received_excerpt,
            "message_count": self.message_count,
            "unread": self.unread,
            "changed": self.changed,
            "new": self.is_new,
            "updated": self.is_updated,
            "elapsed_days": self.elapsed_days,
            "due": self.due,
            "due_source": self.due_source,
            "due_basis": self.due_basis,
            "closed_by_reply": self.closed_by_reply,
            "completion_source": self.completion_source,
            "completion_basis": self.completion_basis,
            "request_body": self.request_body,
            "answered_by_reply": self.answered_by_reply,
            "answer_source": self.answer_source,
            "answer_basis": self.answer_basis,
            "ticket_refs": list(self.ticket_refs),
            "decided_by": self.decided_by,
            "confidence": self.confidence,
            "reason": sanitize_display_text(
                self.reason, fallback=reason_fallback(self.category)
            ),
            "evidence": self.evidence,
            "excerpt": self.excerpt,
            "importance": self.importance,
            "tags": [
                text
                for text in (
                    sanitize_display_text(tag, fallback="") for tag in self.tags
                )
                if text
            ],
            "local_action": self.local_action,
            "last_at": self.last_at,
            "sender_email": self.sender_email or None,
            "sender_name": self.sender_name or None,
            "counterpart_base": self.counterpart_base,
            "counterpart_rule": self.counterpart_rule,
            "rule_status": self.rule_status,
            "rule_reason": self.rule_reason,
            "effort_model": self.effort_model,
            "messages": [
                {
                    "id": message.id,
                    "at": message.when,
                    "from_me": message.is_from_me,
                    "from_name": message.sender_name or "",
                    "subject": message.subject,
                }
                for message in self.messages
            ],
            "folder_path": self.folder_path,
            "folder_name": self.folder_name,
        }


@dataclass
class MailLoadResult:
    messages: list[MailMessage]
    as_of: str
    period_start: str | None
    period_end: str | None
    source_status: str = "go"
    error_code: str | None = None
    is_dummy: bool = False
    detail: str | None = None
    audit: dict[str, Any] | None = None
    flag_changes: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class CalendarEvent:
    """予定1件。参加者、本文、主催者は持たない。"""

    id: str
    start_at: str | None
    end_at: str | None
    subject: str
    all_day: bool = False
    private: bool = False
    tentative: bool = False
    location: str | None = None
    ticket_refs: list[str] = field(default_factory=list)
    online_meeting: dict[str, str] | None = None
    entry_id: str | None = None
    store_id: str | None = None
    local_action: dict[str, Any] | None = None
    # Outlook の「公開方法」。busy / tentative / free / out_of_office / working_elsewhere。
    show_as: str = "busy"
    # Outlook の「分類」。非公開の予定では空。表示は先頭の1つだけ。
    categories: list[str] = field(default_factory=list)


# Outlook の OlBusyStatus に対応する「公開方法」。
SHOW_AS_VALUES = ("busy", "tentative", "free", "out_of_office", "working_elsewhere")


def calendar_show_as(value: Any, tentative: bool) -> str:
    if isinstance(value, str) and value in SHOW_AS_VALUES:
        return value
    return "tentative" if tentative else "busy"


def calendar_categories(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value:
        text = str(item or "").strip()[:40]
        if text and text not in out:
            out.append(text)
        if len(out) >= 5:
            break
    return out


def show_as_from_busy(value: Any) -> str:
    """BusyStatus を show_as の値にする。読めない値は busy に倒す。"""
    try:
        busy = int(value)
    except (TypeError, ValueError):
        return "busy"
    return {
        0: "free",
        1: "tentative",
        3: "out_of_office",
        4: "working_elsewhere",
    }.get(busy, "busy")


@dataclass
class CalendarLoadResult:
    events: list[CalendarEvent]
    as_of: str
    status: str = "ok"
    error_code: str | None = None
    is_dummy: bool = False
    detail: str | None = None


def minus_days(iso: str | None, days: int) -> str | None:
    dt = parse_dt(iso)
    if dt is None:
        return None
    return to_iso(dt - timedelta(days=days))
