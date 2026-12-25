"""Redmine / GitLab の読み取り。接続先と認証の組はローカルの設定で制限する。"""
from __future__ import annotations

import hashlib
import json
import os
import re
import ssl
import time
from datetime import date, datetime
from http.client import HTTPException
from typing import Any
from urllib import error, parse, request

from .config import source_config
from .tracker_identity import _NoRedirect

SERVICES = {"redmine": "REDMINE_API_KEY", "gitlab": "GITLAB_TOKEN"}
SCOPES = {"assigned", "related", "watching"}


class TicketError(Exception):
    """例外からサーバーに返すのは固定の理由だけ。"""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def digest(*values: Any) -> str:
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def positive(value: Any) -> int:
    if not re.fullmatch(r"[1-9][0-9]{0,17}", str(value)):
        raise TicketError("invalid_id")
    return int(value)


def address(value: Any) -> str:
    text = str(value or "").strip().rstrip("/")
    try:
        url = parse.urlsplit(text)
        if (url.scheme == "https" and url.hostname and url.port != 0
                and not url.hostname.endswith(".invalid")
                and not re.search(r"[\s\\@?#%]", text)
                and not set(url.path.split("/")) & {".", ".."}):
            return text
    except ValueError:
        pass
    return ""


def browser_base(feed: dict) -> str:
    """画面のルートだけを返す。API 認証と接続先の識別には使わない。"""
    if feed.get("web_url"):
        return address(feed["web_url"])
    base = feed["base_url"]
    return base.removesuffix("/api/v4") if feed["service"] == "gitlab" else base


def allowed(config: dict, service: str) -> list[dict]:
    source = source_config(config, service)
    pairs = []
    extra = source.get("allowed_connections")
    for item in [source, *(extra if isinstance(extra, list) else [])]:
        if not isinstance(item, dict):
            continue
        url = address(item.get("base_url"))
        env = str(item.get("api_key_env") or SERVICES[service])
        if url and re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", env):
            pair = {"base_url": url, "api_key_env": env}
            if pair not in pairs:
                pairs.append(pair)
    return pairs


def project_ids(values: Any) -> list[int]:
    if not isinstance(values, list):
        raise TicketError("projects")
    return sorted({positive(v) for v in values})


def settings_view(config: dict) -> dict:
    out = {"service": "off"}
    for name, env in SERVICES.items():
        src = source_config(config, name)
        pairs = allowed(config, name)
        pair = pairs[0] if pairs else {"base_url": "", "api_key_env": env}
        try:
            # 以前の単一指定は数値の ID だけを引き継ぐ。名前からは推測しない。
            single = src.get("project_id", src.get("project"))
            ids = project_ids(src.get("project_ids", [single] if single else []))
        except TicketError:
            ids = []
        scope = src.get("scope")
        permit = src.get("comment_target")
        comments = []
        if (isinstance(permit, dict) and address(permit.get("base_url")) == pair["base_url"]
                and permit.get("api_key_env", pair["api_key_env"]) == pair["api_key_env"]
                and type(permit.get("user_id")) is int and isinstance(permit.get("project_ids"), list)):
            comments = [i for i in ids if i in permit["project_ids"]]
        out[name] = {
            **pair, "web_url": address(src.get("web_url")), "connections": pairs, "project_ids": ids, "comment_project_ids": comments,
            "scope": scope if isinstance(scope, str) and scope in SCOPES else "related",
            "interval_minutes": src.get("interval_minutes", 15),
            "configured": bool(pairs and os.getenv(pair["api_key_env"])),
        }
    enabled = [name for name in SERVICES if source_config(config, name).get("enabled") is True]
    if len(enabled) == 2:
        out["service"] = "both"
    elif len(enabled) == 1:
        out["service"] = enabled[0]
    return out


def validate(config: dict, service: str, raw: dict, *, require_ids: bool = True) -> dict:
    if not isinstance(service, str) or service not in SERVICES or not isinstance(raw, dict):
        raise TicketError("service")
    pair = {k: raw.get(k) for k in ("base_url", "api_key_env")}
    if pair not in allowed(config, service):
        raise TicketError("destination")
    ids = project_ids(raw.get("project_ids", []))
    if require_ids and not ids:
        raise TicketError("projects")
    minutes = positive(raw.get("interval_minutes", 15))
    if minutes > 1440:
        raise TicketError("interval")
    scope = raw.get("scope", "related")
    if not isinstance(scope, str) or scope not in SCOPES:
        raise TicketError("scope")
    return {**pair, "project_ids": ids, "scope": scope, "interval_minutes": minutes}


