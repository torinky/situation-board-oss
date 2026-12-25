"""外部フォームの提案と、本人が開いた課題のコメント照合。外部への書き込みは行わない。"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from itertools import islice
from urllib.parse import quote, urlencode

from .llm import LLMClient
from .ticket_source import browser_base, TicketError, TicketSource, address, clean, positive, rows, settings_view

MAX_URL = 1800


def _source(config, feed, pid):
    opts = settings_view(config)
    service = feed.get("service")
    if service not in ("redmine", "gitlab") or opts["service"] not in (service, "both") or pid not in opts[service]["project_ids"]:
        raise ValueError("project")
    source = TicketSource(config, service, opts[service])
    source.identify()
    if source.connection != feed.get("connection"):
        raise ValueError("identity")
    return source


def _options(values):
    return {positive(v["id"]): clean(v["name"], 100) for v in rows(values)
            if v.get("id") and clean(v.get("name"))}


def project_data(config, feed, project):
    """登録先を切り替えるたびに候補を取り直す。取得できない任意の値は外部で設定する。"""
    pid = positive(project["id"])
    source = _source(config, feed, pid)
    legacy_issues = False
    if source.gitlab:
        current = source.get_project(pid)
        try:
            version = source.get("/version").get("version", "")
            legacy_issues = int(version.split(".")[0]) <= 17
        except TicketError as exc:
            if exc.code not in {"missing", "forbidden"}:
                raise
        except (AttributeError, ValueError):
            pass
        trackers = {}
    else:
        data = source.get(f"/projects/{pid}.json", include="trackers")
        current = source.project(data["project"])
        trackers = _options(data["project"].get("trackers") or [])
    if current["id"] != pid or current["path"] != project["path"]:
        raise ValueError("project")
    members, priorities = {}, {}
    try:
        if source.gitlab:
            members = _options([m for m in source.pages(f"/projects/{pid}/members/all", "")
                                if m.get("state") in ("active", None)])
        else:
            memberships = source.pages(f"/projects/{pid}/memberships.json", "memberships")
            members = _options([m["user"] for m in memberships if m.get("user")
                                and (m.get("project") or {}).get("id", pid) == pid])
            priorities = _options(source.get("/enumerations/issue_priorities.json").get("issue_priorities", []))
    except TicketError as exc:
        if exc.code not in {"forbidden", "missing"}:
            raise
    return {"user_id": source.user_id, "members": members, "trackers": trackers, "priorities": priorities,
            "legacy_issues": legacy_issues}


def _ask(config, task, payload):
    try:
        call = LLMClient(config).chat_json(task, payload, max_tokens=500)
        if call.ok and not call.truncated and isinstance(call.data, dict):
            return call.data
    except Exception:
        # 通信失敗や応答の不備があっても、提案の表示と人の確認は止めない。
        pass
    return {}


def _snippet(text, limit):
    # コマンド、メールヘッダー、引用行をそのまま外部に渡さない。
    lines = []
    for line in (text or "").splitlines():
        if line.strip() in ("--", "-----Original Message-----"):
            break
        if line.lstrip().startswith((">", "/")) or re.match(r"^(From|To|Cc|差出人|宛先)[:：]", line, re.I):
            continue
        lines.append(line)
    return clean(" ".join(lines), limit)


def _valid(data, title, body, ctx):
    for key, source, limit in (("title", title, 100), ("description", body, 400)):
        value = data.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > limit or value not in source:
            return False
        if value.startswith("/") or _snippet(value, limit) != value or _conditions(source) != _conditions(value):
            return False
    for field, options in (("assignee_id", "members"), ("tracker_id", "trackers"), ("priority_id", "priorities")):
        value = data.get(field)
        if value is not None and (type(value) is not int or value not in ctx[options]):
            return False
    return True


def build_offer(config, feed, project, thread, mode, ctx):
    """URL と確認画面を同じ値から作る。ブラウザが送る自由入力を転送しない。"""
    base = address(browser_base(feed))
    pid = positive(project["id"])
    gitlab = feed["service"] == "gitlab"
    if not base or mode not in {"self", "handoff"}:
        raise ValueError("form")
    if gitlab:
        path = project["path"]
        if not re.fullmatch(r"[\w./-]+", path) or set(path.split("/")) & {"", ".", ".."}:
            raise ValueError("project")
        section = "issues" if ctx.get("legacy_issues") else "work_items"
        endpoint = base + "/" + quote(path, safe="/") + f"/-/{section}/new"
    else:
        endpoint = f"{base}/projects/{pid}/issues/new"
    title = _snippet(thread.get("subject"), 100) or "依頼内容の確認"
    message = _snippet(thread.get("excerpt") or thread.get("evidence"), 400)
    payload = {"title": title, "excerpt": message, "mode": mode,
               "members": dict(list(ctx["members"].items())[:80]) if mode == "handoff" else {},
               "trackers": ctx["trackers"], "priorities": ctx["priorities"]}
    data = _ask(config, "ticket_offer", payload)
    ai = _valid(data, title, message, payload)
    if not ai:
        data = {}
    title = data.get("title", title)
    description = data.get("description") or ("依頼内容\n" + message if message else "対応内容と期限を確認してください。")
    member = ctx["user_id"] if mode == "self" else data.get("assignee_id")
    if member not in ctx["members"] or (mode == "handoff" and member == ctx["user_id"]):
        member = None
    owner = ("自分" if mode == "self" else ctx["members"].get(member)) or "担当者を選んでください"
    tracker = data.get("tracker_id")
    if len(ctx["trackers"]) == 1:
        tracker = next(iter(ctx["trackers"]))
    priority = data.get("priority_id")
    due = thread.get("due")
    try:
        due = date.fromisoformat(due).isoformat()
    except (TypeError, ValueError):
        due = None
    fields, manual, params = [], [], {}

    def field(label, value, param="", raw=None):
        entry = {"label": label, "value": value}
        if param:
            key = f"issue[{param}]"
            new = {**params, key: raw if raw is not None else value}
            if len(endpoint + "?" + urlencode(new)) <= MAX_URL:
                params.update(new)
                fields.append(entry)
                return
        manual.append(entry)

    field("件名", title, "title" if gitlab else "subject")
    if gitlab:
        field("種別", "Issue", "issue_type", "issue")
    elif tracker:
        field("種別", ctx["trackers"][tracker], "tracker_id", tracker)
    else:
        field("種別", "登録先で選んでください")
    field("担当", owner, "assigned_to_id" if member and not gitlab else "", member)
    if due:
        field("期限", due, "" if gitlab else "due_date")
    if priority:
        field("優先度", ctx["priorities"][priority], "priority_id", priority)
    else:
        field("優先度", "登録先の設定を確認してください")
    if gitlab:
        field("ラベル・マイルストーン", "必要に応じて登録先で選んでください")
    field("本文", description, "description")
    if len(endpoint) > MAX_URL:
        raise ValueError("url")
    return {"url": endpoint + ("?" + urlencode(params) if params else ""), "ai": ai,
            "prefill": fields, "manual": manual, "project": project["name"], "service": feed["service"]}


def _time(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("offset")
    return dt.astimezone()


def _text(value):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value).casefold())


def _grams(value):
    return {value[pos:pos+2] for pos in range(len(value)-1)}


DENIAL = re.compile(r"できない|できません|していません|ありません|不可|未完|未対応|未承認|却下|延期|保留|中止|見送り|不要|ません|ない")
CONDITION = re.compile(r"条件付|場合のみ|に限り|を除く|[月火水木金土日]曜|[<>≦≧≤≥≠=]+|[+-]?\d+(?:[./:,-]\d+)*")


def _conditions(text):
    text = unicodedata.normalize("NFKC", text)
    return CONDITION.findall(text), DENIAL.findall(text)


def _changed(left, right):
    a, b = _conditions(left), _conditions(right)
    return a != b or (bool(a[1]) and _text(left) != _text(right))


def _short_difference(a, b):
    if not a or not b or max(len(a), len(b)) > 8:
        return False
    return (a in b or b in a or bool(set(a) & set(b)) and re.sub(r"\d", "", a) == re.sub(r"\d", "", b))


def comment_content(raw):
    # 自分たちが付けた送信者欄は履歴比較にも AI 入力にも含めない。
    value = raw.replace("\r\n", "\n").strip()
    first, sep, rest = value.partition("\n\n")
    if sep and first.startswith("メールで受領｜送信者：") and "｜受信：" in first and "\n" not in first:
        return rest.strip()
    return value


def compare(config, text, received, notes, *, use_ai=True):
    """同一課題の受信前後を比較する。日付や否定の違いは照合候補として人に示す。"""
    try:
        center = _time(received)
    except (ValueError, AttributeError, TypeError):
        return {"matches": [], "complete": False, "semantic": False, "count": 0}
    message = _snippet(text, 2000)
    original = _text(message)
    grams = _grams(original)
    recent, matches = [], []
    complete = bool(original) and len(text) <= 2000
    for note in notes:
        if note.get("system") or not (note.get("body") or note.get("notes")):
            continue
        try:
            when = _time(note.get("created_at") or note.get("created_on"))
            edited = note.get("updated_at") or note.get("updated_on")
            if edited:
                when = min((when, _time(edited)), key=lambda dt: abs(dt-center))
        except (ValueError, AttributeError, TypeError):
            complete = False
            continue
        if abs(when-center) > timedelta(hours=72):
            continue
        raw = comment_content(note.get("body") or note.get("notes"))
        if len(raw) > 2000:
            complete = False
        body = _snippet(raw, 2000)
        normalized = _text(body)
        if normalized:
            recent.append((abs(when-center), when.isoformat(), body, normalized))
    recent.sort()
    if len(recent) > 60:
        complete = False
    recent = recent[:60]
    semantic = set()
    # 一度の確認で AI を呼ぶのは最大1回。範囲外は文字列比較だけにする。
    semantic_complete = False
    if original and recent and use_ai:
        candidates = {str(i): row[2][:400] for i, row in enumerate(recent[:10])}
        result = _ask(config, "ticket_compare", {"reply": message[:500], "comments": candidates})
        ids = result.get("similar")
        if isinstance(ids, list) and all(type(i) in (int, str) and str(i) in candidates for i in ids):
            semantic.update(str(i) for i in ids)
            semantic_complete = (len(recent) <= 10 and len(message) <= 500
                                 and all(len(row[2]) <= 400 for row in recent))
    for i, (_, when, body, normalized) in enumerate(recent):
        other = _grams(normalized)
        overlap = len(grams & other) / max(1, min(len(grams), len(other)))
        same = original == normalized
        different = _changed(message, body)
        if not original or (not same and str(i) not in semantic and (overlap < .46 or len(grams & other) < 3)
                            and not (different and _short_difference(original, normalized))):
            continue
        kind = "difference" if different else "same" if same else "similar"
        matches.append({"at": when, "text": body[:500], "kind": kind})
    matches.sort(key=lambda x: {"same": 0, "similar": 1, "difference": 2}[x["kind"]])
    return {"matches": matches[:8], "complete": complete and len(matches) <= 8,
            "semantic": semantic_complete, "count": len(recent)}


def compare_history(config, feed, item, thread):
    source = _source(config, feed, item["project_id"])
    pid, number = item["project_id"], item["number"]
    issue = source.detail(pid, number)
    if positive(issue["id"]) != item["id"]:
        raise ValueError("identity")
    limited = False
    if source.gitlab:
        history = source.pages(f"/projects/{pid}/issues/{number}/notes", "", order_by="updated_at", sort="desc")
        notes = list(islice(history, 300))
        limited = len(notes) == 300 and source.next_page != ""
    else:
        notes = rows(issue["journals"])
    excerpt = thread.get("latest_received_excerpt", thread.get("excerpt")) or ""
    result = compare(config, excerpt, thread.get("latest_received_at") or thread.get("last_at"), notes)
    if limited or len(excerpt) >= 400:
        result.update(complete=False, semantic=False)
    return result
