"""本人が確認した受信回答を通常コメントとして1件だけ追加する。"""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
import threading
import time
import unicodedata
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from itertools import islice
from urllib import error, request

from . import ticket_share
from .config import source_config
from .ticket_source import TicketError, address, digest, positive, rows


@dataclass(frozen=True)
class Target:
    config: dict
    feed: dict
    item: dict
    reply: str
    received: str
    source: str
    version: str
    sender: str
    email: str

    def header(self, include_address=True):
        address = f" <{self.email}>" if include_address else ""
        stamp = ticket_share._time(self.received).strftime("%Y/%m/%d %H:%M %z")
        return f"メールで受領｜送信者：{self.sender}{address}｜受信：{stamp}"


HEADER = "メールで受領｜送信者："
EMAIL = re.compile(r"[A-Za-z0-9_+-]+(?:\.[A-Za-z0-9_+-]+)*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")


def check_sender(name, email):
    if (not isinstance(name, str) or not name.strip() or len(name) > 120
            or (email is not None and (not isinstance(email, str) or len(email) > 254 or not EMAIL.fullmatch(email)))
            or any(c in "@<>|\x60[]\\" or unicodedata.category(c)[0] == "C" or c in "\u2028\u2029"
                   for c in unicodedata.normalize("NFKC", name))):
        raise ValueError("sender")


def allowed(config, feed, item):
    service = feed.get("service")
    if service not in ("redmine", "gitlab"):
        return False
    cfg = source_config(config, service)
    permit = cfg.get("comment_target")
    if not isinstance(permit, dict) or type(permit.get("user_id")) is not int or permit["user_id"] <= 0:
        return False
    if "api_key_env" in permit and permit["api_key_env"] != ticket_share.settings_view(config)[service]["api_key_env"]:
        return False
    base = address(permit.get("base_url"))
    identity_base = base.removesuffix("/api/v4") if service == "gitlab" else base
    projects = permit.get("project_ids")
    return bool(base and base == feed.get("base_url") and isinstance(projects, list)
                and any(type(pid) is int and pid == item["project_id"] for pid in projects)
                and digest(service, identity_base, permit["user_id"]) == feed.get("connection"))


def target(config, feed, item, thread, answer, version):
    reply = thread.get("latest_received_excerpt")
    received = thread.get("latest_received_at")
    if (not allowed(config, feed, item) or not isinstance(reply, str) or not reply.strip() or len(reply) >= 400
            or not isinstance(received, str) or thread.get("hidden") or item.get("closed") is not False
            or item.get("as_of") or not answer or not answer.get("latest") or not answer.get("answer")):
        raise ValueError("reply")
    ticket_share._time(received)
    sender, email = thread.get("sender_name"), thread.get("sender_email")
    check_sender(sender, email)
    if not email:
        raise ValueError("sender")
    sender = sender.strip()
    key = digest("reply", answer["key"])
    snapshot = digest(feed["connection"], item["key"], item["project_id"], item["number"], item["id"],
                      item["title"], thread["id"], received, reply, key, answer.get("answer_hash"), version,
                      sender, email)
    return Target(config, feed, item, reply, received, key, snapshot, sender, email)


# AI が省略してよい文を挨拶に絞る。否定・条件を含め本文の一部だけを切り出さない。
GREETING = re.compile(r"(?:いつも)?(?:お世話になっております|お疲れさまです|お疲れ様です|"
                      r"(?:ご連絡|ご確認|ご返信)?ありがとうございます|(?:どうぞ)?よろしくお願い(?:いた)?します)[。！!]*")


def compose(config, text):
    parts = sentences(text)
    result = ticket_share._ask(config, "ticket_comment", {"sentences": dict(enumerate(parts))})
    selected = result.get("keep")
    if (not isinstance(selected, list) or not selected
            or any(type(i) is not int or i < 0 or i >= len(parts) for i in selected)
            or sorted(set(selected)) != selected
            or any(not GREETING.fullmatch(p) for i, p in enumerate(parts) if i not in selected)):
        return text, False
    breaks = result.get("break_before", [])
    if not isinstance(breaks, list) or any(type(i) is not int or i not in selected for i in breaks):
        return text, False
    return "".join(("\n" if i in breaks else "") + parts[i] for i in selected).strip(), True


