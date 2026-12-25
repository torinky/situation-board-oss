"""AI の検査・調整。

モデルの受信可能なコンテキスト、トークン計測の正確さ、thinking の有無、
JSON モードの対応、速度を調べ、`ai.*` の値を計算する。
プローブに送るのは固定の短い文だけで、メールの件名や本文は送らない。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import ai, ai_fit, llm_gate, prompt_settings
from .ai_budget import default_margin, estimate_messages_tokens, estimate_tokens
from .config import app_data_dir

PROFILE_SCHEMA = 2
PROFILE_NAME = "ai-profile.json"
PROBE_TEXT = 'Return exactly this JSON and nothing else: {"ok":true}'

# 調整で書き換えてよいキー。これ以外は触らない。
APPLY_KEYS = {
    "context_window",
    "context_margin_tokens",
    "max_tokens_classify",
    "max_tokens_daily",
    "max_tokens_weekly",
    "max_tokens_split",
    "max_tokens_split_action",
    "max_tokens_split_chain",
    "max_input_tokens_classify",
    "max_input_tokens_daily",
    "max_input_tokens_weekly",
    "max_input_tokens_split_action",
    "max_input_tokens_split_chain",
    "classify_batch_size",
    "max_threads_per_run",
    "max_excerpt_chars",
    "timeout_seconds",
    "json_mode",
    "chat_template_kwargs",
    "no_think",
}

OVERFLOW_HINTS = (
    "maximum context length",
    "max_model_len",
    "maximum input length",
    "prompt is too long",
    "context length",
    "too many tokens",
)

STEP_DEFS: tuple[tuple[str, str, str], ...] = (
    (
        "config",
        "設定",
        "ai.enabled、base_url、model、api_key_env が揃っているか確認する。",
    ),
    (
        "reach",
        "接続",
        "GET /models を呼び、応答するかと遅延を測る。",
    ),
    (
        "model",
        "モデル",
        "一覧から model の ID を探し、公開されている上限を読む。",
    ),
    (
        "context",
        "コンテキスト",
        "/tokenize、/get_server_info、/model/info の順に受信可能量を調べる。",
    ),
    (
        "tokenizer",
        "トークン計測",
        "/tokenize が使えるか確認する。使えなければ日本語向けの概算を使う。",
    ),
    (
        "thinking",
        "thinking",
        "短い応答で reasoning が返るか、content が空になるかを調べる。",
    ),
    (
        "json",
        "JSON モード",
        "response_format=json_object を受け付けるか試す。",
    ),
    (
        "budget",
        "予算の計算",
        "コンテキストから入力と余白を引き、タスク別の上限を出す。",
    ),
)


class ProbeError(RuntimeError):
    def __init__(self, reason: str, detail: str = ""):
        super().__init__(reason)
        self.detail = detail


def _cfg(config: dict[str, Any]) -> dict[str, Any]:
    value = config.get("ai", {})
    return value if isinstance(value, dict) else {}


def _base(config: dict[str, Any]) -> str:
    raw = str(_cfg(config).get("base_url") or "").strip()
    if not raw or "example.invalid" in raw:
        raw = os.environ.get("LAN_LLM_BASE_URL", "").strip()
    return raw.rstrip("/")


def _root(config: dict[str, Any]) -> str:
    base = _base(config)
    return base[:-3] if base.endswith("/v1") else base


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _model_key(config: dict[str, Any]) -> str:
    cfg = _cfg(config)
    model = str(cfg.get("model") or "").strip()
    if not model or model == "your-model-name":
        model = os.environ.get("LAN_LLM_MODEL", "").strip()
    raw = f"{_base(config)}|{model}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def profile_path(config: dict[str, Any]) -> Path:
    return app_data_dir(config) / PROFILE_NAME


def active_profile(config: dict[str, Any]) -> dict[str, Any] | None:
    """今のモデルと接続先に対応し、期限内の検査結果だけを返す。"""
    profile = load_profile(config)
    if not profile or profile.get("model_key") != _model_key(config):
        return None
    if int(profile.get("schema") or 0) != PROFILE_SCHEMA:
        return None
    ttl_days = int(_cfg(config).get("profile_ttl_days") or 7)
    try:
        then = datetime.fromisoformat(str(profile.get("probed_at") or "").replace("Z", "+00:00"))
        age_days = (datetime.now(timezone.utc) - then).days
    except (TypeError, ValueError):
        return None
    if age_days > ttl_days:
        return None
    return profile


def load_profile(config: dict[str, Any]) -> dict[str, Any] | None:
    try:
        value = json.loads(profile_path(config).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def save_profile(config: dict[str, Any], profile: dict[str, Any]) -> Path:
    path = profile_path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    payload = {**profile, "schema": PROFILE_SCHEMA}
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(tmp, path)
    return path


def remember_token_factor(config: dict[str, Any], factor: float) -> None:
    """実測で分かったトークン見積りの補正を、次の実行へ残す。

    モデルか接続先が変わっていたら書かない。件名も本文も保存しない。
    """
    profile = load_profile(config)
    if not profile or profile.get("model_key") != _model_key(config):
        return
    value = round(max(0.5, min(3.0, float(factor))), 3)
    if abs(float(profile.get("token_factor") or 0.0) - value) < 0.005:
        return
    save_profile(config, {**profile, "token_factor": value})


def plan_steps() -> list[dict[str, str]]:
    return [
        {"id": step_id, "label": label, "status": "pending", "detail": "", "why": why}
        for step_id, label, why in STEP_DEFS
    ]


def _http(config: dict[str, Any], url: str, payload: dict[str, Any] | None, timeout: float) -> dict[str, Any]:
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    key = ai._api_key(config)
    if key:
        headers["Authorization"] = f"Bearer {key}"
    request = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        if not llm_gate.wait(60.0):
            raise ProbeError("cooldown")
        with llm_gate.slot():
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:600]
        except Exception:  # noqa: BLE001
            detail = ""
        if exc.code == 429 or exc.code >= 500:
            headers_obj = getattr(exc, "headers", None)
            retry_after = llm_gate.parse_retry_after(
                headers_obj.get("Retry-After") if headers_obj is not None else None
            )
            llm_gate.pause(
                min(60.0, retry_after if retry_after is not None else 1.0),
                reason=f"http_{exc.code}",
            )
        raise ProbeError(f"http_{exc.code}", detail) from exc
    except Exception as exc:  # noqa: BLE001
        raise ProbeError(type(exc).__name__, str(exc)[:200]) from exc
    try:
        value = json.loads(body) if body else {}
    except json.JSONDecodeError as exc:
        raise ProbeError("invalid_json", body[:200]) from exc
    return value if isinstance(value, dict) else {"data": value}


def _http_try(
    config: dict[str, Any], url: str, payload: dict[str, Any] | None, timeout: float
) -> tuple[dict[str, Any] | None, ProbeError | None]:
    try:
        return _http(config, url, payload, timeout), None
    except ProbeError as exc:
        return None, exc


def _message_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts: list[str] = []
        for item in value:
            if isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if isinstance(text, str):
                    parts.append(text)
            elif isinstance(item, str):
                parts.append(item)
        return "".join(parts)
    return ""


def _choice_parts(response: dict[str, Any]) -> dict[str, Any]:
    choices = response.get("choices") or []
    choice = choices[0] if isinstance(choices, list) and choices else {}
    message = choice.get("message") if isinstance(choice, dict) else {}
    if not isinstance(message, dict):
        message = {}
    content = _message_text(message.get("content"))
    reasoning = _message_text(message.get("reasoning")) or _message_text(message.get("reasoning_content"))
    return {
        "content": content,
        "reasoning": reasoning,
        "finish_reason": str(choice.get("finish_reason") or "") if isinstance(choice, dict) else "",
        "usage": response.get("usage") if isinstance(response.get("usage"), dict) else {},
    }


def _chat_probe(
    config: dict[str, Any],
    model: str,
    *,
    extra: dict[str, Any] | None = None,
    max_tokens: int = 256,
    no_think: bool = False,
) -> dict[str, Any]:
    cfg = _cfg(config)
    timeout = max(15.0, min(120.0, float(cfg.get("timeout_seconds") or 30) * 2))
    system = "You reply with JSON only."
    if no_think:
        system += "\n/no_think"
    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": PROBE_TEXT},
        ],
        "temperature": 0.0,
        "max_tokens": max_tokens,
    }
    if extra:
        payload.update(extra)
    started = time.perf_counter()
    response = _http(config, _base(config) + str(cfg.get("chat_path") or "/chat/completions"), payload, timeout)
    latency = int((time.perf_counter() - started) * 1000)
    parts = _choice_parts(response)
    parts["latency_ms"] = latency
    parts["request"] = payload
    return parts


def _discover_context(
    config: dict[str, Any], model: str, card: dict[str, Any] | None
) -> tuple[int, str, bool, int | None]:
    """(context_window, source, exact_tokenizer, max_output) を返す。"""
    cfg = _cfg(config)
    exact = False
    tokenize_window: int | None = None
    for url in (f"{_root(config)}/tokenize", f"{_base(config)}/tokenize"):
        data, _ = _http_try(config, url, {"model": model, "prompt": "ping"}, 8.0)
        if not data:
            continue
        exact = True
        window = data.get("max_model_len") or data.get("max_context_length")
        if isinstance(window, int) and window > 0:
            tokenize_window = window
        break

    max_output: int | None = None
    if isinstance(card, dict):
        output = card.get("max_output_tokens")
        max_output = output if isinstance(output, int) and output > 0 else None

    override = int(cfg.get("context_window") or 0)
    if tokenize_window:
        return tokenize_window, "POST /tokenize の max_model_len", True, max_output

    # LM Studio は /v1/models にコンテキスト長を出さないが、
    # ネイティブの /api/v0/models に loaded_context_length を出す。
    data, _ = _http_try(config, f"{_root(config)}/api/v0/models", None, 8.0)
    if data:
        items = data.get("data") if isinstance(data.get("data"), list) else []
        item = next(
            (
                value
                for value in items
                if isinstance(value, dict) and str(value.get("id")) == model
            ),
            None,
        )
        if isinstance(item, dict):
            for key in ("loaded_context_length", "max_context_length"):
                value = item.get(key)
                if isinstance(value, int) and value > 0:
                    return value, f"LM Studio /api/v0/models の {key}", exact, max_output

    if isinstance(card, dict):
        for key in ("max_model_len", "max_context_length", "context_length", "max_input_tokens"):
            value = card.get(key)
            if isinstance(value, int) and value > 0:
                return value, f"/v1/models の {key}", exact, max_output

    data, _ = _http_try(config, f"{_root(config)}/get_server_info", None, 8.0)
    if data:
        args = data.get("server_args") if isinstance(data.get("server_args"), dict) else {}
        for value in (args.get("context_length"), data.get("context_length")):
            if isinstance(value, int) and value > 0:
                return value, "GET /get_server_info の context_length", exact, max_output

    data, _ = _http_try(config, f"{_root(config)}/model/info", None, 8.0)
    if data:
        items = data.get("data") if isinstance(data.get("data"), list) else []
        info = items[0].get("model_info") if items and isinstance(items[0], dict) else {}
        if isinstance(info, dict):
            window = info.get("max_input_tokens")
            output = info.get("max_output_tokens")
            if isinstance(output, int) and output > 0:
                max_output = output
            if isinstance(window, int) and window > 0:
                return window, "GET /model/info の max_input_tokens", exact, max_output

    if override > 0:
        return override, "設定値（ai.context_window）", exact, max_output
    probed = _probe_context(config, model)
    if probed is not None:
        return probed[0], probed[1], exact, max_output
    return 0, "未確認", exact, max_output


def _is_overflow(detail: str) -> bool:
    lowered = detail.lower()
    return any(hint in lowered for hint in OVERFLOW_HINTS)


_PROBE_UNIT = "進捗を確認しています。"
_WINDOW_PATTERNS = (
    r"maximum context length is\s*([\d,]{4,})",
    r"max_model_len[^\d]{0,24}([\d,]{4,})",
    r"maximum input length[^\d]{0,24}([\d,]{4,})",
    r"context (?:window|length)[^\d]{0,24}([\d,]{4,})",
)


def _window_from_detail(detail: str) -> int:
    """溢れのエラー本文から、サーバが公開した上限を読む。"""
    text = str(detail or "")
    for pattern in _WINDOW_PATTERNS:
        found = re.search(pattern, text, re.IGNORECASE)
        if not found:
            continue
        try:
            value = int(found.group(1).replace(",", ""))
        except ValueError:
            continue
        if 1024 <= value <= 1_000_000:
            return value
    return 0


def _probe_filler(tokens: int) -> str:
    """上限を調べるための、内容のない文。メールの本文は使わない。"""
    size = max(1, int(tokens))
    count = size // len(_PROBE_UNIT) + 1
    return (_PROBE_UNIT * count)[:size]


def _probe_context(config: dict[str, Any], model: str) -> tuple[int, str] | None:
    """受け取れる入力の上限を、実際の応答から調べる。

    公開されていないモデル向けの最後の手段。まず大きめの入力を1回送り、
    溢れたときはエラー本文の数値を読む。読めないときだけ二分探索する。
    送るのは固定の短い文だけで、件名も本文も送らない。
    """
    cfg = _cfg(config)
    if not bool(cfg.get("context_probe", True)):
        return None
    try:
        ceiling = int(cfg.get("context_probe_max_tokens") or 32768)
    except (TypeError, ValueError):
        ceiling = 32768
    ceiling = max(2048, min(131072, ceiling))
    url = _base(config) + str(cfg.get("chat_path") or "/chat/completions")
    timeout = max(30.0, min(180.0, float(cfg.get("timeout_seconds") or 30) * 2))

    def fits(tokens: int) -> tuple[bool, str]:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": "You reply briefly."},
                {"role": "user", "content": _probe_filler(tokens) + "\n\nReply with {}."},
            ],
            "temperature": 0.0,
            "max_tokens": 16,
        }
        try:
            _http(config, url, payload, timeout)
            return True, ""
        except ProbeError as exc:
            return False, exc.detail or str(exc)

    ok, detail = fits(ceiling)
    if ok:
        return ceiling, f"実測（{ceiling:,} tokens 以上を受信）"
    published = _window_from_detail(detail)
    if published:
        return published, "実測（溢れの応答から読んだ上限）"

    low = 2048
    low_ok, _ = fits(low)
    if not low_ok:
        return None
    high = ceiling
    while high - low > max(256, low // 8):
        middle = (low + high) // 2
        ok, detail = fits(middle)
        if ok:
            low = middle
            continue
        high = middle
        published = _window_from_detail(detail)
        if published:
            return published, "実測（溢れの応答から読んだ上限）"
    return low, f"実測（{low:,} tokens まで受信）"


def calibrate(
    config: dict[str, Any],
    *,
    progress: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """モデルを調べ、設定候補を作る。結果はローカルの profile にも保存する。"""
    steps = plan_steps()

    def update(step_id: str, status: str, detail: str) -> None:
        for step in steps:
            if step["id"] == step_id:
                step.update(status=status, detail=detail)
                if progress:
                    progress(dict(step))
                return

    cfg = _cfg(config)
    started = time.perf_counter()
    base = _base(config)
    model = str(cfg.get("model") or "")
    model_key = _model_key(config)
    empty = {
        "schema": PROFILE_SCHEMA,
        "model_key": model_key,
        "model": model or None,
        "steps": steps,
        "suggestions": {},
        "changes": [],
        "probed_at": _now(),
    }

    if not cfg.get("enabled", False):
        update("config", "skip", "AI は設定で無効")
        for step in steps[1:]:
            update(step["id"], "skip", "AI が無効のため未実行")
        return {**empty, "status": "skip", "message": "AI が無効です"}
    if not base or "example.invalid" in base:
        update("config", "nogo", "base_url が未設定")
        for step in steps[1:]:
            update(step["id"], "skip", "接続先がないため未実行")
        return {**empty, "status": "nogo", "error": "base_url"}
    if not model or model == "your-model-name":
        update("config", "nogo", "model が未設定")
        for step in steps[1:]:
            update(step["id"], "skip", "モデル名がないため未実行")
        return {**empty, "status": "nogo", "error": "model"}
    update("config", "go", f"model={model}")

    # 1. /models
    models: list[str] = []
    card: dict[str, Any] | None = None
    reach_started = time.perf_counter()
    data, error = _http_try(config, base + "/models", None, 8.0)
    reach_ms = int((time.perf_counter() - reach_started) * 1000)
    if error or not data:
        update("reach", "nogo", error.detail or str(error) if error else "応答なし")
        for step in steps[2:]:
            update(step["id"], "skip", "接続できないため未実行")
        return {**empty, "status": "nogo", "error": str(error or "no_response"), "steps": steps}
    items = data.get("data") if isinstance(data.get("data"), list) else []
    models = [str(item.get("id")) for item in items if isinstance(item, dict) and item.get("id")]
    card = next((item for item in items if isinstance(item, dict) and str(item.get("id")) == model), None)
    update("reach", "go", f"{len(models)} models / {reach_ms} ms")
    if card:
        update("model", "go", f"{model} を一覧で確認")
    else:
        update("model", "warn", f"一覧に {model} がない。指定名のまま試す")

    # 2. context
    context_window, context_source, exact_tokenizer, max_output = _discover_context(config, model, card)
    if context_window > 0:
        update("context", "go", f"{context_window:,} tokens（{context_source}）")
    else:
        context_window = 8192
        context_source = "未確認のため 8192 と仮定"
        update("context", "warn", "上限を公開していない。8192 と仮定して控えめに計算する")
    update(
        "tokenizer",
        "go" if exact_tokenizer else "warn",
        "サーバの /tokenize を使う" if exact_tokenizer else "文字種から概算する（/tokenize なし）",
    )

    # 3. thinking
    thinking = False
    thinking_control = "none"
    thinking_tokens_est = 0
    probe: dict[str, Any] = {}
    try:
        probe = _chat_probe(config, model)
        reasoning = probe.get("reasoning") or ""
        content = probe.get("content") or ""
        finish = probe.get("finish_reason") or ""
        thinking = bool(reasoning.strip()) or (not content.strip() and finish == "length")
        needs_control = not content.strip() or finish == "length"
        if thinking and needs_control:
            disabled = {"chat_template_kwargs": {"enable_thinking": False}}
            retry: dict[str, Any] | None = None
            try:
                retry = _chat_probe(config, model, extra=disabled)
            except ProbeError:
                retry = None
            if retry is not None and (retry.get("content") or "").strip():
                thinking_control = "chat_template_kwargs"
                probe = retry
                update("thinking", "warn", "thinking が content を空にしていた。chat_template_kwargs で切れる")
            else:
                try:
                    retry = _chat_probe(config, model, no_think=True)
                except ProbeError:
                    retry = None
                if retry is not None and (retry.get("content") or "").strip():
                    thinking_control = "no_think"
                    probe = retry
                    update("thinking", "warn", "thinking が content を空にしていた。/no_think で切れる")
                else:
                    thinking_control = "budget"
                    measure_cap = min(2048, max(512, int(context_window * 0.3)))
                    measured = None
                    try:
                        measured = _chat_probe(config, model, max_tokens=measure_cap)
                    except ProbeError:
                        measured = None
                    if measured:
                        usage = measured.get("usage") or {}
                        details = usage.get("completion_tokens_details") or {}
                        used = int(details.get("reasoning_tokens") or usage.get("completion_tokens") or 0)
                        visible = estimate_tokens(measured.get("content") or "")
                        thinking_tokens_est = max(0, used - visible)
                        probe = measured
                    update(
                        "thinking",
                        "warn",
                        f"thinking が content を空にする。切れないため約 {thinking_tokens_est:,} tokens を出力枠に足す",
                    )
        elif thinking:
            thinking_control = "present"
            update("thinking", "go", "reasoning はあるが content も返る。追加の出力枠は不要")
        else:
            update("thinking", "go", "通常の content が返る（thinking なし）")
    except ProbeError as exc:
        update("thinking", "warn", f"確認できない: {exc}")
        thinking_control = "unknown"

    # 4. JSON mode
    json_mode = False
    extra: dict[str, Any] = {"response_format": {"type": "json_object"}}
    no_think = False
    if thinking_control == "chat_template_kwargs":
        extra["chat_template_kwargs"] = {"enable_thinking": False}
    elif thinking_control in {"no_think", "budget"}:
        no_think = True
    try:
        json_probe = _chat_probe(config, model, extra=extra, max_tokens=128, no_think=no_think)
        json_mode = True
        parsed = bool((json_probe.get("content") or "").strip())
        update("json", "go" if parsed else "warn", "response_format=json_object を受け付けた" + ("" if parsed else "（内容は空）"))
    except ProbeError as exc:
        if _is_overflow(exc.detail) or str(exc) == "http_400":
            update("json", "warn", "response_format は未対応。プロンプトで JSON を指定する")
        else:
            update("json", "warn", f"確認できない: {exc}")

    # 5. budget
    margin = default_margin(context_window)
    # モデルが公開している出力上限が極端に小さい場合は、thinking 用に窓の半分まで使う。
    hard_output = (
        max_output
        if isinstance(max_output, int) and max_output >= 2048
        else min(8192, max(2048, int(context_window * 0.5)))
    )
    base_caps = {
        "max_tokens_classify": 2400,
        "max_tokens_daily": 2000,
        "max_tokens_weekly": 2800,
        "max_tokens_split": 1600,
        "max_tokens_split_action": 1600,
        "max_tokens_split_chain": 1200,
    }
    if thinking and thinking_control == "budget":
        if thinking_tokens_est > 0:
            think_extra = max(1024, int(thinking_tokens_est * 1.25))
        else:
            think_extra = min(4096, max(2048, int(context_window * 0.5)))
    elif thinking_control == "unknown":
        think_extra = 1024
    else:
        think_extra = 0
    caps = {key: min(hard_output, value + think_extra) for key, value in base_caps.items()}
    default_input_caps = {
        "max_input_tokens_classify": 6000,
        "max_input_tokens_daily": 5000,
        "max_input_tokens_weekly": 8000,
        "max_input_tokens_split_action": 4000,
        "max_input_tokens_split_chain": 5000,
    }
    task_caps = {
        "classify": caps["max_tokens_classify"],
        "daily": caps["max_tokens_daily"],
        "weekly": caps["max_tokens_weekly"],
        "split_action": caps["max_tokens_split_action"],
        "split_chain": caps["max_tokens_split_chain"],
    }
    input_caps = {
        key: min(default, max(512, context_window - margin - task_caps[task]))
        for task, (key, default) in zip(
            task_caps,
            default_input_caps.items(),
        )
    }
    classify_cap = caps["max_tokens_classify"]
    hint = ai_fit.classify_hint(
        config, prompt_settings.base_version(config, "classify")
    )
    # 実測があればそれを使う。なければ日本語の本文と 14 項目の出力から見積る。
    per_thread_tokens = hint["in_per_item"] or 260
    per_item_output = hint["out_per_item"] or 110
    input_room = max(512, context_window - margin - classify_cap)
    capped_room = max(512, input_caps["max_input_tokens_classify"] - 800)
    effective_input_room = min(input_room, capped_room)
    batch_by_input = max(1, effective_input_room // max(64, per_thread_tokens))
    batch_by_output = max(1, classify_cap // max(40, per_item_output))
    batch_size = max(1, min(15, batch_by_input, batch_by_output))
    if hint["items_ceiling"] > 1:
        # 切れた・溢れた件数より上は送らない。
        batch_size = min(batch_size, hint["items_ceiling"] - 1)
    max_threads = min(50, max(15, batch_size * 2))

    tok_s = 0.0
    usage = probe.get("usage") if isinstance(probe.get("usage"), dict) else {}
    completion = int(usage.get("completion_tokens") or 0)
    latency = int(probe.get("latency_ms") or 0)
    if completion > 0 and latency > 0:
        tok_s = completion / (latency / 1000)
    tok_s = max(0.0, min(500.0, tok_s))
    worst_cap = max(caps.values())
    timeout = 30
    if tok_s > 0:
        timeout = max(30, min(300, int(worst_cap / tok_s) + 30))
    else:
        timeout = max(60, min(300, int(worst_cap / 6) + 30))

    summary_room = max(512, context_window - margin - caps["max_tokens_daily"])
    excerpt_chars = min(1200, max(200, summary_room // 8))
    suggestions: dict[str, Any] = {
        "context_window": context_window,
        "context_margin_tokens": margin,
        **caps,
        **input_caps,
        "classify_batch_size": batch_size,
        "max_threads_per_run": max_threads,
        "max_excerpt_chars": excerpt_chars,
        "timeout_seconds": timeout,
        "json_mode": json_mode,
        "no_think": thinking_control in {"chat_template_kwargs", "no_think", "budget"},
    }
    if thinking and thinking_control == "chat_template_kwargs":
        suggestions["chat_template_kwargs"] = {"enable_thinking": False}
    elif not thinking:
        suggestions["chat_template_kwargs"] = {}

    reasons = {
        "context_window": f"{context_source}。ここから入力と出力の合計上限を決める。",
        "context_margin_tokens": f"コンテキストの5%（{margin:,}）を、テンプレートと見積り誤差に残す。",
        "max_tokens_classify": f"分類はスレッド数に比例する。出力上限 {classify_cap:,}。",
        "max_tokens_daily": f"日次要約の出力上限 {caps['max_tokens_daily']:,}。",
        "max_tokens_weekly": f"週次要約の出力上限 {caps['max_tokens_weekly']:,}。",
        "max_tokens_split": f"旧分割の出力上限 {caps['max_tokens_split']:,}。",
        "max_tokens_split_action": f"複数単位の要処置判定の出力上限 {caps['max_tokens_split_action']:,}。",
        "max_tokens_split_chain": f"チェーン完了の補助の出力上限 {caps['max_tokens_split_chain']:,}。",
        "max_input_tokens_classify": f"分類1回の入力上限 {input_caps['max_input_tokens_classify']:,}。窓と設定の小さい方。",
        "max_input_tokens_daily": f"日次1回の入力上限 {input_caps['max_input_tokens_daily']:,}。窓と設定の小さい方。",
        "max_input_tokens_weekly": f"週次1回の入力上限 {input_caps['max_input_tokens_weekly']:,}。窓と設定の小さい方。",
        "max_input_tokens_split_action": f"要処置判定1回の入力上限 {input_caps['max_input_tokens_split_action']:,}。複数話題をまとめる範囲。",
        "max_input_tokens_split_chain": f"チェーン補助1回の入力上限 {input_caps['max_input_tokens_split_chain']:,}。",
        "classify_batch_size": (
            f"入力の余り {effective_input_room:,}（窓と入力上限の小さい方）を 1スレッド {per_thread_tokens} で割り、"
            f"出力 {classify_cap:,} を 1件 {per_item_output} で割った小さい方。"
            + ("実測値を使った。" if hint["in_per_item"] else "実測がまだないため見積り。")
        ),
        "max_threads_per_run": f"1回の更新で見る上限。バッチ {batch_size} の2倍を目安にした。",
        "max_excerpt_chars": f"要約の入力余り {summary_room:,} から、1スレッドの抜粋を決めた。",
        "timeout_seconds": (
            f"最大出力 {worst_cap:,} を {tok_s:.1f} tokens/秒で割り、余裕を足した。"
            if tok_s > 0
            else f"速度を測れないため、最大出力 {worst_cap:,} から保守的に決めた。"
        ),
        "json_mode": "response_format=json_object が通るため、JSON を強制する。",
        "no_think": (
            "thinking があるため、最初から /no_think を付けて出力枠を守る。"
            if thinking
            else "thinking がないため指定しない。"
        ),
        "chat_template_kwargs": (
            "thinking を切る。切らないと content が空のまま出力上限に達する。"
            if thinking and thinking_control == "chat_template_kwargs"
            else "thinking がない、または /no_think を使うため指定しない。"
        ),
    }
    update(
        "budget",
        "warn" if thinking_control == "budget" or context_source.startswith("未確認") else "go",
        (
            f"バッチ {batch_size} / 出力 日次{caps['max_tokens_daily']:,} "
            f"週次{caps['max_tokens_weekly']:,} / 余白 {margin:,} / timeout {timeout}s"
        ),
    )

    current = {key: cfg.get(key) for key in suggestions}
    changes = [
        {
            "key": key,
            "current": current.get(key),
            "suggested": value,
            "why": reasons.get(key, ""),
        }
        for key, value in suggestions.items()
        if current.get(key) != value
    ]
    formula = (
        f"context {context_window:,} − 入力見積り（可変） − 余白 {margin:,} "
        f"= 出力に使える上限。thinking {thinking_tokens_est:,} tokens を別に確保。"
        f"分類は {batch_size} 件ずつ送る。"
    )
    result = {
        **empty,
        "status": (
            "warn"
            if thinking_control in {"budget", "unknown"}
            or any(step["status"] in {"warn", "nogo"} for step in steps)
            else "ok"
        ),
        "context_window": context_window,
        "context_source": context_source,
        "exact_tokenizer": exact_tokenizer,
        "max_output_tokens": max_output,
        "thinking": thinking,
        "thinking_control": thinking_control,
        "thinking_tokens_est": thinking_tokens_est,
        "json_mode": json_mode,
        "tok_per_s": round(tok_s, 1) if tok_s else None,
        "probe_ms": int((time.perf_counter() - started) * 1000),
        "margin": margin,
        "suggestions": suggestions,
        "changes": changes,
        "reasons": reasons,
        "formula": formula,
        "steps": steps,
    }
    save_profile(config, {**result, "expires_days": int(cfg.get("profile_ttl_days") or 7)})
    return result


def apply_suggestions(
    config: dict[str, Any], suggestions: dict[str, Any], *, allow_example: bool = False
) -> dict[str, Any]:
    """設定ファイルの ai.* だけを書き換える。他のキーは触らない。"""
    if not isinstance(suggestions, dict) or not suggestions:
        raise ValueError("no_suggestions")
    unknown = set(suggestions) - APPLY_KEYS
    if unknown:
        raise ValueError("unknown_keys")
    meta = config.get("_meta") if isinstance(config.get("_meta"), dict) else {}
    path = Path(str(meta.get("config_path") or ""))
    if not path.is_file():
        raise ValueError("config_not_found")
    if path.name == "config.example.json" and not allow_example:
        raise ValueError("example_config")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("config_invalid") from exc
    if not isinstance(raw, dict):
        raise ValueError("config_invalid")
    ai_block = raw.get("ai")
    if not isinstance(ai_block, dict):
        ai_block = {}
        raw["ai"] = ai_block
    for key, value in suggestions.items():
        ai_block[key] = value
    ai_block["tuned_at"] = _now()
    ai_block["tuned_model"] = _cfg(config).get("model")
    ai_block["tuned_context_window"] = suggestions.get("context_window")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(f"{path.name}.bak-{stamp}")
    shutil.copy2(path, backup)
    tmp = path.with_name(f"{path.name}.tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(raw, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(tmp, path)

    current = config.get("ai")
    if not isinstance(current, dict):
        current = {}
        config["ai"] = current
    current.update(suggestions)
    current["tuned_at"] = ai_block["tuned_at"]
    current["tuned_model"] = ai_block["tuned_model"]
    current["tuned_context_window"] = ai_block["tuned_context_window"]
    return {"ok": True, "path": str(path), "backup": str(backup), "applied": dict(suggestions)}


def learned_status(config: dict[str, Any]) -> dict[str, Any]:
    """分類の実測から分かっている値を、画面の説明用に返す。

    保存するのは件数とトークン数だけ。件名、本文、プロンプトは返さない。
    """
    version = prompt_settings.base_version(config, "classify")
    entry = ai_fit.load(config, "classify", version)
    hint = ai_fit.classify_hint(config, version)
    return {
        "prompt_version": version,
        "items_ok": hint["items_ok"],
        "items_ceiling": hint["items_ceiling"],
        "in_per_item": hint["in_per_item"],
        "out_per_item": hint["out_per_item"],
        "updated_at": str(entry.get("updated_at") or "") or None,
    }


def profile_status(config: dict[str, Any]) -> dict[str, Any]:
    cfg = _cfg(config)
    if not cfg.get("enabled", False):
        return {"status": "disabled", "needs_tune": False, "profile": load_profile(config)}
    profile = load_profile(config)
    ttl_days = int(cfg.get("profile_ttl_days") or 7)
    if not profile:
        return {"status": "missing", "needs_tune": True, "ttl_days": ttl_days, "profile": None}
    if profile.get("model_key") != _model_key(config):
        return {
            "status": "model_changed",
            "needs_tune": True,
            "ttl_days": ttl_days,
            "profile": profile,
        }
    if int(profile.get("schema") or 0) != PROFILE_SCHEMA:
        return {
            "status": "stale",
            "needs_tune": True,
            "ttl_days": ttl_days,
            "profile": profile,
        }
    probed = str(profile.get("probed_at") or "")
    try:
        then = datetime.fromisoformat(probed.replace("Z", "+00:00"))
        age_days = max(0, (datetime.now(timezone.utc) - then).days)
    except (TypeError, ValueError):
        age_days = ttl_days + 1
    if age_days > ttl_days:
        return {
            "status": "stale",
            "needs_tune": True,
            "ttl_days": ttl_days,
            "age_days": age_days,
            "profile": profile,
        }
    return {
        "status": "ok",
        "needs_tune": False,
        "ttl_days": ttl_days,
        "age_days": age_days,
        "profile": profile,
    }


def tokenize_available(config: dict[str, Any], model: str, text: str = "ping") -> tuple[int | None, int | None]:
    """サーバの /tokenize で正確なトークン数と上限を取る。取れなければ (None, None)。"""
    for url in (f"{_root(config)}/tokenize", f"{_base(config)}/tokenize"):
        try:
            data = _http(config, url, {"model": model, "prompt": text}, 6.0)
        except ProbeError:
            continue
        count = data.get("count")
        window = data.get("max_model_len") or data.get("max_context_length")
        return (int(count) if isinstance(count, int) else None, int(window) if isinstance(window, int) else None)
    return None, None


def count_tokens(config: dict[str, Any], model: str, text: str) -> int:
    count, _ = tokenize_available(config, model, text)
    if count is not None:
        return count
    return estimate_tokens(text)


def overflow_message(detail: str) -> bool:
    return _is_overflow(detail)
