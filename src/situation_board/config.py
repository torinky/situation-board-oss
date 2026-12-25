"""設定の読み込み。

優先順位は、既定の config/config.example.json、site/config.json、
環境変数 SITUATIONBOARD_CONFIG で指定したファイルの順で重ねる。
会社固有の値は site に置き、リポジトリには入れない。
"""

from __future__ import annotations

import copy
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from .categories import normalize_categories


# 予定と工数の既定。設定ファイルに無いときのフォールバックに使う。
DEFAULT_COUNT_TENTATIVE = False
DEFAULT_DEFAULT_EFFORT_MODEL = "review"


def repo_root() -> Path:
    """リポジトリのルート。配布時はパッケージの2つ上をアプリのルートとみなす。"""
    return Path(__file__).resolve().parents[2]


def is_windows() -> bool:
    return os.name == "nt"


def _expand_string(value: str) -> str:
    text = value
    # ${env:NAME} 形式
    text = re.sub(
        r"\$\{env:([A-Za-z_][A-Za-z0-9_]*)\}",
        lambda m: os.environ.get(m.group(1), ""),
        text,
    )
    # %NAME% 形式（Windows の環境変数）
    text = re.sub(
        r"%([A-Za-z_][A-Za-z0-9_]*)%",
        lambda m: os.environ.get(m.group(1), ""),
        text,
    )
    if text.startswith("~"):
        text = str(Path(text).expanduser())
    return text


def expand(value: Any) -> Any:
    if isinstance(value, str):
        return _expand_string(value)
    if isinstance(value, list):
        return [expand(v) for v in value]
    if isinstance(value, dict):
        return {k: expand(v) for k, v in value.items()}
    return value


def _is_placeholder(value: Any) -> bool:
    text = str(value or "").strip()
    return not text or "example.invalid" in text or text == "your-model-name"


def _fill_from_env(mapping: dict[str, Any], key: str, env_name: str) -> None:
    """Fill a connection setting only when config has no real value."""
    value = os.environ.get(env_name, "").strip()
    if value and _is_placeholder(mapping.get(key)):
        mapping[key] = value


def apply_client_setup_env(config: dict[str, Any]) -> dict[str, Any]:
    """Use client-setup's environment variables as fallbacks.

    Config values win.  API keys are read from env, never copied into
    site/config.json.
    """
    sources = config.get("sources")
    if isinstance(sources, dict):
        for name, url_env, key_env in (
            ("redmine", "REDMINE_URL", "REDMINE_API_KEY"),
            ("gitlab", "GITLAB_API_URL", "GITLAB_TOKEN"),
            ("external_app", "EXTERNAL_APP_URL", "EXTERNAL_APP_TOKEN"),
        ):
            current = sources.get(name)
            if not isinstance(current, dict):
                if not (os.environ.get(url_env) or os.environ.get(key_env)):
                    continue
                current = {}
                sources[name] = current
            _fill_from_env(current, "base_url", url_env)
            current.setdefault("api_key_env", key_env)

    ai_cfg = config.get("ai")
    if isinstance(ai_cfg, dict):
        _fill_from_env(ai_cfg, "base_url", "LAN_LLM_BASE_URL")
        _fill_from_env(ai_cfg, "model", "LAN_LLM_MODEL")
        if not str(ai_cfg.get("api_key") or "").strip():
            current_env = str(ai_cfg.get("api_key_env") or "").strip()
            if current_env in {"", "SITUATIONBOARD_AI_API_KEY"} and os.environ.get(
                "LAN_LLM_API_KEY"
            ) and not os.environ.get("SITUATIONBOARD_AI_API_KEY"):
                ai_cfg["api_key_env"] = "LAN_LLM_API_KEY"
            elif not current_env:
                ai_cfg["api_key_env"] = "SITUATIONBOARD_AI_API_KEY"
    return config


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"設定はオブジェクトである必要があります: {path}")
    return data