def checked_text(text):
    if not isinstance(text, str):
        raise ValueError("text")
    text = text.replace("\r\n", "\n").strip()
    normalized = unicodedata.normalize("NFKC", text)
    if (not text or len(text) > 1000 or "@" in normalized or re.search(r"(?m)^\s*/", normalized)
            or unicodedata.normalize("NFKC", HEADER) in normalized
            or any(unicodedata.category(c) in {"Cc", "Cf", "Cs"} and c != "\n" for c in text)):
        raise ValueError("text")
    return text


def add_note(source, item, text):
    """送信はこの1回だけ。リダイレクトと自動再送をしない。"""
    if text.startswith(HEADER):
        header, _, content = text.partition("\n\n")
        fields = re.fullmatch(r"メールで受領｜送信者：([^<>｜\n]+?)(?: <([^<>]+)>)?｜受信：\d{4}/\d\d/\d\d \d\d:\d\d [+-]\d{4}", header)
        if not fields:
            raise ValueError("header")
        check_sender(fields[1], fields[2])
        checked_text(content)
    else:
        text = checked_text(text)
    pid, number = positive(item["project_id"]), positive(item["number"])
    if source.gitlab:
        path = f"/projects/{pid}/issues/{number}/notes"
        method, auth, data = "POST", "PRIVATE-TOKEN", {"body": text}
    else:
        path = f"/issues/{number}.json"
        method, auth, data = "PUT", "X-Redmine-API-Key", {"issue": {"notes": text}}
    req = request.Request(source.api + path, method=method, data=json.dumps(data).encode("utf-8"),
                          headers={auth: source.token, "Content-Type": "application/json", "Accept": "application/json"})
    with source.opener.open(req, timeout=15) as response:
        if source.gitlab and response.status == 201:
            return positive(json.loads(response.read(1024 * 1024))["id"])
        if not source.gitlab and response.status in (200, 204):
            return None
        raise TicketError("response")


def read_history(t):
    item = t.item
    pid, number = item["project_id"], item["number"]
    source = ticket_share._source(t.config, t.feed, pid)
    issue = source.detail(pid, number)
    if positive(issue["id"]) != item["id"]:
        raise ValueError("identity")
    if source.gitlab:
        if issue.get("state") != "opened":
            raise ValueError("closed")
        history = source.pages(f"/projects/{pid}/issues/{number}/notes", "", order_by="updated_at", sort="desc")
        notes = list(islice(history, 300))
        if len(notes) == 300 and source.next_page != "":
            raise ValueError("incomplete")
    else:
        source.statuses()
        if source.closed.get(issue["status"]["id"]) is not False:
            raise ValueError("closed")
        notes = rows(issue["journals"])
    title = issue["title" if source.gitlab else "subject"]
    if " ".join(title.split())[:240] != item["title"]:
        raise ValueError("title")
    return source, notes, digest(issue, notes)


def body(note):
    return (note.get("body") or note.get("notes") or "").replace("\r\n", "\n").strip()


def content(note):
    return ticket_share.comment_content(body(note))


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[。！？!?])|\n+|(?<=\.)\s+", text) if s.strip()]


def normalized(text):
    # 符号、不等号、小数点の違いは残す。
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).removesuffix("。")


def known_sentences(notes):
    return {normalized(s): s for n in notes if not n.get("system") for s in sentences(content(n))}


def supports(left, right):
    """話題や数字の一致だけで変更点を消さない。"""
    if ticket_share._changed(left, right):
        return False
    for word in ("禁止", "不要", "必要", "取消", "中止", "変更", "延期", "未", "不可", "以外", "仮", "予定", "取り消", "保留",
                 "場合", "ただし", "条件", "除く", "否", "中断", "停止", "追加", "再開", "再送", "ください"):
        if (word in left) != (word in right):
            return False
    a, b = (set(re.findall(r"[一-龠ァ-ヶA-Za-z]", s)) for s in (left, right))
    return len(a & b) >= 2 and len(a & b) >= len(a) * .45


