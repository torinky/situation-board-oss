"""チェーンメールの分割候補。

分割そのものは決定的なルールで行い、要処置とチェーン完了だけを AI に補助させる。
Outlook Classic の引用ヘッダ、日本語ヘッダ、`>` 引用、署名区切りを優先する。
引用の向きはヘッダの送信者と `identity` で決め、外側のメッセージに頼らない。
AI が失敗しても、ルールの判定を残す。
"""

from __future__ import annotations

import copy
import hashlib
import re
import unicodedata
from datetime import datetime
from typing import Any

from .classify import extract_due, extract_ticket_refs
from .models import MailMessage, Thread, parse_dt

SPLIT_MARKERS = (
    "別件",
    "別途",
    "もう一点",
    "もう1点",
    "もう1件",
    "もう一つ",
    "追加で",
    "追加の",
    "また、",
    "次に",
    "2点",
    "3点",
    "1点目",
    "2点目",
    "3点目",
    "質問",
    "確認事項",
    "依頼事項",
    "対応事項",
    "議題",
    "アジェンダ",
    "TODO",
    "宿題",
)
REQUEST_MARKERS = (
    "ください",
    "下さい",
    "願います",
    "お願い",
    "ご教示",
    "ご共有",
    "ご回答",
    "ご確認",
    "ご検討",
    "ご対応",
    "ご承認",
    "ご判断",
    "返信",
    "回答",
    "提出",
    "送付",
    "確認を",
    "対応を",
    "教えて",
    "送って",
    "至急",
    "本日中",
    "今日中",
)
DECISION_MARKERS = ("決定", "決め", "判断", "承認", "合意")
BULLET = re.compile(
    r"^\s*(?:[-*・●○■□◆◇]|\d+[.)．、]|[①-⑳]|\(\d+\)|（\d+）)\s*"
)
# Outlook、Gmail、Thunderbird、日本語クライアントの引用ヘッダ。
# 完全な解析はできないため、区切りの手がかりとしてだけ使う。
EXPLICIT_QUOTE = re.compile(
    r"^\s*(?:"
    r"-{2,}\s*(?:Original Message|Forwarded message|Forwarded by .+|転送元メッセージ|転送されたメッセージ|転送|元のメッセージ)\s*-{2,}"
    r"|Begin forwarded message\s*:?"
    r"|On\s.+?\swrote\s*:"
    r"|.+?のメッセージ\s*:"
    r")\s*$",
    re.IGNORECASE,
)
HEADER_LINE = re.compile(
    r"^\s*(?:From|Sent|To|Cc|Bcc|Reply-To|Subject|Date|"
    r"差出人|送信日時|送信日付|送信者|送信元|宛先|返信先|件名|題名|日時|日付)\s*[:：]",
    re.IGNORECASE,
)
# 1行だけの `From:` も引用ヘッダとして扱う。英語と日本語の転送で見られる。
LONE_HEADER = re.compile(r"^\s*(?:From|差出人|送信元)\s*[:：]", re.IGNORECASE)
HEADER_FIELD = re.compile(
    r"^\s*(From|Sent|To|Cc|Bcc|Reply-To|Subject|Date|"
    r"差出人|送信日時|送信日付|送信者|送信元|宛先|返信先|件名|題名|日時|日付)"
    r"\s*[:：]\s*(.*)$",
    re.IGNORECASE,
)
SENDER_FIELDS = {"from", "差出人", "送信元"}
DATE_FIELDS = {"sent", "date", "送信日時", "送信日付", "日時", "日付"}
SUBJECT_FIELDS = {"subject", "件名", "題名"}
SEPARATOR = re.compile(r"^\s*(?:_{5,}|-{5,}|={5,})\s*$")
SIGNATURE = re.compile(
    r"^\s*(?:--\s*$|Sent from my\b|Sent from Outlook\b|Get Outlook for\b|送信元\s*[:：]|"
    r"このメールは.*(?:自動|配信)|本メール.*(?:自動|配信))",
    re.IGNORECASE,
)
MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


