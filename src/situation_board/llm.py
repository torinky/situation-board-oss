"""OpenAI 互換のチャット API クライアント。

分類、分割候補、1日要約、1週間要約を JSON で受け取る。
ネットワークやモデルの失敗は例外にせず、呼び出し側が決定的な処理へ戻せる形にする。
プロンプト本文とメール本文はログに残さない。

コンテキスト長はモデルごとに変わる。呼び出しの前に prompt のトークン数を概算し、
入力 + 出力 + 余白が窓を超えないように max_tokens を抑える。
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import llm_gate, prompt_settings
from .ai_budget import (
    ContextOverflow,
    clamp_max_tokens,
    default_margin,
    estimate_json_tokens,
    estimate_messages_tokens,
    estimate_tokens,
    fit_text,
)
from .ai_tune import active_profile, remember_token_factor
from .config import app_data_dir

EXPECT_KEYS: dict[str, set[str]] = prompt_settings.REQUIRED_KEYS

# 1リクエストで送る入力トークンの目安。モデルの窓が大きくても、ここで区切る。
# 0 を明示すると、そのタスクの上乗せ上限を無効にする（窓の上限だけを使う）。
DEFAULT_INPUT_CAPS: dict[str, int] = {
    "classify": 6000,
    "daily": 5000,
    "weekly": 8000,
    "split": 5000,
    "split_action": 4000,
    "split_chain": 5000,
}


@dataclass
class LLMCall:
    ok: bool
    data: Any = None
    error: str | None = None
    latency_ms: int = 0
    usage: dict[str, int] = field(default_factory=dict)
    cached: bool = False
    raw: str | None = None
    finish_reason: str | None = None
    content_chars: int = 0
    reasoning_chars: int = 0
    truncated: bool = False
    effective_max_tokens: int = 0


class LLMHTTPError(RuntimeError):
    def __init__(self, code: int, detail: str = ""):
        super().__init__(f"http_{code}")
        self.code = code
        self.detail = detail


def _ai_config(config: dict[str, Any]) -> dict[str, Any]:
    value = config.get("ai", {})
    return value if isinstance(value, dict) else {}


def _env_first(names: tuple[str, ...]) -> str:
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


def _base_url(config: dict[str, Any]) -> str:
    cfg = _ai_config(config)
    raw = str(cfg.get("base_url") or "").strip()
    if not raw or "example.invalid" in raw:
        raw = _env_first(("LAN_LLM_BASE_URL",))
    return raw.rstrip("/")


def _model(config: dict[str, Any]) -> str:
    cfg = _ai_config(config)
    raw = str(cfg.get("model") or "").strip()
    if not raw or raw == "your-model-name":
        raw = _env_first(("LAN_LLM_MODEL",))
    return raw


def _api_key(config: dict[str, Any]) -> str:
    cfg = _ai_config(config)
    # 端末の設定ファイルに保存したキーを優先する。
    # 共有 PC では環境変数だけを使い、設定ファイルにキーを置かない。
    direct = str(cfg.get("api_key") or "").strip()
    if direct:
        return direct
    configured = str(cfg.get("api_key_env") or "").strip()
    names = ([configured] if configured else []) + ["LAN_LLM_API_KEY", "SITUATIONBOARD_AI_API_KEY"]
    return _env_first(tuple(dict.fromkeys(names)))


load_prompt = prompt_settings.load_prompt


def _strip_fence(text: str) -> str:
    value = text.strip()
    if value.startswith("```"):
        lines = value.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        value = "\n".join(lines).strip()
    return value


def _repair_fragment(fragment: str) -> str:
    """途中で切れた JSON の閉じ忘れを補う。失敗したら呼び出し側が捨てる。"""
    stack: list[str] = []
    in_string = False
    escaped = False
    for char in fragment:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char in "{[":
            stack.append(char)
        elif char in "}]":
            if stack:
                stack.pop()
    repaired = fragment
    if in_string:
        repaired += '"'
    for opener in reversed(stack):
        repaired += "}" if opener == "{" else "]"
    return re.sub(r",\s*([}\]])", r"\1", repaired)


def _expected(parsed: Any, expect: set[str] | None) -> bool:
    """期待したキーを持つか。1段だけ包んだ形も許す。"""
    if not expect:
        return True
    if not isinstance(parsed, dict):
        return False
    if set(parsed) & expect:
        return True
    for value in parsed.values():
        if isinstance(value, dict) and (set(value) & expect):
            return True
    return False


def extract_json(text: str, expect: set[str] | None = None) -> Any:
    """モデルの出力から JSON 値を取り出す。

    thinking の文章に JSON の例が混ざることがあるため、候補を順に試す。
    `expect` を渡したときは、そのキーを持つ値だけを返す。
    途中で切れた断片を「解析できた」とみなさないための条件である。
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty")
    value = _strip_fence(text)
    decoder = json.JSONDecoder()
    starts = [index for index, char in enumerate(value) if char in "{["][:64]
    if not starts:
        raise ValueError("no json")

    for start in starts:
        try:
            parsed, _ = decoder.raw_decode(value[start:])
        except (json.JSONDecodeError, ValueError):
            continue
        if _expected(parsed, expect):
            return parsed

    for start in reversed(starts):
        repaired = _repair_fragment(value[start:])
        try:
            parsed = json.loads(repaired)
        except (json.JSONDecodeError, ValueError):
            continue
        if _expected(parsed, expect):
            return parsed
    if expect:
        raise ValueError("no_expect")
    raise ValueError("no json")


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


