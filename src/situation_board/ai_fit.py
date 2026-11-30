"""AI に渡す入力の長さを、実際の成功から調整する。

モデルのコンテキスト上限は設定値と実際の上限がずれることがある。
固定で短くするのではなく、成功した入力の大きさを覚え、次回は少し上を試す。
失敗した大きさは上限として覚え、無駄な再試行を避ける。
保存するのはトークン数と日時だけ。件名、本文、プロンプトは保存しない。
"""

from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

from .config import app_data_dir

FIT_NAME = "ai-fit.json"
FIT_VERSION = 1


def _path(config: dict[str, Any]) -> Path:
    return app_data_dir(config) / FIT_NAME


def _key(config: dict[str, Any], task: str, prompt_version: str) -> str:
    ai = config.get("ai", {})
    model = str(ai.get("model") or "")
    base = str(ai.get("base_url") or "").rstrip("/")
    return f"{base}|{model}|{task}|{prompt_version}"


def _load_all(config: dict[str, Any]) -> dict[str, Any]:
    try:
        value = json.loads(_path(config).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": FIT_VERSION, "fits": {}}
    if not isinstance(value, dict) or not isinstance(value.get("fits"), dict):
        return {"version": FIT_VERSION, "fits": {}}
    return value


def load(config: dict[str, Any], task: str, prompt_version: str) -> dict[str, Any]:
    """そのモデル・タスク・プロンプト版で分かっている入力を返す。"""
    value = _load_all(config).get("fits", {}).get(_key(config, task, prompt_version))
    return value if isinstance(value, dict) else {}


def _write_all(config: dict[str, Any], data: dict[str, Any]) -> None:
    path = _path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}-{uuid.uuid4().hex}.tmp")
    try:
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        last: OSError | None = None
        for attempt in range(4):
            try:
                os.replace(tmp, path)
                return
            except OSError as exc:  # Windows の一時的な共有違反を待つ
                last = exc
                time.sleep(0.05 * (attempt + 1))
        if last is not None:
            raise last
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def record(
    config: dict[str, Any],
    task: str,
    prompt_version: str,
    *,
    estimate: int,
    actual: int = 0,
    ok: bool,
    overflow: bool = False,
) -> None:
    """成功した入力の最大と、失敗した入力の下限を記録する。

    `overflow` は入力が長すぎた失敗だけ True。JSON 不正や出力切れでは
    入力の上限を下げない。
    """
    estimate = max(0, int(estimate))
    if estimate <= 0:
        return
    data = _load_all(config)
    fits = data.setdefault("fits", {})
    key = _key(config, task, prompt_version)
    entry = fits.get(key) if isinstance(fits.get(key), dict) else {}
    best = int(entry.get("best") or 0)
    ceiling = int(entry.get("ceiling") or 0)
    if ok:
        best = max(best, estimate)
        if ceiling and estimate >= ceiling:
            ceiling = 0
        entry["actual"] = max(int(entry.get("actual") or 0), int(actual or 0))
    elif overflow:
        ceiling = min(ceiling, estimate) if ceiling else estimate
    entry.update(
        {
            "best": best,
            "ceiling": ceiling,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        }
    )
    fits[key] = entry
    data["version"] = FIT_VERSION
    try:
        _write_all(config, data)
    except OSError:
        # 計測の保存に失敗しても、要約の結果は返す。
        pass


def target(config: dict[str, Any], task: str, prompt_version: str, full: int) -> int:
    """次に試す入力のおおよその大きさ。

    成功済みより少し上を試し、失敗済みより下に抑える。
    """
    entry = load(config, task, prompt_version)
    best = int(entry.get("best") or 0)
    ceiling = int(entry.get("ceiling") or 0)
    value = max(1, int(full))
    if best:
        value = min(value, max(256, int(best * 1.15) + 32))
    if ceiling:
        value = min(value, max(256, int(ceiling * 0.98)))
    return max(1, value)


def _ema(old: int, sample: float, weight: float = 0.4) -> int:
    """実測値をならす。急な1回の値で上限を決めない。"""
    if sample <= 0:
        return max(0, int(old))
    if old <= 0:
        return max(1, int(round(sample)))
    return max(1, int(round(old * (1.0 - weight) + sample * weight)))


def classify_hint(config: dict[str, Any], prompt_version: str) -> dict[str, int]:
    """分類で分かっている、1回に送れる件数と1件あたりの入出力を返す。

    値は実測の移動平均。まだ実測がない項目は 0 を返し、
    呼び出し側が見積りへ戻す。
    """
    entry = load(config, "classify", prompt_version)

    def number(key: str, high: int) -> int:
        try:
            value = int(entry.get(key) or 0)
        except (TypeError, ValueError):
            value = 0
        return max(0, min(high, value))

    return {
        "items_ok": number("best", 50),
        "items_ceiling": number("ceiling", 50),
        "in_per_item": number("in_per_item", 20000),
        "out_per_item": number("out_per_item", 2000),
    }


def record_classify(
    config: dict[str, Any],
    prompt_version: str,
    *,
    batch: int,
    applied: int = 0,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    ok: bool,
    truncated: bool = False,
    overflow: bool = False,
) -> None:
    """分類1回分の実測を残す。

    成功した件数は次回の上限に、1件あたりの入出力は次の見積りに使う。
    JSON 不正では件数の上限を下げない。切れと溢れだけを上限として扱う。
    """
    batch = int(batch)
    if batch <= 0:
        return
    data = _load_all(config)
    fits = data.setdefault("fits", {})
    key = _key(config, "classify", prompt_version)
    entry = fits.get(key) if isinstance(fits.get(key), dict) else {}
    best = int(entry.get("best") or 0)
    ceiling = int(entry.get("ceiling") or 0)
    in_per = int(entry.get("in_per_item") or 0)
    out_per = int(entry.get("out_per_item") or 0)
    if prompt_tokens > 0:
        in_per = _ema(in_per, prompt_tokens / batch)
    if completion_tokens > 0:
        produced = applied if ok and applied > 0 else batch
        out_per = _ema(out_per, completion_tokens / max(1, produced))
    if ok:
        best = max(best, batch)
        if truncated and applied < batch:
            # 一部しか返せなかった。次は同じ件数を送らない。
            ceiling = min(ceiling, batch) if ceiling else batch
        elif ceiling and batch >= max(1, ceiling - 1):
            # ほぼ同じ件数で通った。上限を少し上げて、能力を取り戻す。
            ceiling = 0
    elif overflow or truncated:
        ceiling = min(ceiling, batch) if ceiling else batch
    entry.update(
        {
            "best": best,
            "ceiling": ceiling,
            "in_per_item": in_per,
            "out_per_item": out_per,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        }
    )
    fits[key] = entry
    data["version"] = FIT_VERSION
    try:
        _write_all(config, data)
    except OSError:
        # 計測の保存に失敗しても、分類の結果は返す。
        pass