def _next_nonempty(lines: list[str], start: int) -> str:
    for line in lines[start + 1 :]:
        if line.strip():
            return line.strip()
    return ""


def _is_header_block(lines: list[str], index: int) -> bool:
    """From:/Sent:/To:/Subject: が続く Outlook のヘッダ塊か。"""
    stripped = lines[index].strip()
    if not HEADER_LINE.match(stripped):
        return False
    # 単独の `From:` は本文ではなく引用の始まりとして扱う。
    if LONE_HEADER.match(stripped):
        return True
    previous = ""
    for line in reversed(lines[:index]):
        if line.strip():
            previous = line.strip()
            break
    if previous and (EXPLICIT_QUOTE.match(previous) or SEPARATOR.match(previous)):
        return True
    for line in lines[index + 1 : index + 4]:
        value = line.strip()
        if not value:
            continue
        return bool(HEADER_LINE.match(value) or value.startswith("<"))
    return False


def _normalize_name(value: str) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).lower()
    text = re.sub(r"\s+", "", text)
    return text.replace("様", "")


def _identity_aliases(config: dict[str, Any] | None) -> tuple[set[str], set[str]]:
    identity = (config or {}).get("identity", {})
    identity = identity if isinstance(identity, dict) else {}
    emails = {str(value).lower() for value in identity.get("me_emails", []) if str(value)}
    # 匿名 fixture でも自分の向きを判定できるようにする。
    emails.add("me@example.invalid")
    names = {_normalize_name(value) for value in identity.get("me_names", ["自分"]) if str(value)}
    names.add(_normalize_name("自分"))
    return emails, names


def _sender_parts(value: str) -> tuple[str, str]:
    """`名前 <mail>` から表示名とアドレスを分ける。"""
    text = str(value or "").strip()
    match = re.search(r"<([^<>@\s]+@[^<>\s]+)>", text)
    if match:
        name = (text[: match.start()].strip().strip("\"'") or "").strip()
        return name, match.group(1).lower()
    if re.fullmatch(r"[^@\s]+@[^@\s]+", text):
        return "", text.lower()
    return text, ""


def _quoted_date(value: str) -> str | None:
    """引用ヘッダの日付を YYYY-MM-DD にする。読めなければ None。"""
    text = str(value or "").strip()
    if not text:
        return None
    match = re.search(r"(?<!\d)(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
    if match is None:
        match = re.search(r"(?<!\d)(20\d{2})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", text)
    if match:
        try:
            return datetime(int(match.group(1)), int(match.group(2)), int(match.group(3))).date().isoformat()
        except ValueError:
            return None
    match = re.search(
        r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)?[a-z]*\.?,?\s*"
        r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2}),?\s+(20\d{2})",
        text,
        re.IGNORECASE,
    )
    if match:
        month = MONTHS.get(match.group(1).lower()[:3])
        if month:
            try:
                return datetime(int(match.group(3)), month, int(match.group(2))).date().isoformat()
            except ValueError:
                return None
    return None


def _parse_header_line(line: str, meta: dict[str, Any]) -> bool:
    match = HEADER_FIELD.match(str(line or "").strip())
    if not match:
        return False
    key = match.group(1).lower()
    value = match.group(2).strip()
    if key in SENDER_FIELDS:
        name, email = _sender_parts(value)
        if name:
            meta["sender_name"] = name
        if email:
            meta["sender_email"] = email
    elif key in DATE_FIELDS:
        parsed = _quoted_date(value)
        if parsed:
            meta["sent_at"] = parsed
        elif value:
            meta["sent_at_raw"] = value
    elif key in SUBJECT_FIELDS:
        meta["subject"] = value
    return True


def _quoted_from_me(
    meta: dict[str, Any],
    outer: MailMessage | None,
    me_emails: set[str],
    me_names: set[str],
) -> bool:
    """引用元の送信者が自分かを、ヘッダの名前とアドレスだけで決める。"""
    email = str(meta.get("sender_email") or "").lower()
    name = _normalize_name(str(meta.get("sender_name") or ""))
    if email and email in me_emails:
        return True
    if name and name in me_names:
        return True
    if email or name:
        return False
    # ヘッダがない引用だけは、外側の向きに頼る。ヘッダがあれば使わない。
    return bool(outer.is_from_me) if outer is not None else False


