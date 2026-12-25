"""ログと持ち帰り用バンドル。

ログは「実装の妥当性」と「今後の計画」に使う集計だけを残す。
メールの件名、本文、宛先、下書き、view.json の中身は残さない。
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
import re
import threading
import time
import uuid
import zipfile
from contextlib import contextmanager
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Iterator

from . import __version__, activity, log_export
from .config import app_data_dir, is_windows

CONTENT_KEYS = {
    "subject",
    "body",
    "excerpt",
    "sender",
    "sender_name",
    "sender_email",
    "to",
    "cc",
    "draft",
    "drafts",
    "api_key",
    "embed_api_key",
    "authorization",
    "evidence",
    "text",
}
LOGGER_NAME = "situation_board"
_USAGE_LOCK = threading.Lock()


def logs_dir(config: dict[str, Any]) -> Path:
    cfg = config.get("logging", {}) if isinstance(config.get("logging"), dict) else {}
    value = str(cfg.get("dir") or "").strip()
    if value:
        return Path(value).expanduser()
    return app_data_dir(config) / "logs"


def _now() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def _redact(value: str) -> str:
    text = str(value)
    home = str(Path.home())
    if home:
        text = text.replace(home, "%USERPROFILE%")
    for env in ("LOCALAPPDATA", "USERPROFILE", "APPDATA"):
        path = os.environ.get(env)
        if path:
            text = text.replace(path, f"%{env}%")
    text = re.sub(r"(?i)([A-Z]:\\Users\\)[^\\\s]+", r"\1%USERNAME%", text)
    return text


def _scrub(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _scrub(v) for k, v in value.items() if str(k).lower() not in CONTENT_KEYS}
    if isinstance(value, list):
        return [_scrub(v) for v in value[:50]]
    if isinstance(value, str):
        return _redact(value)[:500]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return _redact(str(value))[:500]


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}-{uuid.uuid4().hex}.tmp")
    try:
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(_scrub(value), f, ensure_ascii=False, indent=2, sort_keys=True)
        for attempt in range(4):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 3:
                    raise
                time.sleep(0.05 * (attempt + 1))
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def _append_jsonl(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.stat().st_size > 1_000_000:
        try:
            path.replace(path.with_suffix(path.suffix + ".1"))
        except OSError:
            pass
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(_scrub(value), ensure_ascii=False, separators=(",", ":")) + "\n")


def _read_json(path: Path) -> Any | None:
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def _read_jsonl(path: Path, limit: int = 500) -> list[Any]:
    if not path.is_file():
        return []
    out: list[Any] = []
    try:
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                if len(out) >= limit:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except OSError:
        return []
    return out


def readme_text(config: dict[str, Any], *, first_run: bool) -> str:
    title = "初回起動ログ" if first_run else "ログ一式"
    return f"""SituationBoard {title}
version: {__version__}
created: {_now()}

## これは何か

SituationBoard の動作確認と、今後の計画に使う集計です。
メールの件名、本文、宛先、下書き、view.json と digests.json の中身は含めていません。

## 持ち帰るファイル

- last-run.json: 直近の実行結果。件数、分類、処理時間、AI の使用状況、失敗理由。
- run-history.jsonl: 実行ごとの履歴。時間、分類の偏り、AI とルールの一致、失敗の推移。
- activity.txt / activity.jsonl: 起動ごとの集計と操作の流れ。期限、検索、課題の処理結果。
- events.jsonl: 起動、更新、環境確認、ログ作成、メールを開く操作。利用の判断に使う。
- doctor-latest.json: 環境確認の結果。COM、MCP、AI、共有フォルダ、権限の可否。
- airgap-setup.json: 直近のセットアップまたは更新の結果。
- airgap-latest.json: 直近の起動環境と、各段階の最後の結果。
- airgap-history.jsonl: セットアップ、更新、起動、画面、メール、AI、設定、環境確認、終了の履歴。
- lifecycle-history.jsonl: 起動中の版の判定、停止、再起動、画面の開閉、終了時の後始末の結果。版、理由、方法、待ち時間、残存物の真偽値だけ。
- usage.json: 画面の操作回数。試用の継続判断に使う。
- app.log: 警告とエラーの件数だけ。
- view-summary.json: 表示データの件数とメタ情報だけ。スレッド本文は含まない。
- outlook-diagnostics.jsonl: Outlook の取得状況。許可した指標だけを収録。
- manifest.json: 各ファイルの SHA-256 とサイズ。

