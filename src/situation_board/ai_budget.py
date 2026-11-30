"""トークン量の見積りと、モデルのコンテキストに収めるための計算。

正確な tokenizer は環境によって違う。サーバの /tokenize が使えるときは
その値を使い、使えないときは日本語と英数字を分けた概算を使う。
どちらも、モデルを入れ替えたら再調整する前提の値として扱う。
"""

from __future__ import annotations

import re
from typing import Any

_JSON_GAP = re.compile(r"\s+")


class ContextOverflow(ValueError):
    """入力だけでコンテキストを使い切るときの例外。"""

    def __init__(self, prompt_tokens: int, context_window: int, margin: int):
        super().__init__("prompt_too_long")
        self.prompt_tokens = prompt_tokens
        self.context_window = context_window
        self.margin = margin


def is_wide_char(char: str) -> bool:
    """日本語、中国語、韓国語、全角記号を、1文字およそ1トークンとみなす。"""
    code = ord(char)
    return (
        0x2E80 <= code <= 0x9FFF
        or 0xAC00 <= code <= 0xD7AF
        or 0xF900 <= code <= 0xFAFF
        or 0xFE30 <= code <= 0xFE4F
        or 0xFF00 <= code <= 0xFFEF
        or 0x20000 <= code <= 0x2FA1F
    )


def estimate_tokens(text: str) -> int:
    """文字種で重みを変えた、保守的なトークン数の概算。"""
    if not isinstance(text, str) or not text:
        return 0
    wide = 0
    narrow = 0
    for char in text:
        if is_wide_char(char):
            wide += 1
        else:
            narrow += 1
    # 日本語は 1 文字 1 トークン前後。英数字と記号は 3.6 文字で 1 トークン。
    return max(1, int(wide * 1.05 + narrow / 3.6) + 3)


def estimate_messages_tokens(messages: list[dict[str, Any]]) -> int:
    """chat の messages 全体の概算。role と区切りの分を少し足す。"""
    total = 2
    for message in messages:
        if not isinstance(message, dict):
            continue
        total += 4
        content = message.get("content")
        if isinstance(content, str):
            total += estimate_tokens(content)
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    total += estimate_tokens(part["text"])
    return total


def estimate_json_tokens(value: Any) -> int:
    """JSON にしたときの概算。句読点と引用符の分を少し足す。"""
    import json

    try:
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        return 0
    compact = _JSON_GAP.sub("", text)
    return estimate_tokens(compact) + max(2, len(compact) // 120)


def default_margin(context_window: int) -> int:
    """chat テンプレート、特殊トークン、見積り誤差のための余白。"""
    if context_window <= 0:
        return 256
    return max(192, min(2048, int(context_window * 0.05)))


def clamp_max_tokens(
    context_window: int,
    prompt_tokens: int,
    task_cap: int,
    margin: int | None = None,
) -> int:
    """入力と出力の合計がコンテキストを超えないように max_tokens を抑える。

    vLLM は prompt + max_tokens が窓を超えると 400 を返すため、
    ここで先に削る。窓が不明なときはタスクの上限をそのまま使う。
    """
    cap = max(1, int(task_cap))
    if context_window <= 0:
        return cap
    room = int(context_window) - int(prompt_tokens) - int(margin if margin is not None else default_margin(context_window))
    if room < 64:
        raise ContextOverflow(prompt_tokens, context_window, margin if margin is not None else default_margin(context_window))
    return max(64, min(cap, room))


def fit_text(text: str, max_tokens: int) -> tuple[str, bool]:
    """長い本文を、先頭と末尾を残して切り詰める。"""
    if not isinstance(text, str) or max_tokens <= 0:
        return "", bool(text)
    if estimate_tokens(text) <= max_tokens:
        return text, False
    # 先頭 7 割、末尾 3 割。署名や直近の引用を残す。
    head_budget = max(1, int(max_tokens * 0.7))
    tail_budget = max(1, max_tokens - head_budget - 8)
    head: list[str] = []
    used = 0
    for char in text:
        used += 1.05 if is_wide_char(char) else 1 / 3.6
        if used > head_budget:
            break
        head.append(char)
    tail: list[str] = []
    used = 0
    for char in reversed(text):
        used += 1.05 if is_wide_char(char) else 1 / 3.6
        if used > tail_budget:
            break
        tail.append(char)
    marker = "\n…（長いため中略）…\n"
    return "".join(head) + marker + "".join(reversed(tail)), True