def _kind(text: str) -> str:
    if "？" in text or "?" in text or "でしょうか" in text:
        return "question"
    if any(x in text for x in REQUEST_MARKERS):
        return "request"
    if any(x in text for x in DECISION_MARKERS):
        return "decision"
    if any(x in text for x in ("日程", "日程調整", "いつ", "曜日", "打ち合わせ", "会議")):
        return "schedule"
    return "fyi"


def _who_acts(text: str, kind: str, *, from_me: bool) -> str:
    if from_me:
        if any(x in text for x in ("対応します", "送ります", "確認します", "回答します", "提出します", "進めます")):
            return "me"
        if kind in {"request", "question"}:
            return "other"
        return "me" if kind == "decision" else "other"
    if kind in {"request", "question", "decision"}:
        return "me"
    if any(x in text for x in ("至急", "期限", "本日中", "今日中")):
        return "me"
    return "other"


def _sentences(text: str) -> list[str]:
    chunks: list[str] = []
    for raw in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line:
            continue
        if BULLET.match(line):
            chunks.append(BULLET.sub("", line).strip())
            continue
        chunks.extend(x.strip() for x in re.split(r"(?<=[。！？!?])\s*", line) if x.strip())
    return chunks


def _is_candidate(text: str) -> bool:
    return bool(
        any(marker in text for marker in (*SPLIT_MARKERS, *REQUEST_MARKERS, "？", "?"))
    )


def _topic_chunks(text: str) -> list[str]:
    """1つのメッセージを、話題の手がかりで小さく分ける。"""
    sentences = _sentences(text)
    selected: list[str] = []
    for index, sentence in enumerate(sentences):
        if len(sentence) < 4:
            continue
        if not _is_candidate(sentence):
            continue
        value = sentence
        if index > 0:
            previous = sentences[index - 1]
            if (
                previous
                and not _is_candidate(previous)
                and len(previous) <= 80
                and not BULLET.match(previous)
            ):
                value = previous + sentence
        if value not in selected:
            selected.append(value)
    if selected:
        return selected[:4]
    whole = (text or "").strip()
    return [whole] if len(whole) >= 4 else []


def _consume_quote(lines: list[str], start: int) -> tuple[dict[str, Any], list[str], bool, int]:
    """引用ヘッダ1つ分を読み、メタデータと本文を返す。"""
    meta: dict[str, Any] = {}
    header_parsed = False
    body: list[str] = []
    index = start

    if lines[index].strip().startswith(">"):
        while index < len(lines):
            stripped = lines[index].strip()
            if not stripped:
                body.append("")
                index += 1
                continue
            if not stripped.startswith(">"):
                break
            content = re.sub(r"^(?:>\s*)+", "", stripped).strip()
            if not content:
                index += 1
                continue
            if HEADER_LINE.match(content):
                header_parsed = _parse_header_line(content, meta) or header_parsed
                index += 1
                continue
            if EXPLICIT_QUOTE.match(content):
                index += 1
                continue
            body.append(content)
            index += 1
        return meta, body, header_parsed, index

    if EXPLICIT_QUOTE.match(lines[index].strip()):
        index += 1

    # 引用ヘッダの塊を読み飛ばし、送信者、日付、件名だけを残す。
    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped:
            index += 1
            continue
        if HEADER_LINE.match(stripped):
            header_parsed = _parse_header_line(stripped, meta) or header_parsed
            index += 1
            continue
        if stripped.startswith("<"):
            index += 1
            continue
        break

    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped:
            body.append("")
            index += 1
            continue
        if EXPLICIT_QUOTE.match(stripped) or _is_header_block(lines, index):
            break
        if stripped.startswith(">"):
            break
        if SIGNATURE.match(stripped):
            index = len(lines)
            break
        if SEPARATOR.match(stripped):
            following = _next_nonempty(lines, index)
            if following and (HEADER_LINE.match(following) or EXPLICIT_QUOTE.match(following)):
                break
            # 区切り線だけなら本文を捨てずに読み飛ばす。
            index += 1
            continue
        body.append(lines[index])
        index += 1
    return meta, body, header_parsed, index


