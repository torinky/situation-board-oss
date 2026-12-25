"""モックアップと fixture が規則を守っているかを検査する。

使い方:
    python3 scripts/check_mock.py [--root <リポジトリのルート>]

対象は <root>/mock/ 以下の .html .css .js と、<root>/fixtures/mock/ 以下の .json。
違反は「ファイル:行: 種類: 説明」の形で1行ずつ出す。違反があれば終了コード 1、
なければ OK を出して 0 を返す。標準ライブラリだけを使う。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path, PurePosixPath
from typing import NamedTuple

ROOT_DEFAULT = Path(__file__).resolve().parent.parent

KIND_ENCODING = "文字コード"
KIND_EXTERNAL = "外部参照"
KIND_EMAIL = "メールアドレス"
KIND_TICKET = "チケット番号"
KIND_FORBIDDEN = "禁止の書き方"
KIND_SHAPE = "fixture の形"
KIND_CONSISTENCY = "fixture の整合"

ALLOWED_DOMAIN = "example.invalid"
# 予定の会議リンクだけは Teams の許可ホストを例外的に通す。
ALLOWED_TEAMS_HOSTS = ("teams.microsoft.com", "teams.live.com", "teams.cloud.microsoft")
TICKET_LOW = "10001"
TICKET_HIGH = "10099"
SHOW_MAX = 40


class Violation(NamedTuple):
    line: int
    kind: str
    message: str


def _enumerate_lines(text: str) -> list[tuple[int, str]]:
    return list(enumerate(text.splitlines(), start=1))


def _clean_host(host: str) -> str:
    """ホスト名（ポートや利用者名を除く）を小文字にする。"""
    return host.rsplit("@", 1)[-1].split(":", 1)[0].strip().lower().rstrip(".")


def _allowed_host(host: str) -> bool:
    """ホスト名が example.invalid の下にあるか。"""
    h = _clean_host(host)
    return h == ALLOWED_DOMAIN or h.endswith("." + ALLOWED_DOMAIN)


def _allowed_external_host(host: str) -> bool:
    """外部参照として許すホストか。Teams の会議リンクだけを例外にする。"""
    h = _clean_host(host)
    if _allowed_host(h):
        return True
    return h in ALLOWED_TEAMS_HOSTS or h == "teams.microsoft.us" or h.endswith(".teams.microsoft.us")


# 「このアプリについて」に置く公開情報へのリンク。読み込みではなく、人が開く先である。
# 画像、スクリプト、スタイルの取得には使わない。
ALLOWED_DOC_HOSTS = ("github.com",)
DOC_REPO_MARKER = "torinky/situation-board-oss"


def _allowed_doc_link(line: str, url: str) -> bool:
    """公開情報へのリンクか。URL を定数に置いた行だけを許す。

    `<script src="https://github.com/...">` のような読み込みは許さない。
    画面のリンクは `link.href = APP_HOME_URL + path` で組み立てる。
    """
    m = re.match(r"https?://([^/\s\"'<>)\\]*)", url)
    if not m:
        return False
    return (
        _clean_host(m.group(1)) in ALLOWED_DOC_HOSTS
        and DOC_REPO_MARKER in line
        and "APP_HOME_URL" in line
    )


# ---------------------------------------------------------------- 検査1 外部参照

_ABS_URL = re.compile(r"https?://([^/\s\"'<>)\\]*)", re.IGNORECASE)
# SVG の名前空間は DOM の識別子。画像やスクリプトの読み込み先は引き続き検査する。
_SVG_NAMESPACE = re.compile(r"""\bdocument\.createElementNS\(\s*(['"])http://www\.w3\.org/2000/svg\1\s*,""")
_PROTO_REL = re.compile(
    r"""(?:\bsrc\s*=|\bhref\s*=|\burl\(|@import\b)\s*(?:url\(\s*)?["']?\s*//([^/\s"'<>)]*)""",
    re.IGNORECASE,
)


def check_external_refs(text: str) -> list[Violation]:
    out: list[Violation] = []
    for lineno, line in _enumerate_lines(text):
        # 入力エラーの説明にあるスキーム単体は URL ではない。
        refs = _SVG_NAMESPACE.sub("", line)
        for m in _ABS_URL.finditer(refs):
            if not m.group(1) and refs[m.end():m.end() + 1] == " ":
                continue
            if _allowed_external_host(m.group(1)) or _allowed_doc_link(line, m.group(0)):
                continue
            out.append(Violation(lineno, KIND_EXTERNAL,
                                 f"外部への参照: {m.group(0)[:SHOW_MAX]}"))
        for m in _PROTO_REL.finditer(line):
            if not _allowed_external_host(m.group(1)):
                out.append(Violation(lineno, KIND_EXTERNAL,
                                     f"`//` で始まる外部参照: {m.group(0)[:SHOW_MAX]}"))
    return out


# ---------------------------------------------------------------- 検査2 メールアドレス

_EMAIL = re.compile(r"[\w.%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")


def check_emails(text: str) -> list[Violation]:
    out: list[Violation] = []
    for lineno, line in _enumerate_lines(text):
        for m in _EMAIL.finditer(line):
            if not _allowed_host(m.group(1)):
                out.append(Violation(lineno, KIND_EMAIL,
                                     f"メールアドレスらしき文字列: {m.group(0)[:SHOW_MAX]}"))
    return out


# ---------------------------------------------------------------- 検査3 チケット番号

_TICKET = re.compile(r"(?<![A-Za-z0-9])REDMINE-([0-9]+)")


def _ticket_in_range(digits: str) -> bool:
    # 範囲は5桁の数だけなので、文字列比較で足りる。巨大な数を int にしない。
    s = digits.lstrip("0")
    return len(s) == 5 and TICKET_LOW <= s <= TICKET_HIGH


def check_tickets(text: str) -> list[Violation]:
    out: list[Violation] = []
    for lineno, line in _enumerate_lines(text):
        for m in _TICKET.finditer(line):
            if not _ticket_in_range(m.group(1)):
                out.append(Violation(lineno, KIND_TICKET,
                                     f"範囲外のチケット番号: {m.group(0)[:SHOW_MAX]}"))
    return out


# ---------------------------------------------------------------- 検査4 禁止の書き方（.js）

_FORBIDDEN = (
    (re.compile(r"\bfetch\s*\("), "fetch( は使わない"),
    (re.compile(r"\binnerHTML\b"), "innerHTML は使わない"),
    (re.compile(r"\beval\s*\("), "eval( は使わない"),
)


def check_forbidden_js(text: str) -> list[Violation]:
    out: list[Violation] = []
    for lineno, line in _enumerate_lines(text):
        for pattern, message in _FORBIDDEN:
            if pattern.search(line):
                out.append(Violation(lineno, KIND_FORBIDDEN, message))
    return out


# ---------------------------------------------------------------- 検査5 fixture の形（.json）

TOP_KEYS = ("schema_version", "generated_at", "as_of", "period", "sources",
            "brief", "counts", "threads", "splits", "meta")
PERIOD_KEYS = ("start", "end")
SOURCE_KEYS = ("name", "status", "as_of", "error_code")
SOURCE_NAMES = ("mail", "ai", "embed", "ticket")
SOURCE_STATUS = ("go", "nogo", "na")
ERROR_CODES = ("outlook_not_running", "com_timeout", "object_model_guard",
               "unreachable", "timeout", "auth", "bad_response")
BRIEF_KEYS = ("status", "headline", "bullets", "unknowns", "notice")
BRIEF_STATUS = ("ok", "fallback", "stale")
BULLET_KEYS = ("kind", "text", "thread_id", "evidence", "confidence")
BULLET_KINDS = ("result", "change", "decision", "waiting", "risk", "done", "count")
CONFIDENCE = ("high", "mid", "low")
IMPORTANCE = ("high", "mid", "low")
NOTE_KEYS = ("text", "thread_id", "evidence", "confidence")
NOTE_LIMITS = {"activity": 5, "report": 3, "insights": 4}
WORK_KEYS = ("done", "received", "doing", "blocked")
OVERVIEW_KEYS = ("activity", "report", "insights", "work")
ORGANIZED_KEYS = ("threads", "total", "days", "partial")
COUNT_KEYS = ("threads", "new", "act", "wait", "read", "unknown")
CATEGORIES = ("act", "wait", "read", "unknown")
THREAD_KEYS = ("id", "category", "counterpart", "addressed", "subject", "last_from",
               "message_count", "unread", "changed", "elapsed_days", "due",
               "ticket_refs", "decided_by", "confidence", "reason", "evidence", "excerpt")
COUNTERPARTS = ("customer", "internal", "team", "partner", "external", "unknown")
ADDRESSED = ("to", "cc")
DECIDED_BY = ("rule", "knn", "llm")
SOURCE_VALUES = ("rule", "rule+ai", "ai")
SPLIT_KEYS = ("thread_id", "topics", "note")
TOPIC_KEYS = ("title", "excerpt", "kind", "who_acts", "due_hint",
              "ticket_candidates", "confidence")
TOPIC_KINDS = ("request", "question", "decision", "fyi", "schedule", "other")
WHO_ACTS = ("me", "other", "unknown")
META_KEYS = ("model", "embed_model", "prompt_version", "classify_mode", "coverage_note")
CLASSIFY_MODES = ("rule", "rule+knn", "rule+knn+llm")
SCHEDULE_KEYS = ("status", "enabled", "as_of", "workday", "min_block_minutes",
                 "count_tentative", "today", "week", "error")
SCHEDULE_STATUS = ("ok", "empty", "failed", "disabled")
WORKDAY_KEYS = ("start", "end")
SCHEDULE_TODAY_KEYS = ("date", "free_minutes", "largest_gap_minutes", "next_start", "events")
EVENT_KEYS = ("start_at", "end_at", "subject", "all_day", "private", "tentative",
              "location", "ticket_refs", "online_meeting")
ONLINE_MEETING_KEYS = ("provider", "url")
SCHEDULE_WEEK_KEYS = ("date", "meetings", "due", "free_minutes")


def _show(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)[:SHOW_MAX]


def _key_hint(key: str, value: object) -> str | None:
    """行を探すための文字列。例 `"status": "go"`。値が文字列でなければ None。"""
    if isinstance(value, str):
        return f'"{key}": {json.dumps(value, ensure_ascii=False)}'
    return None


def _hint_for(obj: object, key: str) -> str | None:
    if isinstance(obj, dict):
        return _key_hint(key, obj.get(key))
    return None


def _line_of(lines: list[str], hints: list[str | None]) -> int:
    for hint in hints:
        if not hint:
            continue
        for i, line in enumerate(lines, start=1):
            if hint in line:
                return i
    return 1


class _Report:
    def __init__(self, text: str) -> None:
        self.lines = text.splitlines()
        self.items: list[Violation] = []

    def add(self, kind: str, hints: list[str | None], message: str) -> None:
        self.items.append(Violation(_line_of(self.lines, hints), kind, message))


def _require(rep: _Report, obj: object, keys: tuple[str, ...],
             hints: list[str | None], what: str) -> bool:
    """obj が辞書で、keys を全部持つか。辞書でなければ False を返す。"""
    if not isinstance(obj, dict):
        rep.add(KIND_SHAPE, hints, f"{what} がオブジェクトではない")
        return False
    for key in keys:
        if key not in obj:
            rep.add(KIND_SHAPE, hints, f"{what} に {key} がない")
    return True


def _items(rep: _Report, obj: dict, key: str, hints: list[str | None], what: str) -> list:
    """obj[key] が配列ならその要素を返す。キーがなければ空（欠けは _require が報告する）。"""
    if key not in obj:
        return []
    value = obj[key]
    if not isinstance(value, list):
        rep.add(KIND_SHAPE, hints, f"{what} が配列ではない")
        return []
    return value


def _enum(rep: _Report, obj: dict, key: str, allowed: tuple[str, ...],
          hints: list[str | None], nullable: bool = False) -> None:
    if key not in obj:
        return
    value = obj[key]
    if value is None and nullable:
        return
    if isinstance(value, str) and value in allowed:
        return
    rep.add(KIND_SHAPE, [_key_hint(key, value), *hints],
            f"{key} の値が決まりにない: {_show(value)}")


def _check_sources(rep: _Report, data: dict) -> None:
    hints = ['"sources"']
    sources = _items(rep, data, "sources", hints, "sources")
    for src in sources:
        h = [_hint_for(src, "name"), *hints]
        if not _require(rep, src, SOURCE_KEYS, h, "sources の要素"):
            continue
        _enum(rep, src, "name", SOURCE_NAMES, h)
        _enum(rep, src, "status", SOURCE_STATUS, h)
        _enum(rep, src, "error_code", ERROR_CODES, h, nullable=True)
    if "sources" in data and isinstance(data["sources"], list):
        names = [src.get("name") if isinstance(src, dict) else None for src in sources]
        if names != list(SOURCE_NAMES):
            rep.add(KIND_SHAPE, hints,
                    "sources の順序が mail、ai、embed、ticket と違う")


def _check_note(rep: _Report, note: object, key: str) -> None:
    hints = [_hint_for(note, "thread_id"), f'"{key}"']
    if not _require(rep, note, NOTE_KEYS, hints, f"{key} の要素"):
        return
    assert isinstance(note, dict)
    _enum(rep, note, "confidence", CONFIDENCE, hints, nullable=True)
    _enum(rep, note, "importance", IMPORTANCE, hints)


def _check_notes(rep: _Report, obj: dict, key: str, hints: list[str | None]) -> None:
    if key not in obj:
        return
    notes = _items(rep, obj, key, hints, key)
    if len(notes) > NOTE_LIMITS[key]:
        rep.add(KIND_SHAPE, [f'"{key}"'], f"{key} が上限 {NOTE_LIMITS[key]} を超えている")
    for note in notes:
        _check_note(rep, note, key)


def _check_work(rep: _Report, brief: dict, hints: list[str | None]) -> None:
    if "work" not in brief:
        return
    work = brief["work"]
    if not _require(rep, work, WORK_KEYS, ['"work"', *hints], "work"):
        return
    assert isinstance(work, dict)
    for name in WORK_KEYS:
        notes = _items(rep, work, name, ['"work"', *hints], f"work.{name}")
        if len(notes) > 5:
            rep.add(KIND_SHAPE, [f'"{name}"', '"work"'], f"work.{name} が上限 5 を超えている")
        for note in notes:
            _check_note(rep, note, name)


def _check_overview(rep: _Report, brief: dict, hints: list[str | None]) -> None:
    if "overview" not in brief:
        return
    overview = brief["overview"]
    oh = ['"overview"', *hints]
    if not _require(rep, overview, OVERVIEW_KEYS, oh, "overview"):
        return
    assert isinstance(overview, dict)
    for name in ("activity", "report", "insights"):
        value = overview.get(name)
        if value is not None and not isinstance(value, str):
            rep.add(KIND_SHAPE, [_key_hint(name, value), *oh], f"overview.{name} が文字列でも null でもない")
        elif isinstance(value, str) and len(value) > 120:
            rep.add(KIND_SHAPE, [_key_hint(name, value), *oh], f"overview.{name} が120文字を超えている")
    work = overview.get("work")
    if not isinstance(work, dict):
        rep.add(KIND_SHAPE, ['"work"', *oh], "overview.work がオブジェクトではない")
        return
    for name in WORK_KEYS:
        value = work.get(name)
        if value is not None and not isinstance(value, str):
            rep.add(KIND_SHAPE, [_key_hint(name, value), *oh], f"overview.work.{name} が文字列でも null でもない")
        elif isinstance(value, str) and len(value) > 120:
            rep.add(KIND_SHAPE, [_key_hint(name, value), *oh], f"overview.work.{name} が120文字を超えている")


def _check_brief(rep: _Report, brief: object, key: str = "brief") -> None:
    hints = [f'"{key}"']
    if not _require(rep, brief, BRIEF_KEYS, hints, key):
        return
    assert isinstance(brief, dict)
    _enum(rep, brief, "status", BRIEF_STATUS, hints)
    _check_overview(rep, brief, hints)
    for name in NOTE_LIMITS:
        _check_notes(rep, brief, name, hints)
    _check_work(rep, brief, hints)
    for b in _items(rep, brief, "bullets", hints, "bullets"):
        h = [_hint_for(b, "thread_id"), *hints]
        if _require(rep, b, BULLET_KEYS, h, "bullet"):
            _enum(rep, b, "kind", BULLET_KINDS, h)
            _enum(rep, b, "confidence", CONFIDENCE, h, nullable=True)
            _enum(rep, b, "importance", IMPORTANCE, h)


def _category_ids(data: dict) -> tuple[str, ...]:
    values = list(CATEGORIES)
    raw = data.get("categories")
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"] not in values:
                values.append(item["id"])
    return tuple(values)


def _check_thread(rep: _Report, t: object, categories: tuple[str, ...] = CATEGORIES) -> None:
    hints = [_hint_for(t, "id"), '"threads"']
    if not _require(rep, t, THREAD_KEYS, hints, "threads の要素"):
        return
    assert isinstance(t, dict)
    _enum(rep, t, "category", categories, hints)
    _enum(rep, t, "counterpart", COUNTERPARTS, hints)
    _enum(rep, t, "addressed", ADDRESSED, hints, nullable=True)
    _enum(rep, t, "decided_by", DECIDED_BY, hints, nullable=True)
    _enum(rep, t, "confidence", CONFIDENCE, hints, nullable=True)
    for key in ("closed_by_reply", "answered_by_reply"):
        value = t.get(key)
        if value is not None and not isinstance(value, bool):
            rep.add(KIND_SHAPE, [_key_hint(key, value), *hints],
                    f"{key} が真偽値でも null でもない")
    for key in ("completion_source", "answer_source"):
        value = t.get(key)
        if value is not None and value not in SOURCE_VALUES:
            rep.add(KIND_SHAPE, [_key_hint(key, value), *hints],
                    f"{key} が rule/rule+ai/ai 以外")
    for key in ("completion_basis", "answer_basis"):
        value = t.get(key)
        if value is not None and not isinstance(value, str):
            rep.add(KIND_SHAPE, [_key_hint(key, value), *hints],
                    f"{key} が文字列でも null でもない")
    effort = t.get("effort_minutes")
    if effort is not None and not (isinstance(effort, int) and not isinstance(effort, bool) and effort > 0):
        rep.add(KIND_SHAPE, [_key_hint("effort_minutes", effort), *hints],
                "effort_minutes が正の整数でない")
    for key in ("effort_model", "effort_model_label"):
        value = t.get(key)
        if value is not None and not isinstance(value, str):
            rep.add(KIND_SHAPE, [_key_hint(key, value), *hints],
                    f"{key} が文字列でも null でもない")
    source = t.get("effort_source")
    if source is not None and source not in ("model", "default", "manual", "none"):
        rep.add(KIND_SHAPE, [_key_hint("effort_source", source), *hints],
                "effort_source が model/default/manual/none 以外")


def _check_split(rep: _Report, s: object) -> None:
    hints = [_hint_for(s, "thread_id"), '"splits"']
    if not _require(rep, s, SPLIT_KEYS, hints, "splits の要素"):
        return
    assert isinstance(s, dict)
    for topic in _items(rep, s, "topics", hints, "topics"):
        h = [_hint_for(topic, "title"), *hints]
        if _require(rep, topic, TOPIC_KEYS, h, "topics の要素"):
            _enum(rep, topic, "kind", TOPIC_KINDS, h)
            _enum(rep, topic, "who_acts", WHO_ACTS, h)
            _enum(rep, topic, "confidence", CONFIDENCE, h)


def _check_week(rep: _Report, schedule: dict, today: object, week: list) -> None:
    """week は明日から7日を途切れなく並べる。failed と disabled は空にする。"""
    status = schedule.get("status")
    if status in ("failed", "disabled"):
        if week:
            rep.add(KIND_SHAPE, ['"week"', '"schedule"'],
                    f"schedule.status が {status} なのに week が空でない")
        return
    if not week:
        return
    if len(week) != 7:
        rep.add(KIND_SHAPE, ['"week"', '"schedule"'],
                f"schedule.week が7日でない: {len(week)}")
    anchor = today.get("date") if isinstance(today, dict) else None
    if not isinstance(week[0], dict):
        return
    try:
        first = date.fromisoformat(str(week[0].get("date")))
    except (TypeError, ValueError):
        rep.add(KIND_SHAPE, ['"week"'], "schedule.week の先頭の date が日付でない")
        return
    if anchor:
        try:
            expected_first = date.fromisoformat(str(anchor)) + timedelta(days=1)
        except ValueError:
            expected_first = None
        if expected_first is not None and first != expected_first:
            rep.add(KIND_CONSISTENCY, ['"week"', '"today"'],
                    "schedule.week が今日の次の日から始まっていない")
    for index, day in enumerate(week):
        if not isinstance(day, dict):
            continue
        expected = first + timedelta(days=index)
        if day.get("date") != expected.isoformat():
            rep.add(KIND_CONSISTENCY, [_key_hint("date", day.get("date")), '"week"'],
                    f"schedule.week の date が途切れている: {_show(day.get('date'))}")


def _check_schedule(rep: _Report, s: object) -> None:
    if not _require(rep, s, SCHEDULE_KEYS, ['"schedule"'], "schedule"):
        return
    assert isinstance(s, dict)
    _enum(rep, s, "status", SCHEDULE_STATUS, ['"schedule"'])
    if s.get("status") == "failed" and not isinstance(s.get("error"), str):
        rep.add(KIND_SHAPE, ['"status": "failed"', '"schedule"'],
                "schedule.status が failed なのに error がない")
    if "workday" in s:
        _require(rep, s["workday"], WORKDAY_KEYS, ['"workday"'], "schedule.workday")
    today = s.get("today")
    if isinstance(today, dict):
        _require(rep, today, SCHEDULE_TODAY_KEYS, ['"today"'], "schedule.today")
        events = today.get("events")
        if not isinstance(events, list):
            rep.add(KIND_SHAPE, ['"events"', '"today"'], "schedule.today.events が配列でない")
        else:
            for e in events:
                if not _require(rep, e, EVENT_KEYS, ['"events"'], "schedule の予定"):
                    continue
                assert isinstance(e, dict)
                refs = e.get("ticket_refs")
                if refs is not None and (not isinstance(refs, list)
                                          or any(not isinstance(r, str) or not r for r in refs)):
                    rep.add(KIND_SHAPE, ['"ticket_refs"', '"events"'],
                            "ticket_refs が文字列の配列でない")
                meeting = e.get("online_meeting")
                if meeting is not None:
                    mh = ['"online_meeting"', '"events"']
                    if _require(rep, meeting, ONLINE_MEETING_KEYS, mh, "online_meeting"):
                        assert isinstance(meeting, dict)
                        if meeting.get("provider") != "teams":
                            rep.add(KIND_SHAPE, ['"provider"', *mh],
                                    "online_meeting.provider が teams ではない")
                        url = meeting.get("url")
                        m = _ABS_URL.match(url) if isinstance(url, str) else None
                        if not m or not url.startswith("https://") or not _allowed_external_host(m.group(1)):
                            rep.add(KIND_SHAPE, ['"url"', *mh],
                                    "online_meeting.url が https の Teams リンクではない")
                if e.get("private") is True:
                    if e.get("subject") != "予定あり":
                        rep.add(KIND_SHAPE, ['"subject"', '"events"'],
                                "非公開の予定の件名が「予定あり」ではない")
                    if e.get("location") is not None:
                        rep.add(KIND_SHAPE, ['"location"', '"events"'],
                                "非公開の予定に場所が入っている")
                    if refs:
                        rep.add(KIND_SHAPE, ['"ticket_refs"', '"events"'],
                                "非公開の予定にチケット番号が入っている")
                    if meeting is not None:
                        rep.add(KIND_SHAPE, ['"online_meeting"', '"events"'],
                                "非公開の予定に会議リンクが入っている")
    week = s.get("week")
    if isinstance(week, list):
        for day in week:
            _require(rep, day, SCHEDULE_WEEK_KEYS, ['"week"'], "schedule の週")
        _check_week(rep, s, today, week)


def _check_meta(rep: _Report, meta: object) -> None:
    hints = ['"meta"']
    if _require(rep, meta, META_KEYS, hints, "meta"):
        assert isinstance(meta, dict)
        _enum(rep, meta, "classify_mode", CLASSIFY_MODES, hints)
        if "organized" in meta:
            _require(rep, meta["organized"], ORGANIZED_KEYS, ['"organized"', *hints], "organized")


def _check_effort_models(rep: _Report, data: dict) -> None:
    models = data.get("effort_models")
    if models is None:
        return
    if not isinstance(models, list):
        rep.add(KIND_SHAPE, ['"effort_models"'], "effort_models が配列ではない")
        return
    for model in models:
        hints = ['"effort_models"']
        if not _require(rep, model, ("id", "label", "minutes"), hints, "effort_models の要素"):
            continue
        assert isinstance(model, dict)
        minutes = model.get("minutes")
        if not isinstance(minutes, int) or isinstance(minutes, bool) or minutes <= 0:
            rep.add(KIND_SHAPE, [_key_hint("minutes", minutes), *hints],
                    "effort_models.minutes が正の整数でない")
    default = data.get("default_effort_model")
    if default is not None and not isinstance(default, str):
        rep.add(KIND_SHAPE, ['"default_effort_model"'], "default_effort_model が文字列でも null でもない")


def check_fixture_shape(text: str) -> list[Violation]:
    """fixture の形（SCHEMA.md の必須キーと値の列挙）を検査する。"""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return [Violation(exc.lineno, KIND_SHAPE, "JSON として読めない")]
    rep = _Report(text)
    if not _require(rep, data, TOP_KEYS, [], "最上位"):
        return rep.items
    assert isinstance(data, dict)
    if "period" in data:
        _require(rep, data["period"], PERIOD_KEYS, ['"period"'], "period")
    _check_sources(rep, data)
    if "brief" in data:
        _check_brief(rep, data["brief"])
    if "weekly" in data:
        _check_brief(rep, data["weekly"], "weekly")
    if "counts" in data:
        _require(rep, data["counts"], COUNT_KEYS, ['"counts"'], "counts")
    categories = _category_ids(data)
    for t in _items(rep, data, "threads", ['"threads"'], "threads"):
        _check_thread(rep, t, categories)
    for s in _items(rep, data, "splits", ['"splits"'], "splits"):
        _check_split(rep, s)
    if "meta" in data:
        _check_meta(rep, data["meta"])
    if "schedule" in data:
        _check_schedule(rep, data["schedule"])
    _check_effort_models(rep, data)
    return rep.items


# ---------------------------------------------------------------- 検査6 fixture の整合（.json）

def _is_num(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_substring(needle: object, hay: object) -> bool:
    return isinstance(needle, str) and isinstance(hay, str) and needle in hay


def _check_counts(rep: _Report, counts: object, threads: list, categories: tuple[str, ...] = CATEGORIES) -> None:
    if not isinstance(counts, dict):
        return
    n = len(threads)
    hints = ['"counts"']
    if _is_num(counts.get("threads")) and counts["threads"] != n:
        rep.add(KIND_CONSISTENCY, hints, f"counts.threads が threads の数 {n} と一致しない")
    for c in categories:
        actual = sum(1 for t in threads if isinstance(t, dict) and t.get("category") == c)
        if _is_num(counts.get(c)) and counts[c] != actual:
            rep.add(KIND_CONSISTENCY, hints, f"counts.{c} が category が {c} の数と一致しない")
    values = [counts.get(c) for c in categories]
    if all(_is_num(v) for v in values) and sum(values) != n:
        rep.add(KIND_CONSISTENCY, hints,
                f"counts の分類別の合計が threads の数 {n} と一致しない")


def _check_bullets(rep: _Report, brief: object, thread_map: dict) -> None:
    if not isinstance(brief, dict) or not isinstance(brief.get("bullets"), list):
        return
    for b in brief["bullets"]:
        if not isinstance(b, dict):
            continue
        tid = b.get("thread_id")
        ev = b.get("evidence")
        hints = [_key_hint("thread_id", tid), '"brief"']
        if tid is None:
            if ev is not None:
                rep.add(KIND_CONSISTENCY, hints,
                        "thread_id が null なのに evidence がある（根拠のスレッドがない）")
            continue
        if not isinstance(tid, str) or tid not in thread_map:
            rep.add(KIND_CONSISTENCY, hints,
                    f"bullet の thread_id が threads にない: {_show(tid)}")
            continue
        if ev is not None and not _is_substring(ev, thread_map[tid].get("excerpt")):
            rep.add(KIND_CONSISTENCY, [_key_hint("evidence", ev), *hints],
                    "bullet の evidence が、そのスレッドの excerpt の部分文字列ではない")


def _check_notes_consistency(rep: _Report, brief: object, thread_map: dict, key: str) -> None:
    if not isinstance(brief, dict):
        return
    groups: list[tuple[str, list]] = []
    for name in NOTE_LIMITS:
        notes = brief.get(name)
        if isinstance(notes, list):
            groups.append((name, notes))
    work = brief.get("work")
    if isinstance(work, dict):
        for name in WORK_KEYS:
            notes = work.get(name)
            if isinstance(notes, list):
                groups.append((f"work.{name}", notes))
    for name, notes in groups:
        for note in notes:
            if not isinstance(note, dict):
                continue
            tid = note.get("thread_id")
            ev = note.get("evidence")
            hints = [_key_hint("thread_id", tid), f'"{key}"']
            if tid is None:
                if ev is not None:
                    rep.add(KIND_CONSISTENCY, hints,
                            f"{name} で thread_id が null なのに evidence がある")
                continue
            if not isinstance(tid, str) or tid not in thread_map:
                rep.add(KIND_CONSISTENCY, hints,
                        f"{name} の thread_id が threads にない: {_show(tid)}")
                continue
            if ev is not None and not _is_substring(ev, thread_map[tid].get("excerpt")):
                rep.add(KIND_CONSISTENCY, [_key_hint("evidence", ev), *hints],
                        f"{name} の evidence が、そのスレッドの excerpt の部分文字列ではない")


def _check_thread_evidence(rep: _Report, threads: list) -> None:
    for t in threads:
        if not isinstance(t, dict):
            continue
        ev = t.get("evidence")
        if ev is None:
            continue
        if not _is_substring(ev, t.get("excerpt")):
            rep.add(KIND_CONSISTENCY,
                    [_key_hint("evidence", ev), _key_hint("id", t.get("id")), '"threads"'],
                    "スレッドの evidence が、自分の excerpt の部分文字列ではない")


def _check_split_ids(rep: _Report, splits: object, thread_map: dict) -> None:
    if not isinstance(splits, list):
        return
    for s in splits:
        if not isinstance(s, dict):
            continue
        tid = s.get("thread_id")
        if not isinstance(tid, str) or tid not in thread_map:
            rep.add(KIND_CONSISTENCY, [_key_hint("thread_id", tid), '"splits"'],
                    f"splits の thread_id が threads にない: {_show(tid)}")


def check_fixture_consistency(text: str) -> list[Violation]:
    """fixture の内部の整合（件数、根拠の引用、スレッドの参照）を検査する。"""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []  # 形の検査が報告する
    if not isinstance(data, dict) or not isinstance(data.get("threads"), list):
        return []
    threads = data["threads"]
    categories = _category_ids(data)
    rep = _Report(text)
    thread_map: dict[str, dict] = {}
    for t in threads:
        if isinstance(t, dict) and isinstance(t.get("id"), str):
            thread_map[t["id"]] = t
    _check_counts(rep, data.get("counts"), threads, categories)
    _check_bullets(rep, data.get("brief"), thread_map)
    _check_bullets(rep, data.get("weekly"), thread_map)
    _check_notes_consistency(rep, data.get("brief"), thread_map, "brief")
    _check_notes_consistency(rep, data.get("weekly"), thread_map, "weekly")
    _check_thread_evidence(rep, threads)
    _check_split_ids(rep, data.get("splits"), thread_map)
    return rep.items


# ---------------------------------------------------------------- 振り分けと実行

def check_text(rel_path: str, text: str) -> list[Violation]:
    """ファイルの拡張子に応じて、当てはまる検査をすべて実行する。"""
    suffix = PurePosixPath(rel_path).suffix.lower()
    out: list[Violation] = []
    out += check_external_refs(text)
    out += check_emails(text)
    out += check_tickets(text)
    if suffix == ".js":
        out += check_forbidden_js(text)
    if suffix == ".json":
        out += check_fixture_shape(text)
        out += check_fixture_consistency(text)
    return sorted(out, key=lambda v: v.line)


def collect_targets(root: Path) -> list[Path]:
    targets: list[Path] = []
    groups = (
        (root / "mock", {".html", ".css", ".js"}),
        (root / "fixtures" / "mock", {".json"}),
    )
    for base, suffixes in groups:
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_file() and p.suffix.lower() in suffixes:
                targets.append(p)
    return targets


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="モックと fixture の規則を検査する")
    parser.add_argument("--root", default=None,
                        help="リポジトリのルート（省略時はこのスクリプトの親の親）")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else ROOT_DEFAULT

    problems = 0
    for path in collect_targets(root):
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            print(f"{rel}:1: {KIND_ENCODING}: UTF-8 として読めない")
            problems += 1
            continue
        for v in check_text(rel, text):
            print(f"{rel}:{v.line}: {v.kind}: {v.message}")
            problems += 1
    if problems:
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