def delta(t, notes):
    parts = sentences(t.reply)
    known = known_sentences(notes)
    covered = {i: (known[normalized(s)], False) for i, s in enumerate(parts) if normalized(s) in known}
    candidates = {i: s for i, s in enumerate(parts) if i not in covered and not GREETING.fullmatch(s)}
    # 完全一致は取得済みの全履歴、意味の比較は受信前後と直近に限定する。
    times = (ticket_share._time(t.received), datetime.now(timezone.utc))
    recent = []
    for n in notes:
        if n.get("system") or not content(n):
            continue
        stamps = [ticket_share._time(n[k]) for k in ("created_at", "updated_at", "created_on", "updated_on") if n.get(k)]
        if not stamps:
            raise ValueError("incomplete")
        distance = min(abs(center-stamp) for center in times for stamp in stamps)
        if distance <= timedelta(hours=72):
            recent.extend((distance, s) for s in sentences(content(n)) if 0 < len(s) <= 400)
    history = dict(enumerate(s for _, s in sorted(recent, key=lambda row: row[0])[:20]))
    if candidates and history:
        result = ticket_share._ask(t.config, "ticket_delta", {"sentences": candidates, "history": history})
        pairs = result.get("covered")
        if isinstance(pairs, list):
            for pair in pairs:
                if (not isinstance(pair, list) or len(pair) != 2 or any(type(i) is not int for i in pair)
                        or pair[0] not in candidates or pair[1] not in history):
                    continue
                i, j = pair
                if supports(parts[i], history[j]):
                    covered[i] = (history[j], True)
    proof = [{"sentence": parts[i], "evidence": evidence, "semantic": semantic}
             for i, (evidence, semantic) in sorted(covered.items()) if not GREETING.fullmatch(parts[i])]
    if all(i in covered or GREETING.fullmatch(s) for i, s in enumerate(parts)):
        return "", proof
    remaining = "\n".join(s for i, s in enumerate(parts) if i not in covered)
    return remaining if covered else t.reply, proof


def compare(t, notes, text, use_ai=True):
    # 投稿直前には受信時刻のほか、実行時刻に近いコメントも落とさない。
    now = datetime.now(timezone.utc)
    received = ticket_share._time(t.received)
    notes = [{"body": content(n), "created_at": n.get("created_at") or n.get("created_on"),
              "updated_at": n.get("updated_at") or n.get("updated_on")} for n in notes if not n.get("system")]
    selected = []
    for note in notes:
        if note.get("system") or not body(note):
            continue
        created = note.get("created_at") or note.get("created_on")
        edited = note.get("updated_at") or note.get("updated_on") or created
        if not created or not edited:
            raise ValueError("incomplete")
        times = [ticket_share._time(d) for d in (created, edited)]
        if any(abs(d-now) <= timedelta(hours=72) for d in times) and all(
                abs(d-received) > timedelta(hours=72) for d in times):
            selected.append(note)
    result = ticket_share.compare(t.config, text, t.received, notes, use_ai=use_ai)
    if selected:
        fresh = ticket_share.compare(t.config, text, now.isoformat(), selected, use_ai=use_ai)
        result["matches"].extend(fresh["matches"])
        result["complete"] &= fresh["complete"]
    if not result["complete"]:
        raise ValueError("incomplete")
    return result["matches"]


def identical(text, notes):
    return any(not n.get("system") and normalized(content(n)) == normalized(text) for n in notes)


def receipt(source, before, after, note_id, text):
    previous = {n["id"] for n in before}
    for note in after:
        if note.get("system") or note["id"] in previous or (note_id and note["id"] != note_id):
            continue
        author = note.get("author" if source.gitlab else "user") or {}
        if author.get("id") == source.user_id and body(note) == text:
            return digest(note["id"])
    return None