def updates(config: dict, raw: Any) -> dict:
    if not isinstance(raw, dict) or raw.get("service") not in (*SERVICES, "off", "both"):
        raise ValueError("ticket_service")
    active = raw["service"]
    result = {}
    for service in SERVICES:
        enabled = active in (service, "both")
        data = raw.get(service)
        change = {"enabled": enabled}
        if enabled or (isinstance(data, dict) and data.get("base_url")):
            try:
                change.update(validate(config, service, data, require_ids=enabled))
                previous = settings_view(config)[service]
                same = all(change[k] == previous[k] for k in ("base_url", "api_key_env"))
                value = data.get("web_url", previous["web_url"] if same else "")
                if not isinstance(value, str) or (value.strip() and not address(value)):
                    raise TicketError("web_url")
                change["web_url"] = address(value)
                old_ids = previous["comment_project_ids"] if same else []
                requested = project_ids(data.get("comment_project_ids", [i for i in old_ids if i in change["project_ids"]]))
                if not set(requested).issubset(change["project_ids"]):
                    raise TicketError("comment_scope")
                if not same:
                    # 接続先を変えた後も、元の接続先を選び直せるようにする。
                    if requested:
                        raise TicketError("comment_scope")
                    change["allowed_connections"] = previous["connections"]
                original = source_config(config, service).get("comment_target")
                if not requested:
                    if original or not same:
                        change["comment_target"] = None
                elif not set(requested).issubset(old_ids):
                    try:
                        source = TicketSource(config, service, change)
                        source.identify()
                        for pid in requested:
                            source.get_project(pid)
                    except (TicketError, ValueError, KeyError, AttributeError, TypeError, OSError):
                        raise TicketError("comment_scope") from None
                    if old_ids and original.get("user_id") != source.user_id:
                        raise TicketError("comment_scope")
                    change["comment_target"] = {"base_url": change["base_url"], "api_key_env": change["api_key_env"],
                                                "user_id": source.user_id, "project_ids": requested}
                else:
                    change["comment_target"] = {**original, "project_ids": requested}
            except TicketError as exc:
                raise ValueError("ticket_" + exc.code) from None
        result[service] = change
    return result


def clean(value: Any, limit: int = 160) -> str:
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def rows(data: Any) -> list[dict]:
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise TicketError("response")
    return data