## 含めないもの

- view.json
- digests.json
- mail-cache.json
- メールの件名、本文、宛先、添付名
- site/config.json、API キー、トークン
- ai-cache.json
- メールボックスの実データ
- エアギャップ検証ログの実パス、UNC パス、ホスト名、ユーザー名、メールアドレス、件名、本文、API キー

## 注意

記録は許可された項目だけを取り出します。持ち出す前に内容と共有先を確認してください。
"""


def ensure_logs(config: dict[str, Any]) -> Path:
    path = logs_dir(config)
    path.mkdir(parents=True, exist_ok=True)
    readme = path / "README.txt"
    text = readme_text(config, first_run=False)
    try:
        current = readme.read_text(encoding="utf-8") if readme.is_file() else ""
    except OSError:
        current = ""
    # 版が上がったら README も更新する。古い版の説明を残さない。
    if current != text:
        try:
            readme.write_text(text, encoding="utf-8")
        except OSError:
            pass
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    target = path / "app.log"
    # 出力先が変わったら古いハンドラを閉じる。Windows では開いたままのファイルを
    # 削除できないため、テストの後片付けと設定の切り替えで詰まる。
    for handler in list(logger.handlers):
        if not isinstance(handler, RotatingFileHandler):
            continue
        if _same_path(handler.baseFilename, target):
            return path
        logger.removeHandler(handler)
        handler.close()
    handler = RotatingFileHandler(target, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return path


def _same_path(left: str | Path, right: str | Path) -> bool:
    return os.path.normcase(os.path.abspath(str(left))) == os.path.normcase(os.path.abspath(str(right)))


def close_logs() -> None:
    """開いたままのログファイルを閉じる。終了時とテストの後片付けで使う。"""
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        if isinstance(handler, RotatingFileHandler):
            logger.removeHandler(handler)
            handler.close()


def get_logger() -> logging.Logger:
    return logging.getLogger(LOGGER_NAME)


class EventLogger:
    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.dir = ensure_logs(config)
        self.path = self.dir / "events.jsonl"
        self.session_id = uuid.uuid4().hex[:12]
        self.activity = None

    def event(self, name: str, **fields: Any) -> None:
        if self.activity is not None:
            self.activity.record(name, **fields)
        _append_jsonl(
            self.path,
            {"ts": _now(), "session": self.session_id, "event": name, **fields},
        )


class RunRecorder:
    def __init__(self, config: dict[str, Any], kind: str, *, source: str | None = None, started_from: str = "server"):
        self.config = config
        self.kind = kind
        self.source = source
        self.started_from = started_from
        self.run_id = uuid.uuid4().hex[:12]
        self.started = time.perf_counter()
        self.started_at = _now()
        self.stages: dict[str, int] = {}
        self.errors: list[dict[str, str]] = []
        self.counts: dict[str, int] = {}
        self.quality: dict[str, Any] = {}
        self.ai: dict[str, Any] = {}
        self.features: dict[str, bool] = {}
        self.dir = ensure_logs(config)
        self.events = EventLogger(config)

    @contextmanager
    def stage(self, name: str) -> Iterator[None]:
        start = time.perf_counter()
        try:
            yield
        finally:
            self.stages[name] = int((time.perf_counter() - start) * 1000)

    def error(self, stage: str, code: str) -> None:
        self.errors.append({"stage": stage, "code": str(code)[:120]})

    def finish(self, status: str = "ok", *, view: dict[str, Any] | None = None, error: str | None = None) -> dict[str, Any]:
        meta = view.get("meta", {}) if isinstance(view, dict) else {}
        metrics = meta.get("metrics", {}) if isinstance(meta, dict) else {}
        if view:
            self.counts = view.get("counts", self.counts) if isinstance(view.get("counts"), dict) else self.counts
            self.quality = metrics.get("quality", self.quality) if isinstance(metrics, dict) else self.quality
            self.ai = metrics.get("ai", self.ai) if isinstance(metrics, dict) else self.ai
            self.features = metrics.get("features", self.features) if isinstance(metrics, dict) else self.features
            self.source = meta.get("source", self.source) if isinstance(meta, dict) else self.source
        if error:
            self.error("run", error)
        result = {
            "run_id": self.run_id,
            "kind": self.kind,
            "status": status,
            "app_version": __version__,
            "release": __version__,
            "started_from": self.started_from,
            "config_hash": hashlib.sha256(
                json.dumps(self.config, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
            ).hexdigest()[:16],
            "prompt_versions": meta.get("prompt_versions") if isinstance(meta, dict) else None,
            "started_at": self.started_at,
            "finished_at": _now(),
            "duration_ms": int((time.perf_counter() - self.started) * 1000),
            "source": self.source,
            "stages": {**self.stages, **((metrics.get("stages") or {}) if isinstance(metrics, dict) else {})},
            "counts": self.counts,
            "quality": self.quality,
            "ai": self.ai,
            "features": self.features,
            "errors": self.errors,
            "privacy": {"content_logged": False},
        }
        _write_json(self.dir / "last-run.json", result)
        _append_jsonl(self.dir / "run-history.jsonl", result)
        self.events.event("run_finished", run_id=self.run_id, kind=self.kind, status=status, duration_ms=result["duration_ms"], source=self.source)
        return result


def save_doctor(config: dict[str, Any], result: dict[str, Any]) -> Path:
    path = ensure_logs(config) / "doctor-latest.json"
    _write_json(path, result)
    _append_jsonl(ensure_logs(config) / "doctor-history.jsonl", result)
    EventLogger(config).event("doctor", summary=result.get("summary"), generated_at=result.get("generated_at"))
    return path


def usage(config: dict[str, Any]) -> dict[str, int]:
    value = _read_json(ensure_logs(config) / "usage.json")
    return value if isinstance(value, dict) else {}


def increment_usage(config: dict[str, Any], key: str) -> dict[str, int]:
    with _USAGE_LOCK:
        data = usage(config)
        data[key] = int(data.get(key, 0)) + 1
        data["last_at"] = _now()  # type: ignore[assignment]
        try:
            _write_json(ensure_logs(config) / "usage.json", data)
        except OSError as exc:
            logger = logging.getLogger(LOGGER_NAME)
            if logger.handlers:
                logger.warning("usage.json を更新できません: %s", type(exc).__name__)
            try:
                EventLogger(config).event(
                    "usage_write_failed", key=key, error=type(exc).__name__
                )
            except OSError:
                pass
    return data


def _view_summary(config: dict[str, Any]) -> dict[str, Any] | None:
    value = _read_json(app_data_dir(config) / "view.json")
    if not isinstance(value, dict):
        return None
    return {
        "schema_version": value.get("schema_version"),
        "generated_at": value.get("generated_at"),
        "as_of": value.get("as_of"),
        "counts": value.get("counts"),
        "sources": value.get("sources"),
        "meta": value.get("meta"),
    }


FOLDER_AUDIT_PATH_KEYS = {"path", "folder_path", "folder_name", "name"}


def _sanitize_view_summary(summary: dict[str, Any]) -> dict[str, Any]:
    """持ち帰り用の要約から、フォルダの実パスと表示名だけを落とす。"""
    clean = copy.deepcopy(summary)
    sources = clean.get("sources")
    if not isinstance(sources, list):
        return clean
    for source in sources:
        if not isinstance(source, dict):
            continue
        audit = source.get("audit")
        folders = audit.get("folders") if isinstance(audit, dict) else None
        if not isinstance(folders, list):
            continue
        for folder in folders:
            if not isinstance(folder, dict):
                continue
            for key in FOLDER_AUDIT_PATH_KEYS:
                folder.pop(key, None)
    return clean


def bundle_logs(config: dict[str, Any], *, first_run: bool = False, doctor_result: dict[str, Any] | None = None) -> dict[str, Any]:
    directory = ensure_logs(config)
    if doctor_result is not None:
        save_doctor(config, doctor_result)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    bundle_dir = directory / "bundles"
    bundle_dir.mkdir(parents=True, exist_ok=True)
    name = f"situation-board-first-run-{stamp}.zip" if first_run else f"situation-board-logs-{stamp}.zip"
    path = bundle_dir / name

    entries: list[tuple[str, bytes]] = []
    entries.append(("README.txt", readme_text(config, first_run=first_run).encode("utf-8")))
    for filename in (
        "last-run.json",
        "run-history.jsonl",
        "events.jsonl",
        "usage.json",
        "doctor-latest.json",
        "app.log",
        "outlook-diagnostics.jsonl",
        "airgap-setup.json",
        "airgap-latest.json",
        "airgap-history.jsonl",
        "lifecycle-history.jsonl",
    ):
        file_path = directory / filename
        if file_path.is_file():
            entries.append((filename, log_export.encode(filename, file_path.read_text(encoding="utf-8", errors="replace"))))
    summary = _view_summary(config)
    if summary is not None:
        entries.append(
            (
                "view-summary.json",
                json.dumps(
                    log_export.project(_sanitize_view_summary(summary)),
                    ensure_ascii=False,
                    indent=2,
                ).encode("utf-8"),
            )
        )

    entries.extend(activity.bundle(directory))
    manifest_files = []
    for filename, data in entries:
        manifest_files.append({"name": filename, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    manifest = {
        "app": "SituationBoard",
        "version": __version__,
        "created_at": _now(),
        "first_run": first_run,
        "files": manifest_files,
        "privacy": {"content_included": False},
    }
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for filename, data in entries:
            zf.writestr(filename, data)
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    info = {
        "ok": True,
        "path": str(path),
        "size": path.stat().st_size,
        "sha256": digest,
        "files": [e[0] for e in entries] + ["manifest.json"],
        "first_run": first_run,
        "created_at": _now(),
    }
    EventLogger(config).event("logs_bundle", size=info["size"], first_run=first_run)
    increment_usage(config, "logs_bundle")
    return info


def first_run_info(config: dict[str, Any]) -> dict[str, Any] | None:
    value = _read_json(ensure_logs(config) / "first-run.json")
    return value if isinstance(value, dict) else None


def complete_first_run(config: dict[str, Any], bundle: dict[str, Any], doctor_result: dict[str, Any]) -> dict[str, Any]:
    info = {
        "completed_at": _now(),
        "bundle": bundle,
        "doctor_summary": doctor_result.get("summary"),
    }
    _write_json(ensure_logs(config) / "first-run.json", info)
    EventLogger(config).event("first_run", summary=doctor_result.get("summary"))
    return info


def list_logs(config: dict[str, Any]) -> list[dict[str, Any]]:
    directory = ensure_logs(config)
    out: list[dict[str, Any]] = []
    for path in sorted(directory.iterdir()):
        if path.is_file():
            out.append({"name": path.name, "size": path.stat().st_size, "modified_at": datetime.fromtimestamp(path.stat().st_mtime).astimezone().replace(microsecond=0).isoformat()})
    return out


def platform_label() -> str:
    return "windows" if is_windows() else "linux"