def deep_merge(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for key, value in extra.items():
        if (
            key in out
            and isinstance(out[key], dict)
            and isinstance(value, dict)
        ):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


LEGACY_IDENTITY_DOMAIN_KEYS = {
    "internal": ("internal_domains", "internal_domain"),
    "customer": ("customer_domains",),
    "partner": ("partner_domains",),
}


def migrate_legacy_identity(config: dict[str, Any]) -> dict[str, Any]:
    """旧形式の相手分類ドメインを、値が空のときだけ *_values へ移す。"""
    identity = config.get("identity")
    if not isinstance(identity, dict):
        return config
    for group, legacy_keys in LEGACY_IDENTITY_DOMAIN_KEYS.items():
        new_key = f"{group}_values"
        current = identity.get(new_key)
        if isinstance(current, list) and any(str(value).strip() for value in current):
            continue
        for legacy in legacy_keys:
            value = identity.get(legacy)
            if isinstance(value, str):
                values = [value] if value.strip() else []
            elif isinstance(value, list):
                values = [str(item) for item in value if str(item).strip()]
            else:
                continue
            if values:
                identity[new_key] = values
                break
    return config


def _site_path(root: Path) -> Path | None:
    candidates = [
        root / "site" / "config.json",
        root.parent / "site" / "config.json",
        root / "config" / "site.json",
        Path.home() / ".config" / "situation-board" / "config.json",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def load_config(
    path: str | os.PathLike[str] | None = None,
    *,
    root: Path | None = None,
) -> dict[str, Any]:
    """設定を読み込み、環境変数を展開して返す。"""
    base_root = root or repo_root()
    default_path = base_root / "config" / "config.example.json"

    chosen = path or os.environ.get("SITUATIONBOARD_CONFIG")
    if chosen:
        chosen_path = Path(chosen)
    else:
        chosen_path = default_path

    if not chosen_path.is_file():
        raise FileNotFoundError(f"設定ファイルがありません: {chosen_path}")

    # 既定を土台にし、明示指定または site を重ねる。
    # 明示指定のファイルが完全な設定でも、欠けた既定値を補える。
    config = _read_json(default_path)
    if chosen_path.resolve() != default_path.resolve():
        config = deep_merge(config, _read_json(chosen_path))

    # 明示指定がないときだけ site/config.json を重ねる。
    if path is None and not os.environ.get("SITUATIONBOARD_CONFIG"):
        site = _site_path(base_root)
        if site is not None and site.resolve() != chosen_path.resolve():
            config = deep_merge(config, _read_json(site))

    config = migrate_legacy_identity(config)
    config = expand(config)
    config = apply_client_setup_env(config)
    workflow = config.setdefault("workflow", {})
    if not isinstance(workflow, dict):
        workflow = {}
        config["workflow"] = workflow
    workflow["categories"] = normalize_categories(workflow.get("categories"))
    explicit = bool(path or os.environ.get("SITUATIONBOARD_CONFIG"))
    if explicit:
        user_path = chosen_path
    else:
        site = _site_path(base_root)
        user_path = site if site is not None else base_root / "site" / "config.json"
    config.setdefault("_meta", {})
    config["_meta"]["config_path"] = str(chosen_path)
    config["_meta"]["user_config_path"] = str(user_path)
    config["_meta"]["explicit_config"] = explicit
    config["_meta"]["root"] = str(base_root)
    config["_meta"]["windows"] = is_windows()
    return config


def app_data_dir(config: dict[str, Any]) -> Path:
    """実行時のデータ置き場。会社の共有フォルダには置かない。"""
    app = config.get("app", {}) if isinstance(config.get("app"), dict) else {}
    raw = app.get("data_dir")
    if raw:
        return Path(str(raw)).expanduser()
    if is_windows():
        local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local) / "SituationBoard" / "data"
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "situation-board"


def environment(config: dict[str, Any]) -> dict[str, Any]:
    env = config.get("environment", {})
    return env if isinstance(env, dict) else {}


def source_config(config: dict[str, Any], name: str) -> dict[str, Any]:
    sources = config.get("sources", {})
    if not isinstance(sources, dict):
        return {}
    value = sources.get(name, {})
    return value if isinstance(value, dict) else {}


def outlook_worker_command() -> list[str]:
    """共有の組み込み Python でも、起動中の版と同じワーカーを使う。"""
    script = Path(__file__).resolve().with_name("outlook_worker.py")
    return [sys.executable, "-X", "utf8", str(script)]


def display_python() -> str:
    return sys.executable
