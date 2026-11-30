"""メールの分類。

v0.1 は決定的なルールを土台にし、AI が使えるときは LLM で補正する。
AI が失敗した場合は、このモジュールのルールへ戻る。
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any, Iterable

from .categories import category_order, counts_template
from .models import MailMessage, Thread, days_between, parse_dt, to_iso

REQUEST_MARKERS = (
    "ください",
    "下さい",
    "お願い",
    "ご回答",
    "ご確認",
    "ご検討",
    "ご対応",
    "対応を",
    "至急",
    "可否",
    "見積",
    "提出",
    "締め",
    "期限",
    "回答を",
    "回答ください",
    "確認を",
    "教えて",
    "送って",
)
CC_ACTION_MARKERS = ("至急", "ご対応", "対応を", "期限", "本日中", "今日中")
IMPORTANT_MARKERS = ("至急", "重要", "障害", "クレーム", "期限", "本日中", "今日中")
NOISE_MARKERS = ("自動配信", "配信元", "メルマガ", "no-reply", "noreply", "newsletter")
# 完了・感謝の返信。依頼や質問が残っていれば完了にしない。
CLOSING_MARKERS = (
    "ありがとうございました",
    "ありがとうございます",
    "どうもありがとう",
    "助かりました",
    "感謝いたします",
    "感謝します",
    "感謝申し上げます",
    "完了しました",
    "完了いたしました",
    "完了できました",
    "完了できた",
    "完了いただきました",
    "無事完了",
    "完了となりました",
    "完了です",
    "対応済み",
    "対応が完了",
    "解決しました",
    "解決いたしました",
    "解決できました",
    "終了しました",
    "終わりました",
    "承知しました",
    "了解しました",
    "確認しました",
    "大丈夫です",
    "問題ありません",
    "お世話になりました",
)
CLOSING_BLOCKERS = (
    "ください",
    "下さい",
    "お願いいたします",
    "お願いします",
    "ご回答",
    "ご検討",
    "ご対応を",
    "対応を",
    "至急",
    "可否",
    "見積",
    "提出",
    "期限",
    "締切",
    "回答を",
    "確認を",
    "教えて",
    "送って",
    "相談",
    "いかが",
    "でしょうか",
    "ますか",
    "ましたか",
    "ませんか",
    "ありますか",
    "可能ですか",
    "？",
    "?",
    "まだ",
)
COURTESY_RE = re.compile(r"(?:何卒)?よろしく(?:お願い|頼み)(?:いた)?します[。、！!]?")
# 保留・確認中の語がある返信は、回答がそろっていないものとして完了候補にしない。
ANSWER_PENDING_MARKERS = (
    "確認中",
    "対応中",
    "調査中",
    "調整中",
    "検討中",
    "手配中",
    "保留",
    "後日",
    "追って",
    "改めて",
    "折り返し",
    "のちほど",
    "今しばらく",
    "少々お待ち",
    "未定",
    "まだ",
    "社内で確認",
    "持ち帰り",
)
# 自動返信・不在通知は、人からの回答として扱わない。
AUTO_REPLY_MARKERS = (
    "自動返信",
    "不在",
    "休暇",
    "外出",
    "退社",
    "out of office",
    "auto-reply",
    "ooo",
)
# 引用に残った元の依頼を除く単位。短い「はい」は消さない。
MIN_REPLY_BLOCK_CHARS = 20
CONDITIONAL_COURTESY_RE = re.compile(
    r"(?:また)?(?:何か|なにか)(?:ありましたら|ございましたら|あれば|あったら)"
    r".{0,40}?(?:ご連絡|ご相談|お知らせ)(?:ください|下さい)[。、！!]?"
    r"|(?:ご不明な点|不明点|ご質問|質問)(?:が)?(?:ありましたら|ございましたら|あれば)"
    r".{0,40}?(?:ご連絡|お問い合わせ)(?:ください|下さい)[。、！!]?"
    r"|(?:引き続き|今後とも|今後も).{0,20}?よろしく(?:お願い|頼み)(?:いた)?します[。、！!]?"
)
# 仲介者や相手への「ご確認いただきありがとうございました」は依頼ではない。
COURTESY_THANKS_RE = re.compile(
    r"(?:ご確認|ご対応|ご協力|ご尽力|ご検討|ご回答|ご連絡|お力添え|お世話)"
    r"(?:いただき|頂き|くださり|下さり|いただきました|頂きました)"
    r"(?:まして)?"
    r"(?:ありがとうございました|ありがとうございます|感謝いたします|感謝します|助かりました)?"
)
DUE_PATTERNS = (
    re.compile(r"(?<!\d)(20\d{2})[-/](\d{1,2})[-/](\d{1,2})(?!\d)"),
    re.compile(r"(?<!\d)(20\d{2})年\s*(\d{1,2})月\s*(\d{1,2})日"),
    re.compile(r"(?<!\d)(\d{1,2})月\s*(\d{1,2})日"),
    re.compile(r"(?<![\d/年-])(\d{1,2})\s*/\s*(\d{1,2})(?!\d)"),
)
# 日付の近くにこの語があるときだけ期限として拾う。日付だけでは拾わない。
DUE_MARKERS = ("期限", "締切", "締め切", "まで", "迄", "必着", "厳守")
DUE_MARKER_GAP = 12
DUE_PAST_DAYS = 180
DUE_FUTURE_DAYS = 400
TICKET_RE = re.compile(r"(?<![A-Z0-9-])((?:REDMINE|GITLAB|SUPPORT)-\d{1,8}|#\d{1,8})(?![0-9])", re.I)
WEEKDAYS = {"月": 0, "火": 1, "水": 2, "木": 3, "金": 4, "土": 5, "日": 6}


def clean_subject(subject: str) -> str:
    """表示用の件名。返信・転送の接頭辞とチケット表記を落とす。"""
    text = subject or ""
    for _ in range(8):
        before = text
        text = re.sub(r"^\s*(re|fwd?|返信|転送)\s*[:：]\s*", "", text, flags=re.I)
        text = re.sub(r"^\s*\[(?:REDMINE|GITLAB|SUPPORT)-\d+\]\s*", "", text, flags=re.I)
        text = re.sub(r"^\s*\[#\d+\]\s*", "", text)
        if text == before:
            break
    # 文中に残ったチケット表記も、表示では落とす。
    text = re.sub(r"\[(?:REDMINE|GITLAB|SUPPORT)-\d+\]", "", text, flags=re.I)
    text = re.sub(r"\[#\d+\]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_subject(subject: str) -> str:
    return clean_subject(subject).lower()


def strip_quoted(body: str) -> str:
    """返信本文だけを取り出す。Outlook Classic の引用ヘッダを優先する。"""
    lines = (body or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    kept: list[str] = []
    explicit = re.compile(
        r"^\s*(?:-{2,}\s*(?:Original Message|Forwarded message|転送|元のメッセージ)\s*-{2,}"
        r"|On\s.+?\swrote\s*:|.+?のメッセージ\s*:)\s*$",
        re.I,
    )
    header = re.compile(
        r"^\s*(?:From|Sent|To|Cc|Bcc|Reply-To|Subject|Date|"
        r"差出人|送信日時|送信日付|送信者|送信元|宛先|返信先|件名|題名|日時|日付)\s*[:：]",
        re.I,
    )
    lone_header = re.compile(r"^\s*(?:From|差出人|送信元)\s*[:：]", re.I)
    signature = re.compile(
        r"^\s*(?:--\s*$|Sent from my\b|送信元\s*[:：]|"
        r"このメールは.*(?:自動|配信)|本メール.*(?:自動|配信))",
        re.I,
    )
    separator = re.compile(r"^\s*(?:_{5,}|-{5,}|={5,})\s*$")

    def next_nonempty(start: int) -> str:
        for value in lines[start + 1 :]:
            if value.strip():
                return value.strip()
        return ""

    def header_block(index: int) -> bool:
        if not header.match(lines[index].strip()):
            return False
        # 単独の `From:` も引用の始まりとして扱う。
        if lone_header.match(lines[index].strip()):
            return True
        previous = ""
        for value in reversed(lines[:index]):
            if value.strip():
                previous = value.strip()
                break
        if previous and (explicit.match(previous) or separator.match(previous)):
            return True
        for value in lines[index + 1 : index + 4]:
            text = value.strip()
            if not text:
                continue
            return bool(header.match(text) or text.startswith("<"))
        return False

    for index, raw in enumerate(lines):
        stripped = raw.strip()
        if stripped.startswith(">"):
            continue
        if explicit.match(stripped) or header_block(index):
            break
        if signature.match(stripped):
            break
        if separator.match(stripped):
            # Outlook の区切り線の次にヘッダが続くなら引用。それ以外は署名。
            following = next_nonempty(index)
            if following and (header.match(following) or explicit.match(following)):
                break
            break
        kept.append(raw)
    text = "\n".join(kept).strip()
    return re.sub(r"\n{3,}", "\n\n", text)


def latest_body_text(body: str) -> str:
    """引用より後ろに書かれた返信も拾う。

    Classic Outlook では、返信が引用ブロックの下に置かれることがある。
    `strip_quoted` が空になったときだけ、引用ブロックの後に続く段落を返す。
    引用だけが返ってきたメールでは、引用内の古い感謝を最新本文にしない。
    """
    text = strip_quoted(body)
    if text.strip():
        return text
    source = (body or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = source.split("\n")
    header = re.compile(
        r"^\s*(?:From|Sent|To|Cc|Bcc|Reply-To|Subject|Date|"
        r"差出人|送信日時|送信日付|送信者|送信元|宛先|返信先|件名|題名|日時|日付)\s*[:：]",
        re.I,
    )
    quote_mark = re.compile(
        r"^\s*(?:-{2,}\s*(?:Original Message|Forwarded message|Forwarded by .+|転送元メッセージ|"
        r"転送されたメッセージ|転送|元のメッセージ)\s*-{2,}"
        r"|Begin forwarded message\s*:?"
        r"|On\s.+?\swrote\s*:|.+?のメッセージ\s*:|_{5,}|-{5,}|={5,})\s*$",
        re.I,
    )
    signature = re.compile(r"^\s*(?:--\s*$|Sent from my\b|送信元\s*[:：])", re.I)

    boundary = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if quote_mark.match(stripped) or header.match(stripped) or stripped.startswith(">"):
            boundary = index
            break
    if boundary is None:
        return ""
    # 先頭が `>` の引用だけなら、引用の外に書かれた返信はない。
    if lines[boundary].strip().startswith(">"):
        return ""

    paragraphs: list[str] = []
    kept: list[str] = []
    for line in lines[boundary + 1 :]:
        stripped = line.strip()
        if not stripped:
            value = "\n".join(kept).strip()
            if value:
                paragraphs.append(value)
            kept = []
            continue
        if (
            header.match(stripped)
            or quote_mark.match(stripped)
            or signature.match(stripped)
            or stripped.startswith(">")
            or stripped.startswith("<")
        ):
            continue
        kept.append(line)
    value = "\n".join(kept).strip()
    if value:
        paragraphs.append(value)
    # 引用本体の段落が1つだけなら、それは引用内の古い本文である。
    # 引用の後ろに返信が続く Classic の bottom-post だけを拾う。
    if len(paragraphs) >= 2:
        return paragraphs[-1]
    return ""


def _normalize_reply_block(text: str) -> str:
    """引用かどうかを比べるための正規化。全角半角、空白、改行の差を消す。"""
    value = unicodedata.normalize("NFKC", text or "")
    value = re.sub(r"(?m)^\s*>+\s*", "", value)
    return re.sub(r"\s+", "", value).casefold()


def reply_text(last: MailMessage, thread: Thread | None = None) -> str:
    """相手の返信から、引用に残った元の依頼を除いた本文を返す。

    `latest_body_text` の後に、前のメッセージと同じ長い塊だけを落とす。
    「はい」「11月20日です」のような短い回答は、前の本文と同じでも残す。
    """
    raw = latest_body_text(last.body).strip()
    if not raw or thread is None:
        return raw
    previous: list[str] = []
    for message in thread.messages:
        if message is last:
            continue
        if message.id == last.id and message.when == last.when:
            continue
        previous.append(message.body)
    previous_norms: list[str] = []
    for body in previous:
        norm = _normalize_reply_block(body)
        if len(norm) >= MIN_REPLY_BLOCK_CHARS:
            previous_norms.append(norm)
    if not previous_norms:
        return raw

    def is_previous(value: str, *, exact: bool = False) -> bool:
        norm = _normalize_reply_block(value)
        if len(norm) < MIN_REPLY_BLOCK_CHARS:
            return False
        if exact:
            return any(norm == item for item in previous_norms)
        return any(norm in item for item in previous_norms)

    blocks: list[str] = []
    for block in re.split(r"\n\s*\n", raw):
        lines: list[str] = []
        for line in block.splitlines():
            kept: list[str] = []
            for sentence in re.split(r"(?<=[。！？!?])", line):
                if sentence and not is_previous(sentence):
                    kept.append(sentence)
            value = "".join(kept).strip()
            if value:
                lines.append(value)
        joined = "\n".join(lines).strip()
        if joined and not (is_previous(joined) or is_previous(joined, exact=True)):
            blocks.append(joined)
    return re.sub(r"\n{3,}", "\n\n", "\n\n".join(blocks)).strip()


def _excerpt_text(text: str, limit: int = 400) -> str:
    value = re.sub(r"\s+", " ", text or "").strip()
    return value[:limit]


def first_sentence(text: str, limit: int = 120) -> str | None:
    """引用を除いた本文の最初の1文。回答の根拠に使う。"""
    source = (text or "").strip()
    if not source:
        return None
    for sentence in re.split(r"(?<=[。！？!?])\s*|\n+", source):
        value = sentence.strip()
        if value:
            return value[:limit]
    return None


def _sentence_for_other(
    sentence: str,
    me_names: set[str],
    other_names: set[str],
) -> bool:
    """文頭の宛名が自分以外なら True。"""
    norm = _normalize_name(sentence)
    if not norm:
        return False
    if any(name and norm.startswith(name + "、") for name in me_names):
        return False
    for name in other_names:
        if not name or not norm.startswith(name):
            continue
        rest = norm[len(name) :]
        if rest.startswith(("、", ",", "：", ":")):
            return True
    return False


def completion_evidence(
    body: str,
    *,
    me_names: Iterable[str] = (),
    other_names: Iterable[str] = (),
    from_me: bool = False,
    reply: str | None = None,
) -> dict[str, Any]:
    """完了・感謝の根拠と、依頼・質問の残りを返す。

    `reply` を渡したときは、引用を除いた本文としてそれを使う。
    """
    raw = latest_body_text(body) if reply is None else reply
    me = {_normalize_name(value) for value in me_names if _normalize_name(value)}
    others = {_normalize_name(value) for value in other_names if _normalize_name(value)}
    if not from_me and others:
        # 仲介者など、自分以外の宛名に付いた依頼は完了を妨げない。
        sentences = re.split(r"(?<=[。！？!?])\s*|\n+", raw)
        kept: list[str] = []
        for sentence in sentences:
            normalized = re.sub(r"\s+", "", sentence)
            has_blocker = any(marker in normalized for marker in CLOSING_BLOCKERS)
            if has_blocker and _sentence_for_other(sentence, me, others):
                continue
            kept.append(sentence)
        raw = "\n".join(kept)
    text = re.sub(r"\s+", "", raw)
    matched = [marker for marker in CLOSING_MARKERS if marker in text]
    if not text:
        return {"closed": False, "matched": matched, "blockers": []}
    # 「よろしくお願いします」と、相手への過去の感謝は依頼ではない。
    check = COURTESY_RE.sub("", text)
    check = CONDITIONAL_COURTESY_RE.sub("", check)
    check = COURTESY_THANKS_RE.sub("", check)
    blockers = [marker for marker in CLOSING_BLOCKERS if marker in check]
    return {"closed": bool(matched) and not blockers, "matched": matched, "blockers": blockers}


def completion_names(message: MailMessage, config: dict[str, Any]) -> tuple[list[str], list[str]]:
    """完了判定で使う、自分と自分以外の宛名を返す。"""
    identity = config.get("identity", {}) if isinstance(config.get("identity"), dict) else {}
    me = [str(value) for value in identity.get("me_names", ["自分"]) if str(value)]
    me_norm = {_normalize_name(value) for value in me}
    others: list[str] = []
    for target in [*message.to, *message.cc]:
        name = str(target).split("<", 1)[0].strip()
        if not name or "@" in name:
            continue
        norm = _normalize_name(name)
        if norm and norm not in me_norm and norm not in others:
            others.append(norm)
    return me, others


def _is_closing_message(body: str) -> bool:
    """完了・感謝の返信かを、引用を除いた本文だけで判定する。"""
    return bool(completion_evidence(body)["closed"])


def excerpt_of(body: str, limit: int = 400) -> str:
    return _excerpt_text(latest_body_text(body), limit)


def extract_ticket_refs(text: str) -> list[str]:
    found: list[str] = []
    for match in TICKET_RE.finditer(text or ""):
        value = match.group(1).upper()
        if value.startswith("#"):
            value = "#" + value[1:]
        if value not in found:
            found.append(value)
    return found


def _valid_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _marker_gap(text: str, start: int, end: int) -> int | None:
    """日付の前後で、いちばん近い期限の語までの文字数。語がなければ None。"""
    best: int | None = None
    for marker in DUE_MARKERS:
        index = text.find(marker)
        while index != -1:
            if index >= end:
                gap = index - end
            elif index + len(marker) <= start:
                gap = start - (index + len(marker))
            else:
                gap = 0
            if best is None or gap < best:
                best = gap
            index = text.find(marker, index + 1)
    return best


def _nearest_year_date(base: date, month: int, day: int) -> date | None:
    """年がない日付は、基準日にいちばん近い年で解釈する。"""
    options = [
        value
        for value in (
            _valid_date(base.year - 1, month, day),
            _valid_date(base.year, month, day),
            _valid_date(base.year + 1, month, day),
        )
        if value is not None
    ]
    if not options:
        return None
    return min(options, key=lambda value: (abs((value - base).days), value))


def _in_due_window(value: date, base: date) -> bool:
    """古すぎる日付と、遠すぎる未来の日付は期限にしない。"""
    return base - timedelta(days=DUE_PAST_DAYS) <= value <= base + timedelta(days=DUE_FUTURE_DAYS)


def extract_due(text: str, today: date | None = None) -> str | None:
    """本文から期限を1つだけ拾う。

    日付の近くに「期限」「締切」「まで」などの語があるものだけを拾う。
    年がない日付は基準日に近い年で解釈する。相対の日付は基準日から計算する。
    誤検知より取りこぼしを許す。
    """
    if not text:
        return None
    base = today or date.today()
    candidates: list[tuple[int, int, date]] = []
    full_spans: list[tuple[int, int]] = []

    for index, pattern in enumerate(DUE_PATTERNS):
        for match in pattern.finditer(text):
            if index < 2:
                full_spans.append((match.start(), match.end()))
                value = _valid_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
            else:
                # 「2025年3月10日」の一部を、年なしの日付として拾い直さない。
                if any(start <= match.start() and match.end() <= end for start, end in full_spans):
                    continue
                value = _nearest_year_date(base, int(match.group(1)), int(match.group(2)))
            if value is None or not _in_due_window(value, base):
                continue
            gap = _marker_gap(text, match.start(), match.end())
            # 「11月20日中」のように、日付の直後の「中」も期限の印にする。
            if text[match.end() : match.end() + 1] == "中":
                gap = 0 if gap is None else min(gap, 0)
            if gap is None or gap > DUE_MARKER_GAP:
                continue
            candidates.append((gap, match.start(), value))

    for word, offset in (("明後日", 2), ("明日", 1), ("本日", 0), ("今日", 0)):
        for match in re.finditer(word, text):
            value = base + timedelta(days=offset)
            if not _in_due_window(value, base):
                continue
            gap = _marker_gap(text, match.start(), match.end())
            if text[match.end() : match.end() + 1] in {"中", "迄"}:
                gap = 0 if gap is None else min(gap, 0)
            if gap is None or gap > DUE_MARKER_GAP:
                continue
            candidates.append((gap, match.start(), value))

    match = re.search(r"(今週|来週|再来週)\s*([月火水木金土日])", text)
    if match:
        week_offset = {"今週": 0, "来週": 1, "再来週": 2}[match.group(1)]
        monday = base - timedelta(days=base.weekday()) + timedelta(weeks=week_offset)
        target = monday + timedelta(days=WEEKDAYS[match.group(2)])
        if match.group(1) == "今週" and target < base:
            target += timedelta(weeks=1)
        gap = _marker_gap(text, match.start(), match.end())
        if gap is not None and gap <= DUE_MARKER_GAP and _in_due_window(target, base):
            candidates.append((gap, match.start(), target))

    match = re.search(r"週末|月末", text)
    if match:
        if match.group(0) == "週末":
            monday = base - timedelta(days=base.weekday())
            target = monday + timedelta(days=4)
            if target < base:
                target += timedelta(weeks=1)
        elif base.month == 12:
            target = date(base.year, 12, 31)
        else:
            target = date(base.year, base.month + 1, 1) - timedelta(days=1)
        gap = _marker_gap(text, match.start(), match.end())
        if gap is not None and gap <= DUE_MARKER_GAP and _in_due_window(target, base):
            candidates.append((gap, match.start(), target))

    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    return candidates[0][2].isoformat()


def _first_sentence(text: str, markers: Iterable[str]) -> str | None:
    source = strip_quoted(text)
    if not source:
        return None
    sentences = re.split(r"(?<=[。！？!?])\s*|\n+", source)
    for sentence in sentences:
        candidate = sentence.strip()
        if not candidate:
            continue
        if any(marker in candidate for marker in markers):
            return candidate[:200]
    return None


def _me_aliases(config: dict[str, Any]) -> tuple[set[str], set[str]]:
    identity = config.get("identity", {}) if isinstance(config.get("identity"), dict) else {}
    emails = {str(x).lower() for x in identity.get("me_emails", []) if str(x)}
    emails.add("me@example.invalid")  # dummy fixture 用
    names = {str(x) for x in identity.get("me_names", ["自分"]) if str(x)}
    return emails, names


def _team_aliases(config: dict[str, Any]) -> tuple[set[str], set[str]]:
    identity = config.get("identity", {}) if isinstance(config.get("identity"), dict) else {}
    emails = {str(x).lower() for x in identity.get("team_emails", []) if str(x)}
    names = {str(x) for x in identity.get("team_names", ["部下B", "上長C"]) if str(x)}
    return emails, names


def _domains(identity: dict[str, Any], key: str, legacy: str = "") -> set[str]:
    values = {str(x).strip().lower().lstrip("@") for x in identity.get(key, []) if str(x).strip()}
    if legacy:
        values.add(legacy.strip().lower().lstrip("@"))
    return values


def _me_domains(config: dict[str, Any]) -> set[str]:
    emails, _ = _me_aliases(config)
    return {email.rsplit("@", 1)[-1] for email in emails if "@" in email}


def _in_domain(email: str, domains: set[str]) -> bool:
    if not email or "@" not in email:
        return False
    host = email.rsplit("@", 1)[-1]
    return any(host == domain or host.endswith("." + domain) for domain in domains if domain)


def _target_email(value: str) -> str:
    """Name <email> 形式からメールアドレスを取り出す。"""
    text = str(value or "").strip()
    match = re.search(r"<([^<>@\s]+@[^<>\s]+)>", text)
    if match:
        return match.group(1).lower()
    if "@" in text and " " not in text:
        return text.lower()
    return ""


def _normalize_name(value: str) -> str:
    """表示名の空白・敬称・全角半角をそろえる。"""
    text = unicodedata.normalize("NFKC", str(value or "")).lower()
    text = re.sub(r"\s+", "", text)
    return text.replace("様", "")


def _counterpart(message: MailMessage, config: dict[str, Any]) -> str:
    if message.counterpart_hint:
        return message.counterpart_hint
    identity = config.get("identity", {}) if isinstance(config.get("identity"), dict) else {}
    team_emails, team_names = _team_aliases(config)
    team_domains = {email.rsplit("@", 1)[-1] for email in team_emails if "@" in email}
    customer_names = {_normalize_name(x) for x in identity.get("customer_names", ["顧客A"]) if str(x)}
    partner_names = {_normalize_name(x) for x in identity.get("partner_names", []) if str(x)}
    internal_names = {_normalize_name(x) for x in identity.get("internal_names", ["他部門D"]) if str(x)}
    team_names = {_normalize_name(x) for x in team_names}
    customer_domains = _domains(identity, "customer_domains")
    partner_domains = _domains(identity, "partner_domains")
    internal_domains = _domains(identity, "internal_domains", str(identity.get("internal_domain") or ""))
    internal_domains |= _me_domains(config)
    email = (message.sender_email or "").lower()
    name = _normalize_name(message.sender_name or "")
    if not message.is_from_me:
        if name in team_names or email in team_emails or _in_domain(email, team_domains):
            return "team"
        if name in customer_names or _in_domain(email, customer_domains):
            return "customer"
        if name in partner_names or _in_domain(email, partner_domains):
            return "partner"
        if name in internal_names or _in_domain(email, internal_domains):
            return "internal"
    if message.is_from_me:
        for target in [*message.to, *message.cc]:
            address = _target_email(str(target))
            target_name = _normalize_name(str(target))
            if (
                (address and (address in team_emails or _in_domain(address, team_domains)))
                or any(name and name in target_name for name in team_names)
            ):
                return "team"
            if _in_domain(address, customer_domains) or any(
                name and name in target_name for name in customer_names
            ):
                return "customer"
            if _in_domain(address, partner_domains) or any(
                name and name in target_name for name in partner_names
            ):
                return "partner"
            if _in_domain(address, internal_domains) or any(
                name and name in target_name for name in internal_names
            ):
                return "internal"
    if "@" in email and not email.endswith("@example.invalid"):
        return "external"
    return "unknown"


def _addressed(message: MailMessage, config: dict[str, Any]) -> str | None:
    emails, names = _me_aliases(config)
    targets = [*message.to, *message.cc]
    for target in targets:
        lowered = str(target).lower()
        if any(alias and alias in lowered for alias in emails) or any(
            name and name in str(target) for name in names
        ):
            if target in message.to:
                return "to"
            return "cc"
    # 表示名だけの宛先（TO に自分）を拾う。
    if any(name and name in " ".join(message.to) for name in names):
        return "to"
    if any(name and name in " ".join(message.cc) for name in names):
        return "cc"
    return None


def classify_thread(thread: Thread, config: dict[str, Any], as_of: str) -> Thread:
    thread.messages.sort(key=lambda m: parse_dt(m.when) or datetime.min)
    last = thread.last_message
    if last is None:
        thread.category = "unknown"
        thread.reason = "メッセージがない。"
        return thread

    first_subject = thread.first_message.subject if thread.first_message else last.subject
    thread.subject = clean_subject(first_subject) or "(件名なし)"
    thread.message_count = len(thread.messages)
    thread.unread = any(m.unread for m in thread.messages)
    thread.last_from = "自分" if last.is_from_me else (last.sender_name or "不明")
    addressed_message = thread.latest_received or last
    thread.addressed = _addressed(addressed_message, config)
    if thread.addressed is None and last.is_from_me and last.to:
        thread.addressed = "to"
    reply = reply_text(last, thread)
    thread.excerpt = _excerpt_text(reply)

    other = next((m for m in reversed(thread.messages) if not m.is_from_me), None)
    thread.counterpart = _counterpart(other or last, config)

    text = f"{last.subject}\n{reply}"
    normalized_text = unicodedata.normalize("NFKC", text).lower()
    lowered = normalized_text
    has_request = any(marker in text for marker in REQUEST_MARKERS)
    has_outbound = any(message.is_from_me for message in thread.messages)
    cc_action = any(marker in text for marker in CC_ACTION_MARKERS)
    me_names, other_names = completion_names(last, config)
    completion = completion_evidence(
        last.body,
        me_names=me_names,
        other_names=other_names,
        from_me=last.is_from_me,
        reply=reply,
    )
    closing = bool(completion["closed"])
    noise = any(marker in lowered for marker in NOISE_MARKERS)
    last_at = parse_dt(last.when)
    due_base = last_at.date() if last_at else (parse_dt(as_of).date() if parse_dt(as_of) else None)
    # 期限は最新メッセージの引用を除いた本文から拾う。相対の日付は受信日を基準にする。
    due_text = f"{last.subject}\n{latest_body_text(last.body)}"
    due = last.due_hint or extract_due(due_text, due_base)
    thread.due = due
    thread.due_source = "rule" if due else None
    thread.due_basis = None
    thread.ticket_refs = list(dict.fromkeys([*last.ticket_refs, *extract_ticket_refs(text)]))
    thread.tags = []

    if noise:
        thread.category = "read"
        thread.reason = "自動配信・広告。返信は不要。"
    elif closing:
        thread.category = "read"
        thread.reason = "完了・感謝の返信。返信は不要。"
    elif last.is_from_me:
        thread.category = "wait"
        thread.reason = "最後の送信者が自分。相手の返信がない。"
    elif thread.addressed == "to":
        if has_outbound or has_request:
            thread.category = "act"
            if has_request:
                thread.reason = f"自分宛で、最後の送信者が{last.sender_name or '相手'}。返信していない。"
            else:
                thread.reason = "自分宛の最新返信。往復の最後なので確認する。"
        else:
            thread.category = "read"
            thread.reason = "自分宛だが、依頼の語がない。"
    elif thread.addressed == "cc":
        if cc_action:
            thread.category = "act"
            thread.reason = "CC だが、対応を求める語がある。"
        else:
            thread.category = "read"
            thread.reason = "CC で受けた共有。"
    else:
        thread.category = "read" if thread.counterpart != "unknown" else "unknown"
        thread.reason = "宛先を判定できない。" if thread.category == "unknown" else "自分宛の依頼ではない。"

    if thread.category in {"act", "wait"}:
        thread.elapsed_days = days_between(last.when, as_of)
    else:
        thread.elapsed_days = None

    thread.evidence = _first_sentence(reply, REQUEST_MARKERS) or _first_sentence(reply, ("",))
    if thread.evidence and thread.evidence not in thread.excerpt:
        thread.evidence = thread.excerpt[:160] or None

    # 返信が依頼への回答になっているか。分類は変えず、完了の候補として別に持つ。
    normalized_reply = unicodedata.normalize("NFKC", reply).lower()
    compact_reply = re.sub(r"\s+", "", normalized_reply)
    pending = any(marker in compact_reply for marker in ANSWER_PENDING_MARKERS)
    auto_reply = any(marker in normalized_text for marker in AUTO_REPLY_MARKERS)
    thread.answered_by_reply = bool(
        not last.is_from_me
        and has_outbound
        and thread.addressed == "to"
        and not noise
        and not auto_reply
        and reply.strip()
        and not closing
        and not completion["blockers"]
        and not has_request
        and not pending
    )
    thread.answer_source = "rule" if thread.answered_by_reply else None
    thread.answer_basis = first_sentence(reply) if thread.answered_by_reply else None

    thread.importance = "high" if (
        last.importance >= 2 or any(marker in text for marker in IMPORTANT_MARKERS)
    ) else "normal"
    if thread.category == "act":
        thread.tags.append("要返信")
    elif thread.category == "wait":
        thread.tags.append("返信待ち")
    elif thread.category == "read":
        thread.tags.append("完了" if closing and not noise else "共有")
    if due:
        thread.tags.append("期限あり")
    if thread.importance == "high":
        thread.tags.append("重要")
    if thread.ticket_refs:
        thread.tags.append("チケットあり")

    thread.closed_by_reply = closing and not noise
    thread.completion_source = "rule" if thread.closed_by_reply else None
    thread.completion_basis = (
        str(completion["matched"][0]) if thread.closed_by_reply and completion["matched"] else None
    )
    thread.decided_by = "rule"
    thread.confidence = None
    thread.changed = False
    thread.last_at = last.when
    if last.entry_id:
        thread.local_action = {
            "kind": "open_mail",
            "entry_id": last.entry_id,
        }
        if last.store_id:
            thread.local_action["store_id"] = last.store_id
    return thread


def build_threads(messages: list[MailMessage], config: dict[str, Any], as_of: str) -> list[Thread]:
    groups: dict[str, list[MailMessage]] = {}
    for message in messages:
        key = message.conversation_id or normalize_subject(message.subject) or message.id
        groups.setdefault(key, []).append(message)

    threads: list[Thread] = []
    for key, group in groups.items():
        group.sort(key=lambda m: parse_dt(m.when) or datetime.min)
        first = group[0]
        subject = clean_subject(first.subject) or "(件名なし)"
        thread_id = key if key.startswith("mail:thread:") else "mail:thread:" + hashlib.sha1(
            key.encode("utf-8")
        ).hexdigest()[:8]
        thread = Thread(id=thread_id, subject=subject, messages=group)
        threads.append(classify_thread(thread, config, as_of))

    order = category_order(config)
    threads.sort(
        key=lambda t: (
            order.get(t.category, len(order)),
            -(t.elapsed_days or 0),
            t.due or "9999-99-99",
            t.subject,
        )
    )
    # 画面の id を安定させるため、並び順に採番し直す。dummy の id は保持する。
    for index, thread in enumerate(threads, start=1):
        if not thread.id.startswith("mail:thread:"):
            thread.id = f"mail:thread:{index:03d}"
    return threads


def counts_of(
    threads: list[Thread], config: dict[str, Any] | None = None
) -> dict[str, int]:
    counts = counts_template(config)
    counts["threads"] = len(threads)
    for thread in threads:
        key = thread.category if thread.category in counts else "unknown"
        counts[key] += 1
        if thread.is_new:
            counts["new"] += 1
        if thread.is_updated:
            counts["updated"] += 1
    return counts
