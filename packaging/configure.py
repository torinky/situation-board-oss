#!/usr/bin/env python3
"""SituationBoard の対話式 初期設定。

設定ファイルを手で編集しなくても、Outlook と AI の接続先を決められる。
わからない項目は Enter で既定値を使い、あとから `configure.cmd` でやり直せる。
このスクリプトはネットワークへ接続しない。接続確認は起動後の `AI調整` で行う。
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any


def _input(prompt: str) -> str:
    try:
        return input(prompt)
    except EOFError:
        return ""


def normalize_path_arg(value: str) -> str:
    """cmd から渡されたパスの前後の引用符を落とす。"""
    return value.strip().strip('"')


def ask_text(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    value = _input(f"{prompt}{suffix}: ").strip()
    return value or default


def ask_secret(prompt: str, current: str = "") -> str:
    """API キーを画面に出さずに読む。空 Enter は現状維持、- は削除。"""
    label = "設定済み。Enter で維持" if current else "未設定"
    try:
        value = getpass.getpass(f"{prompt} [{label}]: ")
    except (EOFError, KeyboardInterrupt):
        return current
    if value == "":
        return current
    if value.strip() in {"-", "なし", "空"}:
        return ""
    return value.strip()


def ask_yes(prompt: str, default: bool = True) -> bool:
    mark = "Y/n" if default else "y/N"
    value = _input(f"{prompt} [{mark}]: ").strip().lower()
    if not value:
        return default
    return value in {"y", "yes", "はい", "1", "true"}


_SPLIT_RE = re.compile(r"[;,\n\r、，；]+")
_EMAIL_RE = re.compile(r"[\w.!#$%&'*+/=?^`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_CLEAR_VALUES = {"-", "なし", "空"}

# 工数モデルのプリセット。id は設定ファイルと分類の出力で共通に使う。
PRESET_EFFORT_MODELS = [
    {"id": "reply", "label": "返信だけ", "minutes": 15},
    {"id": "review", "label": "確認・判断", "minutes": 30},
    {"id": "consult", "label": "相談・調整", "minutes": 60},
    {"id": "admin", "label": "管理作業・調査", "minutes": 90},
]


def _is_clear(raw: str) -> bool:
    return raw.strip() in _CLEAR_VALUES


def _split_items(raw: str) -> list[str]:
    return [part.strip() for part in _SPLIT_RE.split(raw) if part.strip()]


def _split_address_items(raw: str) -> list[str]:
    """Outlook の宛先を、表示名のカンマや引用符で壊さずに分ける。"""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    quoted = False
    for char in str(raw or ""):
        if char == '"':
            quoted = not quoted
        elif char == "<" and not quoted:
            depth += 1
        elif char == ">" and not quoted and depth:
            depth -= 1
        if char in ";,\n\r、，；" and depth == 0 and not quoted:
            text = "".join(buf).strip()
            if text:
                parts.append(text)
            buf = []
            continue
        buf.append(char)
    text = "".join(buf).strip()
    if text:
        parts.append(text)
    return parts


def _email_of(value: str) -> str:
    """`名前 <mailto:a@example.invalid>` からメールアドレスだけを取り出す。"""
    text = str(value or "").strip().strip('"').strip("'")
    if "<" in text and ">" in text:
        inside = text[text.rfind("<") + 1 : text.find(">", text.rfind("<"))]
        if "@" in inside:
            text = inside
    if text.lower().startswith("mailto:"):
        text = text[7:]
    match = _EMAIL_RE.search(text)
    return match.group(0).lower() if match else ""


def normalize_addresses(values: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        email = _email_of(str(value))
        if email and email not in seen:
            seen.add(email)
            out.append(email)
    return out


def ask_list(prompt: str, current: list[str]) -> list[str]:
    """カンマ・読点・セミコロン区切りの一覧。Enter は現状維持、- は空にする。"""
    default = "、".join(str(x) for x in current if str(x))
    raw = ask_text(prompt, default)
    if _is_clear(raw):
        return []
    values: list[str] = []
    seen: set[str] = set()
    for value in _split_items(raw):
        key = value.casefold()
        if key not in seen:
            seen.add(key)
            values.append(value)
    return values


def ask_addresses(prompt: str, current: list[str]) -> list[str]:
    """Outlook の複数宛先をそのまま貼り付けられるメール一覧。

    `名前 <a@example.invalid>; b@example.invalid` のような形式を受け付け、
    小文字化と重複除去をして保存する。
    """
    default = "; ".join(str(x) for x in current if str(x))
    raw = ask_text(prompt, default)
    if _is_clear(raw):
        return []
    return normalize_addresses(_split_address_items(raw))


def _domain_of(value: str) -> str:
    email = _email_of(value)
    if email:
        return email.rsplit("@", 1)[-1]
    text = str(value or "").strip().lower().lstrip("@")
    return text if "." in text and " " not in text else ""


def ask_domains(prompt: str, current: list[str]) -> list[str]:
    """ドメイン一覧。メールアドレスを貼った場合はドメインだけを取り出す。"""
    default = "; ".join(str(x) for x in current if str(x))
    raw = ask_text(prompt, default)
    if _is_clear(raw):
        return []
    values: list[str] = []
    seen: set[str] = set()
    for part in _split_address_items(raw):
        domain = _domain_of(part)
        if domain and domain not in seen:
            seen.add(domain)
            values.append(domain)
    return values


def domains_from_emails(values: list[str]) -> list[str]:
    out: list[str] = []
    for email in normalize_addresses(values):
        domain = email.rsplit("@", 1)[-1].strip()
        if domain and domain not in out and domain != "example.invalid":
            out.append(domain)
    return out


def app_src_for(home: Path | None) -> Path | None:
    if home is None:
        return None
    version = ""
    current = home / "current.txt"
    try:
        version = current.read_text(encoding="utf-8").strip()
    except OSError:
        pass
    if version:
        src = home / "releases" / version / "app" / "src"
        if src.is_dir():
            return src
    releases = home / "releases"
    if releases.is_dir():
        for child in sorted(releases.iterdir(), reverse=True):
            src = child / "app" / "src"
            if src.is_dir():
                return src
    return None


def detect_account(home: Path | None, timeout: int = 25) -> dict[str, Any]:
    """Outlook COM から自分のアカウントだけを読む。失敗したら空を返す。"""
    if os.name != "nt" or home is None:
        return {}
    src = app_src_for(home)
    if src is None:
        return {}
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    with tempfile.TemporaryDirectory(prefix="situation-board-account-") as tmp:
        out_path = Path(tmp) / "stdout.json"
        err_path = Path(tmp) / "stderr.txt"
        try:
            with out_path.open("wb") as out_file, err_path.open("wb") as err_file:
                subprocess.run(
                    [sys.executable, "-X", "utf8", str(src / "situation_board" / "outlook_worker.py")],
                    input=json.dumps({"mode": "account"}).encode("utf-8"),
                    stdout=out_file,
                    stderr=err_file,
                    timeout=timeout,
                    check=False,
                    env=env,
                )
            result = json.loads(out_path.read_text(encoding="utf-8", errors="replace") or "{}")
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
            return {}
    if not isinstance(result, dict) or not result.get("ok"):
        return {}
    return {
        "emails": normalize_addresses([str(x) for x in result.get("emails", [])]),
        "names": [str(x) for x in result.get("names", []) if str(x).strip()],
    }


def valid_url(value: str) -> bool:
    return value.startswith(("http://", "https://")) and " " not in value


def _read_config(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"設定を読めません: {path} ({type(exc).__name__})")
    if not isinstance(value, dict):
        raise SystemExit(f"設定の形式が不正です: {path}")
    return value


def _deep_merge(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in extra.items():
        if key in out and isinstance(out[key], dict) and isinstance(value, dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def app_release_src(home: Path) -> Path | None:
    """導入先で動いている版の app/src を返す。

    配布物は releases/<版>/app/src に置く。current.txt が古いときは
    新しい版の app/src を使う。退避の前に import 元を決めるために使う。
    """
    return app_src_for(home)


def defaults_path_for(home: Path) -> Path | None:
    """既定値のファイルを返す。導入先、現行リリース、開発木の順に見る。"""
    candidates = [home / "config-defaults.json"]
    src = app_release_src(home)
    if src is not None:
        candidates.append(src.parent / "config" / "config.example.json")
    candidates.append(Path(__file__).resolve().parents[1] / "config" / "config.example.json")
    for path in candidates:
        if path.is_file():
            return path
    return None


def load_config(path: Path, home: Path | None = None) -> dict[str, Any]:
    """保存済み設定に、既定値を下敷きにして返す。

    古い設定に新しいキーが無くても、configure の質問と保存が
    既定値を使えるようにする。利用者が保存した未知のキーは残す。
    """
    user = _read_config(path)
    defaults = defaults_path_for(home) if home is not None else None
    if defaults is None:
        return user
    return _deep_merge(_read_config(defaults), user)


def write_config(path: Path, data: dict[str, Any], *, backup: bool = True) -> Path | None:
    backup_path = None
    if backup and path.is_file():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_path = path.with_name(f"{path.name}.bak-{stamp}")
        shutil.copy2(path, backup_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    tmp.replace(path)
    return backup_path


USER_ENV_MARKER = "user-env-written.json"


def _expand_setting(value: Any) -> str:
    """Expand %LOCALAPPDATA% and ${env:...} before writing to HKCU."""
    text = os.path.expandvars(str(value or "").strip())
    text = re.sub(
        r"\$\{env:([A-Za-z_][A-Za-z0-9_]*)\}",
        lambda m: os.environ.get(m.group(1), ""),
        text,
    )
    return text.strip()


def read_user_env(name: str) -> str | None:
    """Read one HKCU user environment variable. Missing is None, empty is ''."""
    if os.name != "nt":
        return None
    try:
        import winreg
    except ImportError:
        return None
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ
        ) as key:
            value, _ = winreg.QueryValueEx(key, name)
            return str(value)
    except FileNotFoundError:
        return None
    except OSError:
        return None


def write_user_env(name: str, value: str) -> bool:
    """Write one HKCU user environment variable. Never called for an existing name."""
    if os.name != "nt" or not name or not value:
        return False
    try:
        import winreg
    except ImportError:
        return False
    try:
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        return True
    except OSError:
        return False


def delete_user_env(name: str) -> bool:
    if os.name != "nt" or not name:
        return False
    try:
        import winreg
    except ImportError:
        return False
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.DeleteValue(key, name)
        return True
    except FileNotFoundError:
        return True
    except OSError:
        return False


def broadcast_environment_change() -> None:
    """Tell Explorer that HKCU Environment changed, best effort."""
    if os.name != "nt":
        return
    try:
        import ctypes

        result = ctypes.c_ulong()
        ctypes.windll.user32.SendMessageTimeoutW(
            0xFFFF,
            0x001A,
            0,
            ctypes.c_wchar_p("Environment"),
            0x0002,
            5000,
            ctypes.byref(result),
        )
    except Exception:  # noqa: BLE001 - Windows API differences must not stop setup
        pass


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _marker_path(home: Path) -> Path:
    return home / USER_ENV_MARKER


def _load_marker(home: Path) -> dict[str, Any]:
    try:
        data = json.loads(_marker_path(home).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"schema_version": 1, "vars": {}}
    if not isinstance(data, dict) or not isinstance(data.get("vars"), dict):
        return {"schema_version": 1, "vars": {}}
    return data


def _save_marker(home: Path, marker: dict[str, Any]) -> None:
    path = _marker_path(home)
    if not marker.get("vars"):
        try:
            path.unlink()
        except OSError:
            pass
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(marker, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def client_setup_env_candidates(data: dict[str, Any]) -> dict[str, str]:
    """Values that client-setup can reuse. Secrets stay in HKCU, not this file."""
    out: dict[str, str] = {}
    env_cfg = data.get("environment") if isinstance(data.get("environment"), dict) else {}
    edgeai = _expand_setting(env_cfg.get("edgeai_home") or "")
    if edgeai:
        out["EDGEAI_HOME"] = edgeai

    ai_cfg = data.get("ai") if isinstance(data.get("ai"), dict) else {}
    if ai_cfg.get("enabled"):
        base = _expand_setting(ai_cfg.get("base_url") or "").rstrip("/")
        model = str(ai_cfg.get("model") or "").strip()
        key = str(ai_cfg.get("api_key") or "").strip()
        if base and "example.invalid" not in base:
            out["LAN_LLM_BASE_URL"] = base
        if model and model != "your-model-name":
            out["LAN_LLM_MODEL"] = model
        if key:
            out["LAN_LLM_API_KEY"] = key
    return out


def plan_user_env(
    data: dict[str, Any], *, read=None
) -> tuple[dict[str, str], dict[str, str]]:
    """Return (missing values to write, existing values kept)."""
    read = read or read_user_env
    to_write: dict[str, str] = {}
    existing: dict[str, str] = {}
    for name, value in client_setup_env_candidates(data).items():
        current = read(name)
        if current is None:
            to_write[name] = value
        else:
            existing[name] = current
    return to_write, existing


def _note_existing(data: dict[str, Any], existing: dict[str, str]) -> None:
    if not existing:
        return
    print("既に設定済みのため変更しません: " + ", ".join(sorted(existing)))
    ai_cfg = data.get("ai") if isinstance(data.get("ai"), dict) else {}
    if "LAN_LLM_API_KEY" in existing and str(ai_cfg.get("api_key") or "").strip():
        print(
            "注意: LAN_LLM_API_KEY は既存の値を使います。"
            "SituationBoard の設定ファイルには新しいキーを保存しました。"
        )


def sync_client_setup_env(
    data: dict[str, Any], home: Path, *, mode: str = "ask"
) -> dict[str, list[str]]:
    """Write only missing HKCU variables. Existing values are never overwritten.

    mode: ask / always / never. Values are never printed or logged.
    """
    to_write, existing = plan_user_env(data)
    result = {"written": [], "existing": sorted(existing), "failed": []}
    if not to_write and not existing:
        return result

    print()
    print("== client-setup との共有 ==")
    print("同じ PC で client-setup を使うとき、同じ接続先とキーを再入力しないようにできます。")
    if to_write:
        print("未設定の項目: " + ", ".join(sorted(to_write)))
    _note_existing(data, existing)
    if not to_write:
        print("新しく保存する項目はありません。")
        return result
    if mode == "never":
        print("ユーザー環境変数へは保存しませんでした。")
        return result

    if mode == "ask":
        if not ask_yes("未設定の項目をユーザー環境変数に保存しますか？", default=True):
            print("ユーザー環境変数へは保存しませんでした。")
            return result

    marker = _load_marker(home)
    written: dict[str, str] = {}
    for name, value in sorted(to_write.items()):
        if write_user_env(name, value):
            written[name] = _sha256_text(value)
            marker.setdefault("vars", {})[name] = {
                "sha256": written[name],
                "written_at": datetime.now().astimezone().replace(microsecond=0).isoformat(),
            }
        else:
            result["failed"].append(name)
    if written:
        try:
            _save_marker(home, marker)
        except OSError:
            print("保存した記録を書けませんでした。削除は手動で行ってください。")
        broadcast_environment_change()
        result["written"] = sorted(written)
        print("保存しました: " + ", ".join(result["written"]))
        print("値は表示しません。削除は configure.cmd --clear-user-env で行えます。")
    if result["failed"]:
        print("保存できなかった項目: " + ", ".join(sorted(result["failed"])))
        print("この環境ではユーザー環境変数を変更できないか、権限がありません。")
    return result


def clear_written_user_env(home: Path) -> dict[str, list[str]]:
    """Delete only variables that SituationBoard wrote and that still have that value."""
    marker = _load_marker(home)
    recorded = marker.get("vars") if isinstance(marker.get("vars"), dict) else {}
    result = {"removed": [], "changed": [], "failed": []}
    remaining: dict[str, Any] = {}
    for name, entry in recorded.items():
        if not isinstance(entry, dict):
            continue
        current = read_user_env(name)
        if current is None:
            continue
        expected = str(entry.get("sha256") or "")
        if _sha256_text(current) != expected:
            result["changed"].append(name)
            continue
        if delete_user_env(name):
            result["removed"].append(name)
        else:
            result["failed"].append(name)
            remaining[name] = entry
    marker["vars"] = remaining
    _save_marker(home, marker)
    if result["removed"]:
        broadcast_environment_change()
    print("削除しました: " + ", ".join(sorted(result["removed"])) if result["removed"] else "削除した項目はありません。")
    if result["changed"]:
        print("値が変わっているため残しました: " + ", ".join(sorted(result["changed"])))
    if result["failed"]:
        print("削除できなかった項目: " + ", ".join(sorted(result["failed"])))
    return result


def ask_settings(data: dict[str, Any], home: Path | None = None) -> dict[str, Any]:
    """質問して、設定の更新分を返す。入力をテストしやすいように分離する。"""
    app_cfg = data.get("app") if isinstance(data.get("app"), dict) else {}
    sources = data.get("sources") if isinstance(data.get("sources"), dict) else {}
    outlook = sources.get("outlook") if isinstance(sources.get("outlook"), dict) else {}
    ai_cfg = data.get("ai") if isinstance(data.get("ai"), dict) else {}

    print()
    print("== Outlook ==")
    print("メールは読むだけで、送信・削除・移動はしません。")
    use_outlook = ask_yes("Outlook Classic のメールを読みますか？", default=True)
    port = int(app_cfg.get("port") or 8765)
    for _ in range(3):
        raw = ask_text("画面のポート番号", str(port))
        try:
            value = int(raw)
        except ValueError:
            value = 0
        if 1 <= value <= 65535:
            port = value
            break
        print("  1〜65535 の数字を入れてください。")
    updates: dict[str, Any] = {
        "sources": {"outlook": {"enabled": use_outlook, "mode": "auto" if use_outlook else "dummy"}},
        "app": {"port": port},
    }

    identity = data.get("identity") if isinstance(data.get("identity"), dict) else {}
    detected: dict[str, Any] = {}
    if use_outlook:
        detected = detect_account(home)
        if detected:
            print(
                "Outlook から自分のアカウントを検出しました"
                f"（メール {len(detected.get('emails', []))}件 / 名前 {len(detected.get('names', []))}件）。"
            )
    print()
    print("== 相手の見分け方 ==")
    print("この設定は、複数の案件を持つ PM が、今日動くメールと待つメールを混ぜないために使います。")
    print("顧客: 約束や検収の相手。返信が必要かを見ます。")
    print("チーム: 自分と同じチーム。部下・同僚・上長を含みます。")
    print("社内: 別の部門や別チーム。共有が中心です。")
    print("パートナー: 社外の協力会社。複数社を登録できます。")
    print("分からない項目は Enter で今のままにします。あとからカードの「パートナー」でも追加できます。")
    print("メールは Outlook の宛先をそのまま貼れます（; 区切り）。重複は自動で整理します。")
    print("空にするときは「-」を入れます。")
    me_emails = ask_addresses(
        "自分のメールアドレス（Outlook の宛先を貼り付け可）",
        [str(x) for x in detected.get("emails", [])] or [str(x) for x in identity.get("me_emails", [])],
    )
    me_names = ask_list(
        "自分の表示名",
        [str(x) for x in detected.get("names", [])]
        or [str(x) for x in identity.get("me_names", ["自分"])],
    )
    existing_internal = [str(x) for x in identity.get("internal_values", [])]
    internal_candidates = domains_from_emails(me_emails)
    for domain in existing_internal:
        value = str(domain or "").strip().lower()
        if value and value not in internal_candidates:
            internal_candidates.append(value)
    internal_domains = ask_domains(
        "社内ドメイン（自分のメールから自動。違えば修正）",
        internal_candidates,
    )
    customer_domains = ask_domains(
        "顧客ドメイン（複数可。例: customer-a.example; customer-b.example）",
        [str(x) for x in identity.get("customer_values", [])],
    )
    customer_names = ask_list("顧客の表示名（複数可。読点・カンマ区切り）", [str(x) for x in identity.get("customer_names", ["顧客A"])])
    partner_domains = ask_domains(
        "パートナー会社のドメイン（複数可。2社なら a-partner.example; b-partner.example）",
        [str(x) for x in identity.get("partner_values", [])],
    )
    partner_names = ask_list("パートナー会社の表示名（複数可。例: A社、B社）", [str(x) for x in identity.get("partner_names", [])])
    if partner_domains or partner_names:
        print(
            f"  パートナー: {len(partner_domains)}ドメイン / {len(partner_names)}名。"
            "カードの「パートナー」で後から追加・解除できます。"
        )
    internal_names = ask_list("社内の表示名", [str(x) for x in identity.get("internal_names", ["他部門D"])])
    team_emails = ask_addresses(
        "チームのメールアドレス（Outlook の宛先を貼り付け可）",
        [str(x) for x in identity.get("team_emails", [])],
    )
    team_names = ask_list("チームの表示名", [str(x) for x in identity.get("team_names", ["部下B", "上長C"])])
    updates["identity"] = {
        "me_emails": me_emails,
        "me_names": me_names,
        "internal_values": internal_domains,
        "customer_values": customer_domains,
        "customer_names": customer_names,
        "partner_values": partner_domains,
        "partner_names": partner_names,
        "internal_names": internal_names,
        "team_emails": team_emails,
        "team_names": team_names,
    }

    print()
    print("Redmine の URL と API キーは、client-setup の環境変数 REDMINE_URL / REDMINE_API_KEY から使います。")
    print("設定があると、起動時に自分のユーザー名を自動で取得します。")

    calendar_cfg = sources.get("outlook_calendar")
    calendar_cfg = calendar_cfg if isinstance(calendar_cfg, dict) else {}
    workflow_cfg = data.get("workflow")
    workflow_cfg = workflow_cfg if isinstance(workflow_cfg, dict) else {}
    print()
    print("== 予定と工数 ==")
    print("予定は読むだけで、作成・変更・削除・招待・承諾・辞退はしません。")
    read_calendar = ask_yes(
        "Outlook の予定を読みますか？", default=use_outlook
    )
    count_tentative = ask_yes(
        "未回答の予定を空きに入れますか？",
        default=bool(calendar_cfg.get("count_tentative", False)),
    )
    print(
        "工数は仕事の型から見積もります。部下との相談や管理作業が多い人は、"
        "「相談・調整」と「管理作業・調査」の工数を大きめにすると空きの見積りが実態に合います。"
    )
    use_preset = ask_yes(
        "工数モデルはプリセット（返信15分 / 確認30分 / 相談60分 / 管理90分）を使いますか？",
        default=True,
    )
    current_models = workflow_cfg.get("effort_models")
    current_by_id = {}
    if isinstance(current_models, list):
        for item in current_models:
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                current_by_id[item["id"]] = item
    if use_preset:
        effort_models = [dict(item) for item in PRESET_EFFORT_MODELS]
    else:
        effort_models = []
        for preset in PRESET_EFFORT_MODELS:
            current = current_by_id.get(preset["id"], {})
            label = ask_text(
                f"{preset['label']}の型の名前",
                str(current.get("label") or preset["label"]),
            )
            raw_minutes = ask_text(
                f"{label}の工数（分）",
                str(current.get("minutes") or preset["minutes"]),
            )
            try:
                minutes = int(raw_minutes)
            except ValueError:
                minutes = 0
            if minutes <= 0:
                minutes = int(preset["minutes"])
            effort_models.append(
                {"id": preset["id"], "label": label or preset["label"], "minutes": minutes}
            )
    default_model = str(workflow_cfg.get("default_effort_model") or "review")
    if default_model not in {item["id"] for item in effort_models}:
        default_model = "review"
    updates["sources"]["outlook_calendar"] = {
        "enabled": read_calendar,
        "count_tentative": count_tentative,
    }
    updates["workflow"] = {
        "effort_models": effort_models,
        "default_effort_model": default_model,
    }

    print()
    print("== AI ==")
    print("AI は分類・要約・分割候補だけに使います。メールの送信やチケット変更はしません。")
    print("接続確認は、起動後の画面の「AI調整」で行います。")
    use_ai = ask_yes("社内の AI を使いますか？", default=bool(ai_cfg.get("enabled", False)))
    if use_ai:
        current_url = str(ai_cfg.get("base_url") or "")
        if not current_url or "example.invalid" in current_url:
            current_url = os.environ.get("LAN_LLM_BASE_URL", "")
        base_url = ""
        for _ in range(3):
            base_url = ask_text("接続先の URL（/v1 まで）", current_url).rstrip("/")
            if valid_url(base_url):
                break
            print("  http:// または https:// で始まる URL を入れてください。")
        if not valid_url(base_url):
            raise SystemExit("接続先が決まらないため、設定を保存しませんでした。")

        current_model = str(ai_cfg.get("model") or "")
        if not current_model or current_model == "your-model-name":
            current_model = os.environ.get("LAN_LLM_MODEL", "")
        model = ""
        for _ in range(3):
            model = ask_text("モデルID（/v1/models に出る名前）", current_model)
            if model and model != "your-model-name":
                break
            print("  モデルIDを入れてください。")
        if not model or model == "your-model-name":
            raise SystemExit("モデルIDが決まらないため、設定を保存しませんでした。")

        current_key = str(ai_cfg.get("api_key") or "")
        current_env = str(ai_cfg.get("api_key_env") or "")
        env_key = ""
        for name in (current_env, "LAN_LLM_API_KEY", "SITUATIONBOARD_AI_API_KEY"):
            if name and os.environ.get(name):
                current_env = name
                env_key = os.environ[name]
                break
        if not current_env:
            current_env = "SITUATIONBOARD_AI_API_KEY"
        if env_key and not current_key:
            api_key = ""
            print("APIキーは client-setup の環境変数を使います。設定ファイルには保存しません。")
            print(f"APIキー: 環境変数 {current_env}")
        else:
            print("APIキーはこの端末の site\\config.json にだけ保存します。共有フォルダには置かないでください。")
            print("共有 PC では、設定ファイルに置かず環境変数を使ってください。")
            api_key = ask_secret("APIキー（画面には出ません。空 Enter で維持、- で削除）", current_key)
            if api_key:
                print("APIキー: 設定済み（この端末の設定ファイル）")
            elif current_env and os.environ.get(current_env):
                print(f"APIキー: 環境変数 {current_env} を使います")
            else:
                print("APIキー: 未設定（認証不要の AI ならそのまま進めます）")
        timeout_raw = ask_text("1回の応答待ち時間（秒）", str(ai_cfg.get("timeout_seconds") or 60))
        try:
            timeout = max(10, min(600, int(timeout_raw)))
        except ValueError:
            timeout = 60
        updates["ai"] = {
            "enabled": True,
            "base_url": base_url,
            "model": model,
            "api_key": api_key,
            "api_key_env": current_env.strip(),
            "timeout_seconds": timeout,
        }
    else:
        updates["ai"] = {"enabled": False}
    return updates


def merge(data: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    for key, value in updates.items():
        current = data.get(key)
        if isinstance(current, dict) and isinstance(value, dict):
            merge(current, value)
        else:
            data[key] = value
    return data


def data_dir_for(home: Path, data: dict[str, Any]) -> Path:
    """設定の app.data_dir から、実際のデータ置き場を決める。"""
    app_cfg = data.get("app") if isinstance(data.get("app"), dict) else {}
    raw = str(app_cfg.get("data_dir") or "").strip()
    if not raw:
        return home / "data"
    expanded = os.path.expandvars(raw)
    path = Path(expanded).expanduser()
    return path if path.is_absolute() else home / path


def reset_runtime(data_dir: Path) -> tuple[Path | None, list[str]]:
    """表示データを削除せず、reset-日時のフォルダへ移す。"""
    from situation_board.maintenance import reset_display_data

    return reset_display_data(data_dir)


def summarize(data: dict[str, Any]) -> None:
    app_cfg = data.get("app") if isinstance(data.get("app"), dict) else {}
    sources = data.get("sources") if isinstance(data.get("sources"), dict) else {}
    outlook = sources.get("outlook") if isinstance(sources.get("outlook"), dict) else {}
    calendar = sources.get("outlook_calendar")
    calendar = calendar if isinstance(calendar, dict) else {}
    workflow = data.get("workflow") if isinstance(data.get("workflow"), dict) else {}
    ai_cfg = data.get("ai") if isinstance(data.get("ai"), dict) else {}
    identity = data.get("identity") if isinstance(data.get("identity"), dict) else {}
    outlook_text = "使う" if outlook.get("enabled", True) else "デモデータ"
    if calendar.get("enabled"):
        tentative_text = "未回答も空きに入れる" if calendar.get("count_tentative") else "未回答は空きに入れない"
        calendar_text = f"予定を読む（{tentative_text}）"
    else:
        calendar_text = "予定を読まない"
    models = workflow.get("effort_models")
    if isinstance(models, list) and models:
        parts = []
        for item in models:
            if not isinstance(item, dict):
                continue
            parts.append(f"{item.get('label')} {item.get('minutes')}分")
        effort_text = "プリセット / " + "・".join(parts) if parts else "既定30分"
    else:
        effort_text = f"既定{workflow.get('default_effort_minutes') or 30}分"
    if ai_cfg.get("enabled"):
        if str(ai_cfg.get("api_key") or ""):
            key_text = "端末の設定ファイル"
        elif str(ai_cfg.get("api_key_env") or ""):
            env_name = str(ai_cfg.get("api_key_env"))
            if os.environ.get(env_name):
                key_text = f"環境変数 {env_name}"
            else:
                key_text = f"未設定（環境変数 {env_name} は空）"
        else:
            key_text = "未設定"
        ai_text = f"使う / {ai_cfg.get('base_url')} / {ai_cfg.get('model')} / APIキー: {key_text}"
    else:
        ai_text = "使わない"
    print()
    print("== 保存する内容 ==")
    print(f"Outlook: {outlook_text}")
    print(f"予定:    {calendar_text}")
    print(f"工数:    {effort_text}")
    print(f"AI:      {ai_text}")
    print(f"ポート:  {app_cfg.get('port', 8765)}")
    print(
        "相手:    "
        f"自分 {len(identity.get('me_emails', []))}件 / "
        f"チーム {len(identity.get('team_emails', []))}件 / "
        f"社内 {len(identity.get('internal_values', []))}ドメイン / "
        f"顧客 {len(identity.get('customer_values', []))}ドメイン・{len(identity.get('customer_names', []))}名 / "
        f"パートナー {len(identity.get('partner_values', []))}ドメイン・{len(identity.get('partner_names', []))}名"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SituationBoard の対話式 初期設定")
    parser.add_argument("--home", default="", help="導入先。既定は %%LOCALAPPDATA%%\\SituationBoard")
    parser.add_argument("--config", default="", help="設定ファイルを直接指定する")
    parser.add_argument("--force", action="store_true", help="既存設定でも確認せずに質問する")
    env_group = parser.add_mutually_exclusive_group()
    env_group.add_argument(
        "--write-user-env",
        action="store_true",
        help="未設定のユーザー環境変数を確認なしで保存する",
    )
    env_group.add_argument(
        "--no-write-user-env",
        action="store_true",
        help="ユーザー環境変数を保存しない",
    )
    parser.add_argument(
        "--clear-user-env",
        action="store_true",
        help="SituationBoard が保存したユーザー環境変数を削除する",
    )
    args = parser.parse_args(argv)

    if args.clear_user_env:
        if args.home:
            home = Path(normalize_path_arg(args.home))
        elif args.config:
            home = Path(normalize_path_arg(args.config)).resolve().parent.parent
        else:
            home = Path.home() / "AppData" / "Local" / "SituationBoard"
        clear_written_user_env(home)
        return 0

    if args.config:
        config_arg = normalize_path_arg(args.config)
        if args.home:
            home = Path(normalize_path_arg(args.home))
        else:
            home = Path(config_arg).resolve().parent.parent
        path = Path(config_arg)
    else:
        if args.home:
            home = Path(normalize_path_arg(args.home))
        else:
            home = Path.home() / "AppData" / "Local" / "SituationBoard"
        path = home / "site" / "config.json"
    if not path.is_file():
        print(f"設定ファイルがありません: {path}", file=sys.stderr)
        print("先に setup.cmd を実行してください。", file=sys.stderr)
        return 1

    # 表示データのリセットはアプリ本体と同じ処理を使う。
    app_src = app_release_src(home)
    if app_src is not None and app_src.is_dir() and str(app_src) not in sys.path:
        sys.path.insert(0, str(app_src))

    raw_data = _read_config(path)
    data = load_config(path, home=home)
    print()
    print("SituationBoard 設定案内")
    print("このアプリは、メールを読むだけで、送信・削除・移動はしません。")
    print("わからない項目は Enter で既定値を使えます。あとから configure.cmd でやり直せます。")
    if not args.force and not ask_yes("設定を確認・変更しますか？", default=True):
        print("変更しませんでした。")
        return 0

    try:
        updates = ask_settings(data, home=home)
    except KeyboardInterrupt:
        print("\n変更しませんでした。")
        return 1

    merged = merge(data, updates)
    summarize(merged)
    if not ask_yes("この内容で保存しますか？", default=True):
        print("変更しませんでした。")
        return 0
    backup = write_config(path, merged)
    print()
    print(f"保存しました: {path}")
    if backup:
        print(f"前の設定:   {backup}")
    mode = "always" if args.write_user_env else "never" if args.no_write_user_env else "ask"
    # 既定値はユーザー環境変数の保存対象にしない。利用者が設定した値だけを使う。
    env_data = merge(raw_data, updates)
    sync_client_setup_env(env_data, home, mode=mode)
    print()
    print("== 表示データの初期化 ==")
    print("メールそのものは消えません。表示用のデータとAIキャッシュだけを退避します。")
    if ask_yes("表示データとAIキャッシュを初期状態に戻しますか？", default=False):
        target, moved = reset_runtime(data_dir_for(home, merged))
        if target:
            print(f"退避しました: {target}")
            print("  対象: " + ", ".join(moved))
            print("次の更新で、メールから作り直します。")
        else:
            print("退避するファイルはありませんでした。")
    print("次は launcher.cmd で起動し、画面の「AI調整」を実行してください。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
