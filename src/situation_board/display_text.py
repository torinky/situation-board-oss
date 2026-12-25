"""画面に出す文から、分類 ID などの内部キーを除く。

AI は `reason` や要約の本文に `act`、`wait`、`read`、`unknown` を
そのまま入れることがある。分類 ID は画面の列見出しだけに使い、
日本語の説明文には出さない。ここでは、文の先頭だけでなく文中、
括弧の中、矢印の後ろにあるキーも除く。
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import Any, Iterable

from .categories import category_ids

BUILTIN_IDS = ("act", "wait", "read", "unknown")
REASON_FALLBACKS = {
    "act": "自分の対応が必要。",
    "wait": "相手の返信を待っている。",
    "read": "読むだけでよい。",
    "unknown": "判断できない。",
}
_JAPANESE_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]")
_CUSTOM_ID_RE = re.compile(
    r"(?<![A-Za-z0-9_-])custom-[a-z0-9]{8}(?![A-Za-z0-9_-])",
    re.IGNORECASE,
)
_GENERIC_LABEL_RE = re.compile(
    r"^(?:AI\s*の\s*)?(?:見立て|判定|分類|判断|理由|状態)(?:は|が)?$"
)
# AI が判断理由に、入力のキー名をそのまま書くことがある。
# 日本語の文に英字のキーが混ざると意味が通らないため、ルールの理由へ戻す。
_INTERNAL_KEY_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9_])(?:"
    r"open_items(?:\.owner)?|inbound_requests|outbound_promises|outbound_requests|"
    r"latest_received|latest_outbound|my_last_sent_at|completion_rule|"
    r"due_basis|completion_basis|counterpart_type|effort_model|default_effort_model|"
    r"as_of|notice(?:\.(?:source|role|reason))?"
    r")(?![A-Za-z0-9_])"
)
_INTERNAL_ROLE_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9_])(?:owner|role)\s*(?:が|は|=|:|：)?\s*"
    r"(?:me|other|own|none)(?![A-Za-z0-9_])"
)
# キーの直前に付きやすい見出し。キーごと消して、見出しだけを残さない。
_LABEL_PREFIX = (
    r"(?:(?:AI\s*の\s*)?(?:見立て|判定|分類|判断|理由|状態)"
    r"\s*(?:は|が|[:：])?\s*)?"
)
_EMPTY_BRACKETS_RE = re.compile(r"[（(【\[]\s*[）)】\]]")
_ARROW_RE = re.compile(r"\s*(?:→|->|=>|⇒)\s*")
_DANGLING_LABEL_RE = re.compile(
    r"(?:AI\s*の\s*)?(?:見立て|判定|分類|判断|理由|状態)"
    r"\s*(?:は|が)?\s*[:：]?\s*(?=[。、，,]|$)"
)
_LEADING_PUNCT_RE = re.compile(r"^[\s:：\-–—・、。]+")
_TRAILING_PUNCT_RE = re.compile(r"[\s:：\-–—・、，,]+$")
_LEADING_PARTICLE_RE = re.compile(r"^[のはがをにでと]+")
_TRAILING_PARTICLE_RE = re.compile(r"(?:は|が|を|に|で|と|の)$")


def has_japanese(value: Any) -> bool:
    return bool(_JAPANESE_RE.search(str(value or "")))


def reason_fallback(category: Any) -> str:
    """分類 ID に対応する、画面に出す日本語の理由。"""
    return REASON_FALLBACKS.get(str(category or ""), "判断の理由を表示できない。")


@lru_cache(maxsize=32)
def _term_re(terms: tuple[str, ...]) -> re.Pattern[str]:
    escaped = "|".join(re.escape(term) for term in sorted(terms, key=len, reverse=True))
    return re.compile(
        _LABEL_PREFIX
        + rf"(?<![A-Za-z0-9_-])(?:{escaped})(?![A-Za-z0-9_-])"
        + r"(?:\s*の)?\s*(?:[:：]|→|->|=>|⇒)?\s*",
        re.IGNORECASE,
    )


def _terms(reserved: Iterable[Any], config: dict[str, Any] | None) -> tuple[str, ...]:
    values = set(BUILTIN_IDS)
    values.update(str(item).strip().lower() for item in reserved if str(item).strip())
    if config is not None:
        values.update(category_ids(config))
    return tuple(sorted(values, key=len, reverse=True))


def sanitize_display_text(
    value: Any,
    *,
    fallback: str = "",
    reserved: Iterable[Any] = (),
    config: dict[str, Any] | None = None,
) -> str:
    """表示用の文から分類 ID を除く。

    日本語が残らなくなったとき、またはキーだけの見出しになったときは
    `fallback` を返す。件名や本文には使わない。
    """
    text = unicodedata.normalize("NFKC", str(value or "")).strip()
    if _INTERNAL_KEY_RE.search(text) or _INTERNAL_ROLE_RE.search(text):
        return fallback
    pattern = _term_re(_terms(reserved, config))
    had_term = bool(pattern.search(text) or _CUSTOM_ID_RE.search(text))
    if not had_term:
        if not text or not has_japanese(text) or _GENERIC_LABEL_RE.match(text):
            return fallback
        return text

    text = pattern.sub("", text)
    text = _CUSTOM_ID_RE.sub("", text)

    # キーを消したことで残った空の括弧、矢印、見出しだけの行を片付ける。
    for _ in range(2):
        text = _EMPTY_BRACKETS_RE.sub(" ", text)
    text = _ARROW_RE.sub(" ", text)
    text = _DANGLING_LABEL_RE.sub("", text)
    text = re.sub(r"[:：]\s*(?=[。、，,])", "", text)
    text = re.sub(r"([、，,])\s*[、，,]+", r"\1", text)
    text = re.sub(r"([。．.])\s*[。．.]+", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([。、，,])", r"\1", text)
    text = _LEADING_PUNCT_RE.sub("", text)
    text = _TRAILING_PUNCT_RE.sub("", text)

    # 「ACT のメール」のようにキーを消した後ろに残る助詞を落とす。
    text = _LEADING_PARTICLE_RE.sub("", text)
    text = _TRAILING_PARTICLE_RE.sub("", text).strip()

    if not text or not has_japanese(text) or _GENERIC_LABEL_RE.match(text):
        return fallback
    return text
