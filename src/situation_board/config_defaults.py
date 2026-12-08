"""設定の既定値と、ユーザー設定に足りないキーの検出。

既定値はリリース内の `config/config.example.json` を正本にする。
導入先では `install.py` が同じ内容を `home/config-defaults.json` に置く。
設定画面にはキー名だけを返し、値は返さない。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import deep_merge


def defaults_candidates(root: Path) -> list[Path]:
    """既定値の候補を、優先する順に返す。"""
    return [
        root / "config-defaults.json",
        root / "config" / "config.example.json",
        # 導入先では、アプリのルートが home/releases/<version> になる。
        root.parent.parent / "config-defaults.json",
    ]


def defaults_path(root: Path | None = None) -> Path:
    """既定値のファイルを返す。見つからないときは FileNotFoundError。"""
    base = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    for path in defaults_candidates(base):
        if path.is_file():
            return path
    raise FileNotFoundError(f"既定の設定ファイルがありません: {base}")


def read_json(path: Path) -> dict[str, Any]:
    """JSON オブジェクトを読む。設定以外の形は ValueError。"""
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"設定はオブジェクトである必要があります: {path}")
    return value


def load_defaults(root: Path | None = None) -> dict[str, Any]:
    return read_json(defaults_path(root))


def missing_keys(defaults: dict[str, Any], user: dict[str, Any]) -> list[str]:
    """既定にあってユーザー設定に無いキーを、ドット区切りで返す。

    節ごと無いときは節の名前だけを返す。節があるときは、その中の
    足りないキーだけを返す。値は返さない。
    """
    if not isinstance(defaults, dict) or not isinstance(user, dict):
        return []
    found: list[str] = []
    for key, value in defaults.items():
        if key not in user:
            found.append(str(key))
            continue
        if isinstance(value, dict) and isinstance(user.get(key), dict):
            for child in missing_keys(value, user[key]):
                found.append(f"{key}.{child}")
    return sorted(found)


def unknown_keys(defaults: dict[str, Any], user: dict[str, Any]) -> list[str]:
    """ユーザー設定にあって既定に無いキーを、ドット区切りで返す。"""
    if not isinstance(defaults, dict) or not isinstance(user, dict):
        return []
    found: list[str] = []
    for key, value in user.items():
        if key not in defaults:
            found.append(str(key))
            continue
        if isinstance(value, dict) and isinstance(defaults.get(key), dict):
            for child in unknown_keys(defaults[key], value):
                found.append(f"{key}.{child}")
    return sorted(found)


def unknown_keys_for_config(config: dict[str, Any]) -> list[str]:
    """読み込み済みの設定から、既定に無い保存済みキーを返す。"""
    meta = config.get("_meta") if isinstance(config.get("_meta"), dict) else {}
    root = meta.get("root")
    user_path = meta.get("user_config_path")
    if not root or not user_path:
        return []
    try:
        defaults = load_defaults(Path(str(root)))
        user = read_json(Path(str(user_path)))
    except (OSError, ValueError, json.JSONDecodeError):
        return []
    return unknown_keys(defaults, user)


def missing_keys_for_config(config: dict[str, Any]) -> list[str]:
    """読み込み済みの設定から、保存済みファイルに足りないキーを返す。"""
    meta = config.get("_meta") if isinstance(config.get("_meta"), dict) else {}
    root = meta.get("root")
    user_path = meta.get("user_config_path")
    if not root or not user_path:
        return []
    try:
        defaults = load_defaults(Path(str(root)))
        user = read_json(Path(str(user_path)))
    except (OSError, ValueError, json.JSONDecodeError):
        return []
    return missing_keys(defaults, user)


__all__ = [
    "deep_merge",
    "defaults_candidates",
    "defaults_path",
    "load_defaults",
    "missing_keys",
    "missing_keys_for_config",
    "read_json",
    "unknown_keys",
    "unknown_keys_for_config",
]