def _reasoning_text(message: dict[str, Any]) -> str:
    # vLLM は reasoning、SGLang は reasoning_content を使う。
    return _message_text(message.get("reasoning")) or _message_text(message.get("reasoning_content"))


def _is_overflow(detail: str) -> bool:
    lowered = detail.lower()
    return any(
        hint in lowered
        for hint in (
            "maximum context length",
            "max_model_len",
            "maximum input length",
            "prompt is too long",
            "context length",
            "too many tokens",
        )
    )


def _cacheable_split(task: str, request: Any, data: Any) -> bool:
    """分割の応答は再利用できる形だけ残す。根拠の検証は利用時にも行う。"""
    if not isinstance(request, dict) or not isinstance(data, dict):
        return False
    if task == "split_chain":
        units = data.get("units")
        if not isinstance(data.get("chain_completed"), bool) or not isinstance(units, list):
            return False
        # チェーンの応答では判断できない話題を省略できる。
        sent = {
            str(unit["unit_id"]) for unit in request.get("units") or []
            if isinstance(unit, dict) and unit.get("unit_id")
        }
        return all(isinstance(unit, dict) and str(unit.get("unit_id")) in sent for unit in units)
    items = request.get("items")
    if not isinstance(items, list):  # split-action-v1
        return isinstance(data.get("action_needed"), bool)
    results = data.get("results")
    if not isinstance(results, list) or len(results) != len(items):
        return False
    expected = {str(item["item_id"]) for item in items if isinstance(item, dict) and item.get("item_id")}
    received = {
        str(item.get("item_id")) for item in results
        if isinstance(item, dict) and isinstance(item.get("action_needed"), bool)
    }
    return len(expected) == len(items) and received == expected


class AICache:
    """ローカルだけの小さな応答キャッシュ。本文を含むため共有しない。"""

    def __init__(self, config: dict[str, Any]):
        self.path = app_data_dir(config) / "ai-cache.json"
        self.ttl_days = int(_ai_config(config).get("cache_days") or 0)
        self._data: dict[str, Any] | None = None

    def _load(self) -> dict[str, Any]:
        if self._data is not None:
            return self._data
        if self.ttl_days <= 0:
            self._data = {}
            return self._data
        try:
            with self.path.open("r", encoding="utf-8") as f:
                value = json.load(f)
            self._data = value if isinstance(value, dict) else {}
        except (OSError, json.JSONDecodeError):
            self._data = {}
        return self._data

    def get(self, key: str) -> Any | None:
        if self.ttl_days <= 0:
            return None
        data = self._load()
        item = data.get(key)
        if not isinstance(item, dict):
            return None
        try:
            age = time.time() - float(item.get("ts", 0))
        except (TypeError, ValueError):
            return None
        if age > self.ttl_days * 86400:
            data.pop(key, None)
            return None
        return item.get("data")

    def put(self, key: str, value: Any) -> None:
        if self.ttl_days <= 0:
            return
        data = self._load()
        data[key] = {"ts": time.time(), "data": value}
        if len(data) > 200:
            for old in sorted(data, key=lambda k: data[k].get("ts", 0))[: len(data) - 200]:
                data.pop(old, None)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        tmp.replace(self.path)


