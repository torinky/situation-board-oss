"""OpenAI 互換 API の最小クライアント。

v0.1 では環境確認（/v1/models と /v1/embeddings）に使う。
要約の差し替えは、接続できたときに同じ関数へ足す。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass
class AIStatus:
    status: str
    detail: str | None = None
    models: list[str] | None = None
    embed_model: str | None = None
    embed_error: str | None = None
    latency_ms: int | None = None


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


def _api_key(config: dict[str, Any]) -> str:
    cfg = _ai_config(config)
    direct = str(cfg.get("api_key") or "").strip()
    if direct:
        return direct
    names = []
    configured = str(cfg.get("api_key_env") or "").strip()
    if configured:
        names.append(configured)
    names.extend(("LAN_LLM_API_KEY", "SITUATIONBOARD_AI_API_KEY"))
    return _env_first(tuple(dict.fromkeys(names)))


def _request(
    config: dict[str, Any],
    path: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 4.0,
    *,
    base_url: str | None = None,
    key: str | None = None,
) -> Any:
    base = (base_url if base_url is not None else _base_url(config)).rstrip("/")
    if not base:
        raise ValueError("base_url がない")
    url = base + path if path.startswith("/") else base + "/" + path
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    token = key if key is not None else _api_key(config)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read().decode("utf-8", errors="replace")
    return json.loads(body) if body else {}


def _embed_base_url(config: dict[str, Any]) -> str:
    cfg = _ai_config(config)
    raw = str(cfg.get("embed_base_url") or cfg.get("base_url") or "").strip()
    if not raw or "example.invalid" in raw:
        raw = _env_first(("LAN_LLM_BASE_URL",))
    return raw.rstrip("/")


def _embed_path(config: dict[str, Any]) -> str:
    cfg = _ai_config(config)
    return str(cfg.get("embed_path") or "/embeddings")


def _embed_key(config: dict[str, Any]) -> str:
    cfg = _ai_config(config)
    direct = str(cfg.get("embed_api_key") or cfg.get("api_key") or "").strip()
    if direct:
        return direct
    configured = str(cfg.get("embed_api_key_env") or cfg.get("api_key_env") or "").strip()
    names = ([configured] if configured else []) + ["LAN_LLM_API_KEY", "SITUATIONBOARD_AI_API_KEY"]
    return _env_first(tuple(dict.fromkeys(names)))


def _embed_candidates(cfg: dict[str, Any], models: list[str]) -> list[str]:
    configured = str(cfg.get("embed_model") or "").strip()
    out: list[str] = []
    if configured and configured != "your-embedding-model":
        out.append(configured)
    for model in models:
        low = model.lower()
        if ("embed" in low or "ruri" in low or "bge" in low or "e5-" in low) and model not in out:
            out.append(model)
    if not out:
        # LM Studio が /v1/models に埋め込みモデルを出さないことがある。
        out.append("ruri-v3-310m")
    return out[:3]


def _try_embed(config: dict[str, Any], model: str) -> str | None:
    cfg = _ai_config(config)
    try:
        timeout = float(cfg.get("embed_timeout_seconds") or cfg.get("timeout_seconds") or 4.0)
    except (TypeError, ValueError):
        timeout = 4.0
    try:
        _request(
            config,
            _embed_path(config),
            {"model": model, "input": ["situation-board"]},
            timeout=min(30.0, max(1.0, timeout)),
            base_url=_embed_base_url(config),
            key=_embed_key(config),
        )
        return None
    except urllib.error.HTTPError as exc:
        return f"http {exc.code}"
    except Exception as exc:  # noqa: BLE001 - 環境確認では理由だけ返す
        return type(exc).__name__


def check(config: dict[str, Any]) -> AIStatus:
    cfg = _ai_config(config)
    if not cfg.get("enabled", False):
        return AIStatus("skip", "AI は設定で無効")
    base = _base_url(config)
    if not base or "example.invalid" in base:
        return AIStatus("skip", "AI の接続先が未設定")
    try:
        data = _request(config, "/models")
        models = [str(m.get("id")) for m in data.get("data", []) if isinstance(m, dict) and m.get("id")]
        embed_model = None
        embed_error = None
        candidates = _embed_candidates(cfg, models)
        for candidate in candidates:
            error = _try_embed(config, candidate)
            if error is None:
                embed_model = candidate
                break
            embed_error = error
        detail = f"{len(models)} models"
        if candidates and embed_model is None:
            detail += f" / embed NG: {embed_error or 'unknown'}"
        elif embed_model:
            detail += f" / embed {embed_model}"
        return AIStatus(
            "go",
            detail,
            models=models[:20],
            embed_model=embed_model,
            embed_error=embed_error,
        )
    except urllib.error.HTTPError as exc:
        return AIStatus("nogo", f"http {exc.code}")
    except Exception as exc:
        return AIStatus("nogo", type(exc).__name__)
