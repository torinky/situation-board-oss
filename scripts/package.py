"""SituationBoard のエアギャップ配布パッケージを作る。

使い方:
    python3 scripts/package.py
    python3 scripts/package.py --version 20261111
    python3 scripts/package.py --version 0.1.1 --skip-tests
    python3 scripts/package.py                          # 既定は client-setup と standalone の両方
    python3 scripts/package.py --profile client-setup   # client-setup だけ
    python3 scripts/package.py --profile standalone     # standalone だけ
    python3 scripts/package.py --notes-file notes.txt --critical

出力:
    dist/situation-board-<版数>-client-setup.zip
    dist/situation-board-<版数>-standalone.zip
    dist/situation-board-<版数>-<profile>.sha256
    dist/latest.json
    dist/pack-<版数>.log

パッケージは、展開して setup.cmd を実行するだけで導入できる。
管理者権限は使わない。manifest.json の SHA-256 を導入時に照合する。

`--notes-file` は変更点を1行1項目で書く。最大5件、1件200文字まで。
`--critical` は、この版を必須の更新として扱う。設定画面でスキップできない。
会社名、件名、本文、共有パスは書かない。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = "situation-board"
DEFAULT_PROFILE = "all"
PROFILES = ("client-setup", "standalone")
MAX_NOTES = 5
MAX_NOTE_CHARS = 200
RUNTIME_DIR = "runtime"
RUNTIME_META = "runtime-meta.json"
RUNTIME_MANIFEST = "runtime-manifest.json"
APP_INCLUDE = [
    "src",
    "config",
    "fixtures/mock",
    "tests",
    "docs",
    # 実行時の releases は除外したまま、配布文書のリンク先だけを収録する。
    "docs/releases",
    "run.py",
    "pyproject.toml",
    "README.md",
]
ROOT_INCLUDE = [
    "install.py",
    "install.cmd",
    "setup.cmd",
    "configure.py",
    "configure.cmd",
    "update.py",
    "app_control.py",
    "launcher.py",
    "splash.py",
    "icon.ico",
]
IGNORE_NAMES = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".DS_Store",
    "Thumbs.db",
    ".git",
    "data",
    "site",
    "logs",
    "releases",
    "dist",
    "view.json",
    "ai-cache.json",
}


def read_version() -> str:
    text = (ROOT / "src" / "situation_board" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    return match.group(1) if match else "0.0.0"


def check_source_version(log) -> None:
    """pyproject.toml と __version__ のずれを、配布前に止める。"""
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^\[project\][\s\S]*?^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not match:
        raise SystemExit("pyproject.toml の [project].version を読めません。")
    declared = match.group(1)
    actual = read_version()
    if declared != actual:
        raise SystemExit(
            f"版数が一致しません。pyproject.toml={declared}、__version__={actual}。"
        )
    log(f"完了: 版数 {actual}")


def now_iso() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ignore(_dir: str, names: list[str]) -> set[str]:
    return {name for name in names if name in IGNORE_NAMES or name.endswith((".pyc", ".pyo"))}


def copy_tree(src: Path, dst: Path) -> None:
    shutil.copytree(src, dst, ignore=ignore)


def normalize_cmd(path: Path) -> None:
    """Normalize a .cmd file for Japanese Windows cmd.exe.

    The field environment reads cmd files under CP932. UTF-8 Japanese and a
    BOM caused mojibake, so every .cmd is ASCII-only, CRLF, and BOM-free.
    Japanese instructions belong in README.md, not in .cmd.
    """
    data = path.read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    text = data.decode("utf-8", errors="strict").replace("\r\n", "\n").replace("\r", "\n")
    bad = [(i, ch) for i, ch in enumerate(text) if ord(ch) > 127]
    if bad:
        i, ch = bad[0]
        raise SystemExit(f"NG: .cmd は ASCII だけで書いてください: {path}（U+{ord(ch):04X}）")
    path.write_bytes(text.replace("\n", "\r\n").encode("ascii"))


def profile_record(profile: str, runtime_dir: Path | None) -> dict[str, Any]:
    if profile == "client-setup":
        return {"schema_version": 1, "profile": profile, "runtime": None}
    if profile != "standalone":
        raise SystemExit(f"未知の profile です: {profile}")
    if runtime_dir is None:
        raise SystemExit("standalone には --runtime-dir が必要です")
    meta_path = runtime_dir / RUNTIME_META
    manifest_path = runtime_dir / RUNTIME_MANIFEST
    if not meta_path.is_file() or not manifest_path.is_file():
        raise SystemExit(f"runtime の必須ファイルがありません: {runtime_dir}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    return {
        "schema_version": 1,
        "profile": profile,
        "runtime": {
            "path": "runtime",
            "manifest": f"runtime/{RUNTIME_MANIFEST}",
            "id": str(meta.get("runtime_id") or ""),
            "python": str(meta.get("python") or "bin/python/python/python.exe"),
            "python_version": str(meta.get("python_version") or ""),
            "pywin32_version": str(meta.get("pywin32_version") or ""),
        },
    }


def stage_tree(stage: Path, version: str, profile: str, runtime_dir: Path | None = None) -> None:
    app = stage / "app"
    app.mkdir(parents=True, exist_ok=True)
    for rel in APP_INCLUDE:
        src = ROOT / rel
        dst = app / rel
        if not src.exists():
            raise SystemExit(f"必須資材がありません: {src}")
        if src.is_dir():
            copy_tree(src, dst)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    # --version で作る試験用の2版でも、起動したサーバと manifest の版を一致させる。
    if version != read_version():
        for path, key in ((app / "src/situation_board/__init__.py", "__version__"), (app / "pyproject.toml", "version")):
            text = path.read_text(encoding="utf-8")
            text = re.sub(rf'^{key}\s*=\s*"[^"]+"', f'{key} = "{version}"', text, count=1, flags=re.MULTILINE)
            path.write_text(text, encoding="utf-8", newline="\n")
    for rel in ROOT_INCLUDE:
        src = ROOT / "packaging" / rel
        if not src.is_file():
            raise SystemExit(f"梱包資材がありません: {src}")
        shutil.copy2(src, stage / rel)

    record = profile_record(profile, runtime_dir)
    (stage / "profile.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    if profile == "standalone":
        assert runtime_dir is not None
        copy_tree(runtime_dir, stage / RUNTIME_DIR)

    readme_tpl = ROOT / "packaging" / "README.dist.md"
    if not readme_tpl.is_file():
        raise SystemExit(f"梱包資材がありません: {readme_tpl}")
    readme = readme_tpl.read_text(encoding="utf-8")
    readme = readme.replace("{{VERSION}}", version).replace("{{PROFILE}}", profile)
    readme = readme.replace("{{GENERATED}}", now_iso())
    (stage / "README.md").write_text(readme, encoding="utf-8", newline="\n")
    for path in stage.rglob("*.cmd"):
        if RUNTIME_DIR not in path.relative_to(stage).parts:
            normalize_cmd(path)


def run_precheck(version: str, skip_tests: bool, skip_retrospective: bool, log) -> dict[str, Any]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    precheck: dict[str, Any] = {
        "tests": not skip_tests,
        "tests_passed": None,
        "tests_ran": None,
        "ui_text": False,
        "compileall": False,
        "retrospective": False,
    }
    log("開始: 事前検査")
    check_source_version(log)

    if skip_retrospective:
        precheck["retrospective"] = None
        log("SKIP: 振り返りゲート（--skip-retrospective）")
    else:
        proc = subprocess.run(
            [sys.executable, "scripts/check_retrospective.py", "--latest", "--require-covers"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        precheck["retrospective"] = proc.returncode == 0
        if proc.returncode != 0:
            print((proc.stdout or "") + (proc.stderr or ""), file=sys.stderr)
            raise SystemExit("振り返りが現在の変更を覆っていないため、パッケージを作りません。")
        log("完了: 振り返り")
    if not skip_tests:
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            # Windows の初回導入・更新とブラウザー操作を含む全テストは5分を超える。
            timeout=15 * 60,
            check=False,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        match = re.search(r"Ran (\d+) tests?", output)
        precheck["tests_ran"] = int(match.group(1)) if match else None
        precheck["tests_passed"] = proc.returncode == 0
        if proc.returncode != 0:
            print(output[-4000:], file=sys.stderr)
            raise SystemExit("テストが失敗したため、パッケージを作りません。")
        log(f"完了: テスト {precheck['tests_ran']} 件")
    else:
        log("SKIP: テスト（--skip-tests）")

    proc = subprocess.run(
        [sys.executable, "scripts/check_ui_text.py", "--strict"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    precheck["ui_text"] = proc.returncode == 0
    if proc.returncode != 0:
        print((proc.stdout or "") + (proc.stderr or ""), file=sys.stderr)
        raise SystemExit("UI テキストの検査が失敗したため、パッケージを作りません。")
    log("完了: UI テキスト")

    proc = subprocess.run(
        [sys.executable, "-m", "compileall", "-q", "src"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    precheck["compileall"] = proc.returncode == 0
    if proc.returncode != 0:
        print((proc.stdout or "") + (proc.stderr or ""), file=sys.stderr)
        raise SystemExit("compileall が失敗したため、パッケージを作りません。")
    log("完了: compileall")
    return precheck


def make_manifest(stage: Path, version: str, profile: str, precheck: dict[str, Any]) -> dict[str, Any]:
    files: list[dict[str, str]] = []
    for path in sorted(stage.rglob("*")):
        if not path.is_file() or path.name == "manifest.json":
            continue
        rel = path.relative_to(stage).as_posix()
        if rel.startswith(RUNTIME_DIR + "/"):
            # runtime は runtime-manifest.json で別に照合する。
            continue
        files.append({"path": rel, "sha256": sha256_file(path)})
    return {
        "package": PACKAGE,
        "profile": profile,
        "version": version,
        "schema_version": 4,
        "created": now_iso(),
        "precheck": precheck,
        "files": files,
    }


def write_manifest(stage: Path, manifest: dict[str, Any]) -> Path:
    path = stage / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def zip_stage(stage: Path, out: Path) -> None:
    """zip を作る。親フォルダの entry も書く。

    ファイルの entry だけの zip は、展開ツールによっては中間フォルダを
    作らない。実際に app/ 以下が丸ごと欠けた状態で導入に失敗した。
    """
    if out.exists():
        out.unlink()
    entries = sorted(stage.rglob("*"))
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in entries:
            if not path.is_dir():
                continue
            rel = path.relative_to(stage).as_posix()
            info = zipfile.ZipInfo(rel + "/")
            info.external_attr = (0o40755 << 16) | 0x10
            info.compress_type = zipfile.ZIP_STORED
            zf.writestr(info, b"")
        for path in entries:
            if path.is_file():
                zf.write(path, path.relative_to(stage).as_posix())


def _safe_rel(rel: str, *, label: str) -> PurePosixPath:
    path = PurePosixPath(rel)
    if path.is_absolute() or ".." in path.parts or "\\" in rel or rel.startswith("/"):
        raise SystemExit(f"{label} のパスが不正です: {rel}")
    return path


def _verify_manifest_files(
    zf: zipfile.ZipFile,
    names: set[str],
    dirs: set[str],
    files: list[dict[str, Any]],
    *,
    label: str,
    prefix: str = "",
) -> set[str]:
    declared: set[str] = set()
    for item in files:
        rel = str(item.get("path") or "")
        path = _safe_rel(rel, label=label)
        zip_rel = f"{prefix}{path.as_posix()}"
        if zip_rel in declared:
            raise SystemExit(f"{label} に重複があります: {zip_rel}")
        declared.add(zip_rel)
        parent = PurePosixPath(zip_rel).parent.as_posix()
        if parent != "." and parent not in dirs:
            raise SystemExit(f"zip に親フォルダの entry がありません: {parent}")
        if zip_rel not in names:
            raise SystemExit(f"{label} のファイルが zip にありません: {zip_rel}")
        digest = hashlib.sha256(zf.read(zip_rel)).hexdigest()
        if digest.lower() != str(item.get("sha256") or "").lower():
            raise SystemExit(f"zip 内の SHA-256 が不一致: {zip_rel}")
    return declared


def verify_zip(out: Path) -> dict[str, Any]:
    with zipfile.ZipFile(out) as zf:
        infos = zf.infolist()
        names = {info.filename for info in infos}
        if len(names) != len(infos):
            raise SystemExit("zip に重複した entry があります")
        dirs = {info.filename.rstrip("/") for info in infos if info.is_dir()}
        required = {
            "manifest.json",
            "profile.json",
            "install.py",
            "install.cmd",
            "setup.cmd",
            "configure.py",
            "configure.cmd",
            "update.py",
            "app_control.py",
            "launcher.py",
            "splash.py",
            "icon.ico",
            "README.md",
            "app/run.py",
        }
        missing = sorted(required - names)
        if missing:
            raise SystemExit("zip に必須ファイルがありません: " + ", ".join(missing))
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        profile = json.loads(zf.read("profile.json").decode("utf-8"))
        kind = str(profile.get("profile") or "")
        if kind not in PROFILES:
            raise SystemExit(f"profile.json の profile が不正です: {kind}")
        if str(manifest.get("profile") or "") != kind:
            raise SystemExit("manifest.json と profile.json の profile が一致しません")
        for item in manifest.get("files", []):
            rel = str(item.get("path") or "")
            if rel.startswith(RUNTIME_DIR + "/"):
                raise SystemExit(f"runtime を manifest.json に入れないでください: {rel}")
        _verify_manifest_files(zf, names, dirs, list(manifest.get("files", [])), label="manifest.json")

        runtime_entries = {name for name in names if name.startswith(RUNTIME_DIR + "/") and not name.endswith("/")}
        if kind == "client-setup":
            if runtime_entries:
                raise SystemExit("client-setup 版に runtime が入っています")
        else:
            runtime = profile.get("runtime") if isinstance(profile.get("runtime"), dict) else {}
            runtime_manifest_rel = str(runtime.get("manifest") or f"{RUNTIME_DIR}/{RUNTIME_MANIFEST}")
            if runtime_manifest_rel not in names:
                raise SystemExit(f"runtime manifest がありません: {runtime_manifest_rel}")
            runtime_manifest = json.loads(zf.read(runtime_manifest_rel).decode("utf-8"))
            if str(runtime_manifest.get("runtime_id") or "") != str(runtime.get("id") or ""):
                raise SystemExit("runtime の識別子が profile.json と一致しません")
            declared_runtime = _verify_manifest_files(
                zf,
                names,
                dirs,
                list(runtime_manifest.get("files", [])),
                label="runtime-manifest.json",
                prefix=RUNTIME_DIR + "/",
            )
            actual_runtime = runtime_entries - {runtime_manifest_rel}
            if actual_runtime != declared_runtime:
                extra = sorted(actual_runtime - declared_runtime)[:5]
                lack = sorted(declared_runtime - actual_runtime)[:5]
                raise SystemExit(f"runtime のファイル一覧が一致しません: extra={extra} missing={lack}")
            python_rel = RUNTIME_DIR + "/" + str(runtime.get("python") or "bin/python/python/python.exe")
            if python_rel not in names:
                raise SystemExit(f"runtime の Python がありません: {python_rel}")
            if str(PurePosixPath(python_rel).with_name("pythonw.exe")) not in names:
                raise SystemExit("runtime に pythonw.exe がありません。runtime を作り直してください。")

        for name in names:
            if name.startswith("/") or "\\" in name or ".." in PurePosixPath(name).parts:
                raise SystemExit(f"zip の entry 名が不正です: {name}")
            if name.endswith(("/data/", "/site/", "/logs/")) or name.endswith("view.json") or name.endswith("ai-cache.json"):
                raise SystemExit(f"実行時データが zip に入っています: {name}")
        for name in sorted(n for n in names if n.endswith(".cmd")):
            data = zf.read(name)
            if data.startswith(b"\xef\xbb\xbf"):
                raise SystemExit(f"zip の .cmd に BOM があります: {name}")
            if any(byte > 127 for byte in data):
                raise SystemExit(f"zip の .cmd に非 ASCII があります: {name}")
            if b"\r\n" not in data:
                raise SystemExit(f"zip の .cmd が CRLF ではありません: {name}")
        return manifest


def read_notes(path: Path) -> list[str]:
    """変更点を読む。1行1項目、空行と `#` 行は無視する。"""
    if not path.is_file():
        raise SystemExit(f"変更点のファイルがありません: {path}")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise SystemExit(f"変更点のファイルが UTF-8 ではありません: {path}") from exc
    notes: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        line = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", " ", line)
        line = " ".join(line.split())[:MAX_NOTE_CHARS]
        if line:
            notes.append(line)
        if len(notes) >= MAX_NOTES:
            break
    if not notes:
        raise SystemExit(f"変更点が空です: {path}")
    return notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SituationBoard の配布パッケージを作る")
    parser.add_argument("--version", default=read_version(), help="版数。既定は src の __version__")
    parser.add_argument(
        "--profile",
        default=DEFAULT_PROFILE,
        choices=(*PROFILES, "all"),
        help="構成。既定は all（client-setup と standalone の両方）。片方だけ作るときは client-setup か standalone",
    )
    parser.add_argument("--runtime-dir", default="", help="standalone に同梱する runtime。既定は build/runtime")
    parser.add_argument("--out-dir", default=str(ROOT / "dist"), help="出力先。既定は dist")
    parser.add_argument("--stage-dir", default="", help="作業場所。既定は一時ディレクトリ")
    parser.add_argument("--skip-tests", action="store_true", help="テストを省略する（非推奨）")
    parser.add_argument(
        "--notes-file",
        default="",
        help="変更点のファイル。1行1項目、最大5件、1件200文字まで",
    )
    parser.add_argument(
        "--critical",
        action="store_true",
        help="この版を必須の更新として扱う（設定画面でスキップできない）",
    )
    parser.add_argument(
        "--skip-retrospective",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args(argv)

    version = str(args.version)
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z._-]*", version):
        parser.error("版数は英数字と . _ - だけで指定してください")
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / f"pack-{version}.log"
    lines: list[str] = []

    def log(message: str) -> None:
        stamped = f"[{datetime.now().strftime('%H:%M:%S')}] {message}"
        lines.append(stamped)
        print(stamped)

    profiles = list(PROFILES) if args.profile == "all" else [args.profile]
    runtime_dir = Path(args.runtime_dir).resolve() if args.runtime_dir else ROOT / "build" / "runtime"
    if "standalone" in profiles and not runtime_dir.is_dir():
        raise SystemExit(
            f"runtime がありません: {runtime_dir}。"
            "scripts/build_runtime.py を引数なしで実行すると、"
            "インストール済み client-setup かビルド機の Python から作れます。"
        )

    base = Path(args.stage_dir).resolve() if args.stage_dir else Path(tempfile.mkdtemp(prefix=f"situation-board-{version}-"))
    base.mkdir(parents=True, exist_ok=True)
    started = time.time()
    log(f"== SituationBoard 配布パッケージ {version} ==")
    log(f"profiles={','.join(profiles)} out={out_dir}")
    try:
        precheck = run_precheck(version, args.skip_tests, args.skip_retrospective, log)
        latest_path = out_dir / "latest.json"
        latest: dict[str, Any] = {}
        if latest_path.is_file():
            try:
                old = json.loads(latest_path.read_text(encoding="utf-8"))
                if isinstance(old, dict) and str(old.get("version") or "") == version:
                    latest = old
            except (OSError, json.JSONDecodeError):
                latest = {}
        latest.update(
            {
                "package": PACKAGE,
                "version": version,
                "schema_version": 4,
                "precheck": precheck,
                "published_at": now_iso(),
            }
        )
        if args.notes_file:
            notes = read_notes(Path(args.notes_file))
            latest["notes"] = notes
            log(f"変更点: {len(notes)} 件")
        else:
            latest.pop("notes", None)
        if args.critical:
            latest["critical"] = True
        else:
            latest.pop("critical", None)
        latest.setdefault("profiles", {})

        built: dict[str, dict[str, Any]] = {}
        for profile in profiles:
            stage = base / profile
            if stage.exists() and any(stage.iterdir()):
                raise SystemExit(f"作業場所が空ではありません: {stage}")
            stage.mkdir(parents=True, exist_ok=True)
            log(f"開始: 資材の複写（{profile}）")
            stage_tree(stage, version, profile, runtime_dir if profile == "standalone" else None)
            log(f"完了: 資材の複写（{profile}）")
            manifest = make_manifest(stage, version, profile, precheck)
            write_manifest(stage, manifest)
            log(f"完了: manifest（{profile} / {len(manifest['files'])} ファイル）")

            out = out_dir / f"{PACKAGE}-{version}-{profile}.zip"
            log(f"開始: 圧縮（{profile}）")
            zip_stage(stage, out)
            log(f"完了: 圧縮 {out.name}（{out.stat().st_size} bytes）")
            verified = verify_zip(out)
            log(f"完了: zip 自己検査（{profile} / {len(verified.get('files', []))} ファイル）")

            digest = sha256_file(out)
            sha_path = out_dir / f"{PACKAGE}-{version}-{profile}.sha256"
            sha_path.write_text(digest + "\n", encoding="utf-8")
            record = {
                "profile": profile,
                "archive": out.name,
                "sha256": digest,
                "size": out.stat().st_size,
                "manifest_sha256": sha256_file(stage / "manifest.json"),
                "runtime": (
                    json.loads((runtime_dir / RUNTIME_META).read_text(encoding="utf-8"))
                    if profile == "standalone"
                    else None
                ),
            }
            built[profile] = record
            latest["profiles"][profile] = record
            log(f"完了: {out.name} / .sha256")

        preferred = built.get("standalone") or built.get("client-setup")
        assert preferred is not None
        latest.update(
            {
                "profile": preferred["profile"],
                "archive": preferred["archive"],
                "sha256": preferred["sha256"],
                "size": preferred["size"],
                "manifest_sha256": preferred["manifest_sha256"],
            }
        )
        latest_path.write_text(json.dumps(latest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        log("完了: latest.json / .sha256")
        elapsed = time.time() - started
        log(f"合格: 合計 {elapsed:.1f} 秒")
        if profiles == ["client-setup"]:
            log("注意: client-setup だけを作りました。Python のない配布先には standalone が必要です。")
            log("手順は docs/guides/airgap-deploy.md です。")
        log("次: zip と latest.json と .sha256 を共有フォルダへ置く。")
        log("次: 導入先で setup.cmd を実行し、verify.cmd とログ zip を回収する。")
        print()
        for profile, record in built.items():
            print(f"{profile}: {out_dir / record['archive']}")
            print(f"  sha256: {record['sha256']}")
        print(f"latest: {latest_path}")
        return 0
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        log(f"失敗: {type(exc).__name__}: {exc}")
        raise
    finally:
        log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        if not args.stage_dir:
            shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