class LLMClient:
    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.cfg = _ai_config(config)
        self.aux_continue = prompt_settings.aux_continue(config)
        self.base_url = _base_url(config)
        self.model = _model(config)
        self.timeout = float(self.cfg.get("timeout_seconds") or 30)
        self.cache = AICache(config)
        self.profile = active_profile(config) or {}
        self.context_window = int(self.profile.get("context_window") or self.cfg.get("context_window") or 0)
        self.margin = int(self.cfg.get("context_margin_tokens") or default_margin(self.context_window) or 0)
        self.token_factor = float(self.profile.get("token_factor") or 1.0)
        self.calls = 0
        self.successes = 0
        self.failures = 0
        self.cache_hits = 0
        self.latency_ms = 0
        self.truncated = 0
        self.truncated_retries = 0
        self.logical_calls = 0
        self.tasks: dict[str, dict[str, int]] = {}
        self.reasoning_only = 0
        self.continuations = 0
        self.finish_reasons: dict[str, int] = {}
        self.usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        self.fallback_reasons: list[str] = []
        self.classified = 0
        self.agreement = 0
        self.confidence_total = 0.0
        self.max_tokens_sent = 0
        self.prompt_estimate_max = 0
        self.overloaded = False
        self.diagnostics: dict[str, list[dict[str, Any]]] = {
            "rejections": [],
            "summary_plans": [],
        }
        self._factor_saved = False

    def enabled(self) -> bool:
        if not self.cfg.get("enabled", False):
            return False
        if not self.base_url or "example.invalid" in self.base_url:
            return False
        if not self.model or self.model == "your-model-name":
            return False
        return True

    def prompt_parts(self, task: str) -> prompt_settings.PromptParts:
        return prompt_settings.compose(self.config, task)

    def prompt_version(self, task: str) -> str:
        try:
            return self.prompt_parts(task).version
        except (OSError, ValueError):
            defaults = {
                "classify": "classify-v8",
                "split": "split-v1",
                "split_action": "split-action-v2",
                "split_chain": "split-chain-v1",
                "daily": "daily-v7",
                "weekly": "weekly-v8",
                "annotate": "annotate-v1",
                "draft": "draft-v1",
            }
            return str(self.cfg.get(f"{task}_prompt_version") or defaults.get(task, f"{task}-v1"))

    def system_tokens(self, task: str) -> int:
        """そのタスクの system プロンプトが使うトークン数の概算。"""
        try:
            system = self.prompt_parts(task).system
        except (OSError, ValueError):
            return 0
        return int(estimate_tokens(system) * self.token_factor) + 8

    def fallback(self, reason: str) -> None:
        if reason and reason not in self.fallback_reasons:
            self.fallback_reasons.append(reason)

    def _diagnostic(self, bucket: str, entry: dict[str, Any], *, limit: int = 16) -> None:
        """本文を含めない数値・理由コードだけの診断を直近 limit 件だけ残す。"""
        items = self.diagnostics.setdefault(bucket, [])
        items.append(entry)
        if len(items) > limit:
            del items[: len(items) - limit]

    def note_summary_plan(
        self,
        task: str,
        *,
        plan_index: int,
        plan_count: int,
        thread_count: int,
        case_count: int,
        day_count: int,
        excerpt_chars: int,
        day_mode: Any,
        days_keep: int | None,
        has_schedule: bool,
        estimate: int,
        target: int,
        budget: int | None,
        max_tokens: int,
        ok: bool,
        error: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
    ) -> None:
        mode = day_mode if isinstance(day_mode, list) else list(day_mode) if isinstance(day_mode, tuple) else None
        self._diagnostic(
            "summary_plans",
            {
                "task": task,
                "plan_index": int(plan_index),
                "plan_count": int(plan_count),
                "thread_count": int(thread_count),
                "case_count": int(case_count),
                "day_count": int(day_count),
                "excerpt_chars": int(excerpt_chars),
                "day_mode": mode,
                "days_keep": days_keep,
                "has_schedule": bool(has_schedule),
                "estimate": int(estimate),
                "target": int(target),
                "budget": budget,
                "max_tokens": int(max_tokens),
                "input_cap": self.input_token_cap(task),
                "context_window": self.context_window or None,
                "margin": self.margin,
                "ok": bool(ok),
                "error": error,
                "prompt_tokens": int(prompt_tokens),
                "completion_tokens": int(completion_tokens),
            },
        )

    def _note_rejection(
        self,
        task: str,
        reason: str,
        *,
        prompt_tokens: int,
        max_tokens: int,
        input_cap: int | None,
    ) -> None:
        self._diagnostic(
            "rejections",
            {
                "task": task,
                "reason": reason,
                "prompt_est": int(prompt_tokens),
                "input_cap": input_cap,
                "context_window": self.context_window or None,
                "margin": self.margin,
                "max_tokens": int(max_tokens),
                "token_factor": round(self.token_factor, 3),
            },
        )

    def _task(self, task: str) -> dict[str, int]:
        return self.tasks.setdefault(
            task,
            {
                "logical_calls": 0,
                "attempts": 0,
                "cache_hits": 0,
                "success": 0,
                "failure": 0,
                "truncated_retries": 0,
            },
        )

    def _task_success(self, task: str) -> None:
        self._task(task)["success"] += 1

    def _task_failure(self, task: str) -> None:
        self._task(task)["failure"] += 1

    def _estimate_prompt(self, messages: list[dict[str, Any]]) -> int:
        return max(1, int(estimate_messages_tokens(messages) * self.token_factor))

    def prompt_budget(self, max_tokens: int) -> int | None:
        """この出力上限のとき、入力に使えるトークン数。窓が不明なら None。"""
        if self.context_window <= 0:
            return None
        return max(256, self.context_window - self.margin - int(max_tokens))

    def input_token_cap(self, task: str) -> int | None:
        """そのタスクで1リクエストに含める system + 入力の上限。0 は無効。"""
        key = f"max_input_tokens_{task}"
        raw = self.cfg.get(key, DEFAULT_INPUT_CAPS.get(task, 0))
        try:
            value = int(raw)
        except (TypeError, ValueError):
            value = DEFAULT_INPUT_CAPS.get(task, 0)
        return value if value > 0 else None

    def payload_budget(self, task: str, max_tokens: int, *, reserve: int = 64) -> int | None:
        """system と応答拡張の余白を除いた、入力 JSON に使えるトークン数。

        設定の入力上限と、モデルのコンテキスト窓の両方を満たす小さい方を返す。
        どちらも無いときは None。
        """
        system = self.system_tokens(task) + max(0, int(reserve))
        limits: list[int] = []
        cap = self.input_token_cap(task)
        if cap is not None:
            limits.append(cap - system)
        window = self.prompt_budget(max_tokens)
        if window is not None:
            limits.append(window - system)
        if not limits:
            return None
        return max(64, min(limits))

    def estimate_json(self, value: Any) -> int:
        return max(1, int(estimate_json_tokens(value) * self.token_factor))

    def _calibrate_prompt(self, estimated: int, actual: int) -> None:
        if estimated < 64 or actual < 32:
            return
        ratio = actual / estimated
        if 0.5 <= ratio <= 3.0:
            self.token_factor = max(0.5, min(3.0, self.token_factor * 0.7 + ratio * 0.3))
            if not self._factor_saved:
                # 見積り補正は実行をまたいで効かせる。保存できなくても処理は続ける。
                self._factor_saved = True
                try:
                    remember_token_factor(self.config, self.token_factor)
                except Exception:  # noqa: BLE001 - 計測の保存で止めない
                    pass

    def _record_usage(self, usage: Any) -> None:
        if not isinstance(usage, dict):
            return
        for src, dst in (
            ("prompt_tokens", "prompt_tokens"),
            ("completion_tokens", "completion_tokens"),
            ("total_tokens", "total_tokens"),
            ("input_tokens", "prompt_tokens"),
            ("output_tokens", "completion_tokens"),
        ):
            try:
                self.usage[dst] += int(usage.get(src) or 0)
            except (TypeError, ValueError):
                pass

    def _post(self, payload: dict[str, Any]) -> tuple[dict[str, Any], str]:
        url = self.base_url + str(self.cfg.get("chat_path") or "/chat/completions")
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        key = _api_key(self.config)
        if key:
            headers["Authorization"] = f"Bearer {key}"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        def number(name: str, default: float) -> float:
            try:
                return max(0.0, float(self.cfg.get(name, default)))
            except (TypeError, ValueError):
                return default

        retry = max(0, int(self.cfg.get("retry") or 0))
        backoff_base = number("retry_backoff_seconds", 1.0)
        backoff_jitter = number("retry_jitter_seconds", 0.5)
        max_wait = number("retry_after_max_seconds", 60.0)
        overload_pause = number("overload_pause_seconds", 30.0)
        last: Exception | None = None
        for attempt in range(retry + 1):
            # 直前に 429 や 5xx があったときは、プロセス全体で待ってから送る。
            if not llm_gate.wait(max_wait):
                last = RuntimeError("cooldown")
                break
            try:
                request = urllib.request.Request(url, data=body, headers=headers, method="POST")
                with llm_gate.slot():
                    with urllib.request.urlopen(request, timeout=self.timeout) as response:
                        text = response.read().decode("utf-8", errors="replace")
                value = json.loads(text) if text else {}
                return value if isinstance(value, dict) else {}, text
            except urllib.error.HTTPError as exc:
                detail = ""
                try:
                    detail = exc.read().decode("utf-8", errors="replace")[:600]
                except Exception:  # noqa: BLE001
                    pass
                last = LLMHTTPError(exc.code, detail)
                if exc.code < 500 and exc.code != 429:
                    break
                headers_obj = getattr(exc, "headers", None)
                retry_after = llm_gate.parse_retry_after(
                    headers_obj.get("Retry-After") if headers_obj is not None else None
                )
                delay = retry_after
                if delay is None:
                    delay = llm_gate.backoff_delay(
                        attempt,
                        base=backoff_base,
                        jitter=backoff_jitter,
                        max_seconds=max_wait,
                    )
                delay = min(max_wait, max(0.0, float(delay)))
                if attempt < retry:
                    llm_gate.pause(delay, reason=f"http_{exc.code}")
                    continue
                llm_gate.pause(min(overload_pause, max_wait), reason=f"http_{exc.code}")
                break
            except Exception as exc:  # noqa: BLE001 - 呼び出し側で分類する
                last = exc
                if attempt < retry:
                    time.sleep(
                        llm_gate.backoff_delay(
                            attempt,
                            base=backoff_base,
                            jitter=backoff_jitter,
                            max_seconds=max_wait,
                        )
                    )
                    continue
                break
        if isinstance(last, LLMHTTPError):
            raise last
        if isinstance(last, (TimeoutError, socket.timeout)) or "timed out" in str(last).lower():
            raise RuntimeError("timeout")
        raise RuntimeError(str(last) if isinstance(last, RuntimeError) else (type(last).__name__ if last else "request_failed"))

    def _payload(self, system: str, input_value: Any, max_tokens: int) -> dict[str, Any]:
        system_text = system
        if self.cfg.get("no_think", False) and "/no_think" not in system_text:
            system_text = system_text.rstrip() + "\n/no_think"
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_text},
                {
                    "role": "user",
                    "content": json.dumps(input_value, ensure_ascii=False, separators=(",", ":")),
                },
            ],
            "temperature": float(self.cfg.get("temperature") or 0.1),
            "max_tokens": max_tokens,
        }
        reasoning = str(self.cfg.get("reasoning_effort") or "")
        if reasoning and reasoning != "none":
            payload["reasoning_effort"] = reasoning
        if self.cfg.get("json_mode", False):
            payload["response_format"] = {"type": "json_object"}
        extra = self.cfg.get("chat_template_kwargs")
        if isinstance(extra, dict) and extra:
            payload["chat_template_kwargs"] = extra
        return payload

    def _thinking_off_payload(
        self, payload: dict[str, Any], mode: int, prompt_tokens: int, effective: int
    ) -> tuple[dict[str, Any], int]:
        """reasoning だけが返ったときの再試行用。thinking を切る指定を足す。"""
        value = copy.deepcopy(payload)
        messages = value.get("messages")
        if isinstance(messages, list) and messages and isinstance(messages[0], dict):
            system = str(messages[0].get("content") or "")
            if "/no_think" not in system:
                messages[0]["content"] = system + "\n/no_think"
        if mode == 0:
            value["chat_template_kwargs"] = {"enable_thinking": False}
        else:
            # vLLM は reasoning_effort=none を enable_thinking=false に対応させる。
            value.pop("chat_template_kwargs", None)
            value["reasoning_effort"] = "none"
        try:
            bigger = clamp_max_tokens(
                self.context_window, prompt_tokens, max(effective * 2, 4096), self.margin
            )
        except ContextOverflow:
            bigger = effective
        if bigger > effective:
            value["max_tokens"] = bigger
        else:
            bigger = effective
        return value, bigger

    def _continuation_payload(
        self, payload: dict[str, Any], reasoning: str, prompt_tokens: int
    ) -> tuple[dict[str, Any], int] | None:
        """thinking だけで終わったとき、その分析を assistant に入れて回答だけ求める。"""
        if not reasoning.strip():
            return None
        value = copy.deepcopy(payload)
        messages = value.get("messages")
        if not isinstance(messages, list):
            return None
        budget = 1024
        if self.context_window > 0:
            room = self.context_window - prompt_tokens - self.margin - 512
            budget = max(128, min(1536, room))
        text, _ = fit_text(reasoning, budget)
        if not text.strip():
            return None
        messages.append({"role": "assistant", "content": text})
        messages.append(
            {
                "role": "user",
                "content": self.aux_continue,
            }
        )
        value["chat_template_kwargs"] = {"enable_thinking": False}
        value["reasoning_effort"] = "none"
        try:
            cap = clamp_max_tokens(
                self.context_window,
                prompt_tokens + estimate_tokens(text),
                2048,
                self.margin,
            )
        except ContextOverflow:
            cap = 1024
        value["max_tokens"] = max(512, min(2048, cap))
        return value, value["max_tokens"]

    def chat_json(self, task: str, input_value: Any, *, max_tokens: int = 1200) -> LLMCall:
        started = time.perf_counter()
        if not self.enabled():
            return LLMCall(False, error="disabled")
        self.logical_calls += 1
        task_stats = self._task(task)
        task_stats["logical_calls"] += 1
        if self.overloaded:
            self.failures += 1
            self._task_failure(task)
            self.fallback("overloaded")
            return LLMCall(False, error="overloaded")
        try:
            parts = self.prompt_parts(task)
            version = parts.version
            system = parts.system
            if not system.strip():
                raise FileNotFoundError("prompt empty")
        except (FileNotFoundError, OSError, ValueError):
            self.failures += 1
            self._task_failure(task)
            self.fallback("prompt_missing")
            return LLMCall(False, error="prompt_missing")

        messages = [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": json.dumps(input_value, ensure_ascii=False, separators=(",", ":")),
            },
        ]
        prompt_tokens = self._estimate_prompt(messages)
        input_cap = self.input_token_cap(task)
        if input_cap is not None and prompt_tokens > input_cap:
            self._note_rejection(
                task, "input_cap", prompt_tokens=prompt_tokens, max_tokens=max_tokens, input_cap=input_cap
            )
            self.failures += 1
            self._task_failure(task)
            self.fallback("prompt_too_long")
            return LLMCall(False, error="prompt_too_long", latency_ms=int((time.perf_counter() - started) * 1000))
        try:
            effective = clamp_max_tokens(self.context_window, prompt_tokens, max_tokens, self.margin)
        except ContextOverflow:
            self._note_rejection(
                task, "context_overflow", prompt_tokens=prompt_tokens, max_tokens=max_tokens, input_cap=input_cap
            )
            self.failures += 1
            self._task_failure(task)
            self.fallback("prompt_too_long")
            return LLMCall(False, error="prompt_too_long", latency_ms=int((time.perf_counter() - started) * 1000))

        payload = self._payload(system, input_value, effective)
        if (task in {"ticket_delta", "ticket_comment"} and self.cfg.get("no_think") is True
                and self.cfg.get("reasoning_effort") == "none"):
            payload["reasoning_effort"] = "none"
        self.prompt_estimate_max = max(self.prompt_estimate_max, prompt_tokens)
        self.max_tokens_sent = effective
        cache_key = hashlib.sha256(
            json.dumps(
                {
                    "model": self.model,
                    "version": version,
                    "prompt": hashlib.sha1(system.encode("utf-8")).hexdigest(),
                    "aux": hashlib.sha1(self.aux_continue.encode("utf-8")).hexdigest(),
                    "payload": payload,
                },
                ensure_ascii=False,
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()
        ephemeral = task in {"ticket_offer", "ticket_compare", "ticket_comment", "ticket_delta"}
        cached = None if ephemeral else self.cache.get(cache_key)
        split_task = task in {"split_chain", "split_action"}
        if cached is not None and (not split_task or _cacheable_split(task, input_value, cached)):
            self.calls += 1
            self.successes += 1
            self.cache_hits += 1
            task_stats["attempts"] += 1
            task_stats["cache_hits"] += 1
            task_stats["success"] += 1
            return LLMCall(True, data=cached, cached=True, latency_ms=0)

        attempts = 0
        thinking_retries = 0
        continuation_tried = False
        while True:
            self.calls += 1
            task_stats["attempts"] += 1
            try:
                response, raw = self._post(payload)
            except LLMHTTPError as exc:
                if exc.code == 429 or exc.code >= 500:
                    self.overloaded = True
                if 0 < thinking_retries < 2:
                    payload, effective = self._thinking_off_payload(
                        payload, thinking_retries, prompt_tokens, effective
                    )
                    thinking_retries += 1
                    continue
                self.failures += 1
                self._task_failure(task)
                reason = "prompt_too_long" if _is_overflow(exc.detail) else str(exc)
                self.fallback(reason)
                self.latency_ms += int((time.perf_counter() - started) * 1000)
                return LLMCall(False, error=reason, latency_ms=int((time.perf_counter() - started) * 1000))
            except Exception as exc:  # noqa: BLE001 - 失敗を状態へ変換する
                if 0 < thinking_retries < 2:
                    payload, effective = self._thinking_off_payload(
                        payload, thinking_retries, prompt_tokens, effective
                    )
                    thinking_retries += 1
                    continue
                self.failures += 1
                self._task_failure(task)
                reason = str(exc)
                self.fallback(reason)
                self.latency_ms += int((time.perf_counter() - started) * 1000)
                return LLMCall(False, error=reason, latency_ms=int((time.perf_counter() - started) * 1000))

            usage = response.get("usage") if isinstance(response.get("usage"), dict) else {}
            self._record_usage(usage)
            try:
                actual_prompt = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
            except (TypeError, ValueError):
                actual_prompt = 0
            self._calibrate_prompt(prompt_tokens, actual_prompt)

            choices = response.get("choices") or []
            choice = choices[0] if isinstance(choices, list) and choices else {}
            message = choice.get("message") if isinstance(choice, dict) else {}
            if not isinstance(message, dict):
                message = {}
            content = _message_text(message.get("content"))
            reasoning = _reasoning_text(message)
            finish = str(choice.get("finish_reason") or "") if isinstance(choice, dict) else ""
            self.finish_reasons[finish or "unknown"] = self.finish_reasons.get(finish or "unknown", 0) + 1

            if not content.strip() and reasoning.strip():
                if thinking_retries < 2:
                    payload, effective = self._thinking_off_payload(
                        payload, thinking_retries, prompt_tokens, effective
                    )
                    thinking_retries += 1
                    continue
                if not continuation_tried:
                    continuation = self._continuation_payload(payload, reasoning, prompt_tokens)
                    if continuation is not None:
                        payload, effective = continuation
                        continuation_tried = True
                        self.continuations += 1
                        continue
                self.failures += 1
                self._task_failure(task)
                self.reasoning_only += 1
                self.fallback("reasoning_only")
                self.latency_ms += int((time.perf_counter() - started) * 1000)
                return LLMCall(
                    False,
                    error="reasoning_only",
                    finish_reason=finish,
                    content_chars=0,
                    reasoning_chars=len(reasoning),
                    raw=raw[:2000],
                    latency_ms=int((time.perf_counter() - started) * 1000),
                )

            try:
                expected = set(prompt_settings.required_keys(task, version))
                data = extract_json(content, expected)
            except Exception:  # noqa: BLE001
                data = None

            if data is not None:
                self.successes += 1
                task_stats["success"] += 1
                latency = int((time.perf_counter() - started) * 1000)
                self.latency_ms += latency
                truncated = finish == "length"
                if truncated:
                    self.truncated += 1
                # 分割では思考を切って得た回答も元の入力で引けるようにする。
                # 思考文を会話に足した応答は元の入力だけでは再現できない。
                cacheable = not thinking_retries
                if split_task:
                    cacheable = not continuation_tried and not truncated and _cacheable_split(task, input_value, data)
                if cacheable and not ephemeral:
                    self.cache.put(cache_key, data)
                return LLMCall(
                    True,
                    data=data,
                    latency_ms=latency,
                    usage=usage,
                    finish_reason=finish,
                    content_chars=len(content),
                    reasoning_chars=len(reasoning),
                    truncated=truncated,
                    effective_max_tokens=effective,
                )

            if finish == "length" and attempts < 1:
                try:
                    bigger = clamp_max_tokens(
                        self.context_window, prompt_tokens, max(1, effective * 2), self.margin
                    )
                except ContextOverflow:
                    bigger = effective
                if bigger > effective:
                    payload["max_tokens"] = bigger
                    effective = bigger
                    attempts += 1
                    self.truncated_retries += 1
                    task_stats["truncated_retries"] += 1
                    continue

            self.failures += 1
            self._task_failure(task)
            if finish == "length":
                self.truncated += 1
                reason = "truncated"
            else:
                reason = "invalid_json"
            self.fallback(reason)
            self.latency_ms += int((time.perf_counter() - started) * 1000)
            return LLMCall(
                False,
                error=reason,
                finish_reason=finish,
                content_chars=len(content),
                reasoning_chars=len(reasoning),
                raw=raw[:2000],
                latency_ms=int((time.perf_counter() - started) * 1000),
                effective_max_tokens=effective,
            )

    def stats(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled(),
            "model": self.model or None,
            "temperature": float(self.cfg.get("temperature") or 0.1),
            "seed": self.cfg.get("seed"),
            "calls": self.calls,
            "logical_calls": self.logical_calls,
            "attempts": self.calls,
            "tasks": {key: dict(value) for key, value in self.tasks.items()},
            "success": self.successes,
            "failure": self.failures,
            "cache_hits": self.cache_hits,
            "latency_ms": self.latency_ms,
            "tokens": dict(self.usage),
            "fallback_reasons": list(self.fallback_reasons),
            "classified": self.classified,
            "agreement": self.agreement,
            "agreement_rate": round(self.agreement / self.classified, 3) if self.classified else None,
            "confidence_avg": round(self.confidence_total / self.classified, 3) if self.classified else None,
            "context_window": self.context_window or None,
            "token_factor": round(self.token_factor, 3),
            "max_tokens_sent": self.max_tokens_sent or None,
            "prompt_tokens_est_max": self.prompt_estimate_max or None,
            "finish_reasons": dict(self.finish_reasons),
            "truncated": self.truncated,
            "truncated_retries": self.truncated_retries,
            "reasoning_only": self.reasoning_only,
            "continuations": self.continuations,
            "diagnostics": copy.deepcopy(self.diagnostics),
        }