class TicketSource:
    """認証ヘッダーを固定し、外部から受け取った URL をたどらない。"""

    def __init__(self, config: dict, service: str, options: dict):
        self.options = validate(config, service, options, require_ids=False)
        self.service = service
        self.gitlab = service == "gitlab"
        self.base = self.options["base_url"]
        if self.gitlab:
            self.base = self.base.removesuffix("/api/v4")
        self.api = self.base + ("/api/v4" if self.gitlab else "")
        self.token = os.getenv(self.options["api_key_env"], "").strip()
        if not self.token:
            raise TicketError("credential")
        self.opener = request.build_opener(_NoRedirect())
        self.user_id = 0
        src = source_config(config, service)
        self.priorities = {v: i for i, v in enumerate(src.get("priority_ids") or [], 1) if isinstance(v, int)}
        self.review_ids = set(src.get("review_status_ids") or [])
        self.closed: dict[int, bool] = {}
        self.connection = ""
        self.next_page: str | None = None

    def get(self, path: str, **query: Any) -> Any:
        url = self.api + path
        if query:
            url += "?" + parse.urlencode(query, doseq=True)
        header = "PRIVATE-TOKEN" if self.gitlab else "X-Redmine-API-Key"
        req = request.Request(url, headers={header: self.token, "Accept": "application/json"})
        for attempt in range(2):
            try:
                with self.opener.open(req, timeout=8) as response:
                    self.next_page = response.headers.get("X-Next-Page")
                    raw = response.read(8 * 1024 * 1024 + 1)
                if len(raw) > 8 * 1024 * 1024:
                    raise TicketError("response")
                return json.loads(raw)
            except error.HTTPError as exc:
                status = exc.code
                delay = str((exc.headers or {}).get("Retry-After", "1"))
                exc.close()
                if not attempt and (status == 429 or 500 <= status < 600):
                    if delay.isdigit() and len(delay) <= 2 and int(delay) <= 5:
                        time.sleep(int(delay))
                        continue
                code = {401: "auth", 403: "forbidden", 404: "missing", 429: "busy"}.get(status)
                raise TicketError(code or ("redirect" if 300 <= status < 400 else "http")) from None
            except (ValueError, RecursionError):
                raise TicketError("response") from None
            except (OSError, HTTPException) as exc:
                reason = getattr(exc, "reason", exc)
                code = "tls" if isinstance(reason, ssl.SSLError) else (
                    "timeout" if isinstance(reason, TimeoutError) else "offline")
                raise TicketError(code) from None
        raise TicketError("http")

    def identify(self) -> None:
        data = self.get("/user" if self.gitlab else "/users/current.json")
        user = data if self.gitlab else data.get("user") if isinstance(data, dict) else None
        if not isinstance(user, dict):
            raise TicketError("identity")
        self.user_id = positive(user.get("id"))
        self.connection = digest(self.service, self.base, self.user_id)

    def pages(self, path: str, field: str, **filters: Any):
        seen = set()
        offset = 0
        page = 1
        while page <= 1000:
            self.next_page = None
            args = {"page": page, "per_page": 100} if self.gitlab else {"offset": offset, "limit": 100}
            result = self.get(path, **filters, **args)
            batch = rows(result if self.gitlab else result.get(field) if isinstance(result, dict) else None)
            if batch:
                signature = tuple(positive(item.get("id")) for item in batch)
                if signature in seen:
                    raise TicketError("pagination")
                seen.add(signature)
                yield from batch
            offset += len(batch)
            total = None if self.gitlab else result.get("total_count")
            if isinstance(total, int):
                if offset >= total:
                    return
                if not batch:
                    raise TicketError("pagination")
            elif self.gitlab and self.next_page is not None:
                if not self.next_page:
                    return
                if not batch or positive(self.next_page) != page + 1:
                    raise TicketError("pagination")
            elif len(batch) < 100:
                return
            page += 1
        raise TicketError("pagination")

    def project(self, item: dict) -> dict:
        pid = positive(item.get("id"))
        path = clean(item.get("path_with_namespace" if self.gitlab else "identifier"), 320)
        name = clean(item.get("name"))
        if not name:
            raise TicketError("response")
        return {"id": pid, "name": name, "path": path or str(pid)}

    def projects(self) -> list[dict]:
        source = (self.pages("/projects", "", simple="true", membership="true") if self.gitlab
                  else self.pages("/projects.json", "projects"))
        return list({p["id"]: p for p in map(self.project, source)}.values())

    def get_project(self, pid: int) -> dict:
        result = self.get(f"/projects/{pid}" + ("" if self.gitlab else ".json"))
        project = result if self.gitlab else result.get("project") if isinstance(result, dict) else None
        if not isinstance(project, dict) or positive(project.get("id")) != pid:
            raise TicketError("project")
        return self.project(project)

    def probe(self, pid: int) -> dict:
        project = self.get_project(pid)
        if self.gitlab:
            items = rows(self.get(f"/projects/{pid}/issues", scope="assigned_to_me", per_page=1, state="opened"))
        else:
            data = self.get("/issues.json", project_id=pid, subproject_id="!*", assigned_to_id="me",
                            status_id="open", limit=1)
            items = rows(data.get("issues") if isinstance(data, dict) else None)
        if any(self.project_id(item) != pid for item in items):
            raise TicketError("project")
        return {**project, "status": "ok" if items else "empty"}

    def project_id(self, item: dict) -> int:
        return positive(item.get("project_id") if self.gitlab else (item.get("project") or {}).get("id"))

    def statuses(self) -> None:
        if not self.gitlab:
            data = self.get("/issue_statuses.json")
            self.closed = {positive(s["id"]): s["is_closed"] for s in rows(data["issue_statuses"])
                           if isinstance(s.get("is_closed"), bool)}


    def involved(self, pid: int, since: str):
        if self.gitlab:
            query = {"updated_after": since} if since else {}
            yield from self.pages(f"/projects/{pid}/issues", "", scope="assigned_to_me",
                                  state="all", order_by="updated_at", sort="desc", **query)
            if self.options["scope"] != "assigned":
                for item in self.pages(f"/projects/{pid}/issues", "", scope="created_by_me",
                                       state="opened", order_by="updated_at", sort="desc", **query):
                    if (item.get("author") or {}).get("id") == self.user_id:
                        yield item
        else:
            query = {"updated_on": ">=" + since[:10]} if since else {}
            yield from self.pages("/issues.json", "issues", project_id=pid, subproject_id="!*",
                                  assigned_to_id="me", status_id="*", sort="updated_on:desc,id:desc", **query)

    def attention(self, pid: int) -> dict[int, str]:
        """確認の理由。未処理の To-Do が無くても担当課題は別に読む。"""
        if self.options["scope"] == "assigned":
            return {}
        reasons = {}
        if self.gitlab:
            for row in self.pages("/todos", "", type="Issue", state="pending", project_id=pid):
                if row.get("target_type") != "Issue" or (row.get("project") or {}).get("id") != pid:
                    continue
                issue = row.get("target") or {}
                number = positive(issue.get("iid"))
                action = row.get("action")
                if action in {"mentioned", "directly_addressed", "approval_required", "review_requested"}:
                    reasons[number] = "review"
                elif self.options["scope"] == "watching":
                    reasons.setdefault(number, "watch")
        else:
            # 作成者本人の課題と、版により取得可能なウォッチ対象。対象外の行を鵜呑みにしない。
            filters = ["author_id"]
            if self.options["scope"] == "watching":
                filters.append("watcher_id")
            for field in filters:
                for row in self.pages("/issues.json", "issues", project_id=pid, subproject_id="!*",
                                      status_id="open", **{field: "me"}):
                    if self.project_id(row) != pid:
                        continue
                    if field == "author_id" and (row.get("author") or {}).get("id") != self.user_id:
                        continue
                    reasons[positive(row.get("id"))] = "author" if field == "author_id" else "watch"
        return reasons

    def detail(self, pid: int, number: int) -> dict:
        if self.gitlab:
            item = self.get(f"/projects/{pid}/issues/{number}")
        else:
            data = self.get(f"/issues/{number}.json", include="journals,watchers,attachments")
            item = data["issue"]
        if (not isinstance(item, dict) or self.project_id(item) != pid
                or positive(item.get("iid" if self.gitlab else "id")) != number):
            raise TicketError("project")
        return item

    def catalog(self, project: dict, guard) -> dict:
        """選択したプロジェクトの一覧だけを読む。履歴の個別取得はしない。"""
        pid = project["id"]
        if self.gitlab:
            rows = self.pages(f"/projects/{pid}/issues", "", scope="all",
                              state="all", order_by="updated_at", sort="desc")
        else:
            rows = self.pages("/issues.json", "issues", project_id=pid, subproject_id="!*",
                              status_id="*", sort="updated_on:desc,id:desc")
        result = {}
        for row in rows:
            guard()
            if self.project_id(row) != pid:
                raise TicketError("project")
            item = self.normalize(project, row, "", {}, catalog=True)
            result[item["key"]] = item
        return result

    def normalize(self, project: dict, item: dict, attention: str, previous: dict, *, catalog=False) -> dict | None:
        pid = project["id"]
        gid = positive(item.get("id"))
        number = positive(item.get("iid")) if self.gitlab else gid
        updated = clean(item.get("updated_at" if self.gitlab else "updated_on"), 48)
        if not updated:
            raise TicketError("response")
        stamp = datetime.fromisoformat(updated.replace("Z", "+00:00")).timestamp()
        same = previous.get("id") == gid
        if same and stamp < previous["stamp"]:
            return {**previous, "project": project["name"], "path": project["path"]}
        changed = not same or stamp != previous["stamp"]
        notes = previous.get("notes", [])
        comment_key = previous.get("comment_key") if same else None
        attachments = previous.get("attachments", [])
        if self.gitlab:
            assignees = rows(item.get("assignees") or ([item["assignee"]] if item.get("assignee") else []))
            state = item.get("state")
            closed = {"opened": False, "closed": True}.get(state)
            subject = item.get("title")
            if changed and not catalog:
                raw_notes = self.get(f"/projects/{pid}/issues/{number}/notes",
                                     sort="desc", order_by="updated_at", per_page=3)
                comments = [x for x in rows(raw_notes)[:3] if x.get("body") and not x.get("system")]
                notes = [clean(x.get("body")) for x in comments]
                comment_key = self.comment_key(comments, "author")
        else:
            if not catalog and ((changed and "journals" not in item) or (attention == "watch" and "watchers" not in item)):
                details = self.detail(pid, number)
                if details.get("id") != gid:
                    raise TicketError("project")
                item = details
            if changed and not catalog:
                comments = [x for x in rows(item.get("journals", [])) if x.get("notes")]
                notes = [clean(x.get("notes")) for x in comments[-3:]]
                comment_key = self.comment_key(reversed(comments), "user")
                attachments = [clean(x.get("filename")) for x in rows(item.get("attachments", []))[:10]]
            status = item.get("status") or {}
            state = clean(status.get("name"))
            closed = self.closed.get(status.get("id"))
            subject = item.get("subject")
            assignees = [item["assigned_to"]] if item.get("assigned_to") else []
            if attention == "watch" and not any(
                w.get("id") == self.user_id for w in rows(item.get("watchers") or [])
            ):
                attention = ""
        mine = any(a.get("id") == self.user_id for a in assignees)
        author = (item.get("author") or {}).get("id") == self.user_id
        if self.options["scope"] == "assigned":
            attention = ""
        if not self.gitlab and author and self.options["scope"] != "assigned" and status.get("id") in self.review_ids:
            attention = "review"
        if catalog:
            role = "catalog"
        elif mine:
            role = "mine"
        elif attention == "review":
            role = "review"
        elif author and self.options["scope"] != "assigned":
            role = "wait" if assignees else "watch"
        elif attention == "watch" and self.options["scope"] == "watching":
            role = "watch"
        else:
            return None
        if closed is True:
            role = "done"
        due = item.get("due_date")
        if due:
            due = date.fromisoformat(due).isoformat()
        return {
            "id": gid, "number": number, "project_id": pid, "stamp": stamp,
            "key": digest(self.connection, gid), "ref": f"{self.service.upper()}-{number}",
            "priority": self.priorities.get((item.get("priority") or {}).get("id"), 0) if not self.gitlab else 0,
            "title": clean(subject, 240) or "—", "project": project["name"], "path": project["path"],
            "role": role, "attention": attention, "closed": closed, "due": due or None,
            "owner_kind": "mine" if mine else "other" if any(
                type(a.get("id")) is int and a["id"] > 0 and a.get("name") for a in assignees) else "unknown",
            "state": clean(state) if closed is not None else "unknown",
            "owner": "自分" if mine else "、".join(clean(a.get("name")) for a in assignees) or "—",
            "excerpt": clean(item.get("description"), 240), "notes": notes, "attachments": attachments,
            "comment_key": comment_key,
        }

    def comment_key(self, comments, author):
        for comment in comments:
            user = (comment.get(author) or {}).get("id")
            if user and user != self.user_id and comment.get("id"):
                return digest(comment["id"], comment.get("updated_at") or comment.get("updated_on"))
        return None

    def fetch(self, pid: int, previous: dict, since: str) -> tuple[dict, list[dict]]:
        project = self.get_project(pid)
        attention = self.attention(pid)
        old = {i["number"]: i for i in previous.get("items", [])}
        incoming = {}
        for row in self.involved(pid, since):
            if self.project_id(row) != pid:
                continue
            number = positive(row.get("iid" if self.gitlab else "id"))
            stamp = "updated_at" if self.gitlab else "updated_on"
            if number not in incoming or row.get(stamp, "") >= incoming[number].get(stamp, ""):
                incoming[number] = row
        # 差分だけでは担当解除や他人の回答を見失う。既知の課題をまとめて再照合する。
        wanted = set(attention)
        if since:
            wanted.update(old)
        missing = sorted(wanted.difference(incoming))
        for pos in range(0, len(missing), 50):
            chunk = missing[pos:pos+50]
            if self.gitlab:
                batch = self.pages(f"/projects/{pid}/issues", "", scope="all", state="all",
                                   **{"iids[]": chunk})
            else:
                batch = self.pages("/issues.json", "issues", project_id=pid, subproject_id="!*",
                                   status_id="*", issue_id=",".join(map(str, chunk)))
            for item in batch:
                if self.project_id(item) != pid:
                    continue
                number = positive(item.get("iid" if self.gitlab else "id"))
                if number in chunk:
                    incoming[number] = item
        output = []
        for number, item in incoming.items():
            normalized = self.normalize(project, item, attention.get(number, ""), old.get(number, {}))
            if normalized:
                output.append(normalized)
        return project, output


def inspect_connection(config: dict, payload: dict) -> dict:
    """設定の確認用。設定、キャッシュ、検索には触れない。"""
    try:
        name = payload.get("service")
        source = TicketSource(config, name, payload.get("options"))
        source.identify()
        if payload.get("action") == "projects":
            return {"ok": True, "projects": source.projects()}
        ids = source.options["project_ids"]
        if not ids:
            raise TicketError("projects")
        results = []
        for pid in ids:
            try:
                results.append(source.probe(pid))
            except TicketError as exc:
                if exc.code == "auth":
                    raise
                results.append({"id": pid, "status": exc.code})
        return {"ok": True, "projects": results}
    except TicketError as exc:
        return {"ok": False, "error": "ticket_" + exc.code}
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        return {"ok": False, "error": "ticket_response"}