def _message_blocks_meta(text: str) -> list[dict[str, Any]]:
    """引用ヘッダで本文を区切り、送信者、日付、件名を覚えておく。"""
    lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks: list[dict[str, Any]] = []
    current: list[str] = []
    quote_index = 0
    index = 0

    def flush_current() -> None:
        nonlocal current
        value = "\n".join(current).strip()
        if len(value) >= 8:
            blocks.append(
                {
                    "text": value,
                    "is_quote": False,
                    "quote_index": None,
                    "header_parsed": False,
                    "meta": {},
                }
            )
        current = []

    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped:
            if current:
                current.append("")
            index += 1
            continue

        if EXPLICIT_QUOTE.match(stripped) or _is_header_block(lines, index) or stripped.startswith(">"):
            flush_current()
            meta, body, header_parsed, index = _consume_quote(lines, index)
            value = "\n".join(body).strip()
            if len(value) >= 8:
                blocks.append(
                    {
                        "text": value,
                        "is_quote": True,
                        "quote_index": quote_index,
                        "header_parsed": header_parsed,
                        "meta": meta,
                    }
                )
                quote_index += 1
            continue

        if SEPARATOR.match(stripped):
            following = _next_nonempty(lines, index)
            if following and (HEADER_LINE.match(following) or EXPLICIT_QUOTE.match(following)):
                flush_current()
                index += 1
                continue
            # 区切り線だけなら本文を捨てずに読み飛ばす。
            index += 1
            continue

        if SIGNATURE.match(stripped):
            break

        current.append(lines[index])
        index += 1

    flush_current()
    return blocks


def _message_blocks(text: str) -> list[str]:
    """後方互換のため、区切った本文だけを返す。"""
    return [block["text"] for block in _message_blocks_meta(text)]


def _unit(
    thread: Thread,
    text: str,
    *,
    as_of: str,
    message: MailMessage | None = None,
    message_index: int = 0,
    source: str = "topic",
    is_latest: bool = False,
    thread_message_count: int = 1,
    from_me: bool | None = None,
    sender: str | None = None,
    anchor_at: str | None = None,
    quoted: bool = False,
    quote_index: int | None = None,
    header_parsed: bool = False,
) -> dict[str, Any]:
    message_at = parse_dt(message.when) if message else None
    anchor = parse_dt(anchor_at) if anchor_at else message_at
    today = anchor.date() if anchor else (parse_dt(as_of).date() if parse_dt(as_of) else None)
    if from_me is None:
        from_me = bool(message.is_from_me) if message else False
    kind = _kind(text)
    who = _who_acts(text, kind, from_me=from_me)
    due = extract_due(text, today)
    action = False
    if from_me:
        # 自分が送った依頼は、期限があっても相手の返信待ちである。
        action = any(
            x in text for x in ("対応します", "送ります", "確認します", "回答します", "提出します", "進めます")
        )
        reason = "自分が対応すると書いている。" if action else "相手の返信待ち。"
    else:
        action = (who == "me" and kind in {"request", "question", "decision"}) or bool(due)
        reason = (
            "自分が返信・判断する可能性がある。"
            if action
            else "共有・参考の可能性がある。"
        )
    if due and not action and not from_me:
        action = True
        reason = "期限の手がかりがある。"
    title = text[:32] + ("…" if len(text) > 32 else "")
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
    tickets = list(dict.fromkeys([*thread.ticket_refs, *extract_ticket_refs(text)]))[:5]
    return {
        "id": f"{thread.id}:{message_index}:{digest}",
        "message_id": message.id if message else None,
        "message_index": message_index,
        "source": source,
        "is_latest": is_latest,
        "thread_message_count": thread_message_count,
        "sender": sender or (message.sender_name if message else None) or ("自分" if from_me else "不明"),
        "from_me": from_me,
        "received_at": anchor_at or (message.when if message else None),
        "quoted": quoted,
        "quote_index": quote_index,
        "header_parsed": header_parsed,
        "title": title,
        "excerpt": text[:600],
        "kind": kind,
        "who_acts": who,
        "due_hint": due,
        "ticket_candidates": tickets,
        "confidence": "mid",
        "action_needed": action,
        "action_reason": reason,
        "action_confidence": None,
        "decided_by": "rule",
    }


