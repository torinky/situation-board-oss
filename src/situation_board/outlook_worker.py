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


def _message_id(internet_id: str, store_id: str, entry_id: str) -> tuple[str, str | None]:
    """安定したメール ID を返す。InternetMessageID があればそれを優先する。"""
    if internet_id:
        digest = hashlib.sha1(("mid:" + internet_id).encode("utf-8")).hexdigest()[:16]
        return f"mail:{digest}", digest
    digest = hashlib.sha1((store_id + ":" + entry_id).encode("utf-8")).hexdigest()[:16]
    return f"mail:{digest}", None


def _sensitivity(item: Any) -> int:
    """機密区分を読む。取れなければ通常扱い。"""
    try:
        return int(getattr(item, "Sensitivity", 0) or 0)
    except Exception:
        return 0


def _excluded_sensitivity(item: Any, excluded: set[int]) -> bool:
    return _sensitivity(item) in excluded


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
        max_items = max(1, min(int(payload.get("max_items_per_folder") or 200), 500))
        body_chars = max(0, min(int(payload.get("body_excerpt_chars") or 2000), 5000))
        overlap = max(0, min(int(payload.get("overlap_days") or 2), 30))
        excluded_sensitivity: set[int] = set()
        for value in payload.get("exclude_sensitivity") or []:
            try:
                excluded_sensitivity.add(int(value))
            except (TypeError, ValueError):
                pass
        since = (datetime.now() - timedelta(days=overlap)).strftime("%Y-%m-%d %H:%M")
        messages: list[dict[str, Any]] = []
        diag_salt = str(payload.get("diag_salt") or "")
        diagnostics: list[dict[str, Any]] = []

        folders = [(6, "inbox", "[ReceivedTime]", "ReceivedTime"), (5, "sent", "[SentOn]", "SentOn")]
        for folder_id, folder_name, sort_field, date_field in folders:
            try:
                progress("folder", folder=folder_name, phase="open")
                folder = namespace.GetDefaultFolder(folder_id)
                items = folder.Items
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
                    restrained = int(getattr(items, "Count", 0) or 0)
                except Exception:
                    restrained = None
                progress("folder", folder=folder_name, phase="restricted", count=restrained)
                # 全件を先に Sort すると、大きいメールボックスで時間切れになる。
                # 期間で絞ってから並べる。並べられなくても取得は続ける。
                try:
                    progress("folder", folder=folder_name, phase="sort")
                    items.Sort(sort_field, True)
                    progress("folder", folder=folder_name, phase="sorted")
                except Exception:
                    progress("folder", folder=folder_name, phase="sort_skipped")
                item = items.GetFirst()
                count = 0
                while item is not None and count < max_items:
                    count += 1
                    try:
                        if getattr(item, "Class", 43) == 43 and not _excluded_sensitivity(
                            item, excluded_sensitivity
                        ):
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
                            recipients = _recipients_from_item(item)
                            to, cc = recipients if recipients is not None else (
                                _recipients(getattr(item, "To", "")),
                                _recipients(getattr(item, "CC", "")),
                            )
                            record = {
                                "id": message_id,
                                "subject": str(getattr(item, "Subject", "") or ""),
                                "sender_name": str(getattr(item, "SenderName", "") or ""),
                                "sender_email": str(getattr(item, "SenderEmailAddress", "") or ""),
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
                                "is_from_me": folder_name == "sent",
                                "due_hint": _task_due(item),
                                "internet_message_id_hash": internet_id_hash,
                                "last_modified_at": _iso(getattr(item, "LastModificationTime", None)),
                            }
                            messages.append(record)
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
                        pass
                    if count % 25 == 0:
                        progress(
                            "folder",
                            folder=folder_name,
                            phase="scan",
                            scanned=count,
                            kept=len(messages),
                        )
                    item = items.GetNext()
                progress(
                    "folder",
                    folder=folder_name,
                    phase="done",
                    scanned=count,
                    kept=len(messages),
                )
            except Exception as exc:
                progress("folder", folder=folder_name, phase="error", error=type(exc).__name__)
                return {"ok": False, "error": "com_error", "detail": f"{folder_name}:{type(exc).__name__}"}

        now = datetime.now().astimezone().replace(microsecond=0).isoformat(timespec="seconds")
        progress("done", kept=len(messages))
        return {
            "ok": True,
            "messages": messages,
            "diagnostics": diagnostics,
            "as_of": now,
            "period_start": (datetime.now() - timedelta(days=overlap)).astimezone().replace(microsecond=0).isoformat(timespec="seconds"),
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


def _open_mail(payload: dict[str, Any]) -> dict[str, Any]:
    pythoncom = None
    try:
        pythoncom, app = _outlook()
        namespace = app.GetNamespace("MAPI")
        entry_id = str(payload.get("entry_id") or "")
        store_id = str(payload.get("store_id") or "")
        if not entry_id:
            return {"ok": False, "error": "bad_request"}
        item = namespace.GetItemFromID(entry_id, store_id) if store_id else namespace.GetItemFromID(entry_id)
        item.Display()
        return {"ok": True}
    except Exception as exc:
        return {"ok": False, "error": "com_error", "detail": str(exc)[:300]}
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
