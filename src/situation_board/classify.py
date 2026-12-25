"""メールの分類。

v0.1 は決定的なルールを土台にし、AI が使えるときは LLM で補正する。
AI が失敗した場合は、このモジュールのルールへ戻る。
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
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
# 依頼と質問の判定。話題の名詞（見積、提出、期限など）は依頼の形ではないので入れない。
# 回答の判定は従来どおり request_body_text を使い、この判定は送信の意図と開いた項目に使う。
REQUEST_SIGNAL_MARKERS = (
    "ください",
    "下さい",
    "お願い",
    "ご確認",
    "ご回答",
    "ご返信",
    "ご対応",
    "ご検討",
    "ご承認",
    "ご教示",
    "至急",
    "急ぎ",
    "回答を",
    "回答ください",
    "確認を",
    "教えて",
    "送って",
)
REQUEST_FORM_MARKERS = (
    "ください",
    "下さい",
    "お願いします",
    "お願いいたします",
    "ご回答ください",
    "ご回答のほど",
    "ご確認ください",
    "ご確認のほど",
    "ご検討ください",
    "ご検討のほど",
    "ご対応ください",
    "ご対応のほど",
    "教えて",
    "確認したい",
    "いただけますか",
    "いただけますと",
    "幸いです",
)
QUESTION_MARKERS = (
    "いかが",
    "でしょうか",
    "ますか",
    "ましたか",
    "ませんか",
    "ありますか",
    "可能ですか",
    "ましょうか",
    "？",
    "?",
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
    "完了しています",
    "完了しております",
    "対応しました",
    "対応いたしました",
    "対応済みです",
    "対応済み",
    "対応が完了",
    "作業完了です",
    "送付しました",
    "送付いたしました",
    "送りました",
    "送りいたしました",
    "提出しました",
    "提出いたしました",
    "共有しました",
    "共有いたしました",
    "解決しました",
    "解決いたしました",
    "解決できました",
    "終了しました",
    "終わりました",
    "了解です",
    "了解しました",
    "承知しました",
    "承知いたしました",
    "かしこまりました",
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
# 実作業を終えたと明示する語。話題の名詞だけの blocker では止めない。
ACTION_COMPLETION_MARKERS = (
    "送付しました",
    "送付いたしました",
    "送りました",
    "送りいたしました",
    "提出しました",
    "提出いたしました",
    "共有しました",
    "共有いたしました",
)
TOPIC_BLOCKERS = ("見積", "提出", "期限", "至急", "可否")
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
# 自分の短い相づち。最新の受信メールが完了なら、この返信だけでは閉じ直さない。
COURTESY_ACK_MARKERS = (
    "ありがとうございました",
    "ありがとうございます",
    "どうもありがとう",
    "助かりました",
    "感謝いたします",
    "感謝します",
    "感謝申し上げます",
    "お疲れ様です",
    "お疲れさまです",
    "了解です",
    "了解しました",
    "承知しました",
    "承知いたしました",
    "かしこまりました",
    "大丈夫です",
    "問題ありません",
    "はい",
    "よろしくお願いします",
    "よろしくお願いいたします",
)
# 相づちに見えても、次の行動を約束する文は新しい依頼への返信として扱う。
ACTION_PROMISE_MARKERS = (
    "対応します",
    "対応いたします",
    "対応する",
    "確認します",
    "確認いたします",
    "進めます",
    "進めていきます",
    "送ります",
    "送付します",
    "返信します",
    "連絡します",
    "着手します",
    "折り返します",
)
# 相づちや完了の語が付いていても、これから動く約束がある文は完了にしない。
COMPLETION_BLOCKERS = CLOSING_BLOCKERS + ACTION_PROMISE_MARKERS
ACK_MAX_CHARS = 120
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
TICKET_RE = re.compile(r"(?<![A-Z0-9_-])((?:REDMINE|GITLAB|SUPPORT)-\d{1,8}|#\d{1,8})(?![A-Z0-9_-])", re.I)
WEEKDAYS = {"月": 0, "火": 1, "水": 2, "木": 3, "金": 4, "土": 5, "日": 6}


def clean_subject(subject: str) -> str:
    """表示用の件名。返信・転送の接頭辞とチケット表記を落とす。"""
    text = subject or ""
    for _ in range(8):
        before = text
        text = re.sub(
            r"^\s*(re|fwd?|返信|転送)(?:\[\d+\])?\s*[:：]\s*", "", text, flags=re.I
        )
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
            has_blocker = any(marker in normalized for marker in COMPLETION_BLOCKERS)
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
    blockers = [marker for marker in COMPLETION_BLOCKERS if marker in check]
    # 「提出しました」のような実作業の完了は、話題の名詞だけでは止めない。
    # 依頼の形（ください、お願いします、質問）は従来どおり止める。
    if any(marker in check for marker in ACTION_COMPLETION_MARKERS):
        blockers = [marker for marker in blockers if marker not in TOPIC_BLOCKERS]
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


def request_body_text(body: str) -> str:
    """回答判定に使う本文。挨拶と感謝を除き、依頼語だけを残す。"""
    text = str(body or "")
    check = COURTESY_RE.sub("", text)
    check = CONDITIONAL_COURTESY_RE.sub("", check)
    check = COURTESY_THANKS_RE.sub("", check)
    for marker in sorted(COURTESY_ACK_MARKERS, key=len, reverse=True):
        check = check.replace(marker, "")
    return check


def _is_courtesy_ack(body: str) -> bool:
    """短い相づちだけで、依頼も行動の約束もない返信か。"""
    text = unicodedata.normalize("NFKC", str(body or ""))
    compact = re.sub(r"[\s。、！!．.・,，]+", "", text).lower()
    if not compact or len(compact) > ACK_MAX_CHARS:
        return False
    if any(marker in compact for marker in REQUEST_MARKERS):
        return False
    if any(marker in compact for marker in CLOSING_BLOCKERS):
        return False
    if any(marker in compact for marker in ACTION_PROMISE_MARKERS):
        return False
    remaining = compact
    for marker in sorted(COURTESY_ACK_MARKERS, key=len, reverse=True):
        remaining = remaining.replace(marker, "")
    return not remaining


def is_request_or_question(text: str) -> bool:
    """依頼・質問の形か。話題の名詞だけでは依頼にしない。"""
    value = unicodedata.normalize("NFKC", request_body_text(text))
    return any(marker in value for marker in REQUEST_FORM_MARKERS) or any(
        marker in value for marker in QUESTION_MARKERS
    )


def has_request_signal(text: str) -> bool:
    """依頼の印があるか。件名・本文の話題の名詞だけでは依頼にしない。"""
    return is_request_or_question(text) or any(
        marker in text for marker in REQUEST_SIGNAL_MARKERS
    )


def sent_last_intent(body: str, *, reply: str | None = None) -> str:
    """自分の送信が、約束・依頼・共有のどれかを返す。

    引用を除いた本文だけで決める。決められないときは `unknown` にする。
    相づちだけの送信は `informational` とし、新しい依頼にはしない。
    依頼の形を約束より先に見る。`確認しますか?` は依頼、`確認します` は約束である。
    """
    raw = latest_body_text(body) if reply is None else reply
    compact = re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(raw or "")))
    if not compact:
        return "unknown"
    if _is_courtesy_ack(raw):
        return "informational"
    if is_request_or_question(raw):
        return "request"
    if any(marker in compact for marker in ACTION_PROMISE_MARKERS):
        return "promise"
    return "informational"


def _request_text_for_ledger(
    message: MailMessage, reply: str, config: dict[str, Any] | None
) -> str:
    """受信メールの依頼から、自分以外の宛名に付いた依頼を除く。"""
    if message.is_from_me or not config:
        return reply
    me_names, other_names = completion_names(message, config)
    me = {_normalize_name(value) for value in me_names if _normalize_name(value)}
    others = {_normalize_name(value) for value in other_names if _normalize_name(value)}
    if not others:
        return reply
    kept: list[str] = []
    for sentence in re.split(r"(?<=[。！？!?])\s*|\n+", reply):
        if is_request_or_question(sentence) and _sentence_for_other(sentence, me, others):
            continue
        kept.append(sentence)
    return "\n".join(kept)


def apply_open_item_ledger(
    thread: Thread, config: dict[str, Any] | None = None
) -> dict[str, Any]:
    """時系列で開いた依頼と約束を数える決定論的な近似。

    意味解析はしない。各メッセージを1回だけ見て、次の規則で増減する。

    - 受信の依頼・質問は、開いた受信依頼を1つ増やす。
    - 送信の約束は、開いた送信約束を1つ増やす。
    - 送信の依頼・質問は、開いた送信依頼を1つ増やす。受信依頼は閉じない。
    - 実質的な送信の回答は、受信依頼を1つ閉じる。
    - 受信の回答は、送信依頼を1つ閉じる。
    - 送信の完了は、送信約束をすべて閉じ、受信依頼を1つ閉じる。送信依頼は閉じない。
    - 受信の完了は、送信依頼を1つ閉じる。送信約束と受信依頼は閉じない。
    - 完了と同じメッセージに新しい依頼・質問があれば、完了の後にそれも開く。
    - 相づちだけの送信は、受信依頼を閉じない。
    """
    ordered = [
        message
        for _, message in sorted(
            enumerate(thread.messages),
            key=lambda pair: (parse_dt(pair[1].when) or datetime.min, pair[0]),
        )
    ]
    inbound = 0
    promises = 0
    outbound = 0
    for message in ordered:
        # 監視中・自分の操作の通知は、依頼として数えず、開いた項目も閉じない。
        if not message.is_from_me and message.notice_role in {"other", "own"}:
            continue
        # 各メッセージ自身の引用だけを除く。他のメッセージとの比較はしない。
        # 比較すると、後続の返信が引用した元の依頼まで消してしまう。
        reply = latest_body_text(message.body)
        compact = re.sub(r"\s+", "", unicodedata.normalize("NFKC", reply))
        courtesy = _is_courtesy_ack(reply)
        auto_reply = (not message.is_from_me) and any(
            marker in unicodedata.normalize("NFKC", reply).lower()
            for marker in AUTO_REPLY_MARKERS
        )
        completion = bool(
            completion_evidence(
                message.body,
                from_me=message.is_from_me,
                reply=reply,
            )["closed"]
        )
        request_reply = _request_text_for_ledger(message, reply, config)
        request = (
            bool(compact)
            and not courtesy
            and is_request_or_question(request_reply)
        )
        # 依頼の形を約束より先に見る。`確認しますか?` は依頼で、約束ではない。
        promise = (
            bool(compact)
            and not courtesy
            and not request
            and any(marker in compact for marker in ACTION_PROMISE_MARKERS)
        )
        if message.is_from_me:
            if courtesy:
                # 相づちだけの送信は、受信依頼を閉じない。
                continue
            if completion:
                promises = 0
                inbound = max(0, inbound - 1)
            # 完了と同じメッセージにある新しい依頼・約束も開く。
            if request:
                outbound += 1
            elif promise:
                promises += 1
            elif not completion:
                inbound = max(0, inbound - 1)
        else:
            if auto_reply:
                # 自動返信・不在通知は、人からの回答として扱わない。
                continue
            if courtesy:
                # 相づちでも、自分の依頼への返事なら送信依頼を1つ閉じる。
                outbound = max(0, outbound - 1)
                continue
            if completion:
                # 相手の完了は自分の依頼への回答。約束と受信依頼は閉じない。
                outbound = max(0, outbound - 1)
            if request:
                inbound += 1
            elif not completion:
                outbound = max(0, outbound - 1)
    owner = "me" if (inbound or promises) else ("other" if outbound else "none")
    thread.open_inbound_requests = inbound
    thread.open_outbound_promises = promises
    thread.open_outbound_requests = outbound
    thread.unresolved_owner = owner
    return {
        "open_inbound_requests": inbound,
        "open_outbound_promises": promises,
        "open_outbound_requests": outbound,
        "unresolved_owner": owner,
    }


def _message_completion(
    message: MailMessage, thread: Thread, config: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    reply = reply_text(message, thread)
    me_names, other_names = completion_names(message, config)
    evidence = completion_evidence(
        message.body,
        me_names=me_names,
        other_names=other_names,
        from_me=message.is_from_me,
        reply=reply,
    )
    return reply, evidence


def _notice_guard_applies(thread: Thread) -> bool:
    """監視中・自分の操作の通知を READ にしてよいか。

    同じスレッドに開いた依頼や約束が残るなら、通知だけでは閉じない。
    """
    last = thread.last_message
    if last is None or last.is_from_me:
        return False
    if last.notice_role not in {"other", "own"}:
        return False
    return not (
        thread.open_inbound_requests
        or thread.open_outbound_promises
        or thread.open_outbound_requests
    )


def _apply_notice_read(thread: Thread) -> None:
    """通知を、返信不要の READ にする。理由は画面に出す日本語にする。"""
    last = thread.last_message
    role = last.notice_role if last is not None else ""
    thread.category = "read"
    thread.closed_by_reply = False
    thread.completion_source = None
    thread.completion_basis = None
    reason = last.notice_reason if last is not None else ""
    if role == "own":
        thread.reason_code = "ticket_notice_own_activity"
        thread.reason = "自分の操作によるチケットの通知。対応は不要。"
    elif reason == "forum_posted":
        thread.reason_code = "ticket_notice_watched"
        thread.reason = "Redmine のフォーラム投稿の通知。担当は自分ではない。対応は不要。"
    else:
        thread.reason_code = "ticket_notice_watched"
        thread.reason = "監視中のチケットの更新。担当は自分ではない。対応は不要。"


def _set_guard_category(thread: Thread, category: str, code: str, reason: str) -> bool:
    # ACT / WAIT に補正したら、AI やキャッシュの完了の印は残さない。
    # 分類が同じでも、古い完了の印だけが残っている場合はここで消す。
    if category != "read":
        thread.closed_by_reply = False
        thread.completion_source = None
        thread.completion_basis = None
    if thread.category == category:
        return False
    thread.category = category
    thread.reason_code = code
    thread.reason = reason
    thread.direction_guard_applied = True
    return True


def enforce_direction_guard(thread: Thread, config: dict[str, Any] | None = None) -> bool:
    """開いた項目と送信の意図で、AI や分類キャッシュの分類を補正する。

    向きと送信内容は決定的な事実であり、AI や分類キャッシュは上書きできない。
    自分の約束か未回答の受信依頼は ACT、自分の依頼は WAIT、
    共有と相づちは READ、判定不能は WAIT にする。
    開いた項目が自分のものなら、最後が相手でも完了より先に ACT にする。
    """
    last = thread.last_message
    if last is None:
        return False
    body = reply_text(last, thread)
    intent = sent_last_intent(last.body, reply=body) if last.is_from_me else None
    thread.sent_last_intent = intent
    state = apply_open_item_ledger(thread, config)
    owner = state["unresolved_owner"]
    # 監視中・自分の操作の通知は、依頼語があっても READ にする。
    # ただし同じスレッドに開いた項目が残るなら、通知では閉じない。
    if _notice_guard_applies(thread):
        changed = thread.category != "read"
        _apply_notice_read(thread)
        thread.direction_guard_applied = thread.direction_guard_applied or changed
        return changed
    # CC の共有は、質問が含まれても READ のままにする。
    if (
        thread.addressed == "cc"
        and not last.is_from_me
        and not any(marker in f"{last.subject}\n{body}" for marker in CC_ACTION_MARKERS)
    ):
        return _set_guard_category(
            thread, "read", "ai_direction_cc_share", "CC で受けた共有。"
        )
    if owner == "me":
        if intent == "promise":
            code = "ai_direction_promise"
            reason = "自分の約束が残っている。対応する。"
        else:
            code = "ai_direction_open_item"
            reason = "相手の依頼か自分の約束が残っている。対応する。"
        return _set_guard_category(thread, "act", code, reason)
    if not last.is_from_me:
        if thread.closed_by_reply:
            return False
        # 自分の送信がない初回メールは、依頼か質問があるときだけ ACT にする。
        if (
            not any(message.is_from_me for message in thread.messages)
            and not thread.answered_by_reply
        ):
            if thread.addressed == "to":
                if has_request_signal(f"{last.subject}\n{body}"):
                    return _set_guard_category(
                        thread, "act", "ai_direction_request", "自分宛で、依頼の語がある。"
                    )
                return _set_guard_category(
                    thread, "read", "ai_direction_to_no_request", "自分宛だが、依頼の語がない。"
                )
            if thread.addressed is None:
                if thread.counterpart != "unknown":
                    return _set_guard_category(
                        thread, "read", "ai_direction_not_to_me", "自分宛の依頼ではない。"
                    )
                return _set_guard_category(
                    thread, "unknown", "ai_direction_unknown_addressed", "宛先を判定できない。"
                )
        return False
    if thread.closed_by_reply:
        return False
    if intent == "request":
        return _set_guard_category(
            thread,
            "wait",
            "ai_direction_request",
            "自分の依頼を送り、相手の返信を待っている。",
        )
    if intent == "informational":
        return _set_guard_category(
            thread, "read", "ai_direction_informational", "自分の共有。返信は不要。"
        )
    if intent == "promise":
        return _set_guard_category(
            thread, "act", "ai_direction_promise", "自分の約束が残っている。対応する。"
        )
    return _set_guard_category(
        thread,
        "wait",
        "ai_direction_unknown",
        "送信の意図を判定できない。相手の返信を待つ。",
    )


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
    names = {str(x) for x in identity.get("team_names", []) if str(x)}
    return emails, names


def _match_mode(identity: dict[str, Any], group: str) -> str:
    """対向グループの一致方式。未設定は domain。"""
    text = str(identity.get(f"{group}_match_mode") or "domain").strip().lower()
    return "email" if text == "email" else "domain"


def _group_matchers(identity: dict[str, Any], group: str) -> tuple[str, set[str], set[str]]:
    """グループの一致方式と、ドメイン・メールアドレスの照合値。"""
    mode = _match_mode(identity, group)
    values = {
        str(x).strip().lower()
        for x in identity.get(f"{group}_values", [])
        if str(x).strip()
    }
    if mode == "email":
        return mode, set(), values
    return mode, {value.lstrip("@") for value in values if value}, set()


def _matches_group(
    mode: str,
    domains: set[str],
    emails: set[str],
    address: str,
    target_name: str,
    names: set[str],
) -> bool:
    if mode == "email":
        if address and address in emails:
            return True
    elif _in_domain(address, domains):
        return True
    return any(name and name in target_name for name in names)


def _me_domains(config: dict[str, Any]) -> set[str]:
    emails, _ = _me_aliases(config)
    return {email.rsplit("@", 1)[-1] for email in emails if "@" in email}


def _in_domain(email: str, domains: set[str]) -> bool:
    if not email or "@" not in email:
        return False
    host = email.rsplit("@", 1)[-1]
    return any(host == domain or host.endswith("." + domain) for domain in domains if domain)


def _target_email(value: str, config: dict[str, Any] | None = None) -> str:
    """Name <email> 形式からメールアドレスを取り出す。別アドレスは正規化する。"""
    text = str(value or "").strip()
    match = re.search(r"<([^<>@\s]+@[^<>\s]+)>", text)
    if match:
        email = match.group(1).lower()
    elif "@" in text and " " not in text:
        email = text.lower()
    else:
        email = ""
    if config and email:
        email = _canonical_email(email, config)
    return email


def _canonical_email(email: str, config: dict[str, Any]) -> str:
    identity = config.get("identity") if isinstance(config, dict) else None
    aliases = identity.get("address_aliases") if isinstance(identity, dict) else None
    if not isinstance(aliases, dict) or not email:
        return email
    seen: set[str] = set()
    value = email.strip().lower()
    while value and value in aliases and value not in seen:
        seen.add(value)
        value = str(aliases.get(value) or "").strip().lower()
    return value or email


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
    customer_names = {_normalize_name(x) for x in identity.get("customer_names", []) if str(x)}
    partner_names = {_normalize_name(x) for x in identity.get("partner_names", []) if str(x)}
    internal_names = {_normalize_name(x) for x in identity.get("internal_names", []) if str(x)}
    team_names = {_normalize_name(x) for x in team_names}
    customer_mode, customer_domains, customer_emails = _group_matchers(identity, "customer")
    partner_mode, partner_domains, partner_emails = _group_matchers(identity, "partner")
    internal_mode, internal_domains, internal_emails = _group_matchers(identity, "internal")
    if internal_mode == "domain":
        internal_domains |= _me_domains(config)
    email = _canonical_email((message.sender_email or "").lower(), config)
    name = _normalize_name(message.sender_name or "")
    if not message.is_from_me:
        if name in team_names or email in team_emails:
            return "team"
        if _matches_group(customer_mode, customer_domains, customer_emails, email, name, customer_names):
            return "customer"
        if _matches_group(partner_mode, partner_domains, partner_emails, email, name, partner_names):
            return "partner"
        if _matches_group(internal_mode, internal_domains, internal_emails, email, name, internal_names):
            return "internal"
    if message.is_from_me:
        for target in [*message.to, *message.cc]:
            address = _target_email(str(target), config)
            target_name = _normalize_name(str(target))
            if (
                (address and address in team_emails)
                or any(name and name in target_name for name in team_names)
            ):
                return "team"
            if _matches_group(customer_mode, customer_domains, customer_emails, address, target_name, customer_names):
                return "customer"
            if _matches_group(partner_mode, partner_domains, partner_emails, address, target_name, partner_names):
                return "partner"
            if _matches_group(internal_mode, internal_domains, internal_emails, address, target_name, internal_names):
                return "internal"
    if "@" in email and not email.endswith("@example.invalid"):
        return "external"
    return "unknown"


def rule_counterpart(message: MailMessage, config: dict[str, Any]) -> str:
    """送信者ルールで決まる相手だけを返す。決まらなければ空文字。"""
    value = _counterpart(message, config)
    return value if value in {"team", "customer", "partner", "internal"} else ""


_RECIPIENT_DISPLAY = re.compile(r'^\s*"?([^"<>]*)"?\s*<[^<>]*>\s*$')


def _recipient_display(value: Any) -> str:
    """宛先の文字列から表示名を取る。名前がなければアドレスをそのまま返す。"""
    text = str(value or "").strip()
    match = _RECIPIENT_DISPLAY.match(text)
    if match:
        name = match.group(1).strip()
        if name:
            return name
    return text


def _recipient_pairs(values: list[str]) -> list[tuple[str, str]]:
    """宛先を表示名とアドレスの対にする。同じ表示名は先頭だけを残す。"""
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for value in values:
        name = _recipient_display(value)
        if not name or name in seen:
            continue
        seen.add(name)
        pairs.append((name, _target_email(str(value or ""))))
    return pairs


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
        thread.rule_category = "unknown"
        thread.reason_code = "no_messages"
        thread.rule_reason_code = "no_messages"
        return thread

    first_subject = thread.first_message.subject if thread.first_message else last.subject
    thread.subject = clean_subject(first_subject) or "(件名なし)"
    thread.message_count = len(thread.messages)
    thread.unread = any(m.unread for m in thread.messages)
    thread.last_from = "自分" if last.is_from_me else (last.sender_name or "不明")
    if last.is_from_me:
        to_pairs = _recipient_pairs(last.to)
        thread.last_to = [name for name, _ in to_pairs]
        thread.last_to_emails = [email for _, email in to_pairs]
        cc_pairs = _recipient_pairs(last.cc)
        thread.last_cc = [name for name, _ in cc_pairs]
        thread.last_cc_emails = [email for _, email in cc_pairs]
    else:
        thread.last_to = []
        thread.last_to_emails = []
        thread.last_cc = []
        thread.last_cc_emails = []
    received = thread.latest_received
    if received is not None:
        thread.latest_received_at = received.when
        thread.latest_received_from = received.sender_name or received.sender_email or None
        received_text = _excerpt_text(reply_text(received, thread), 400)
        thread.latest_received_excerpt = received_text or None
    else:
        thread.latest_received_at = None
        thread.latest_received_from = None
        thread.latest_received_excerpt = None
    # addressed は「最新の受信メールが自分宛か」を表す。送信のみのスレッドは
    # 自分宛ではないので null のままにする。送信先は last_to / last_cc を使う。
    addressed_message = thread.latest_received or last
    thread.addressed = _addressed(addressed_message, config)
    reply = reply_text(last, thread)
    thread.excerpt = _excerpt_text(reply)
    thread.reply_empty = not bool(reply.strip())
    thread.excerpt_from_me = bool(last.is_from_me)

    identity = config.get("identity", {}) if isinstance(config.get("identity"), dict) else {}
    me_emails = identity.get("me_emails", [])
    me_names = identity.get("me_names", [])
    thread.identity_me_email_count = len(me_emails) if isinstance(me_emails, list) else 0
    thread.identity_me_name_count = len(me_names) if isinstance(me_names, list) else 0
    thread.identity_me_configured = bool(
        thread.identity_me_email_count or thread.identity_me_name_count
    )

    other = next((m for m in reversed(thread.messages) if not m.is_from_me), None)
    thread.counterpart = _counterpart(other or last, config)

    text = f"{last.subject}\n{reply}"
    normalized_text = unicodedata.normalize("NFKC", text).lower()
    lowered = normalized_text
    # ACT の判定は件名と本文の両方を使う。話題の名詞だけでは ACT にしない。
    has_request = has_request_signal(text)
    # 回答の判定は本文だけを使う。件名の依頼語で回答を打ち消さない。
    thread.request_subject = has_request_signal(last.subject or "")
    request_body = request_body_text(reply)
    thread.request_body = has_request_signal(request_body)
    has_outbound = any(message.is_from_me for message in thread.messages)
    cc_action = any(marker in text for marker in CC_ACTION_MARKERS)

    latest_inbound = thread.latest_received
    outbound = [m for m in thread.messages if m.is_from_me]
    latest_outbound = (
        max(enumerate(outbound), key=lambda pair: (parse_dt(pair[1].when) or datetime.min, pair[0]))[1]
        if outbound
        else None
    )
    inbound_reply, inbound_completion = (
        _message_completion(latest_inbound, thread, config)
        if latest_inbound is not None
        else ("", {"closed": False, "matched": [], "blockers": []})
    )
    outbound_reply, outbound_completion = (
        _message_completion(latest_outbound, thread, config)
        if latest_outbound is not None
        else ("", {"closed": False, "matched": [], "blockers": []})
    )
    thread.latest_inbound_closed = bool(inbound_completion["closed"])
    thread.latest_outbound_closed = bool(outbound_completion["closed"])

    completion = {"closed": False, "matched": [], "blockers": []}
    completion_direction = "none"
    if last.is_from_me:
        inbound_before = bool(latest_inbound) and bool(latest_outbound) and (
            (parse_dt(latest_outbound.when) or datetime.min)
            >= (parse_dt(latest_inbound.when) or datetime.min)
        )
        if (
            thread.latest_inbound_closed
            and inbound_before
            and _is_courtesy_ack(outbound_reply)
        ):
            # 相手の完了に、自分の短い相づちだけが続く場合は完了のままにする。
            completion = inbound_completion
            completion_direction = "inbound"
        elif thread.latest_outbound_closed:
            completion = outbound_completion
            completion_direction = "outbound"
    elif thread.latest_inbound_closed:
        completion = inbound_completion
        completion_direction = "inbound"
    # 開いた項目が残るなら、完了・感謝が来ても閉じない。
    # 完了と同じメッセージの新しい依頼・質問は、台帳が完了の後に開く。
    thread.completion_direction = completion_direction

    thread.sent_last_intent = sent_last_intent(last.body, reply=reply) if last.is_from_me else None
    apply_open_item_ledger(thread, config)
    notice_guard = _notice_guard_applies(thread)
    closing = (
        bool(completion["closed"])
        and thread.unresolved_owner == "none"
        and not notice_guard
    )
    thread.direction_guard_applied = False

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

    if notice_guard:
        # 監視中・自分の操作の通知。依頼語があっても ACT にしない。
        _apply_notice_read(thread)
    elif noise:
        thread.category = "read"
        thread.reason = "自動配信・広告。返信は不要。"
        thread.reason_code = "noise"
    elif thread.addressed == "cc" and not cc_action and not last.is_from_me:
        # CC の共有は、本文に質問があっても READ のままにする。
        thread.category = "read"
        thread.reason = "CC で受けた共有。"
        thread.reason_code = "cc_share"
    elif thread.unresolved_owner == "me":
        # 自分の約束や未回答の受信依頼は、後から来た感謝より優先する。
        thread.category = "act"
        if (
            last.is_from_me
            and thread.sent_last_intent == "promise"
            and thread.open_inbound_requests == 0
            and thread.open_outbound_promises == 1
        ):
            thread.reason = "自分の約束が残っている。対応する。"
            thread.reason_code = "sent_promise"
        elif thread.open_inbound_requests and thread.open_outbound_promises:
            thread.reason = "相手の依頼と自分の約束が残っている。対応する。"
            thread.reason_code = "open_commitment"
        elif thread.open_inbound_requests:
            thread.reason = f"自分宛で、最後の送信者が{last.sender_name or '相手'}。返信していない。"
            thread.reason_code = "open_inbound_request"
        else:
            thread.reason = "自分の約束が残っている。対応する。"
            thread.reason_code = "open_outbound_promise"
    elif closing:
        thread.category = "read"
        thread.reason = "完了・感謝の返信。返信は不要。"
        if completion_direction == "inbound" and last.is_from_me:
            thread.reason_code = "closing_inbound_ack_outbound"
        elif completion_direction == "inbound":
            thread.reason_code = "closing_inbound"
        else:
            thread.reason_code = "closing_outbound"
    elif last.is_from_me:
        intent = thread.sent_last_intent
        if intent == "promise":
            thread.category = "act"
            thread.reason = "自分の約束が残っている。対応する。"
            thread.reason_code = "sent_promise"
        elif intent == "request":
            thread.category = "wait"
            thread.reason = "自分の依頼を送り、相手の返信を待っている。"
            thread.reason_code = "sent_request"
        elif intent == "informational":
            thread.category = "read"
            thread.reason = "自分の共有。返信は不要。"
            thread.reason_code = "sent_informational"
        else:
            thread.category = "wait"
            thread.reason = "送信の意図を判定できない。相手の返信を待つ。"
            thread.reason_code = "sent_unknown"
    elif thread.unresolved_owner == "other":
        thread.category = "wait"
        thread.reason = "自分の依頼を送り、相手の返信を待っている。"
        thread.reason_code = "open_outbound_request"
    elif thread.addressed == "to":
        if has_outbound or has_request:
            thread.category = "act"
            if has_request:
                thread.reason = f"自分宛で、最後の送信者が{last.sender_name or '相手'}。返信していない。"
                thread.reason_code = "to_unanswered"
            else:
                thread.reason = "自分宛の最新返信。往復の最後なので確認する。"
                thread.reason_code = "to_latest_reply"
        else:
            thread.category = "read"
            thread.reason = "自分宛だが、依頼の語がない。"
            thread.reason_code = "to_no_request"
    elif thread.addressed == "cc":
        if cc_action:
            thread.category = "act"
            thread.reason = "CC だが、対応を求める語がある。"
            thread.reason_code = "cc_action"
        else:
            thread.category = "read"
            thread.reason = "CC で受けた共有。"
            thread.reason_code = "cc_share"
    else:
        thread.category = "read" if thread.counterpart != "unknown" else "unknown"
        thread.reason = "宛先を判定できない。" if thread.category == "unknown" else "自分宛の依頼ではない。"
        thread.reason_code = "unknown_addressed" if thread.category == "unknown" else "not_to_me"

    thread.rule_category = thread.category
    thread.rule_reason_code = thread.reason_code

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
        and not notice_guard
        and not auto_reply
        and reply.strip()
        and not closing
        and not completion["blockers"]
        and not thread.request_body
        and not pending
    )
    # 回答候補にしなかった理由を残す。件名・本文・宛先は残さない。
    # 同じ判定条件の順に書き、最初に当たった理由だけを採る。
    if thread.answered_by_reply:
        thread.answer_block_reason = None
    elif last.is_from_me:
        thread.answer_block_reason = "outbound_last"
    elif notice_guard:
        thread.answer_block_reason = "notice"
    elif not has_outbound:
        thread.answer_block_reason = "no_outbound"
    elif thread.addressed == "cc":
        thread.answer_block_reason = "cc"
    elif thread.addressed != "to":
        thread.answer_block_reason = "not_to_me"
    elif noise:
        thread.answer_block_reason = "noise"
    elif auto_reply:
        thread.answer_block_reason = "auto_reply"
    elif not reply.strip():
        thread.answer_block_reason = "empty"
    elif closing:
        thread.answer_block_reason = "closing"
    elif completion["blockers"]:
        thread.answer_block_reason = "blocker"
    elif thread.request_body:
        thread.answer_block_reason = "request_body"
    elif pending:
        thread.answer_block_reason = "pending"
    else:
        thread.answer_block_reason = "unknown"
    thread.answer_source = "rule" if thread.answered_by_reply else None
    thread.answer_basis = first_sentence(reply) if thread.answered_by_reply else None
    thread.rule_answered = thread.answered_by_reply

    thread.importance = "high" if (
        last.importance >= 2 or any(marker in text for marker in IMPORTANT_MARKERS)
    ) else "normal"
    if thread.category == "act":
        thread.tags.append("要返信")
    elif thread.category == "wait":
        thread.tags.append("返信待ち")
    elif thread.category == "read":
        thread.tags.append("完了" if closing and not noise else "共有")
    # チケット通知は、分類が READ でも ACT でも「通知」と分かるようにする。
    if getattr(last, "notice_source", None):
        thread.tags = [tag for tag in thread.tags if tag != "共有"]
        thread.tags.append("通知")
    if due:
        thread.tags.append("期限あり")
    if thread.importance == "high":
        thread.tags.append("重要")
    if thread.ticket_refs:
        thread.tags.append("チケットあり")

    thread.closed_by_reply = closing and not noise
    thread.rule_closed = thread.closed_by_reply
    thread.completion_source = "rule" if thread.closed_by_reply else None
    thread.completion_basis = (
        str(completion["matched"][0]) if thread.closed_by_reply and completion["matched"] else None
    )
    thread.decided_by = "rule"
    thread.confidence = None
    thread.changed = False
    thread.last_at = last.when
    # フォルダは最新のメッセージのものを使う。古いメッセージの場所は残さない。
    thread.folder_path = last.folder_path
    thread.folder_name = last.folder_name
    if last.entry_id:
        thread.local_action = {
            "kind": "open_mail",
            "entry_id": last.entry_id,
        }
        if last.store_id:
            thread.local_action["store_id"] = last.store_id
    return thread


THREAD_MERGE_MAX_GAP_DAYS = 14
_THREAD_MERGE_GUARD = "participants+time+direction+store+reply+ticket+list+forward"
_THREAD_MERGE_GUARD_DISTINCT = (
    "participants+time+direction+store+reply_or_history+ticket+list+forward+distinct_id"
)
_THREAD_MERGE_GUARD_REFERENCE = (
    "reference+participants+counterpart+time+direction+store+ticket+list+forward"
)
_REPLY_SUBJECT_PREFIX = re.compile(
    r"^\s*(?:(?:fwd?|転送)\s*[:：]\s*)*(?:re|返信)(?:\[\d+\])?\s*[:：]",
    re.I,
)


def _thread_group_dt(message: MailMessage) -> datetime | None:
    """比較用の日時。タイムゾーン付きは UTC の naive にそろえる。"""
    value = parse_dt(message.when)
    if value is None:
        return None
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _thread_group_participant_token(value: str, config: dict[str, Any] | None = None) -> str:
    email = _target_email(value, config)
    if email:
        return "email:" + email
    name = _normalize_name(value)
    return "name:" + name if name else ""


def _thread_group_tokens(values: Iterable[str], config: dict[str, Any]) -> set[str]:
    me_emails, me_names = _me_aliases(config)
    me_names_norm = {_normalize_name(name) for name in me_names if _normalize_name(name)}
    tokens: set[str] = set()
    for value in values:
        token = _thread_group_participant_token(str(value or ""), config)
        if not token:
            continue
        kind, raw = token.split(":", 1)
        if kind == "email" and raw in me_emails:
            continue
        if kind == "name" and raw in me_names_norm:
            continue
        tokens.add(token)
    return tokens


def _thread_group_message_tokens(message: MailMessage, config: dict[str, Any]) -> set[str]:
    return _thread_group_tokens(
        [message.sender_email, message.sender_name, *(message.to or []), *(message.cc or [])],
        config,
    )


def _thread_group_sender_tokens(message: MailMessage, config: dict[str, Any]) -> set[str]:
    return _thread_group_tokens([message.sender_email, message.sender_name], config)


def _thread_group_recipient_tokens(message: MailMessage, config: dict[str, Any]) -> set[str]:
    return _thread_group_tokens([*(message.to or []), *(message.cc or [])], config)


def _thread_group_all_tokens(group: list[MailMessage], config: dict[str, Any]) -> set[str]:
    tokens: set[str] = set()
    for message in group:
        tokens |= _thread_group_message_tokens(message, config)
    return tokens


def _thread_group_counterpart_token(message: MailMessage, config: dict[str, Any]) -> str:
    if message.is_from_me:
        return ""
    tokens = _thread_group_sender_tokens(message, config)
    for token in sorted(tokens):
        if token.startswith("email:"):
            return token
    return next(iter(tokens), "")


def _thread_group_counterpart(group: list[MailMessage], config: dict[str, Any]) -> str:
    inbound = [message for message in group if not message.is_from_me]
    if not inbound:
        return ""
    latest = max(
        enumerate(inbound),
        key=lambda pair: (_thread_group_dt(pair[1]) or datetime.min, pair[0]),
    )[1]
    return _thread_group_counterpart_token(latest, config)


def _thread_group_stores(group: list[MailMessage]) -> set[str]:
    return {str(message.store_id) for message in group if message.store_id}


def _thread_group_dt_range(group: list[MailMessage]) -> tuple[datetime, datetime] | None:
    values = [value for value in (_thread_group_dt(message) for message in group) if value]
    if not values:
        return None
    return min(values), max(values)


def _thread_merge_gap_days(config: dict[str, Any]) -> int:
    sources = config.get("sources") if isinstance(config, dict) else None
    outlook = sources.get("outlook") if isinstance(sources, dict) else None
    value = outlook.get("thread_merge_max_gap_days") if isinstance(outlook, dict) else None
    try:
        if isinstance(value, bool):
            raise ValueError("bool")
        days = int(str(value).strip())
    except (TypeError, ValueError):
        days = THREAD_MERGE_MAX_GAP_DAYS
    return min(365, max(1, days))


def _thread_group_within_gap(
    left: tuple[datetime, datetime] | None,
    right: tuple[datetime, datetime] | None,
    config: dict[str, Any],
) -> bool:
    if left is None or right is None:
        return False
    if left[1] < right[0]:
        gap = right[0] - left[1]
    elif right[1] < left[0]:
        gap = left[0] - right[1]
    else:
        gap = timedelta(0)
    return gap <= timedelta(days=_thread_merge_gap_days(config))


def _thread_group_message_within_gap(
    message: MailMessage, group: list[MailMessage], config: dict[str, Any]
) -> bool:
    value = _thread_group_dt(message)
    if value is None:
        return False
    return _thread_group_within_gap((value, value), _thread_group_dt_range(group), config)


def _thread_group_directions(
    group: list[MailMessage], config: dict[str, Any]
) -> tuple[set[str], set[str]]:
    out_recipients: set[str] = set()
    in_senders: set[str] = set()
    for message in group:
        if message.is_from_me:
            out_recipients |= _thread_group_recipient_tokens(message, config)
        else:
            in_senders |= _thread_group_sender_tokens(message, config)
    return out_recipients, in_senders


def _thread_group_direction_compatible(
    message: MailMessage, group: list[MailMessage], config: dict[str, Any]
) -> bool:
    out_recipients, in_senders = _thread_group_directions(group, config)
    if message.is_from_me:
        recipients = _thread_group_recipient_tokens(message, config)
        if not recipients:
            return False
        if in_senders and out_recipients:
            return bool(recipients & (in_senders | out_recipients))
        if in_senders:
            return bool(recipients & in_senders)
        if out_recipients:
            return bool(recipients & out_recipients)
        return True
    senders = _thread_group_sender_tokens(message, config)
    if not senders:
        return False
    if out_recipients and in_senders:
        return bool(senders & (out_recipients | in_senders))
    if out_recipients:
        return bool(senders & out_recipients)
    if in_senders:
        return bool(senders & in_senders)
    return True


def _thread_group_topic_key(group: list[MailMessage]) -> str:
    for message in group:
        key = normalize_subject(message.conversation_topic or "")
        if key:
            return key
    return ""


def _thread_group_topic_text(group: list[MailMessage]) -> str:
    for message in group:
        text = clean_subject(message.conversation_topic or "")
        if text:
            return text
    return ""


def _thread_group_subject_is_reply(message: MailMessage) -> bool:
    subject = unicodedata.normalize("NFKC", str(message.subject or ""))
    return bool(_REPLY_SUBJECT_PREFIX.match(subject))


def _thread_group_can_attach_without_id(message: MailMessage) -> bool:
    """ConversationID がないメールを話題・件名で既存のスレッドへ付けるか。"""
    if message.auto_submitted:
        return False
    if message.forwarded:
        return False
    if _thread_group_subject_is_reply(message):
        return True
    # 返信の印がない新規メールと、転送だけのメールは件名で付けない。
    return False


def _thread_group_matches_key(message: MailMessage, group: list[MailMessage]) -> bool:
    """話題または正規化件名が、既存のグループのどれかと一致するか。"""
    topic = normalize_subject(message.conversation_topic or "")
    subject = normalize_subject(message.subject)
    if topic:
        if any(topic == normalize_subject(item.conversation_topic or "") for item in group):
            return True
    if subject:
        if any(subject == normalize_subject(item.subject) for item in group):
            return True
    return False


def _thread_group_ticket_refs(messages: list[MailMessage]) -> set[str]:
    refs: set[str] = set()
    for message in messages:
        for value in message.ticket_refs or []:
            text = str(value).strip().upper()
            if text:
                refs.add(text)
        refs.update(extract_ticket_refs(message.subject or ""))
    return refs


def _thread_group_tickets_compatible(
    left: list[MailMessage], right: list[MailMessage], config: dict[str, Any]
) -> bool:
    left_refs = _thread_group_ticket_refs(left)
    right_refs = _thread_group_ticket_refs(right)
    if not left_refs or not right_refs:
        return True
    common = left_refs & right_refs
    gitlab = (config.get("sources") or {}).get("gitlab") or {}
    if not gitlab.get("enabled") or not common:
        return bool(common)
    # GitLab の表示番号は、両方で同じプロジェクトの URL を確認できた場合だけ使う。
    if any(ref.startswith(("REDMINE-", "SUPPORT-")) for ref in common):
        return True
    base = str(gitlab.get("base_url") or "").rstrip("/").removesuffix("/api/v4")
    if not base:
        return False
    pattern = re.compile(re.escape(base) + r"/[\w./-]+/-/issues/(\d+)(?!\d)")
    def locators(group):
        return {m[0] for mail in group for m in pattern.finditer(latest_body_text(mail.body))
                if "GITLAB-" + m[1] in common or "#" + m[1] in common}
    keys = locators(left)
    return len(keys) == 1 and keys == locators(right)


def _thread_group_lists_compatible(
    left: list[MailMessage], right: list[MailMessage]
) -> bool:
    left_ids = {message.list_id_hash for message in left if message.list_id_hash}
    right_ids = {message.list_id_hash for message in right if message.list_id_hash}
    if not left_ids or not right_ids:
        return True
    return bool(left_ids & right_ids)


def _thread_group_has_forward_without_header(group: list[MailMessage]) -> bool:
    return any(
        message.forwarded and not (message.in_reply_to_hash or message.references_hashes)
        for message in group
    )


def _thread_group_parent_hashes(message: MailMessage) -> list[str]:
    seen: set[str] = set()
    values: list[str] = []
    for value in [message.in_reply_to_hash, *(message.references_hashes or [])]:
        if value and value not in seen:
            seen.add(value)
            values.append(value)
    return values


def _thread_group_has_reply_marker(group: list[MailMessage]) -> bool:
    for message in group:
        if _thread_group_subject_is_reply(message):
            return True
        body = str(message.body or "")
        if re.search(
            r"(?im)^\s*(?:-{2,}\s*(?:Original Message|元のメッセージ)"
            r"|On\s.+?\swrote\s*:|.+?のメッセージ\s*:)",
            body,
        ):
            return True
    return False


def _thread_group_can_merge_message(
    message: MailMessage, group: list[MailMessage], config: dict[str, Any]
) -> bool:
    if not group:
        return False
    if not _thread_group_matches_key(message, group):
        return False
    candidate_tokens = _thread_group_message_tokens(message, config)
    if not candidate_tokens or not (candidate_tokens & _thread_group_all_tokens(group, config)):
        return False

    if not _thread_group_tickets_compatible([message], group, config):
        return False

    if not _thread_group_lists_compatible([message], group):
        return False

    if message.forwarded and not _thread_group_parent_hashes(message):
        return False

    candidate_counterpart = _thread_group_counterpart_token(message, config)
    group_counterpart = _thread_group_counterpart(group, config)
    if candidate_counterpart and group_counterpart and candidate_counterpart != group_counterpart:
        return False

    if not _thread_group_message_within_gap(message, group, config):
        return False

    stores = _thread_group_stores(group)
    if message.store_id and stores and message.store_id not in stores:
        return False

    return _thread_group_direction_compatible(message, group, config)


def _thread_group_can_merge_groups(
    left: list[MailMessage], right: list[MailMessage], config: dict[str, Any]
) -> bool:
    if not left or not right:
        return False
    if not (_thread_group_all_tokens(left, config) & _thread_group_all_tokens(right, config)):
        return False

    left_counterpart = _thread_group_counterpart(left, config)
    right_counterpart = _thread_group_counterpart(right, config)
    if left_counterpart and right_counterpart and left_counterpart != right_counterpart:
        return False

    if not _thread_group_lists_compatible(left, right):
        return False

    left_forward = _thread_group_has_forward_without_header(left)
    right_forward = _thread_group_has_forward_without_header(right)
    if left_forward or right_forward:
        return False

    if not _thread_group_within_gap(
        _thread_group_dt_range(left), _thread_group_dt_range(right), config
    ):
        return False

    left_stores = _thread_group_stores(left)
    right_stores = _thread_group_stores(right)
    if left_stores and right_stores and not (left_stores & right_stores):
        return False

    left_out, left_in = _thread_group_directions(left, config)
    right_out, right_in = _thread_group_directions(right, config)
    if (left_out & right_in) or (right_out & left_in):
        return True
    if (left_out & right_out) or (left_in & right_in):
        return True
    if (left_out and right_in) or (right_out and left_in):
        return False
    return True


def _thread_group_is_simple_reply_pair(
    left: list[MailMessage], right: list[MailMessage], config: dict[str, Any]
) -> bool:
    """1通の送信と1通の受信が、同じ話題でこの順に並ぶ組か。"""
    if len(left) != 1 or len(right) != 1:
        return False
    left_out, left_in = _thread_group_directions(left, config)
    right_out, right_in = _thread_group_directions(right, config)
    if left_out and right_in and not left_in and not right_out:
        outbound, inbound = left, right
    elif right_out and left_in and not right_in and not left_out:
        outbound, inbound = right, left
    else:
        return False
    out_range = _thread_group_dt_range(outbound)
    in_range = _thread_group_dt_range(inbound)
    return bool(out_range and in_range and out_range[1] <= in_range[0])


def _thread_group_can_merge_distinct_ids(
    left: list[MailMessage], right: list[MailMessage], config: dict[str, Any]
) -> bool:
    left_ids = {message.conversation_id for message in left if message.conversation_id}
    right_ids = {message.conversation_id for message in right if message.conversation_id}
    if not left_ids or not right_ids or (left_ids & right_ids):
        return False
    topic = _thread_group_topic_key(left)
    if not topic or topic != _thread_group_topic_key(right):
        return False
    if not (
        _thread_group_has_reply_marker(left)
        or _thread_group_has_reply_marker(right)
        or len(left) >= 2
        or len(right) >= 2
        or _thread_group_is_simple_reply_pair(left, right, config)
    ):
        return False
    if not _thread_group_tickets_compatible(left, right, config):
        return False
    return _thread_group_can_merge_groups(left, right, config)


def _thread_group_can_attach_by_reference(
    message: MailMessage, group: list[MailMessage], config: dict[str, Any]
) -> bool:
    """返信ヘッダの親に、件名が変わっていても付けてよいか。"""
    if not group or not _thread_group_parent_hashes(message):
        return False
    if _thread_group_has_forward_without_header([message]):
        return False
    if not _thread_group_lists_compatible([message], group):
        return False
    if not _thread_group_tickets_compatible([message], group, config):
        return False
    candidate_tokens = _thread_group_message_tokens(message, config)
    if not candidate_tokens or not (candidate_tokens & _thread_group_all_tokens(group, config)):
        return False

    candidate_counterpart = _thread_group_counterpart_token(message, config)
    group_counterpart = _thread_group_counterpart(group, config)
    if candidate_counterpart and group_counterpart and candidate_counterpart != group_counterpart:
        return False

    if not _thread_group_message_within_gap(message, group, config):
        return False

    stores = _thread_group_stores(group)
    if message.store_id and stores and message.store_id not in stores:
        return False

    return _thread_group_direction_compatible(message, group, config)


def _thread_group_reference_key(group: list[MailMessage]) -> str:
    ids = sorted(str(message.id) for message in group if message.id)
    return "reference:" + (ids[0] if ids else "unknown")


def _thread_group_hash_index(groups: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for group in groups:
        for message in group["messages"]:
            if message.internet_message_id_hash:
                index[message.internet_message_id_hash] = group
    return index


def _thread_group_find_reference(
    message: MailMessage,
    groups: list[dict[str, Any]],
    index: dict[str, dict[str, Any]],
    config: dict[str, Any],
) -> tuple[dict[str, Any] | None, str | None]:
    for parent_hash in _thread_group_parent_hashes(message):
        group = index.get(parent_hash)
        if group is None:
            continue
        if any(item is message for item in group["messages"]):
            return None, None
        if _thread_group_can_attach_by_reference(message, group["messages"], config):
            return group, parent_hash
        return None, None
    return None, None


def _thread_group_key(message: MailMessage) -> tuple[str, str]:
    topic = normalize_subject(message.conversation_topic or "")
    if topic:
        return "topic:" + topic, "conversation_topic"
    subject = normalize_subject(message.subject)
    if subject:
        return subject, "subject"
    return message.id, "message_id"


def _thread_group_unique_key(
    groups: list[dict[str, Any]], key: str, message: MailMessage
) -> str:
    existing = {group["key"] for group in groups}
    if key not in existing:
        return key
    suffix = message.id or str(len(groups))
    candidate = f"{key}\x1f{suffix}"
    index = 2
    while candidate in existing:
        candidate = f"{key}\x1f{suffix}\x1f{index}"
        index += 1
    return candidate


def _thread_group_first_dt(group: list[MailMessage]) -> datetime | None:
    values = [value for value in (_thread_group_dt(message) for message in group) if value]
    return min(values) if values else None


def _thread_group_score(
    message: MailMessage, group: dict[str, Any], config: dict[str, Any]
) -> tuple[int, int, float]:
    tokens = _thread_group_message_tokens(message, config)
    overlap = len(tokens & _thread_group_all_tokens(group["messages"], config))
    value = _thread_group_dt(message)
    group_range = _thread_group_dt_range(group["messages"])
    if value is None or group_range is None:
        gap = timedelta.max
    else:
        if group_range[0] <= value <= group_range[1]:
            gap = timedelta(0)
        else:
            gap = min(abs(value - group_range[0]), abs(value - group_range[1]))
    anchor = 1 if group["kind"] == "conversation_id" else 0
    return anchor, overlap, -gap.total_seconds()


def _thread_group_id(group: dict[str, Any]) -> str:
    key = str(group["key"])
    if key.startswith("mail:thread:"):
        return key
    return "mail:thread:" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]


def _thread_group_apply_manual(
    groups: list[dict[str, Any]], assignments: dict[str, str]
) -> None:
    """利用者の分割・統合を、自動でまとめたグループの後ろに適用する。"""
    if not assignments:
        return
    moved: dict[str, list[MailMessage]] = {}
    source_counts: dict[str, int] = {}
    kept: list[dict[str, Any]] = []
    for group in groups:
        keep: list[MailMessage] = []
        for message in group["messages"]:
            target = assignments.get(str(message.id))
            if target:
                moved.setdefault(target, []).append(message)
                source_counts[target] = source_counts.get(target, 0) + 1
            else:
                keep.append(message)
        if keep:
            group["messages"] = keep
            kept.append(group)
    groups[:] = kept
    for target, messages in moved.items():
        existing = next(
            (group for group in groups if _thread_group_id(group) == target), None
        )
        if existing is None:
            groups.append(
                {
                    "messages": [],
                    "key": target,
                    "kind": "manual",
                    "merge_guard": None,
                    "merged_from_count": 1,
                }
            )
            existing = groups[-1]
        existing["messages"].extend(messages)
        existing["kind"] = "manual"
        existing["merge_guard"] = None
        existing["merged_from_count"] = max(
            int(existing.get("merged_from_count") or 1), source_counts.get(target, 1)
        )


def _merge_distinct_topics(groups: list[dict[str, Any]], config: dict[str, Any]) -> None:
    # 統合には空でない同一の話題が必要。統合後も先頭の話題と最古の日時は変わらない。
    # 話題ごとに従来と同じ日時順で判定し、再比較は統合があった話題に限る。
    topics: dict[str, list[dict[str, Any]]] = {}
    for group in groups:
        topic = _thread_group_topic_key(group["messages"])
        if topic:
            topics.setdefault(topic, []).append(group)
    for topic, ordered in topics.items():
        if len(ordered) < 2:
            continue
        ordered.sort(key=lambda group: _thread_group_first_dt(group["messages"]) or datetime.min)
        changed = True
        while changed:
            changed = False
            for index, left in enumerate(ordered):
                for right in ordered[index + 1 :]:
                    if not _thread_group_can_merge_distinct_ids(
                        left["messages"], right["messages"], config
                    ):
                        continue
                    left["messages"].extend(right["messages"])
                    left["merged_from_count"] += right["merged_from_count"]
                    left["kind"] = "merged_conversation_topic"
                    left["key"] = "topic:" + topic
                    left["merge_guard"] = _THREAD_MERGE_GUARD_DISTINCT
                    groups.remove(right)
                    ordered.remove(right)
                    changed = True
                    break
                if changed:
                    break


def build_threads(
    messages: list[MailMessage],
    config: dict[str, Any],
    as_of: str,
    *,
    message_threads: dict[str, str] | None = None,
) -> list[Thread]:
    groups: list[dict[str, Any]] = []
    id_index: dict[str, dict[str, Any]] = {}
    loose: list[MailMessage] = []

    for message in messages:
        if message.conversation_id:
            group = id_index.get(message.conversation_id)
            if group is None:
                group = {
                    "messages": [],
                    "key": message.conversation_id,
                    "kind": "conversation_id",
                    "merge_guard": None,
                    "merged_from_count": 1,
                }
                id_index[message.conversation_id] = group
                groups.append(group)
            group["messages"].append(message)
        else:
            loose.append(message)

    loose.sort(key=lambda message: _thread_group_dt(message) or datetime.min)
    for message in loose:
        reference_group, _ = _thread_group_find_reference(
            message, groups, _thread_group_hash_index(groups), config
        )
        if reference_group is not None:
            reference_group["messages"].append(message)
            reference_group["merged_from_count"] += 1
            reference_group["kind"] = "reference"
            reference_group["key"] = _thread_group_reference_key(
                reference_group["messages"]
            )
            reference_group["merge_guard"] = _THREAD_MERGE_GUARD_REFERENCE
            continue

        key, kind = _thread_group_key(message)
        attach_by_subject = kind != "message_id" and _thread_group_can_attach_without_id(message)
        if attach_by_subject:
            candidates = [
                group
                for group in groups
                if _thread_group_can_merge_message(message, group["messages"], config)
            ]
            if candidates:
                best = max(
                    candidates, key=lambda group: _thread_group_score(message, group, config)
                )
                best["messages"].append(message)
                best["merged_from_count"] += 1
                if best["merge_guard"] is None:
                    best["merge_guard"] = _THREAD_MERGE_GUARD
                continue
        if not attach_by_subject:
            # 返信の印がないメールは、件名が同じでも推測でまとめず1通1スレッドにする。
            key, kind = message.id, "message_id"
        groups.append(
            {
                "messages": [message],
                "key": _thread_group_unique_key(groups, key, message),
                "kind": kind,
                "merge_guard": None,
                "merged_from_count": 1,
            }
        )

    # 返信ヘッダは件名より優先する。後から現れた親にもつなぐため、統合が止まるまで繰り返す。
    changed = True
    while changed:
        changed = False
        index = _thread_group_hash_index(groups)
        for group in list(groups):
            for message in list(group["messages"]):
                parent_group, _ = _thread_group_find_reference(
                    message, groups, index, config
                )
                if parent_group is None or parent_group is group:
                    continue
                parent_group["messages"].extend(group["messages"])
                parent_group["merged_from_count"] += group["merged_from_count"]
                parent_group["kind"] = "reference"
                parent_group["key"] = _thread_group_reference_key(
                    parent_group["messages"]
                )
                parent_group["merge_guard"] = _THREAD_MERGE_GUARD_REFERENCE
                groups.remove(group)
                changed = True
                break
            if changed:
                break

    _merge_distinct_topics(groups, config)

    threads: list[Thread] = []
    _thread_group_apply_manual(groups, message_threads or {})
    for group in groups:
        group_messages = group["messages"]
        group_messages.sort(key=lambda message: parse_dt(message.when) or datetime.min)
        first = group_messages[0]
        subject = clean_subject(first.subject) or "(件名なし)"
        thread = Thread(id=_thread_group_id(group), subject=subject, messages=group_messages)
        thread.conversation_key_kind = group["kind"]
        thread.thread_key_kind = group["kind"]
        thread.merge_guard = group["merge_guard"]
        thread.merged_from_count = group["merged_from_count"]
        thread.conversation_topic = _thread_group_topic_text(group_messages) or None
        conversation_ids = {
            message.conversation_id for message in group_messages if message.conversation_id
        }
        thread.conversation_id_distinct_count = len(conversation_ids)
        thread.has_conversation_id = bool(group_messages) and all(
            bool(message.conversation_id) for message in group_messages
        )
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
