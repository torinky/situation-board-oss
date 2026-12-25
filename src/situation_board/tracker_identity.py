"""チケット通知の役割照合に使うユーザー名を扱う。

Redmine の通知ヘッダには担当者や更新者のユーザー名が入る。自分の
ユーザー名と照合するため、Redmine の設定があるときだけ読み取り専用の
API から現在のユーザーを取得する。取得した値や API キーはログに残さない。
"""

from __future__ import annotations

import json
import os
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

MAX_TRACKERS = 10
MAX_ACCOUNT_LENGTH = 254
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


class TrackerIdentityError(Exception):
    """取得に失敗した理由を、安全なコードだけで表す。"""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _clean_account(value: Any) -> str:
    text = str(value or "").strip()
    if not text or len(text) > MAX_ACCOUNT_LENGTH:
        return ""
    if _CONTROL_RE.search(text) or re.search(r"\s", text):
        return ""
    return text


def _account_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        cleaned = _clean_account(item)
        if cleaned and cleaned not in result:
            result.append(cleaned)
        if len(result) >= MAX_TRACKERS:
            break
    return result


def _explicit_accounts(config: dict[str, Any]) -> dict[str, list[str]]:
    identity = config.get("identity") if isinstance(config.get("identity"), dict) else {}
    raw = identity.get("tracker_accounts")
    if not isinstance(raw, dict):
        return {}
    result: dict[str, list[str]] = {}
    for source in ("redmine", "gitlab", "github"):
        values = _account_list(raw.get(source))
        if values:
            result[source] = values
    return result


def _email_candidates(config: dict[str, Any]) -> list[str]:
    """Redmine のユーザー名が未設定のとき、自分のメールから候補を作る。"""
    identity = config.get("identity") if isinstance(config.get("identity"), dict) else {}
    emails = identity.get("me_emails")
    if not isinstance(emails, list):
        return []
    result: list[str] = []
    for item in emails:
        address = str(item or "").strip().lower()
        if "@" not in address:
            continue
        local = address.split("@", 1)[0]
        cleaned = _clean_account(local)
        if cleaned and cleaned not in result:
            result.append(cleaned)
        if len(result) >= MAX_TRACKERS:
            break
    return result


def tracker_accounts(config: dict[str, Any]) -> dict[str, list[str]]:
    """通知の役割照合に使うユーザー名を返す。ワーカーへ渡す形。"""
    accounts = _explicit_accounts(config)
    if "redmine" not in accounts:
        candidates = _email_candidates(config)
        if candidates:
            accounts["redmine"] = candidates
    return accounts


def tracker_accounts_view(config: dict[str, Any]) -> dict[str, list[str]]:
    """設定画面に出す形。三つのツールのキーを必ず返す。"""
    accounts = tracker_accounts(config)
    return {
        "redmine": list(accounts.get("redmine") or []),
        "gitlab": list(accounts.get("gitlab") or []),
        "github": list(accounts.get("github") or []),
    }


def _redmine_credentials(config: dict[str, Any]) -> tuple[str, str] | None:
    sources = config.get("sources") if isinstance(config.get("sources"), dict) else {}
    redmine = sources.get("redmine") if isinstance(sources.get("redmine"), dict) else {}
    base_url = str(redmine.get("base_url") or "").strip().rstrip("/")
    if not base_url or "example.invalid" in base_url:
        return None
    parsed = urllib.parse.urlsplit(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    if parsed.query or parsed.fragment:
        return None
    direct = str(redmine.get("api_key") or "").strip()
    env_name = str(redmine.get("api_key_env") or "REDMINE_API_KEY").strip()
    api_key = direct or (os.environ.get(env_name, "").strip() if env_name else "")
    if not api_key:
        return None
    return base_url, api_key


def redmine_configured(config: dict[str, Any]) -> bool:
    return _redmine_credentials(config) is not None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """API キーを別ホストへ送らないため、リダイレクトを追わない。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


def fetch_redmine_username(config: dict[str, Any], *, timeout: float = 5.0) -> str:
    """Redmine の `/users/current.json` から自分のユーザー名を取得する。"""
    credentials = _redmine_credentials(config)
    if credentials is None:
        raise TrackerIdentityError("not_configured")
    base_url, api_key = credentials
    request = urllib.request.Request(
        base_url + "/users/current.json",
        headers={
            "X-Redmine-API-Key": api_key,
            "Accept": "application/json",
            "User-Agent": "SituationBoard",
        },
        method="GET",
    )
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect()
    )
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(65536)
    except urllib.error.HTTPError as exc:
        code = int(exc.code)
        try:
            exc.close()
        except OSError:
            pass
        if 300 <= code < 400:
            raise TrackerIdentityError("redirect") from None
        raise TrackerIdentityError("http_error") from None
    except (TimeoutError, socket.timeout) as exc:
        raise TrackerIdentityError("timeout") from exc
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (TimeoutError, socket.timeout)):
            raise TrackerIdentityError("timeout") from exc
        raise TrackerIdentityError("network_error") from exc
    except OSError as exc:
        raise TrackerIdentityError("network_error") from exc
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise TrackerIdentityError("invalid_response") from exc
    user = payload.get("user") if isinstance(payload, dict) else None
    login = _clean_account(user.get("login") if isinstance(user, dict) else "")
    if not login:
        raise TrackerIdentityError("invalid_response")
    return login


def ensure_redmine_identity(
    config: dict[str, Any], *, timeout: float = 5.0, persist: bool = True
) -> str | None:
    """Redmine の設定があれば自分のユーザー名を取得し、既定として保存する。

    すでに保存済みなら上書きしない。取得に失敗しても起動を止めない。
    """
    existing = _explicit_accounts(config)
    if existing.get("redmine"):
        return existing["redmine"][0]
    if not redmine_configured(config):
        return None
    try:
        login = fetch_redmine_username(config, timeout=timeout)
    except TrackerIdentityError:
        return None
    identity = config.get("identity")
    if not isinstance(identity, dict):
        identity = {}
        config["identity"] = identity
    raw = identity.get("tracker_accounts")
    accounts = dict(raw) if isinstance(raw, dict) else {}
    accounts["redmine"] = [login]
    accounts.setdefault("gitlab", [])
    accounts.setdefault("github", [])
    identity["tracker_accounts"] = accounts
    if persist:
        try:
            from . import settings

            settings.write_user_config(
                settings.user_config_path(config),
                {"identity": {"tracker_accounts": accounts}},
            )
        except (OSError, ValueError):
            pass
    return login
