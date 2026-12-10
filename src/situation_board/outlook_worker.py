"""Outlook Classic を COM で読む別プロセス。

標準出力には JSON だけを書く。本文は短い抜粋だけを返す。
Outlook が起動していないときは、勝手に起動せずエラーを返す。
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from . import calendar_links, outlook_diag


def _progress_writer(payload: dict[str, Any]):
    """進捗を JSON Lines で残す。件数と段階だけで、内容は書かない。"""
    path_text = str(payload.get("progress_path") or "")
    if not path_text:
        return lambda stage, **fields: None
    started = time.monotonic()

    def write(stage: str, **fields: Any) -> None:
        record = {
            "stage": stage,
            "elapsed_ms": int((time.monotonic() - started) * 1000),
            **fields,
        }
        try:
            with open(path_text, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError:
            pass

    return write


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    try:
        if hasattr(value, "strftime"):
            return value.strftime("%Y-%m-%dT%H:%M:%S%z")
    except Exception:
        pass
    return None


def _date_only(value: Any) -> str | None:
    """Outlook の日付を YYYY-MM-DD にする。空の日付 4501 は期限なし。"""
    if value is None:
        return None
    year = getattr(value, "year", None)
    if year is not None:
        try:
            if int(year) >= 4500:
                return None
            return f"{int(year):04d}-{int(value.month):02d}-{int(value.day):02d}"
        except Exception:
            return None
    text = str(value).strip()
    if not text:
        return None
    match = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text)
    if not match:
        match = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})", text)
        if not match:
            return None
        year, month, day = match.group(3), match.group(1), match.group(2)
    else:
        year, month, day = match.group(1), match.group(2), match.group(3)
    try:
        parsed = datetime(int(year), int(month), int(day))
    except ValueError:
        return None
    if parsed.year >= 4500:
        return None
    return parsed.date().isoformat()


def _task_due(item: Any) -> str | None:
    """フラグ付きメールの期限を読む。フラグがなければ期限なし。"""
    try:
        if not bool(getattr(item, "IsMarkedAsTask", False)):
            return None
        if _date_only(getattr(item, "TaskCompletedDate", None)):
            return None
        return _date_only(getattr(item, "TaskDueDate", None))
    except Exception:
        return None


def _store_id(item: Any) -> str:
    """StoreID は Parent から読む。取れなければ空にする。"""
    try:
        parent = getattr(item, "Parent", None)
        value = str(getattr(parent, "StoreID", "") or "").strip()
        if value:
            return value
    except Exception:
        pass
    try:
        return str(getattr(item, "StoreID", "") or "").strip()
    except Exception:
        return ""


def _internet_message_id(item: Any) -> str:
    """PR_INTERNET_MESSAGE_ID を PropertyAccessor から読む。"""
    try:
        accessor = getattr(item, "PropertyAccessor", None)
        value = accessor.GetProperty("http://schemas.microsoft.com/mapi/proptag/0x1035001F")
        text = str(value or "").strip()
        if text:
            return text
    except Exception:
        pass
    try:
        return str(getattr(item, "InternetMessageID", "") or "").strip()
    except Exception:
        return ""


def _internet_id_digest(value: str) -> str:
    """InternetMessageID を、山括弧の有無をそろえて保存用のハッシュにする。"""
    text = str(value or "").strip()
    if text.startswith("<") and text.endswith(">"):
        text = text[1:-1].strip()
    if not text:
        return ""
    return hashlib.sha1(("mid:<" + text + ">").encode("utf-8")).hexdigest()[:16]


def _message_id(internet_id: str, store_id: str, entry_id: str) -> tuple[str, str | None]:
    """安定したメール ID を返す。InternetMessageID があればそれを優先する。"""
    if internet_id:
        digest = _internet_id_digest(internet_id)
        return f"mail:{digest}", digest
    digest = hashlib.sha1((store_id + ":" + entry_id).encode("utf-8")).hexdigest()[:16]
    return f"mail:{digest}", None


_PROPERTY_IN_REPLY_TO = "http://schemas.microsoft.com/mapi/proptag/0x1042001F"
_PROPERTY_REFERENCES = "http://schemas.microsoft.com/mapi/proptag/0x1039001F"
_PROPERTY_CONVERSATION_INDEX = "http://schemas.microsoft.com/mapi/proptag/0x00710102"
_PROPERTY_TRANSPORT_HEADERS = "http://schemas.microsoft.com/mapi/proptag/0x007D001F"
_REFERENCES_LIMIT = 20
_FORWARD_SUBJECT = re.compile(r"^\s*(?:fw|fwd)\s*:|^\s*転送\s*:", re.IGNORECASE)


def _property_value(item: Any, tag: str) -> Any:
    """PropertyAccessor から読む。取れなければ None。"""
    try:
        accessor = getattr(item, "PropertyAccessor", None)
        if accessor is None:
            return None
        return accessor.GetProperty(tag)
    except Exception:
        return None


def _property_text(item: Any, tag: str) -> str:
    value = _property_value(item, tag)
    if value is None:
        return ""
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", "replace").strip()
    return str(value).strip()


def _parse_headers(text: str) -> dict[str, str]:
    """折り返しを含むヘッダを、小文字の名前で読む。"""
    headers: dict[str, str] = {}
    current = ""
    for line in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line[:1] in (" ", "\t") and current:
            headers[current] = f"{headers[current]} {line.strip()}".strip()
            continue
        if ":" not in line:
            current = ""
            continue
        name, value = line.split(":", 1)
        current = name.strip().lower()
        if current and current not in headers:
            headers[current] = value.strip()
    return headers


def _message_id_tokens(value: Any) -> list[str]:
    """References や In-Reply-To から、山括弧を除いた ID を取り出す。"""
    text = str(value or "").strip()
    if not text:
        return []
    tokens = re.findall(r"<[^<>]+>", text)
    if not tokens:
        tokens = text.split()
    result: list[str] = []
    for token in tokens:
        clean = token.strip().strip("<>").strip()
        if clean:
            result.append(clean)
    return result


def _text_digest(prefix: str, value: Any) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    return hashlib.sha1((prefix + text).encode("utf-8")).hexdigest()[:16]


def _binary_digest(value: Any) -> str | None:
    """ConversationIndex などのバイナリ値を、保存用のハッシュにする。"""
    if value is None:
        return None
    if isinstance(value, (bytes, bytearray)):
        raw = bytes(value)
    else:
        text = str(value).strip()
        if not text:
            return None
        raw = text.encode("utf-8")
    if not raw:
        return None
    return hashlib.sha1(b"cidx:" + raw).hexdigest()[:16]


def _first_message_id_digest(value: Any) -> str | None:
    tokens = _message_id_tokens(value)
    return _internet_id_digest(tokens[0]) if tokens else None


def _reference_digests(value: Any) -> list[str]:
    """References を新しい順に最大20件へ切り、照合用のハッシュにする。"""
    tokens = _message_id_tokens(value)
    if not tokens:
        return []
    return [_internet_id_digest(token) for token in reversed(tokens[-_REFERENCES_LIMIT:])]


def _is_forward_subject(subject: str) -> bool:
    text = unicodedata.normalize("NFKC", str(subject or ""))
    return bool(_FORWARD_SUBJECT.match(text))


def _thread_headers(item: Any, subject: str) -> dict[str, Any]:
    """返信関係のヘッダを、照合用のハッシュまたは真偽値だけにする。"""
    headers = _parse_headers(_property_text(item, _PROPERTY_TRANSPORT_HEADERS))
    in_reply_to = _property_text(item, _PROPERTY_IN_REPLY_TO) or headers.get("in-reply-to", "")
    references = _property_text(item, _PROPERTY_REFERENCES) or headers.get("references", "")
    list_id = headers.get("list-id", "")
    auto_submitted = headers.get("auto-submitted", "")
    precedence = headers.get("precedence", "")
    return {
        "in_reply_to_hash": _first_message_id_digest(in_reply_to),
        "references_hashes": _reference_digests(references),
        "conversation_index_hash": _binary_digest(
            _property_value(item, _PROPERTY_CONVERSATION_INDEX)
        ),
        "list_id_hash": _text_digest("list:", list_id.lower()),
        "auto_submitted": bool(auto_submitted and auto_submitted.strip().lower() != "no"),
        "precedence_bulk": precedence.strip().lower() in {"bulk", "list", "junk"},
        "forwarded": _is_forward_subject(subject),
    }


def _sensitivity(item: Any) -> int:
    """機密区分を読む。取れなければ通常扱い。"""
    try:
        return int(getattr(item, "Sensitivity", 0) or 0)
    except Exception:
        return 0


def _excluded_sensitivity(item: Any, excluded: set[int]) -> bool:
    return _sensitivity(item) in excluded


def _folder_text(folder: Any, attr: str) -> str:
    """フォルダの表示名とパスを読む。取れなければ空文字。"""
    try:
        return str(getattr(folder, attr, "") or "").strip()
    except Exception:
        return ""


def _clamped_int(value: Any, default: int, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(low, min(high, number))


# 取得できるフォルダの役割。ここに無い役割は読まず、監査だけに残す。
_FOLDER_ROLES = {
    "inbox": (6, "[ReceivedTime]", "ReceivedTime"),
    "sent": (5, "[SentOn]", "SentOn"),
}
_FOLDER_SCAN_ROLES = (*_FOLDER_ROLES, "all")

# メール以外の既定フォルダ。全フォルダ取得でも、同期ログや RSS を読まない。
# 3=削除済み, 4=送信トレイ, 9=予定表, 10=連絡先, 11=履歴, 12=メモ,
# 13=仕事, 14=催促, 16=下書き, 19-22=同期の問題, 23=迷惑メール,
# 25=RSS, 26=検索フォルダ, 28=To Do, 29=管理, 30=提案された連絡先。
_SKIP_DEFAULT_FOLDER_IDS = (
    3,
    4,
    9,
    10,
    11,
    12,
    13,
    14,
    16,
    19,
    20,
    21,
    22,
    23,
    25,
    26,
    28,
    29,
    30,
)


def _walk_mail_folders(
    folder,
    seen: set[str] | None = None,
    *,
    include_root: bool = True,
    skip_entries: set[str] | None = None,
):
    """フォルダとサブフォルダを、EntryID の重複を避けて順に返す。"""
    if folder is None:
        return
    seen = seen if seen is not None else set()
    entry_id = str(getattr(folder, "EntryID", "") or "")
    key = entry_id or f"object:{id(folder)}"
    if key in seen:
        return
    if entry_id and skip_entries and entry_id in skip_entries:
        return
    seen.add(key)
    if include_root:
        yield folder
    try:
        children = folder.Folders
        count = int(getattr(children, "Count", 0) or 0)
    except Exception:
        return
    for index in range(1, count + 1):
        try:
            child = children.Item(index)
        except Exception:
            continue
        yield from _walk_mail_folders(
            child, seen, include_root=True, skip_entries=skip_entries
        )


def _message_is_from_me(
    folder_role: str,
    sender_email: str,
    me_emails: set[str],
    sender_name: str = "",
    me_names: set[str] | None = None,
) -> bool:
    """フォルダ役割と送信者から、自分の送信かどうかを決める。"""
    if folder_role == "sent":
        return True
    if sender_email and me_emails and sender_email.strip().lower() in me_emails:
        return True
    names = me_names or set()
    return bool(sender_name and names and sender_name.strip() in names)


def _window_days_by_role(
    read_roles: list[str], windows_by_role: dict[str, int]
) -> dict[str, int]:
    """監査に出す、実際に読む役割ごとの日数。`all` は `other` に読み替える。"""
    result: dict[str, int] = {}
    for role in read_roles:
        key = "other" if role == "all" else role
        if key in windows_by_role:
            result[key] = windows_by_role[key]
    return result


def _folder_specs(
    namespace,
    declared_roles: list[str],
    windows_by_role: dict[str, int],
    max_items_by_role: dict[str, int],
    *,
    skip_system_folders: bool = True,
    selected_paths: list[str] | None = None,
) -> list[tuple[object, str, str, str, int, int]]:
    """宣言された役割から、実際に読むフォルダの一覧を作る。

    `all` は既定のメールボックスのルートから、サブフォルダを再帰的に含める。
    Inbox と Sent は役割を保ち、それ以外は `other` として監査に残す。
    同期ログや RSS などの既定フォルダは、時間切れを避けるため既定で除外する。
    """
    defaults: dict[str, object] = {}
    for role in _FOLDER_ROLES:
        try:
            defaults[role] = namespace.GetDefaultFolder(_FOLDER_ROLES[role][0])
        except Exception:
            continue

    skip_entries: set[str] = set()
    if skip_system_folders:
        for folder_id in _SKIP_DEFAULT_FOLDER_IDS:
            try:
                folder = namespace.GetDefaultFolder(folder_id)
            except Exception:
                continue
            entry_id = str(getattr(folder, "EntryID", "") or "")
            if entry_id:
                skip_entries.add(entry_id)

    specs: list[tuple[object, str, str, str, int, int]] = []
    used: set[str] = set()

    def add(folder, role: str) -> None:
        entry_id = str(getattr(folder, "EntryID", "") or "")
        key = entry_id or f"object:{id(folder)}"
        if key in used:
            return
        used.add(key)
        role_def = _FOLDER_ROLES.get(role)
        sort_field = role_def[1] if role_def else _FOLDER_ROLES["inbox"][1]
        date_field = role_def[2] if role_def else _FOLDER_ROLES["inbox"][2]
        specs.append(
            (
                folder,
                role,
                sort_field,
                date_field,
                windows_by_role.get(role, windows_by_role.get("inbox", 7)),
                max_items_by_role.get(role, max_items_by_role.get("inbox", 500)),
            )
        )

    if "all" in declared_roles:
        root = None
        try:
            root = defaults["inbox"].Store.GetRootFolder()
        except Exception:
            try:
                root = namespace.Folders.Item(1).GetRootFolder()
            except Exception:
                root = None
        default_entries = {
            role: str(getattr(folder, "EntryID", "") or "")
            for role, folder in defaults.items()
        }
        for folder in _walk_mail_folders(
            root, include_root=False, skip_entries=skip_entries
        ):
            entry_id = str(getattr(folder, "EntryID", "") or "")
            role = next(
                (name for name, value in default_entries.items() if value and value == entry_id),
                "other",
            )
            add(folder, role)

    for role in declared_roles:
        if role not in _FOLDER_ROLES:
            continue
        folder = defaults.get(role)
        if folder is not None:
            add(folder, role)
    # 受信トレイと送信済みを先に読み、残りは名前順にする。
    # 全フォルダの途中で時間切れになっても、主要なメールは毎回そろう。
    order = {"inbox": 0, "sent": 1, "other": 2}
    specs.sort(
        key=lambda spec: (
            order.get(spec[1], 3),
            str(getattr(spec[0], "Name", "") or "").lower(),
        )
    )
    if selected_paths:
        wanted = {str(path).strip() for path in selected_paths if str(path).strip()}
        if wanted:
            specs = [
                spec
                for spec in specs
                if (
                    _folder_text(spec[0], "FolderPath")
                    or _folder_text(spec[0], "Name")
                )
                in wanted
            ]
    return specs


_AUDIT_COUNT_KEYS = (
    "total",
    "restricted",
    "scanned",
    "kept",
    "non_mail",
    "sensitivity",
    "item_error",
    "missing_entry_id",
    "missing_conversation_id",
    "missing_body",
    "duplicates",
)


def _audit_totals(folders: list[dict[str, Any]]) -> dict[str, Any]:
    """フォルダごとの監査件数を合計する。

    どれか1つのフォルダで取れなかった数（`None`）があれば、その項目の合計は
    `None` にする。知らない数を 0 で埋めない。`cap_hit` だけは OR を取る。
    """
    totals: dict[str, Any] = {}
    for key in (*_AUDIT_COUNT_KEYS, "window_out"):
        values = [folder.get(key) for folder in folders]
        if any(value is None for value in values):
            totals[key] = None
        else:
            totals[key] = sum(int(value or 0) for value in values)
    totals["cap_hit"] = any(bool(folder.get("cap_hit")) for folder in folders)
    return totals


def _outlook():
    import pythoncom  # type: ignore
    import win32com.client  # type: ignore

    pythoncom.CoInitialize()
    try:
        app = win32com.client.GetActiveObject("Outlook.Application")
    except Exception:
        pythoncom.CoUninitialize()
        raise RuntimeError("outlook_not_running")
    return pythoncom, app


def _probe() -> dict[str, Any]:
    pythoncom = None
    try:
        pythoncom, app = _outlook()
        namespace = app.GetNamespace("MAPI")
        inbox = namespace.GetDefaultFolder(6)
        name_len = len(str(getattr(inbox, "Name", "") or ""))
        return {"ok": True, "detail": f"Outlook 到達 / 受信トレイ名 {name_len} 文字"}
    except Exception as exc:
        code = "outlook_not_running" if "outlook_not_running" in str(exc) else "com_error"
        return {"ok": False, "error": code, "detail": type(exc).__name__}
    finally:
        if pythoncom is not None:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass


def _recipients(value: Any) -> list[str]:
    text = str(value or "")
    return [x.strip() for x in text.replace(",", ";").split(";") if x.strip()]


def _smtp_address(recipient: Any, *, resolve_exchange: bool = True) -> str:
    """受信者から SMTP アドレスを取る。取れなければ空文字。"""
    try:
        value = recipient.PropertyAccessor.GetProperty(
            "http://schemas.microsoft.com/mapi/proptag/0x39FE001F"
        )
        if value:
            return str(value).strip()
    except Exception:
        pass
    if resolve_exchange:
        try:
            user = recipient.AddressEntry.GetExchangeUser()
            if user is not None:
                value = str(getattr(user, "PrimarySmtpAddress", "") or "").strip()
                if value:
                    return value
        except Exception:
            pass
    for attr in ("Address", "Name"):
        value = str(getattr(recipient, attr, "") or "").strip()
        if value:
            return value
    return ""


def _sender_smtp(item: Any, *, resolve_exchange: bool = True) -> tuple[str, bool]:
    """送信者の SMTP アドレスと、解決できたかを返す。"""
    try:
        sender = item.Sender
    except Exception:
        sender = None
    if sender is not None:
        address = _smtp_address(sender, resolve_exchange=resolve_exchange)
        if address and "@" in address:
            return address, True
    return str(getattr(item, "SenderEmailAddress", "") or "").strip(), False


def _smtp_sender(item: Any) -> str:
    """送信者の SMTP アドレスを取る。取れなければ SenderEmailAddress を返す。"""
    return _sender_smtp(item)[0]


def _recipients_from_item(
    item: Any, *, resolve_exchange: bool = True
) -> tuple[list[str], list[str]] | None:
    """Outlook の Recipients から To / CC のアドレスを取る。"""
    try:
        recipients = item.Recipients
        count = int(getattr(recipients, "Count", 0) or 0)
    except Exception:
        return None
    if count <= 0:
        return None
    to: list[str] = []
    cc: list[str] = []

    def add(target: list[str], value: str) -> None:
        if value and value.lower() not in {x.lower() for x in target}:
            target.append(value)

    for index in range(1, count + 1):
        try:
            recipient = recipients.Item(index)
            address = _smtp_address(recipient, resolve_exchange=resolve_exchange)
            if not address:
                continue
            name = str(getattr(recipient, "Name", "") or "").strip()
            label = f"{name} <{address}>" if name and name.lower() != address.lower() else address
            kind = int(getattr(recipient, "Type", 1) or 1)
            add(cc if kind in (2, 3) else to, label)
        except Exception:
            continue
    if not to and not cc:
        return None
    return to, cc


def _account() -> dict[str, Any]:
    """自分のアカウントのメールアドレスと表示名だけを返す。"""
    pythoncom = None
    try:
        pythoncom, app = _outlook()
        namespace = app.GetNamespace("MAPI")
        emails: list[str] = []
        names: list[str] = []

        def add(email: Any, name: Any) -> None:
            value = str(email or "").strip()
            if value and value.lower() not in {x.lower() for x in emails}:
                emails.append(value)
            label = str(name or "").strip()
            if label and label not in names:
                names.append(label)

        current = getattr(namespace, "CurrentUser", None)
        if current is not None:
            add(getattr(current, "Address", ""), getattr(current, "Name", ""))
            entry = getattr(current, "AddressEntry", None)
            if entry is not None:
                try:
                    exchange = entry.GetExchangeUser()
                    if exchange is not None:
                        add(getattr(exchange, "PrimarySmtpAddress", ""), getattr(exchange, "Name", ""))
                except Exception:
                    pass
                add(getattr(entry, "Address", ""), getattr(entry, "Name", ""))

        try:
            accounts = namespace.Accounts
            for index in range(1, int(getattr(accounts, "Count", 0) or 0) + 1):
                account = accounts.Item(index)
                add(
                    getattr(account, "SmtpAddress", ""),
                    getattr(account, "UserName", "") or getattr(account, "DisplayName", ""),
                )
        except Exception:
            pass
        return {"ok": True, "emails": emails, "names": names}
    except Exception as exc:
        code = "outlook_not_running" if "outlook_not_running" in str(exc) else "com_error"
        return {"ok": False, "error": code, "detail": type(exc).__name__}
    finally:
        if pythoncom is not None:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass


def _collect(payload: dict[str, Any]) -> dict[str, Any]:
    pythoncom = None
    progress = _progress_writer(payload)
    try:
        progress("start")
        pythoncom, app = _outlook()
        progress("attached")
        namespace = app.GetNamespace("MAPI")
        max_items = _clamped_int(payload.get("max_items_per_folder"), 200, 1, 500)
        inbox_max_items = _clamped_int(
            payload.get("inbox_max_items"), max_items, 1, 500
        )
        sent_max_items = _clamped_int(
            payload.get("sent_max_items"), max_items, 1, 500
        )
        # 0 は自動。走査の上限は、メール以外や除外が多いフォルダで
        # 際限なく読まないために、フォルダの取得上限の2倍を既定にする。
        scan_setting = _clamped_int(payload.get("max_scanned_per_folder"), 0, 0, 10000)
        raw_body_chars = payload.get("body_excerpt_chars")
        # 0 は本文を読まない指定として残す。未指定と空だけ 2000 に戻す。
        if raw_body_chars in (None, ""):
            body_chars = 2000
        else:
            body_chars = max(0, min(int(raw_body_chars), 5000))
        # `overlap_days` は受信の互換。送信は独立した日数を使う。
        inbox_window = _clamped_int(
            payload.get("inbox_overlap_days", payload.get("overlap_days")),
            7,
            0,
            30,
        )
        sent_window = _clamped_int(
            payload.get("sent_overlap_days"), inbox_window, 0, 30
        )
        if sent_window <= 0:
            sent_window = inbox_window
        windows_by_role = {
            "inbox": inbox_window,
            "sent": sent_window,
            "other": inbox_window,
        }
        other_max_items = _clamped_int(
            payload.get("other_max_items"), max_items, 1, 500
        )
        folder_time_budget = _clamped_int(
            payload.get("folder_time_budget_seconds"), 20, 5, 60
        )
        collect_budget = _clamped_int(
            payload.get("collect_budget_seconds"), 80, 30, 600
        )
        folder_offset = _clamped_int(payload.get("folder_offset"), 0, 0, 100000)
        max_items_by_role = {
            "inbox": inbox_max_items,
            "sent": sent_max_items,
            "other": other_max_items,
        }
        excluded_sensitivity: set[int] = set()
        for value in payload.get("exclude_sensitivity") or []:
            try:
                excluded_sensitivity.add(int(value))
            except (TypeError, ValueError):
                pass
        declared_roles: list[str] = []
        raw_folders = payload.get("folders")
        if raw_folders is None:
            declared_roles = ["inbox", "sent"]
        else:
            values = raw_folders if isinstance(raw_folders, (list, tuple)) else [raw_folders]
            for value in values:
                role = str(value or "").strip().lower()
                if role and role not in declared_roles:
                    declared_roles.append(role)
        read_roles = [role for role in declared_roles if role in _FOLDER_SCAN_ROLES]
        unsupported_roles = [role for role in declared_roles if role not in _FOLDER_SCAN_ROLES]
        all_folders = _folder_specs(
            namespace,
            read_roles,
            windows_by_role,
            max_items_by_role,
            skip_system_folders=bool(payload.get("skip_system_folders", True)),
            selected_paths=payload.get("folder_paths"),
        )
        folder_offset = min(folder_offset, max(0, len(all_folders) - 1))
        folders = all_folders[folder_offset:]
        messages: list[dict[str, Any]] = []
        diag_salt = str(payload.get("diag_salt") or "")
        me_emails = {
            str(value).strip().lower()
            for value in payload.get("me_emails") or []
            if str(value).strip()
        }
        me_names = {
            str(value).strip()
            for value in payload.get("me_names") or []
            if str(value).strip()
        }
        diagnostics: list[dict[str, Any]] = []
        audit_folders: list[dict[str, Any]] = []
        run_started = time.monotonic()
        processed_folders = 0
        deferred_folders = 0
        for folder, folder_name, sort_field, date_field, window_days, kept_cap in folders:
            if processed_folders and time.monotonic() - run_started >= collect_budget:
                deferred_folders = len(folders) - processed_folders
                progress(
                    "budget",
                    phase="deferred",
                    processed=processed_folders,
                    deferred=deferred_folders,
                )
                break
            folder_started = time.monotonic()
            scan_cap = scan_setting if scan_setting > 0 else kept_cap * 2
            since = (datetime.now() - timedelta(days=window_days)).strftime("%Y-%m-%d %H:%M")
            try:
                progress("folder", folder=folder_name, phase="open")
                display_name = _folder_text(folder, "Name")
                folder_path = _folder_text(folder, "FolderPath")
                items = folder.Items
                try:
                    total = int(getattr(items, "Count", 0) or 0)
                except Exception:
                    total = None
                progress("folder", folder=folder_name, phase="restrict")
                # 更新日時の OR は、大きいフォルダで索引を使わず時間切れになる。
                # まず受信日時だけで絞り、失敗したときだけ更新日時も見る。
                try:
                    items = items.Restrict(f"[{date_field}] >= '{since}'")
                except Exception:
                    try:
                        items = items.Restrict(
                            f"[{date_field}] >= '{since}'"
                            f" OR [LastModificationTime] >= '{since}'"
                        )
                    except Exception:
                        pass
                try:
                    restricted = int(getattr(items, "Count", 0) or 0)
                except Exception:
                    restricted = None
                window_out = (
                    total - restricted if total is not None and restricted is not None else None
                )
                progress("folder", folder=folder_name, phase="restricted", count=restricted)
                # 全件を先に Sort すると、大きいメールボックスで時間切れになる。
                # 期間で絞ってから並べる。並べられなくても取得は続ける。
                # それでも大きいフォルダは Sort 自体が重いので、上限を超えたら省く。
                sort_skipped = False
                if restricted is not None and restricted > 300:
                    sort_skipped = True
                    progress("folder", folder=folder_name, phase="sort_skipped")
                else:
                    try:
                        progress("folder", folder=folder_name, phase="sort")
                        items.Sort(sort_field, True)
                        progress("folder", folder=folder_name, phase="sorted")
                    except Exception:
                        sort_skipped = True
                        progress("folder", folder=folder_name, phase="sort_skipped")
                item = items.GetFirst()
                count = 0
                kept = 0
                non_mail = 0
                sensitivity_skipped = 0
                item_error = 0
                missing_entry_id = 0
                missing_conversation_id = 0
                missing_body: int | None = 0 if body_chars else None
                duplicates = 0
                time_capped = False
                seen_ids: set[str] = set()
                while item is not None and kept < kept_cap and count < scan_cap:
                    if (
                        count
                        and time.monotonic() - folder_started >= folder_time_budget
                    ):
                        time_capped = True
                        progress(
                            "folder",
                            folder=folder_name,
                            phase="time_capped",
                            scanned=count,
                            kept=kept,
                        )
                        break
                    count += 1
                    try:
                        if getattr(item, "Class", 43) != 43:
                            non_mail += 1
                        elif _excluded_sensitivity(item, excluded_sensitivity):
                            sensitivity_skipped += 1
                        else:
                            body = ""
                            body_len = 0
                            body_format = None
                            if body_chars and _sensitivity(item) not in (2, 3):
                                try:
                                    raw_body = str(item.Body or "")
                                    body_len = len(raw_body)
                                    body = raw_body[:body_chars]
                                    body_format = int(getattr(item, "BodyFormat", 0) or 0)
                                except Exception:
                                    body = ""
                            entry_id = str(getattr(item, "EntryID", "") or "")
                            store_id = _store_id(item)
                            internet_id = _internet_message_id(item)
                            message_id, internet_id_hash = _message_id(
                                internet_id, store_id, entry_id
                            )
                            subject = str(getattr(item, "Subject", "") or "")
                            thread_headers = _thread_headers(item, subject)
                            # 仕分け先のフォルダは Exchange の住所解決を省く。
                            # 1件ごとのディレクトリ照会が、全フォルダ取得を遅くしていた。
                            resolve_exchange = folder_name != "other"
                            recipients = _recipients_from_item(
                                item, resolve_exchange=resolve_exchange
                            )
                            to, cc = recipients if recipients is not None else (
                                _recipients(getattr(item, "To", "")),
                                _recipients(getattr(item, "CC", "")),
                            )
                            sender_email, sender_smtp_resolved = _sender_smtp(
                                item, resolve_exchange=resolve_exchange
                            )
                            # 仕分けで送信済みから移したメールは folder が sent でない。
                            # 送信者のアドレスで向きを補い、取れないときだけ役割で決める。
                            is_from_me = _message_is_from_me(
                                folder_name,
                                sender_email,
                                me_emails,
                                str(getattr(item, "SenderName", "") or ""),
                                me_names,
                            )
                            record = {
                                "id": message_id,
                                "subject": subject,
                                "sender_name": str(getattr(item, "SenderName", "") or ""),
                                "sender_email": sender_email,
                                "sender_smtp_resolved": sender_smtp_resolved,
                                "to": to,
                                "cc": cc,
                                "received_at": _iso(getattr(item, "ReceivedTime", None)),
                                "sent_at": _iso(getattr(item, "SentOn", None)),
                                "unread": bool(getattr(item, "Unread", False)),
                                "importance": int(getattr(item, "Importance", 1) or 1),
                                "conversation_id": str(getattr(item, "ConversationID", "") or ""),
                                "conversation_topic": str(getattr(item, "ConversationTopic", "") or ""),
                                "body": body,
                                "entry_id": entry_id,
                                "store_id": store_id,
                                "folder": folder_name,
                                "folder_name": display_name,
                                "folder_path": folder_path,
                                "is_from_me": is_from_me,
                                "due_hint": _task_due(item),
                                "internet_message_id_hash": internet_id_hash,
                                "in_reply_to_hash": thread_headers["in_reply_to_hash"],
                                "references_hashes": thread_headers["references_hashes"],
                                "conversation_index_hash": thread_headers["conversation_index_hash"],
                                "list_id_hash": thread_headers["list_id_hash"],
                                "auto_submitted": thread_headers["auto_submitted"],
                                "precedence_bulk": thread_headers["precedence_bulk"],
                                "forwarded": thread_headers["forwarded"],
                                "last_modified_at": _iso(getattr(item, "LastModificationTime", None)),
                            }
                            if message_id in seen_ids:
                                duplicates += 1
                            else:
                                seen_ids.add(message_id)
                                messages.append(record)
                                kept += 1
                                if not entry_id.strip():
                                    missing_entry_id += 1
                                if not record["conversation_id"].strip():
                                    missing_conversation_id += 1
                                if missing_body is not None and not body.strip():
                                    missing_body += 1
                                if diag_salt:
                                    diagnostics.append(
                                        outlook_diag.message_diag(
                                            {
                                                **record,
                                                "body_len": body_len,
                                                "body_format": body_format,
                                                "attachment_count": int(
                                                    getattr(getattr(item, "Attachments", None), "Count", 0) or 0
                                                ),
                                                "internet_message_id": internet_id,
                                            },
                                            diag_salt,
                                        )
                                    )
                    except Exception:
                        item_error += 1
                    if count % 25 == 0:
                        progress(
                            "folder",
                            folder=folder_name,
                            phase="scan",
                            scanned=count,
                            kept=kept,
                        )
                    item = items.GetNext()
                progress(
                    "folder",
                    folder=folder_name,
                    phase="done",
                    scanned=count,
                    kept=kept,
                )
                remaining = item is not None or time_capped
                if time_capped:
                    cap_reason = "time"
                elif not remaining:
                    cap_reason = "none"
                elif kept >= kept_cap:
                    cap_reason = "kept"
                elif count >= scan_cap:
                    cap_reason = "scan"
                else:
                    cap_reason = "none"
                audit_folders.append(
                    {
                        "role": folder_name,
                        "name": display_name,
                        "path": folder_path,
                        "path_hash": (
                            outlook_diag.diag_hash(diag_salt, folder_path)
                            if diag_salt and folder_path
                            else None
                        ),
                        "window_days": window_days,
                        "max_items": kept_cap,
                        "max_scanned": scan_cap,
                        "total": total,
                        "restricted": restricted,
                        "window_out": window_out,
                        "scanned": count,
                        "kept": kept,
                        # 上限で止まり、まだ次の項目が残っているときだけ true。
                        # ちょうど上限の件数で終わったときは false。
                        "cap_hit": remaining,
                        "cap_reason": cap_reason,
                        "non_mail": non_mail,
                        "sensitivity": sensitivity_skipped,
                        "item_error": item_error,
                        "missing_entry_id": missing_entry_id,
                        "missing_conversation_id": missing_conversation_id,
                        "missing_body": missing_body,
                        "duplicates": duplicates,
                        "sort_skipped": sort_skipped,
                        "time_capped": time_capped,
                        "elapsed_ms": int((time.monotonic() - folder_started) * 1000),
                    }
                )
                processed_folders += 1
            except Exception as exc:
                progress("folder", folder=folder_name, phase="error", error=type(exc).__name__)
                audit_folders.append(
                    {
                        "role": folder_name,
                        "error": type(exc).__name__,
                        "total": None,
                        "restricted": None,
                        "scanned": 0,
                        "kept": 0,
                        "cap_hit": False,
                    }
                )
                processed_folders += 1

        next_offset = folder_offset + processed_folders
        if next_offset >= len(all_folders):
            next_offset = 0
        partial = next_offset != 0

        now = datetime.now().astimezone().replace(microsecond=0).isoformat(timespec="seconds")
        progress("done", kept=len(messages))
        window_days_by_role = _window_days_by_role(read_roles, windows_by_role)
        period_window = (
            max(window_days_by_role.values()) if window_days_by_role else inbox_window
        )
        return {
            "ok": True,
            "messages": messages,
            "diagnostics": diagnostics,
            "audit": {
                # 旧表示との互換。受信の日数と上限を指す。
                "window_days": inbox_window,
                "max_items_per_folder": inbox_max_items,
                "scope": {
                    "declared": declared_roles,
                    "read": read_roles,
                    "unsupported": unsupported_roles,
                },
                "window_days_by_role": window_days_by_role,
                "folders": audit_folders,
                "totals": _audit_totals(audit_folders),
                "collect": {
                    "offset": folder_offset,
                    "next_offset": next_offset,
                    "total_folders": len(all_folders),
                    "processed": processed_folders,
                    "deferred": deferred_folders,
                    "partial": partial,
                },
            },
            "collect_cursor": {
                "offset": next_offset,
                "total": len(all_folders),
                "partial": partial,
            },
            "as_of": now,
            "period_start": (datetime.now() - timedelta(days=period_window)).astimezone().replace(microsecond=0).isoformat(timespec="seconds"),
            "period_end": now,
        }
    except Exception as exc:
        code = "outlook_not_running" if "outlook_not_running" in str(exc) else "com_error"
        return {"ok": False, "error": code, "detail": type(exc).__name__}
    finally:
        if pythoncom is not None:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass


def _calendar(payload: dict[str, Any]) -> dict[str, Any]:
    """予定表を読む。作成、変更、削除はしない。

    件名と場所は、非公開・機密の予定では返さない。
    参加者、添付は読まない。本文は Teams の参加 URL を探すときだけ読む。
    """
    pythoncom = None
    try:
        pythoncom, app = _outlook()
        namespace = app.GetNamespace("MAPI")
        try:
            days = max(1, min(int(payload.get("days_ahead") or 7), 31))
        except (TypeError, ValueError):
            days = 7
        try:
            max_items = max(1, min(int(payload.get("max_items") or 200), 500))
        except (TypeError, ValueError):
            max_items = 200
        folder = namespace.GetDefaultFolder(9)  # olFolderCalendar
        items = folder.Items
        try:
            items.IncludeRecurrences = True
        except Exception:
            pass
        items.Sort("[Start]")
        start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=days)
        fmt = "%Y-%m-%d %H:%M"
        try:
            items = items.Restrict(
                f"[Start] >= '{start.strftime(fmt)}' AND [Start] < '{end.strftime(fmt)}'"
            )
        except Exception:
            pass

        events: list[dict[str, Any]] = []
        private_count = all_day_count = tentative_count = with_location = 0
        teams_url_count = 0
        item = items.GetFirst()
        while item is not None and len(events) < max_items:
            try:
                if getattr(item, "Class", 26) == 26:
                    if int(getattr(item, "MeetingStatus", 0) or 0) == 5:
                        pass  # キャンセルされた予定は出さない
                    else:
                        busy = int(getattr(item, "BusyStatus", 2) or 0)
                        if busy != 0:  # 空き時間の予定は出さない
                            sensitivity = int(getattr(item, "Sensitivity", 0) or 0)
                            private = sensitivity in (2, 3)
                            ticket_refs: list[str] = []
                            online_meeting: dict[str, str] | None = None
                            if private:
                                private_count += 1
                                subject = "予定あり"
                                location = None
                            else:
                                subject = str(getattr(item, "Subject", "") or "")[:120]
                                raw_location = str(getattr(item, "Location", "") or "")[:80]
                                location = raw_location or None
                                if location:
                                    with_location += 1
                                ticket_refs = calendar_links.event_ticket_refs(subject)
                                try:
                                    meeting_url = calendar_links.extract_teams_url(
                                        getattr(item, "Body", "")
                                    )
                                except Exception:
                                    meeting_url = None
                                if meeting_url:
                                    online_meeting = {"provider": "teams", "url": meeting_url}
                                    teams_url_count += 1
                            all_day = bool(getattr(item, "AllDayEvent", False))
                            if all_day:
                                all_day_count += 1
                            tentative = busy == 1
                            if tentative:
                                tentative_count += 1
                            key = str(getattr(item, "GlobalAppointmentID", "") or "") or str(
                                getattr(item, "EntryID", "") or ""
                            )
                            key = f"{key}|{getattr(item, 'Start', '')}"
                            events.append(
                                {
                                    "id": hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
                                    if key.strip("|")
                                    else "",
                                    "start_at": _iso(getattr(item, "Start", None)),
                                    "end_at": _iso(getattr(item, "End", None)),
                                    "subject": subject,
                                    "all_day": all_day,
                                    "private": private,
                                    "tentative": tentative,
                                    "location": location,
                                    "ticket_refs": ticket_refs,
                                    "online_meeting": online_meeting,
                                    "entry_id": str(getattr(item, "EntryID", "") or ""),
                                    "store_id": _store_id(item),
                                }
                            )
            except Exception:
                pass
            item = items.GetNext()

        now = datetime.now().astimezone().replace(microsecond=0).isoformat(timespec="seconds")
        return {
            "ok": True,
            "events": events,
            "as_of": now,
            "private_count": private_count,
            "all_day_count": all_day_count,
            "tentative_count": tentative_count,
            "with_location_count": with_location,
            "teams_url_count": teams_url_count,
        }
    except Exception as exc:
        code = "outlook_not_running" if "outlook_not_running" in str(exc) else "com_error"
        return {"ok": False, "error": code, "detail": type(exc).__name__}
    finally:
        if pythoncom is not None:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass


_OPEN_MAIL_MESSAGE_CLASSES = {
    "note",
    "appointment",
    "meeting",
    "schedule",
    "report",
    "ndr",
    "recall",
    "task",
    "post",
    "other",
}
_OPEN_MAIL_FOLDERS = ((6, "inbox"), (5, "sent"), (16, "drafts"), (4, "outbox"), (3, "deleted"))


def _com_hresult(exc: Exception) -> int | None:
    """COM の HRESULT を返す。例外の文面は返さない。"""
    value = getattr(exc, "hresult", None)
    if value is None and exc.args and isinstance(exc.args[0], int):
        value = exc.args[0]
    try:
        return int(value) & 0xFFFFFFFF
    except (TypeError, ValueError):
        return None


def _is_com_denied(exc: Exception) -> bool:
    """アクセス拒否・操作キャンセルかどうかだけを見る。文面はログに出さない。"""
    if _com_hresult(exc) in (0x80070005, 0x80004004):
        return True
    text = str(exc).lower()
    return any(
        token in text
        for token in (
            "access is denied",
            "access denied",
            "アクセスが拒否",
            "operation was canceled",
            "operation has been canceled",
            "操作はキャンセル",
        )
    )


def _com_code(exc: Exception) -> str:
    """アイテム解決の失敗を、安全な理由コードにする。

    見つからないと確実に言える HRESULT だけを item_not_found にし、
    それ以外の COM 失敗は com_error にする。
    """
    if _is_com_denied(exc):
        return "com_error"
    if isinstance(exc, LookupError):
        return "item_not_found"
    if _com_hresult(exc) in (0x8004010F,):  # MAPI_E_NOT_FOUND
        return "item_not_found"
    return "com_error"


def _attempt(
    stage: str,
    has_store_id: bool,
    started: float,
    *,
    error: str | None = None,
    recovered: bool = False,
    exc: Exception | None = None,
) -> dict[str, Any]:
    """1回の試行を、生の値を持たない形で返す。"""
    attempt: dict[str, Any] = {
        "stage": stage,
        "has_store_id": has_store_id,
        "ok": error is None,
        "recovered": recovered,
        "elapsed_ms": int((time.monotonic() - started) * 1000),
    }
    if error:
        attempt["error"] = error
    if exc is not None:
        attempt["exception"] = type(exc).__name__
        hresult = _com_hresult(exc)
        if hresult is not None:
            attempt["com_hresult"] = f"0x{hresult:08X}"
    return attempt


def _open_mail_message_class(item: Any) -> str | None:
    """MessageClass は IPM の2段目だけに丸める。独自フォーム名は other にする。"""
    try:
        value = str(getattr(item, "MessageClass", "") or "").strip()
    except Exception:
        return None
    if not value:
        return None
    parts = value.split(".")
    token = parts[1].lower() if len(parts) >= 2 and parts[0].upper() == "IPM" else ""
    if token in _OPEN_MAIL_MESSAGE_CLASSES and token != "other":
        return token
    return "other"


def _open_mail_folder(namespace: Any, item: Any) -> str | None:
    """既定フォルダと EntryID を比べ、種別だけを返す。フォルダ名は返さない。"""
    try:
        parent = getattr(item, "Parent", None)
        parent_entry = str(getattr(parent, "EntryID", "") or "")
    except Exception:
        return None
    if not parent_entry:
        return None
    for folder_id, name in _OPEN_MAIL_FOLDERS:
        try:
            folder = namespace.GetDefaultFolder(folder_id)
            if str(getattr(folder, "EntryID", "") or "") == parent_entry:
                return name
        except Exception:
            continue
    return "other"


def _open_mail(payload: dict[str, Any]) -> dict[str, Any]:
    """メールを開く。store_id 付きで失敗したら、store_id なしで1回だけ再試行する。

    返すのは理由コード、試行の要約、安全な種別だけ。
    EntryID、StoreID、件名、本文、例外の文面は返さない。
    """
    pythoncom = None
    entry_id = str(payload.get("entry_id") or "")
    store_id = str(payload.get("store_id") or "")
    has_entry_id = bool(entry_id)
    has_store_id = bool(store_id)
    attempts: list[dict[str, Any]] = []
    if not entry_id:
        return {"ok": False, "error": "bad_request", "attempts": [], "has_entry_id": False, "has_store_id": has_store_id}
    try:
        started = time.monotonic()
        try:
            pythoncom, app = _outlook()
        except Exception as exc:
            code = "outlook_not_running" if "outlook_not_running" in str(exc) else "com_error"
            attempts.append(
                _attempt("outlook", has_store_id, started, error=code, exc=exc)
            )
            return {"ok": False, "error": code, "attempts": attempts, "has_entry_id": has_entry_id, "has_store_id": has_store_id}
        try:
            namespace = app.GetNamespace("MAPI")
        except Exception as exc:
            code = "outlook_not_running" if "outlook_not_running" in str(exc) else "com_error"
            attempts.append(
                _attempt("outlook", has_store_id, started, error=code, exc=exc)
            )
            return {
                "ok": False,
                "error": code,
                "attempts": attempts,
                "has_entry_id": has_entry_id,
                "has_store_id": has_store_id,
            }
        item = None
        first_failed = False
        if store_id:
            started = time.monotonic()
            try:
                item = namespace.GetItemFromID(entry_id, store_id)
                if item is None:
                    raise LookupError("item_not_found")
                attempts.append(_attempt("item_resolve", True, started))
            except Exception as exc:
                first_failed = True
                attempts.append(
                    _attempt("item_resolve", True, started, error=_com_code(exc), exc=exc)
                )
        if item is None:
            started = time.monotonic()
            try:
                item = namespace.GetItemFromID(entry_id)
                if item is None:
                    raise LookupError("item_not_found")
                attempts.append(
                    _attempt("item_resolve", False, started)
                )
            except Exception as exc:
                code = _com_code(exc)
                attempts.append(_attempt("item_resolve", False, started, error=code, exc=exc))
                result: dict[str, Any] = {
                    "ok": False,
                    "error": code,
                    "attempts": attempts,
                    "has_entry_id": has_entry_id,
                    "has_store_id": has_store_id,
                }
                if code == "item_not_found":
                    result["subreason"] = "deleted_or_moved"
                return result
        if first_failed and attempts:
            attempts[0]["error"] = "store_mismatch"
            attempts[0]["recovered"] = True
        message_class = _open_mail_message_class(item)
        folder = _open_mail_folder(namespace, item)
        started = time.monotonic()
        try:
            item.Display()
            attempts.append(_attempt("display", False, started))
        except Exception as exc:
            code = "display_denied" if _is_com_denied(exc) else "com_error"
            attempts.append(_attempt("display", False, started, error=code, exc=exc))
            return {
                "ok": False,
                "error": code,
                "attempts": attempts,
                "has_entry_id": has_entry_id,
                "has_store_id": has_store_id,
                "message_class": message_class,
                "folder": folder,
            }
        return {
            "ok": True,
            "recovered": first_failed,
            "attempts": attempts,
            "has_entry_id": has_entry_id,
            "has_store_id": has_store_id,
            "message_class": message_class,
            "folder": folder,
        }
    finally:
        if pythoncom is not None:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass


def _folders(payload: dict[str, Any]) -> dict[str, Any]:
    """設定画面に出す、取得できるフォルダの一覧。本文は読まない。"""
    pythoncom = None
    try:
        pythoncom, app = _outlook()
        namespace = app.GetNamespace("MAPI")
        windows = {"inbox": 7, "sent": 7, "other": 7}
        caps = {"inbox": 1, "sent": 1, "other": 1}
        specs = _folder_specs(
            namespace,
            ["all"],
            windows,
            caps,
            skip_system_folders=bool(payload.get("skip_system_folders", True)),
        )
        folders: list[dict[str, Any]] = []
        seen: set[str] = set()
        for folder, role, _, _, _, _ in specs:
            path = _folder_text(folder, "FolderPath") or _folder_text(folder, "Name")
            if not path or path in seen:
                continue
            seen.add(path)
            folders.append(
                {
                    "path": path,
                    "name": _folder_text(folder, "Name"),
                    "role": role,
                }
            )
        return {"ok": True, "folders": folders}
    except Exception as exc:
        code = "outlook_not_running" if "outlook_not_running" in str(exc) else "com_error"
        return {"ok": False, "error": code, "detail": type(exc).__name__}
    finally:
        if pythoncom is not None:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass


def _archive_folder(folder: Any) -> bool:
    text = " ".join(
        str(getattr(folder, attr, "") or "") for attr in ("Name", "FolderPath")
    ).lower()
    return any(token in text for token in ("archive", "アーカイブ"))


def _archive_record(
    item: Any,
    *,
    folder_name: str,
    folder_path: str,
    body_chars: int,
    me_emails: set[str],
    me_names: set[str],
) -> dict[str, Any] | None:
    try:
        if getattr(item, "Class", 43) != 43:
            return None
        body = ""
        try:
            body = str(item.Body or "")[:body_chars]
        except Exception:
            body = ""
        entry_id = str(getattr(item, "EntryID", "") or "")
        store_id = _store_id(item)
        internet_id = _internet_message_id(item)
        message_id, internet_id_hash = _message_id(internet_id, store_id, entry_id)
        if not message_id:
            return None
        subject = str(getattr(item, "Subject", "") or "")
        recipients = _recipients_from_item(item, resolve_exchange=False)
        to, cc = recipients if recipients is not None else (
            _recipients(getattr(item, "To", "")),
            _recipients(getattr(item, "CC", "")),
        )
        sender_email, _ = _sender_smtp(item, resolve_exchange=False)
        sender_name = str(getattr(item, "SenderName", "") or "")
        is_from_me = _message_is_from_me(
            folder_name, sender_email, me_emails, sender_name, me_names
        )
        return {
            "id": message_id,
            "thread_id": str(getattr(item, "ConversationID", "") or ""),
            "subject": subject,
            "sender_name": sender_name,
            "sender_email": sender_email,
            "to_text": "; ".join(to),
            "cc_text": "; ".join(cc),
            "received_at": _iso(getattr(item, "ReceivedTime", None)),
            "sent_at": _iso(getattr(item, "SentOn", None)),
            "folder": folder_name,
            "folder_path": folder_path,
            "body": body,
            "entry_id": entry_id,
            "store_id": store_id,
            "internet_message_id_hash": internet_id_hash,
            "in_reply_to_hash": _thread_headers(item, subject)["in_reply_to_hash"],
            "is_from_me": is_from_me,
            "unread": bool(getattr(item, "Unread", False)),
            "importance": int(getattr(item, "Importance", 1) or 1),
        }
    except Exception:
        return None


def _archive_collect(payload: dict[str, Any]) -> dict[str, Any]:
    """全フォルダを、時間で区切りながら検索用の SQLite へ保存する。"""
    from . import mail_archive

    db_path = str(payload.get("archive_db") or "")
    if not db_path:
        return {"ok": False, "error": "archive_db_missing"}
    pythoncom = None
    progress = _progress_writer(payload)
    try:
        pythoncom, app = _outlook()
        namespace = app.GetNamespace("MAPI")
        read_roles = ["all"]
        window = 7
        max_items = 500
        windows = {"inbox": window, "sent": window, "other": window}
        caps = {"inbox": max_items, "sent": max_items, "other": max_items}
        folders = [
            spec
            for spec in _folder_specs(
                namespace,
                read_roles,
                windows,
                caps,
                skip_system_folders=True,
                selected_paths=payload.get("folder_paths"),
            )
            if not _archive_folder(spec[0])
        ]
        if not folders:
            return {"ok": True, "done": True, "stored": 0, "scanned": 0, "folders": 0}
        cursor = mail_archive.load_cursor(Path(db_path))
        folder_index = min(
            cursor.get("folder_index", 0), max(0, len(folders) - 1)
        )
        item_offset = cursor.get("item_offset", 0)
        if cursor.get("total_folders", 0) != len(folders):
            folder_index = 0
            item_offset = 0
        body_chars = _clamped_int(payload.get("body_excerpt_chars"), 50000, 1000, 100000)
        batch_size = _clamped_int(payload.get("archive_batch_size"), 50, 1, 200)
        collect_budget = _clamped_int(payload.get("collect_budget_seconds"), 80, 20, 600)
        folder_budget = _clamped_int(
            payload.get("folder_time_budget_seconds"), 30, 10, 120
        )
        me_emails = {
            str(value).strip().lower()
            for value in payload.get("me_emails") or []
            if str(value).strip()
        }
        me_names = {
            str(value).strip()
            for value in payload.get("me_names") or []
            if str(value).strip()
        }
        started = time.monotonic()
        scanned = 0
        stored = 0
        current_index = folder_index
        batch: list[dict[str, Any]] = []
        for index in range(folder_index, len(folders)):
            if time.monotonic() - started >= collect_budget:
                break
            folder, folder_name, sort_field, date_field, _, _ = folders[index]
            folder_path = _folder_text(folder, "FolderPath")
            progress("archive", phase="folder", folder=folder_name)
            try:
                items = folder.Items
                # 全件の Sort は大きいフォルダで時間切れになる。
                # 保管は全件を順に読むので、並べ替えずに位置で再開する。
                start = item_offset + 1 if index == folder_index else 1
                try:
                    item = items.Item(start)
                except Exception:
                    item = items.GetFirst()
                    for _ in range(max(0, start - 1)):
                        if item is None:
                            break
                        item = items.GetNext()
                count = 0
                folder_started = time.monotonic()
                while item is not None:
                    if (
                        count
                        and time.monotonic() - folder_started >= folder_budget
                    ):
                        break
                    count += 1
                    scanned += 1
                    record = _archive_record(
                        item,
                        folder_name=folder_name,
                        folder_path=folder_path,
                        body_chars=body_chars,
                        me_emails=me_emails,
                        me_names=me_names,
                    )
                    if record is not None:
                        batch.append(record)
                        if len(batch) >= batch_size:
                            stored += mail_archive.upsert_messages(Path(db_path), batch)
                            batch = []
                    item_offset += 1
                    item = items.GetNext()
                    if time.monotonic() - started >= collect_budget:
                        break
                if batch:
                    stored += mail_archive.upsert_messages(Path(db_path), batch)
                    batch = []
                if item is None:
                    item_offset = 0
                    current_index = index + 1
                    mail_archive.save_cursor(
                        Path(db_path),
                        folder_index=current_index,
                        item_offset=0,
                        total_folders=len(folders),
                        cycle=cursor.get("cycle", 0),
                    )
                else:
                    mail_archive.save_cursor(
                        Path(db_path),
                        folder_index=index,
                        item_offset=item_offset,
                        total_folders=len(folders),
                        cycle=cursor.get("cycle", 0),
                    )
                    break
            except Exception:
                # 1フォルダの失敗で全体を止めない。次回は次のフォルダから読む。
                item_offset = 0
                current_index = index + 1
                mail_archive.save_cursor(
                    Path(db_path),
                    folder_index=index + 1,
                    item_offset=0,
                    total_folders=len(folders),
                    cycle=cursor.get("cycle", 0),
                )
        done = current_index >= len(folders) and item_offset == 0
        if done:
            mail_archive.save_cursor(
                Path(db_path),
                folder_index=0,
                item_offset=0,
                total_folders=len(folders),
                cycle=cursor.get("cycle", 0) + 1,
            )
        progress("archive", phase="done", scanned=scanned, stored=stored)
        return {
            "ok": True,
            "done": done,
            "stored": stored,
            "scanned": scanned,
            "folders": len(folders),
            "partial": not done,
        }
    except Exception as exc:
        code = "outlook_not_running" if "outlook_not_running" in str(exc) else "com_error"
        return {"ok": False, "error": code, "detail": type(exc).__name__}
    finally:
        if pythoncom is not None:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        payload = {}
    mode = str(payload.get("mode") or "collect")
    if mode == "probe":
        result = _probe()
    elif mode == "account":
        result = _account()
    elif mode == "calendar":
        result = _calendar(payload)
    elif mode == "open_mail":
        result = _open_mail(payload)
    elif mode == "archive":
        result = _archive_collect(payload)
    elif mode == "folders":
        result = _folders(payload)
    else:
        result = _collect(payload)
    sys.stdout.write(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