def _unit_priority(unit: dict[str, Any]) -> int:
    """重複した転送のどれを残すか。小さいほど優先する。"""
    if unit.get("quoted") and unit.get("header_parsed"):
        return 0
    if not unit.get("quoted") and unit.get("source") == "message":
        return 1
    if unit.get("quoted"):
        return 2
    return 1


def _dedupe_units(units: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """正規化した本文が同じ単位を1件にする。"""
    best: dict[str, tuple[tuple[int, int, int, int], int, dict[str, Any]]] = {}
    for index, unit in enumerate(units):
        text = unicodedata.normalize("NFKC", str(unit.get("excerpt") or ""))
        key = re.sub(r"\s+", "", text).lower()
        if not key:
            continue
        score = (
            _unit_priority(unit),
            int(unit.get("message_index") or 0),
            int(unit.get("quote_index") or 0),
            index,
        )
        current = best.get(key)
        if current is None or score < current[0]:
            best[key] = (score, index, unit)
    return [item[2] for item in sorted(best.values(), key=lambda value: value[1])]


def _units_from_thread(
    thread: Thread, as_of: str, config: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    units: list[dict[str, Any]] = []
    messages = sorted(thread.messages, key=lambda m: parse_dt(m.when) or datetime.min)
    me_emails, me_names = _identity_aliases(config)
    latest_index = len(messages) - 1
    multi = len(messages) > 1

    for index, message in enumerate(messages):
        blocks = _message_blocks_meta(message.body or "")
        if not blocks:
            text = ((message.body or "") if multi else ((message.body or "") or thread.excerpt)).strip()
            if text:
                blocks = [
                    {
                        "text": text,
                        "is_quote": False,
                        "quote_index": None,
                        "header_parsed": False,
                        "meta": {},
                    }
                ]
        for block in blocks:
            text = block["text"]
            chunks = _topic_chunks(text)
            if not chunks and not block["is_quote"] and index == latest_index:
                # 最新の返信が短い・引用だけでも、最新の状態として1件は残す。
                chunks = _topic_chunks((message.body or "").strip())
            for chunk in chunks:
                if block["is_quote"]:
                    meta = block["meta"]
                    quoted_from_me = _quoted_from_me(meta, message, me_emails, me_names)
                    sender = str(meta.get("sender_name") or "") or (
                        "自分" if quoted_from_me else (message.sender_name or "不明")
                    )
                    units.append(
                        _unit(
                            thread,
                            chunk,
                            as_of=as_of,
                            message=message,
                            message_index=index,
                            source="quote",
                            is_latest=index == latest_index,
                            thread_message_count=len(messages),
                            from_me=quoted_from_me,
                            sender=sender,
                            anchor_at=str(meta.get("sent_at") or "") or message.when,
                            quoted=True,
                            quote_index=block["quote_index"],
                            header_parsed=bool(block["header_parsed"]),
                        )
                    )
                else:
                    units.append(
                        _unit(
                            thread,
                            chunk,
                            as_of=as_of,
                            message=message,
                            message_index=index,
                            source="message",
                            is_latest=index == latest_index,
                            thread_message_count=len(messages),
                            quoted=False,
                        )
                    )
    units = _dedupe_units(units)
    if len(units) > 8:
        # 複数メッセージでは、最初のやり取りと直近6件を残す。
        units = units[:2] + units[-6:] if multi else units[:8]
    if multi:
        # 引用内の日時ではなく、スレッドの最新メールを先頭に置く。
        # 最新が引用だけの返信でも、先頭3件から落とさない。
        units.sort(
            key=lambda unit: (
                1 if unit.get("is_latest") else 0,
                int(unit.get("message_index") or 0),
                str(unit.get("received_at") or ""),
                int(unit.get("quote_index") or 0),
            ),
            reverse=True,
        )
    return units[:8]


def _annotate_split(split: dict[str, Any]) -> dict[str, Any]:
    topics = split.get("topics")
    if not isinstance(topics, list):
        return split
    for topic in topics:
        if not isinstance(topic, dict):
            continue
        kind = str(topic.get("kind") or "fyi")
        who = str(topic.get("who_acts") or "unknown")
        if "action_needed" not in topic:
            topic["action_needed"] = who == "me" or kind in {"request", "question", "decision"}
        if "action_reason" not in topic:
            topic["action_reason"] = (
                "自分が返信・判断する可能性がある。"
                if topic["action_needed"]
                else "共有・参考の可能性がある。"
            )
        topic.setdefault("decided_by", "rule")
    action_count = sum(1 for topic in topics if isinstance(topic, dict) and topic.get("action_needed"))
    split["action_count"] = action_count
    split.setdefault("summary", f"要処置 {action_count} / 話題 {len(topics)}")
    return split


def build_splits(
    threads: list[Thread],
    as_of: str,
    *,
    dummy_splits: list[dict[str, Any]] | None = None,
    config: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if dummy_splits:
        return [_annotate_split(copy.deepcopy(s)) for s in dummy_splits if isinstance(s, dict)]

    pairs: list[tuple[Thread, list[dict[str, Any]]]] = [
        (thread, _units_from_thread(thread, as_of, config)) for thread in threads
    ]
    for thread, units in pairs:
        if not thread.closed_by_reply:
            continue
        # 完了の返信が付いたチェーンでは、引用内の相手の依頼だけを伏せる。
        # 自分が書いた単位には触らない。AI はこの判定を戻せない。
        for unit in units:
            if unit.get("quoted") and not unit.get("from_me"):
                unit["action_needed"] = False
                unit["action_reason"] = "完了の返信済み。引用内の依頼は残っていない。"
                unit["deterministic_suppressed"] = True
                unit["ai_action_locked"] = True
    candidates = [pair for pair in pairs if len(pair[1]) >= 2]
    if not candidates:
        # 長いスレッドなのに話題の手がかりが少ない場合も、最新の状態を見せる。
        candidates = [pair for pair in pairs if len(pair[0].messages) > 1 and pair[1]]
    else:
        # 最新メールが短い・引用だけ・空で話題にならない場合も、
        # 位置ラベルだけは出せるようにスレッドを残す。
        for thread, units in pairs:
            last = thread.last_message
            if (
                last is not None
                and len(thread.messages) > 1
                and units
                and not any(unit.get("message_id") == last.id for unit in units)
            ):
                candidates.append((thread, units))
    candidates.sort(
        key=lambda pair: (
            len(pair[0].messages),
            len(pair[1]),
            str(pair[0].last_at or ""),
        ),
        reverse=True,
    )

    out: list[dict[str, Any]] = []
    for thread, units in candidates:
        action_count = sum(1 for unit in units if unit.get("action_needed"))
        ordered = sorted(thread.messages, key=lambda message: parse_dt(message.when) or datetime.min)
        last = thread.last_message
        latest_index = (
            next((index for index, message in enumerate(ordered) if message is last), len(ordered) - 1)
            if last is not None
            else max(0, len(ordered) - 1)
        )
        latest_sender = (last.sender_name if last is not None else None) or (
            "自分" if last is not None and last.is_from_me else "不明"
        )
        out.append(
            {
                "thread_id": thread.id,
                "topics": units,
                "action_count": action_count,
                "summary": f"要処置 {action_count} / 話題 {len(units)}",
                "note": "最新のやり取りを先に表示する。1通ずつ要処置を確認する。",
                "latest_at": last.when if last is not None else None,
                "latest_sender": latest_sender,
                "latest_message_id": last.id if last is not None else None,
                "latest_is_from_me": bool(last.is_from_me) if last is not None else False,
                "latest_message_index": latest_index,
                "latest_message_total": len(ordered),
                "closed_by_reply": bool(thread.closed_by_reply),
            }
        )
    return out
