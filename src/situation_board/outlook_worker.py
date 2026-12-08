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


def _smtp_address(recipient: Any) -> str:
    """受信者から SMTP アドレスを取る。取れなければ空文字。"""
    try:
        value = recipient.PropertyAccessor.GetProperty(
            "http://schemas.microsoft.com/mapi/proptag/0x39FE001F"
        )
        if value:
            return str(value).strip()
    except Exception:
        pass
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


def _sender_smtp(item: Any) -> tuple[str, bool]:
    """送信者の SMTP アドレスと、解決できたかを返す。"""
    try:
        sender = item.Sender
    except Exception:
        sender = None
    if sender is not None:
        address = _smtp_address(sender)
        if address and "@" in address:
            return address, True
    return str(getattr(item, "SenderEmailAddress", "") or "").strip(), False


def _smtp_sender(item: Any) -> str:
    """送信者の SMTP アドレスを取る。取れなければ SenderEmailAddress を返す。"""
    return _sender_smtp(item)[0]


def _recipients_from_item(item: Any) -> tuple[list[str], list[str]] | None:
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
            address = _smtp_address(recipient)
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
        windows_by_role = {"inbox": inbox_window, "sent": sent_window}
        max_items_by_role = {"inbox": inbox_max_items, "sent": sent_max_items}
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
        read_roles = [role for role in declared_roles if role in _FOLDER_ROLES]
        unsupported_roles = [role for role in declared_roles if role not in _FOLDER_ROLES]
        folders = [
            (folder_id, role, sort_field, date_field, windows_by_role[role], max_items_by_role[role])
            for role in read_roles
            for folder_id, sort_field, date_field in (_FOLDER_ROLES[role],)
        ]
        messages: list[dict[str, Any]] = []
        diag_salt = str(payload.get("diag_salt") or "")
        diagnostics: list[dict[str, Any]] = []
        audit_folders: list[dict[str, Any]] = []
        for folder_id, folder_name, sort_field, date_field, window_days, kept_cap in folders:
            scan_cap = scan_setting if scan_setting > 0 else kept_cap * 2
            since = (datetime.now() - timedelta(days=window_days)).strftime("%Y-%m-%d %H:%M")
            try:
                progress("folder", folder=folder_name, phase="open")
                folder = namespace.GetDefaultFolder(folder_id)
                display_name = _folder_text(folder, "Name")
                folder_path = _folder_text(folder, "FolderPath")
                items = folder.Items
                try:
                    total = int(getattr(items, "Count", 0) or 0)
                except Exception:
                    total = None
                progress("folder", folder=folder_name, phase="restrict")
                try:
                    items = items.Restrict(
                        f"[{date_field}] >= '{since}' OR [LastModificationTime] >= '{since}'"
                    )
                except Exception:
                    try:
                        items = items.Restrict(f"[{date_field}] >= '{since}'")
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
                sort_skipped = False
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
                seen_ids: set[str] = set()
                while item is not None and kept < kept_cap and count < scan_cap:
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
                            recipients = _recipients_from_item(item)
                            to, cc = recipients if recipients is not None else (
                                _recipients(getattr(item, "To", "")),
                                _recipients(getattr(item, "CC", "")),
                            )
                            sender_email, sender_smtp_resolved = _sender_smtp(item)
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
                                "is_from_me": folder_name == "sent",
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
                remaining = item is not None
                if not remaining:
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
                    }
                )
            except Exception as exc:
                progress("folder", folder=folder_name, phase="error", error=type(exc).__name__)
                return {"ok": False, "error": "com_error", "detail": f"{folder_name}:{type(exc).__name__}"}

        now = datetime.now().astimezone().replace(microsecond=0).isoformat(timespec="seconds")
        progress("done", kept=len(messages))
        window_days_by_role = {
            role: windows_by_role[role] for role in read_roles
        }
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
    else:
        result = _collect(payload)
    sys.stdout.write(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
