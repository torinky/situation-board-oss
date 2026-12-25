"""LLM への HTTP リクエストをプロセス内で調整する。

複数の処理（自動整理、手動更新、AI調整）が同じ接続先を同時に呼ばないようにし、
429 や 5xx のあとは全処理で少し待つ。待つ時間は Retry-After を優先し、
なければ指数的に増やす。乱数でばらつきを足し、多数の利用者が同時に再試行しないようにする。
"""

from __future__ import annotations

import email.utils
import random
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

_INFLIGHT = threading.Lock()
_STATE_LOCK = threading.Lock()
_PAUSE_UNTIL = 0.0
_PAUSE_REASON = ""


def reset() -> None:
    """テストと新しい実行のために、待機状態を消す。"""
    global _PAUSE_UNTIL, _PAUSE_REASON
    with _STATE_LOCK:
        _PAUSE_UNTIL = 0.0
        _PAUSE_REASON = ""


@contextmanager
def slot() -> Iterator[None]:
    """同じプロセスから同時に1件だけ HTTP を流す。"""
    _INFLIGHT.acquire()
    try:
        yield
    finally:
        _INFLIGHT.release()


def pause(seconds: float, *, reason: str = "") -> float:
    """全処理の次のリクエストを seconds 秒待たせる。既存の長い待機は短くしない。"""
    global _PAUSE_UNTIL, _PAUSE_REASON
    try:
        value = max(0.0, float(seconds))
    except (TypeError, ValueError):
        value = 0.0
    with _STATE_LOCK:
        until = time.monotonic() + value
        if until > _PAUSE_UNTIL:
            _PAUSE_UNTIL = until
            _PAUSE_REASON = reason
    return cooldown_remaining()


def cooldown_remaining() -> float:
    with _STATE_LOCK:
        return max(0.0, _PAUSE_UNTIL - time.monotonic())


def cooldown_reason() -> str:
    with _STATE_LOCK:
        return _PAUSE_REASON if cooldown_remaining() > 0 else ""


def wait(max_seconds: float = 60.0) -> bool:
    """待機中なら残り時間だけ眠る。max_seconds を超える待ちなら False を返す。

    呼び出し側は False のとき、このリクエストを送らずに失敗へ戻す。
    """
    remaining = cooldown_remaining()
    if remaining <= 0:
        return True
    try:
        limit = max(0.0, float(max_seconds))
    except (TypeError, ValueError):
        limit = 0.0
    if remaining > limit:
        return False
    time.sleep(remaining)
    return True


def parse_retry_after(value: str | None, *, now: datetime | None = None) -> float | None:
    """Retry-After の秒数または HTTP 日時を秒へ変換する。読めなければ None。"""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        seconds = float(text)
    except ValueError:
        try:
            when = email.utils.parsedate_to_datetime(text)
        except (TypeError, ValueError, IndexError):
            return None
        if when is None:
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        return max(0.0, (when - current).total_seconds())
    if seconds != seconds:  # NaN
        return None
    return max(0.0, seconds)


def backoff_delay(
    attempt: int,
    *,
    base: float = 1.0,
    jitter: float = 0.5,
    max_seconds: float = 60.0,
) -> float:
    """attempt 回目の失敗後の待ち時間。base を2倍ずつ増やし、乱数を足す。"""
    try:
        index = max(0, int(attempt))
    except (TypeError, ValueError):
        index = 0
    try:
        base_value = max(0.0, float(base))
        jitter_value = max(0.0, float(jitter))
        limit = max(0.0, float(max_seconds))
    except (TypeError, ValueError):
        base_value, jitter_value, limit = 1.0, 0.5, 60.0
    delay = base_value * (2 ** min(index, 10))
    if jitter_value > 0:
        delay += random.uniform(0, jitter_value)
    return min(limit, delay)


__all__ = [
    "backoff_delay",
    "cooldown_reason",
    "cooldown_remaining",
    "parse_retry_after",
    "pause",
    "reset",
    "slot",
    "wait",
]
