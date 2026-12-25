"""手動更新。署名なしの配布物を、明示した共有フォルダから読む。

自動更新は行わない。`update.cmd` からだけ動かし、確認を取ってから
`install.py` を呼ぶ。失敗しても `current.txt` は変えない。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import install  # noqa: E402


SCHEMA_VERSION = 4
PACKAGE_NAME = "situation-board"
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
PREFIX_LEN = 12
MAX_EXTRACT_BYTES = 1024 * 1024 * 1024


class UpdateError(RuntimeError):
    """更新を続けられない理由を持つ。理由コードはログにだけ残す。"""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_current(home: Path) -> str | None:
    path = home / "current.txt"
    if not path.is_file():
        return None
    value = path.read_text(encoding="utf-8").strip()
    return value or None


def _read_latest(path: Path) -> tuple[dict[str, Any], str]:
    try:
        raw = path.read_bytes()
    except FileNotFoundError as exc:
        raise UpdateError(
            "manifest_missing",
            f"更新マニフェストが見つかりません: {path.name}。"
            "共有フォルダに接続できるか、`update.manifest` の場所を確認してください。",
        ) from exc
    except OSError as exc:
        raise UpdateError(
            "manifest_unreachable",
            f"更新マニフェストを読めません: {path.name}。"
            "共有フォルダに接続できるか、読み取り権限を確認してください。",
        ) from exc
    digest = _sha256_bytes(raw)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UpdateError(
            "manifest_invalid",
            f"更新マニフェストが JSON ではありません: {path.name}。配布担当に連絡してください。",
        ) from exc
    if not isinstance(data, dict):
        raise UpdateError(
            "manifest_invalid",
            f"更新マニフェストの形式が不正です: {path.name}。配布担当に連絡してください。",
        )
    if data.get("schema_version") != SCHEMA_VERSION:
        raise UpdateError(
            "manifest_schema",
            f"更新マニフェストの版が対応していません: {path.name}。アプリの版を確認してください。",
        )
    if str(data.get("package") or "") != PACKAGE_NAME:
        raise UpdateError(
            "manifest_package",
            f"更新マニフェストの package が違います: {path.name}。配布担当に連絡してください。",
        )
    version = str(data.get("version") or "")
    if not install.VERSION_RE.match(version):
        raise UpdateError(
            "manifest_version",
            f"更新マニフェストの版数が不正です: {path.name}。配布担当に連絡してください。",
        )
    return data, digest


def _profile_entry(data: dict[str, Any], profile: str) -> dict[str, Any]:
    profiles = data.get("profiles")
    if not isinstance(profiles, dict):
        raise UpdateError("profile_missing", "更新マニフェストに profiles がありません。")
    entry = profiles.get(profile)
    if not isinstance(entry, dict):
        raise UpdateError("profile_missing", f"更新マニフェストに {profile} がありません。")
    archive = str(entry.get("archive") or "")
    sha256 = str(entry.get("sha256") or "")
    manifest_sha256 = str(entry.get("manifest_sha256") or "")
    size = entry.get("size")
    if not archive:
        raise UpdateError("profile_invalid", f"{profile} の archive がありません。")
    if not SHA256_RE.match(sha256):
        raise UpdateError("profile_invalid", f"{profile} の sha256 が不正です。")
    if not SHA256_RE.match(manifest_sha256):
        raise UpdateError("profile_invalid", f"{profile} の manifest_sha256 が不正です。")
    if not isinstance(size, int) or size < 0:
        raise UpdateError("profile_invalid", f"{profile} の size が不正です。")
    return entry


def _safe_child(base: Path, relative: str) -> Path:
    value = str(relative or "").replace("\\", "/")
    pure = PurePosixPath(value)
    if not pure.parts or pure.is_absolute() or ".." in pure.parts:
        raise UpdateError("unsafe_path", "配布物の相対パスが不正です。")
    target = base.joinpath(*pure.parts)
    try:
        target.resolve().relative_to(base.resolve())
    except ValueError as exc:
        raise UpdateError("unsafe_path", "配布物のパスが共有フォルダの外を指しています。") from exc
    return target


def _manifest_path(home: Path, explicit: str | None) -> Path:
    raw = str(explicit or "").strip()
    if not raw:
        config_path = home / "site" / "config.json"
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise UpdateError(
                "manifest_missing",
                "更新マニフェストの場所が設定されていません。"
                "`site\\config.json` の `update.manifest` に `latest.json` の場所を設定してください。",
            ) from exc
        update = config.get("update") if isinstance(config, dict) else None
        if isinstance(update, dict):
            raw = str(update.get("manifest") or "").strip()
    if not raw:
        raise UpdateError(
            "manifest_missing",
            "更新マニフェストの場所が設定されていません。"
            "`site\\config.json` の `update.manifest` に `latest.json` の場所を設定してください。",
        )
    expanded = os.path.expandvars(os.path.expanduser(raw))
    path = Path(expanded)
    if not path.is_absolute():
        path = home / "site" / path
    if path.is_dir():
        path = path / "latest.json"
    return path


def _installed_profile(home: Path, current: str) -> str:
    runtime_path = home / "runtime.json"
    if runtime_path.is_file():
        try:
            record = json.loads(runtime_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            record = {}
        profile = str(record.get("profile") or "") if isinstance(record, dict) else ""
        if not profile and isinstance(record, dict) and record.get("source") == "bundled":
            profile = "standalone"
        if profile:
            return profile
    profile_path = home / "releases" / current / "profile.json"
    if profile_path.is_file():
        try:
            record = json.loads(profile_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            record = {}
        profile = str(record.get("profile") or "") if isinstance(record, dict) else ""
        if profile:
            return profile
    return "client-setup"


def _edgeai_home(home: Path) -> Path | None:
    runtime_path = home / "runtime.json"
    if not runtime_path.is_file():
        return None
    try:
        record = json.loads(runtime_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    raw = str(record.get("edgeai_home") or "").strip() if isinstance(record, dict) else ""
    return Path(raw) if raw else None


def _extract_zip(archive: Path, dest: Path) -> None:
    total = 0
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            pure = PurePosixPath(name)
            if not pure.parts or pure.is_absolute() or ".." in pure.parts:
                raise UpdateError("unsafe_zip", "配布 zip に安全でないパスがあります。")
            target = dest.joinpath(*pure.parts)
            try:
                target.resolve().relative_to(dest.resolve())
            except ValueError as exc:
                raise UpdateError("unsafe_zip", "配布 zip のパスが展開先の外を指しています。") from exc
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise UpdateError("unsafe_zip", "配布 zip にシンボリックリンクがあります。")
            total += max(0, int(info.file_size))
            if total > MAX_EXTRACT_BYTES:
                raise UpdateError("zip_too_large", "配布 zip の展開後の大きさが上限を超えています。")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)


def _verify_inner(temp: Path, entry: dict[str, Any], version: str, profile: str) -> None:
    manifest_path = temp / install.MANIFEST_NAME
    if not manifest_path.is_file():
        raise UpdateError("inner_manifest_missing", "配布 zip に manifest.json がありません。")
    digest = install.sha256_file(manifest_path)
    if digest.lower() != str(entry.get("manifest_sha256") or "").lower():
        raise UpdateError("inner_manifest_hash", "配布 zip の manifest.json の SHA-256 が不一致です。")
    try:
        inner = install.load_manifest(temp)
        inner_profile = install.load_profile(temp)
    except install.InstallError as exc:
        raise UpdateError("inner_manifest_invalid", f"配布 zip の manifest を読めません: {exc}") from exc
    if str(inner.get("version") or "") != version:
        raise UpdateError("inner_manifest_version", "配布 zip の版数が更新マニフェストと違います。")
    if str(inner_profile.get("profile") or "") != profile:
        raise UpdateError("inner_manifest_profile", "配布 zip の profile が導入済みの profile と違います。")


def _log_path(home: Path) -> Path:
    base = home / "logs"
    base.mkdir(parents=True, exist_ok=True)
    stem = f"update-{install.stamp()}"
    path = base / f"{stem}.json"
    index = 1
    while path.exists():
        path = base / f"{stem}-{index}.json"
        index += 1
    return path


def _write_log(home: Path, record: dict[str, Any]) -> Path:
    path = _log_path(home)
    install.write_text(path, json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    return path


def _fail(home: Path, record: dict[str, Any], reason: str, message: str) -> None:
    record = dict(record)
    current = str(record.get("from_version") or "")
    record.update(result="fail", reason=reason, current_unchanged=_read_current(home) == current)
    try:
        _write_log(home, record)
    except OSError:
        pass
    try:
        releases = home / "releases"
        rollback_available = releases.is_dir() and sum(
            1 for item in releases.iterdir() if item.is_dir()
        ) > 1
    except OSError:
        rollback_available = None
    try:
        install.write_airgap_update(
            home,
            install.installed_app(home),
            from_version=str(record.get("from_version") or ""),
            to_version=str(record.get("to_version") or ""),
            result="fail",
            reason=reason,
            manifest_schema=record.get("manifest_schema"),
            manifest_sha256=record.get("manifest_sha256"),
            archive_sha256=record.get("archive_sha256"),
            profile=record.get("profile"),
            current_before=record.get("from_version"),
            current_after=_read_current(home),
            rollback_available=rollback_available or None,
        )
    except Exception:  # noqa: BLE001 - 記録の失敗で更新を止めない
        pass
    raise UpdateError(reason, message)


def run(
    home: Path,
    *,
    manifest: str | None = None,
    yes: bool = False,
    allow_downgrade: bool = False,
    force: bool = False,
    no_restart: bool = False,
    confirm: Callable[[str], bool] | None = None,
    install_runner: Callable[..., Any] | None = None,
    out: Callable[[str], None] = print,
) -> dict[str, Any]:
    home = home.resolve()
    current = _read_current(home)
    if not current:
        raise UpdateError("current_missing", "current.txt がありません。先に setup.cmd を実行してください。")
    record: dict[str, Any] = {
        "schema_version": 1,
        "ts": install.now_iso(),
        "event": "update",
        "result": "running",
        "reason": None,
        "from_version": current,
        "to_version": None,
        "profile": None,
        "archive_sha256": None,
        "manifest_sha256": None,
        "current_unchanged": True,
    }
    try:
        latest_path = _manifest_path(home, manifest)
        data, manifest_digest = _read_latest(latest_path)
    except UpdateError as exc:
        # マニフェストを読む段階の失敗も、更新の1回として残す。
        _fail(home, record, exc.reason, exc.message)

    try:
        version = str(data.get("version") or "")
        profile = _installed_profile(home, current)
        record.update(
            to_version=version,
            profile=profile,
            manifest_schema=data.get("schema_version"),
            manifest_sha256=manifest_digest[:PREFIX_LEN],
        )
        entry = _profile_entry(data, profile)
        record["archive_sha256"] = str(entry.get("sha256") or "").lower()[:PREFIX_LEN]

        try:
            current_key = install._version_tuple(current)
            candidate_key = install._version_tuple(version)
        except ValueError as exc:
            raise UpdateError("version_invalid", "版数を比較できません。") from exc
        if candidate_key == current_key and not force:
            record.update(result="same", reason="same_version", current_unchanged=True)
            _write_log(home, record)
            try:
                install.write_airgap_update(
                    home,
                    install.installed_app(home),
                    from_version=current,
                    to_version=version,
                    result="skip",
                    reason="version_same",
                    manifest_schema=record.get("manifest_schema"),
                    manifest_sha256=record.get("manifest_sha256"),
                    archive_sha256=record.get("archive_sha256"),
                    profile=profile,
                    current_before=current,
                    current_after=current,
                )
            except Exception:  # noqa: BLE001 - 記録の失敗で更新を止めない
                pass
            out(f"同じ版です: {current}")
            return record
        if candidate_key < current_key and not allow_downgrade:
            _fail(home, record, "downgrade", "前の版へは戻しません。戻すときは rollback.cmd を使ってください。")

        archive = _safe_child(latest_path.parent, str(entry.get("archive") or ""))
        if not archive.is_file():
            _fail(home, record, "archive_missing", "更新の zip がありません。")
        if archive.stat().st_size != int(entry.get("size") or -1):
            _fail(home, record, "archive_size", "更新の zip の大きさが一致しません。")
        archive_digest = install.sha256_file(archive)
        if archive_digest.lower() != str(entry.get("sha256") or "").lower():
            _fail(home, record, "archive_hash", "更新の zip の SHA-256 が一致しません。")

        try:
            current_manifest = latest_path.read_bytes()
        except OSError as exc:
            _fail(home, record, "manifest_changed", "更新マニフェストを読み直せません。")
        if _sha256_bytes(current_manifest) != manifest_digest:
            _fail(home, record, "manifest_changed", "更新マニフェストが途中で変わりました。")

        out("署名なしの手動更新です。配布元の共有フォルダを確認してください。")
        out(f"現在: {current}")
        out(f"更新先: {version}")
        out(f"profile: {profile}")
        out(f"zip SHA-256: {archive_digest[:PREFIX_LEN]}")
        if not yes:
            ask = confirm or (lambda prompt: input(prompt).strip().lower() in {"y", "yes"})
            if not ask("更新しますか？ [y/N] "):
                record.update(result="cancel", reason="cancelled", current_unchanged=True)
                _write_log(home, record)
                try:
                    install.write_airgap_update(
                        home,
                        install.installed_app(home),
                        from_version=current,
                        to_version=version,
                        result="skip",
                        reason="cancelled",
                        manifest_schema=record.get("manifest_schema"),
                        manifest_sha256=record.get("manifest_sha256"),
                        archive_sha256=record.get("archive_sha256"),
                        profile=profile,
                        current_before=current,
                        current_after=current,
                    )
                except Exception:  # noqa: BLE001 - 記録の失敗で更新を止めない
                    pass
                out("更新を中止しました。")
                return record

        try:
            site_manifest = install.read_update_manifest(latest_path.parent)
        except install.SiteManifestError as exc:
            _fail(home, record, exc.reason, str(exc))
        record["site_manifest"] = {
            "present": site_manifest is not None,
            "sha256": (
                hashlib.sha256(site_manifest.encode("utf-8")).hexdigest()[:PREFIX_LEN]
                if site_manifest
                else None
            ),
        }

        with tempfile.TemporaryDirectory(prefix="sb-update-") as raw_temp:
            temp = Path(raw_temp)
            try:
                _extract_zip(archive, temp)
            except (OSError, zipfile.BadZipFile) as exc:
                _fail(home, record, "archive_invalid", f"更新の zip を展開できません: {type(exc).__name__}")
            _verify_inner(temp, entry, version, profile)
            runner = install_runner or install.install
            try:
                install_result = runner(
                    source=temp,
                    home=home,
                    python_override=sys.executable,
                    edgeai_home=_edgeai_home(home),
                    force=force,
                    update_manifest_override=site_manifest,
                    no_restart=no_restart,
                )
            except install.InstallError as exc:
                _fail(home, record, "install_failed", f"導入に失敗しました: {exc}")
            except Exception as exc:  # noqa: BLE001
                _fail(home, record, "install_failed", f"導入に失敗しました: {type(exc).__name__}")

        after = _read_current(home)
        if after != version:
            _fail(home, record, "current_not_switched", "導入後に current.txt が切り替わりませんでした。")
        result_data = install_result if isinstance(install_result, dict) else {}
        lifecycle = result_data.get("app_lifecycle") or {}
        restart = lifecycle.get("restart") or {}
        warning = restart.get("ok") is False
        reason = "installed"
        if warning:
            reason = "restart_timeout" if restart.get("reason") == "restart_timeout" else "restart_failed"
        record.update(
            result="warn" if warning else "ok",
            reason=reason,
            current_unchanged=False,
            app_lifecycle=result_data.get("app_lifecycle"),
        )
        _write_log(home, record)
        try:
            releases = home / "releases"
            rollback_available = releases.is_dir() and sum(1 for item in releases.iterdir() if item.is_dir()) > 1
            install.write_airgap_update(
                home,
                install.installed_app(home),
                from_version=current,
                to_version=version,
                result=record["result"],
                reason=reason,
                manifest_schema=record.get("manifest_schema"),
                manifest_sha256=record.get("manifest_sha256"),
                archive_sha256=record.get("archive_sha256"),
                profile=profile,
                backup_created=bool(result_data.get("config_backup")),
                rollback_available=rollback_available,
                current_before=current,
                current_after=after,
            )
        except Exception:  # noqa: BLE001 - 記録の失敗で更新を止めない
            pass
        out(f"更新しました: {current} -> {version}")
        return record
    except UpdateError:
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SituationBoard manual updater")
    parser.add_argument("--home", default=str(install.default_home()), help="導入先")
    parser.add_argument("--manifest", help="latest.json の場所。既定は site/config.json の update.manifest")
    parser.add_argument(
        "--set-manifest",
        help="更新先を変更して保存する。latest.json の場所",
    )
    parser.add_argument("--yes", action="store_true", help="確認を省略する")
    parser.add_argument("--allow-downgrade", action="store_true", help="前の版への更新を許可する")
    parser.add_argument("--force", action="store_true", help="同じ版をもう一度入れる")
    parser.add_argument("--no-restart", action="store_true", help="更新後にアプリを起動し直さない")
    args = parser.parse_args(argv)
    home = Path(install.normalize_path_arg(args.home))
    try:
        if args.set_manifest:
            if args.manifest:
                print(
                    "--set-manifest と --manifest は同時に使えません。",
                    file=sys.stderr,
                )
                return 2
            result = install.set_update_manifest(home, args.set_manifest)
            if result.get("changed"):
                print("更新先を変更しました。")
            else:
                print("更新先は既に設定されています。")
            return 0
        record = run(
            home,
            manifest=args.manifest,
            yes=args.yes,
            allow_downgrade=args.allow_downgrade,
            force=args.force,
            no_restart=args.no_restart,
        )
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0
    except UpdateError as exc:
        print(f"NG: {exc.message}", file=sys.stderr)
        print(json.dumps({"ok": False, "reason": exc.reason}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