class CommentFlow:
    """1回限りの確認キーと、この端末の送信済み・結果不明の記録を分ける。"""

    def __init__(self, connect):
        self.connect = connect
        self.lock = threading.Lock()
        self.tickets = {}

    def _issue(self, action, target, history, text, matches, covered):
        token = secrets.token_urlsafe(32)
        with self.lock:
            now = time.monotonic()
            self.tickets = {k: v for k, v in self.tickets.items() if v["until"] > now}
            if len(self.tickets) >= 24:
                self.tickets.pop(next(iter(self.tickets)))
            self.tickets[token] = {"until": now+600, "version": target.version, "action": action,
                                   "history": history, "text": text, "matches": matches, "covered": covered}
        return token

    def _get(self, token, action, target):
        with self.lock:
            saved = self.tickets.get(token)
            if not saved or saved["until"] <= time.monotonic() or saved["version"] != target.version or (
                    action != saved["action"]):
                raise ValueError("expired")
            if action == "send":
                del self.tickets[token]
            return saved

    def run(self, action, args, current):
        if action not in {"draft", "review", "send"}:
            raise ValueError("action")
        t = current()
        if action == "draft" and "version" in args and args["version"] != t.version:
            raise ValueError("changed")
        if action != "draft":
            saved = self._get(args.get("token"), action, t)
        with closing(self.connect(t.config)) as db:
            row = db.execute("SELECT status,target_key FROM work_comment WHERE answer_key=?", (t.source,)).fetchone()
            if row:
                return {"status": row[0] if row[1] == t.item["key"] else "other"}
        source, notes, history = read_history(t)
        if action != "draft" and saved["history"] != history:
            return {"status": "changed"}
        if action == "send":
            if set(args) != {"token"}:
                raise ValueError("fields")
            return self._send(t, current, source, notes, saved["text"])
        if action == "draft":
            matches = compare(t, notes, t.reply, use_ai=False)
            remaining, covered = delta(t, notes)
            if not remaining or identical(t.reply, notes):
                return {"status": "duplicate", "covered": covered}
            text, ai = compose(t.config, remaining)
            include = True
        else:
            if args.keys() - {"token", "text", "distinct", "include_address"}:
                raise ValueError("fields")
            include = args.get("include_address", True)
            if type(include) is not bool:
                raise ValueError("address")
            text = checked_text(args.get("text"))
            matches = list(saved["matches"])
            covered = saved["covered"]
            if text != saved["text"]:
                for match in compare(t, notes, text, use_ai=False):
                    if match not in matches:
                        matches.append(match)
            ai = False
        known = known_sentences(notes)
        known.update({normalized(entry["sentence"]): entry["evidence"] for entry in covered})
        if identical(text, notes) or any(normalized(s) in known for s in sentences(text)):
            return {"status": "duplicate", "covered": covered}
        if current().version != t.version:
            raise ValueError("changed")
        result = {"status": action, "text": text, "matches": matches, "covered": covered,
                  "header": t.header(include), "without_address": t.header(False), "ai": ai}
        if action == "review" and (matches or covered) and (
                args.get("distinct") is not True or matches != saved["matches"]):
            result["status"] = "similar"
        if result["status"] == "review":
            result["full_text"] = t.header(include) + "\n\n" + text
            result["token"] = self._issue("send", t, history, result["full_text"], matches, covered)
        else:
            result["token"] = self._issue("review", t, history, text, matches, covered)
        return result

    def _send(self, t, current, source, notes, text):
        if not any(text.startswith(t.header(include) + "\n\n") for include in (False, True)):
            raise ValueError("sender")
        checked_text(text.split("\n\n", 1)[1])
        if identical(text, notes) or identical(t.reply, notes):
            return {"status": "duplicate"}
        if current().version != t.version:
            raise ValueError("changed")
        # このトランザクションを外部通信より前に確定する。途中終了でも自動再送しない。
        with closing(self.connect(t.config)) as db, db:
            reserved = db.execute("INSERT OR IGNORE INTO work_comment VALUES (?,?,?,'unknown',NULL)",
                                  (t.source, t.item["key"], digest(text)))
            if not reserved.rowcount:
                return {"status": "unknown"}
        try:
            note_id = add_note(source, t.item, text)
            _, after, _ = read_history(t)
            new = receipt(source, notes, after, note_id, text)
            if new:
                with closing(self.connect(t.config)) as db, db:
                    db.execute("UPDATE work_comment SET status='posted', receipt=? WHERE answer_key=?", (new, t.source))
                return {"status": "posted"}
        except error.HTTPError as exc:
            exc.close()
            if exc.code in (400, 401, 403, 404, 422):
                with closing(self.connect(t.config)) as db, db:
                    db.execute("DELETE FROM work_comment WHERE answer_key=? AND status='unknown'", (t.source,))
                return {"status": "denied"}
        except (TicketError, OSError, HTTPException, ValueError, KeyError, TypeError, sqlite3.Error, AttributeError):
            pass
        return {"status": "unknown"}
