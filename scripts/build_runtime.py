#!/usr/bin/env python3
r"""SituationBoard の単体版に同梱する Python ランタイムを作る。

次の3つの供給元から、Python 本体、標準ライブラリ、pywin32 だけを取り出す。
Node、MCP、VS Code、無関係な site-packages は入れない。

1. client-setup の配布 zip
2. インストール済み client-setup の Python home
3. ビルド機の Python（pywin32 が無ければ作業用の複製にだけ入れる）

使い方:
    python3 scripts/build_runtime.py \
        --client-setup-zip /path/to/client-setup.zip \
        --out build/runtime
    python3 scripts/build_runtime.py \
        --source-dir "%EDGEAI_HOME%\\bin\\python\\python" \
        --out build/runtime
    python3 scripts/build_runtime.py \
        --from-python .venv\\Scripts\\python.exe \
        --out build/runtime

引数を省くと、インストール済み client-setup、ビルド機の Python の順に探す。
ビルド機の Python を使う場合、その環境は変更しない。作業用の複製を
`build/runtime-src` に作り、pywin32 はその複製にだけ入れる。

runtime は Windows 用である。WSL や macOS では Windows 用 pywin32 の
DLL 探索を実行できないため、`--from-python` は Windows でだけ使う。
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
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

RUNTIME_PREFIX = "bin/python/python/"
CORE_FILE_PATTERNS = (
    re.compile(r"^python\d*\.exe$"),
    re.compile(r"^pythonw\.exe$"),
    re.compile(r"^python\d*\.dll$"),
    re.compile(r"^python3\.dll$"),
    re.compile(r"^vcruntime\d+.*\.dll$"),
    re.compile(r"^LICENSE\.txt$"),
)
LIB_EXCLUDE = {
    "site-packages",
    "test",
    "tests",
    "idlelib",
    "tkinter",
    "turtledemo",
    "ensurepip",
    "venv",
    "distutils",
    "lib2to3",
    "pydoc_data",
}
SITE_DIRS = ("win32", "win32com", "win32comext", "pywin32_system32")
SITE_FILES = ("pywin32.pth", "pywin32.version.txt", "pythoncom.py")
SITE_EXCLUDE_DIRS = {"test", "tests", "include", "libs", "Demos", "scripts", "__pycache__"}
REQUIRED = (
    "bin/python/python/python.exe",
    "bin/python/python/pythonw.exe",
    "bin/python/python/Lib/site-packages/win32com/client/__init__.py",
    "bin/python/python/Lib/site-packages/win32/lib/pywintypes.py",
    "bin/python/python/Lib/site-packages/pywin32_system32/pywintypes314.dll",
    "bin/python/python/Lib/site-packages/pywin32.pth",
    "bin/python/python/Lib/site-packages/pywin32.version.txt",
    "bin/python/python/Lib/site-packages/pythoncom.py",
)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STAGING = "build/runtime-src"


def now_iso() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def norm(name: str) -> str:
    return name.replace("\\", "/")


def is_dir_entry(info: zipfile.ZipInfo) -> bool:
    return info.is_dir() or info.filename.endswith(("\\", "/"))


def load_members(zf: zipfile.ZipFile) -> dict[str, zipfile.ZipInfo]:
    members: dict[str, zipfile.ZipInfo] = {}
    for info in zf.infolist():
        if is_dir_entry(info):
            continue
        name = norm(info.filename)
        if name in members:
            raise SystemExit(f"zip に重複した entry があります: {name}")
        members[name] = info
    return members


def select_rel(rel: str) -> bool:
    """Python home からの相対パスを runtime に含めるかを決める。"""
    parts = PurePosixPath(rel).parts
    if not parts or "__pycache__" in parts or rel.endswith((".pyc", ".pyo")):
        return False

    if len(parts) == 1:
        return any(pattern.match(parts[0]) for pattern in CORE_FILE_PATTERNS)

    top = parts[0]
    if top == "DLLs":
        return True
    if top == "Lib":
        if len(parts) == 1:
            return False
        second = parts[1]
        if second == "site-packages":
            if len(parts) < 3:
                return False
            third = parts[2]
            if third in SITE_FILES:
                return True
            if third not in SITE_DIRS:
                return False
            if any(part in SITE_EXCLUDE_DIRS for part in parts[3:]):
                return False
            return True
        if second in LIB_EXCLUDE:
            return False
        return True
    return False


def select_member(name: str) -> bool:
    """client-setup zip 内のパスを runtime に含めるかを決める。"""
    if not name.startswith(RUNTIME_PREFIX):
        return False
    return select_rel(name[len(RUNTIME_PREFIX):])


def selected_files(zf: zipfile.ZipFile) -> list[tuple[str, zipfile.ZipInfo]]:
    members = load_members(zf)
    if not any(name.startswith(RUNTIME_PREFIX) for name in members):
        raise SystemExit(f"client-setup zip に {RUNTIME_PREFIX} がありません")
    chosen = [(name, members[name]) for name in sorted(members) if select_member(name)]
    return chosen


def _allow_dir(parts: tuple[str, ...], name: str) -> bool:
    """インストール済み Python home で、降りてよいディレクトリかを決める。"""
    if name == "__pycache__" or name in SITE_EXCLUDE_DIRS:
        return False
    if not parts:
        return name in {"DLLs", "Lib"}
    if parts[0] == "DLLs":
        return True
    if parts[0] == "Lib":
        if len(parts) == 1:
            # site-packages は SITE_DIRS だけを選ぶため、ここでは通す。
            return name == "site-packages" or name not in LIB_EXCLUDE
        if parts[1] == "site-packages":
            if len(parts) == 2:
                return name in SITE_DIRS
            return True
        return True
    return False


def selected_dir_files(source: Path) -> list[tuple[str, Path]]:
    """インストール済み client-setup の Python home から、runtime に入れるファイルを選ぶ。"""
    chosen: list[tuple[str, Path]] = []
    for root, dirs, files in os.walk(source):
        root_path = Path(root)
        rel_root = root_path.relative_to(source).as_posix()
        parts: tuple[str, ...] = () if rel_root == "." else PurePosixPath(rel_root).parts
        dirs[:] = sorted(name for name in dirs if _allow_dir(parts, name))
        for name in sorted(files):
            rel = "/".join((*parts, name)) if parts else name
            if select_rel(rel):
                chosen.append((RUNTIME_PREFIX + rel, root_path / name))
    return chosen


def read_text_member(zf: zipfile.ZipFile, members: dict[str, zipfile.ZipInfo], name: str) -> str:
    if name not in members:
        return ""
    return zf.read(members[name]).decode("utf-8", errors="replace").strip()


def infer_python_tag(names: list[str]) -> str:
    tags: list[str] = []
    for name in names:
        match = re.search(r"/python(\d+)(?:\.dll|\.exe)$", name, re.IGNORECASE)
        if match:
            tags.append(match.group(1))
    # python3.dll より python314.dll を優先する。
    return max(tags, key=len) if tags else ""


def read_text_file(source: Path, rel: str) -> str:
    path = source.joinpath(*PurePosixPath(rel).parts)
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace").strip()


def log(message: str) -> None:
    print(message, flush=True)


def pywin32_version(home: Path) -> str:
    path = home / "Lib" / "site-packages" / "pywin32.version.txt"
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace").strip()


def resolve_python_home(python_exe: Path) -> Path:
    """python.exe から、標準ライブラリを持つ home を求める。venv は base へ戻す。"""
    exe = python_exe.expanduser()
    if not exe.is_file():
        raise SystemExit(f"Python がありません: {exe}")
    home = exe.parent
    if (home / "python.exe").is_file() and (home / "Lib").is_dir():
        return home
    probe = subprocess.run(
        [str(exe), "-c", "import sys; print(sys.base_prefix)"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if probe.returncode != 0:
        raise SystemExit(f"Python の home を調べられません: {exe}\n{probe.stderr.strip()}")
    base = Path(probe.stdout.strip())
    if not (base / "python.exe").is_file() or not (base / "Lib").is_dir():
        raise SystemExit(f"Windows 用の Python home ではありません: {base}")
    return base


def install_pywin32(python_exe: Path, *, wheel: str = "") -> None:
    args = [
        str(python_exe),
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--no-input",
    ]
    if wheel:
        log(f"pywin32: wheel を使う {wheel}")
        args += ["--no-index", "--no-deps", wheel]
    else:
        log("pywin32: pip で取得する")
        args += ["pywin32"]
    done = subprocess.run(args)
    if done.returncode != 0:
        raise SystemExit(
            "pywin32 を入れられません。ネットワークのないビルド機では "
            "--pywin32-wheel に .whl を指定してください。"
        )


def prepare_host_python(
    python_exe: Path,
    staging: Path,
    *,
    wheel: str = "",
    refresh: bool = False,
) -> Path:
    """ビルド機の Python から、pywin32 入りの作業用複製を作る。

    複製先にだけ pywin32 を入れる。ビルド機の Python 環境は変更しない。
    """
    home = resolve_python_home(python_exe)
    staged_python = staging / "python.exe"
    if refresh or not staged_python.is_file():
        if staging.exists():
            shutil.rmtree(staging)
        staging.parent.mkdir(parents=True, exist_ok=True)
        log(f"複写: {home} -> {staging}")
        shutil.copytree(
            home,
            staging,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )
    version = pywin32_version(staging)
    if not version:
        install_pywin32(staged_python, wheel=wheel)
        version = pywin32_version(staging)
    if not version:
        raise SystemExit(f"pywin32 が入っていません: {staging}")
    log(f"pywin32: {version}")
    return staging


def discover_source() -> tuple[str, Path]:
    """引数が無いときの供給元を探す。client-setup を優先する。"""
    homes: list[Path] = []
    edgeai = os.environ.get("EDGEAI_HOME", "").strip()
    if edgeai:
        homes.append(Path(os.path.expandvars(edgeai)) / "bin" / "python" / "python")
    local = os.environ.get("LOCALAPPDATA", "").strip()
    if local:
        homes.append(Path(local) / "EdgeAI" / "bin" / "python" / "python")
    for home in homes:
        if (home / "python.exe").is_file() and pywin32_version(home):
            return "dir", home

    venv = ROOT / ".venv" / "Scripts" / "python.exe"
    if venv.is_file():
        return "host", venv
    found = shutil.which("python")
    if found:
        return "host", Path(found)
    # python という名前の入口が無い開発機でも、実行中の Python を使える。
    # Windows 以外では、この後の Windows 限定の判定で止まる。
    if sys.executable:
        return "host", Path(sys.executable)
    raise SystemExit(
        "runtime の供給元がありません。"
        "--client-setup-zip、--source-dir、--from-python のどれかを指定してください。"
    )


def prune_bytecode(out: Path) -> int:
    """runtime から __pycache__ と .pyc を落とす。

    ビルド機の Python を動かすと、その Python 自身が標準ライブラリの
    __pycache__ を書く。機械依存の .pyc を配布物に入れないため、
    一覧を作る前に必ず取り除く。
    """
    removed = 0
    for cache in sorted(out.rglob("__pycache__")):
        if cache.is_dir():
            shutil.rmtree(cache)
            removed += 1
    for path in sorted(out.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".pyc", ".pyo"}:
            path.unlink()
            removed += 1
    return removed


def _write_runtime(
    out: Path,
    names: list[str],
    *,
    source: str,
    source_archive: str,
    python_version: str,
    runtime_id: str,
    pywin32_version: str,
) -> dict[str, Any]:
    prune_bytecode(out)
    tag = infer_python_tag(names)
    abi = f"cp{tag}" if tag else ""
    version = python_version or (f"{tag[0]}.{tag[1:]}" if len(tag) >= 2 else "unknown")
    if not runtime_id:
        platform_tag = "win64" if tag else "win"
        runtime_id = (
            f"py{tag}-{platform_tag}-pywin32-{pywin32_version}"
            if tag
            else f"pywin32-{pywin32_version}"
        )

    required = [
        rel.replace("pywintypes314.dll", f"pywintypes{tag}.dll") if tag else rel
        for rel in REQUIRED
    ]
    missing = [rel for rel in required if not out.joinpath(*PurePosixPath(rel).parts).is_file()]
    if missing:
        raise SystemExit("runtime に必須ファイルがありません: " + ", ".join(missing))

    meta = {
        "schema_version": 1,
        "runtime_id": runtime_id,
        "python": "bin/python/python/python.exe",
        "python_version": version,
        "python_abi": abi,
        "platform": "win64" if tag else "win",
        "pywin32_version": pywin32_version,
        "source": source,
        "source_archive": source_archive,
        "built_at": now_iso(),
    }
    (out / "runtime-meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    files: list[dict[str, Any]] = []
    for path in sorted(out.rglob("*")):
        if not path.is_file() or path.name == "runtime-manifest.json":
            continue
        rel = path.relative_to(out).as_posix()
        # 一覧の作成中にも __pycache__ ができることがある。manifest と
        # 配布 zip の内容を一致させるため、ここでも除く。
        if "__pycache__" in rel or rel.endswith((".pyc", ".pyo")):
            continue
        files.append({"path": rel, "sha256": sha256_file(path), "size": path.stat().st_size})
    manifest = {
        "schema_version": 1,
        "runtime_id": runtime_id,
        "python_version": version,
        "pywin32_version": pywin32_version,
        "files": files,
    }
    (out / "runtime-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    prune_bytecode(out)
    return manifest


def _prepare_out(out: Path) -> None:
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)


def build(zip_path: Path, out: Path, *, python_version: str = "", runtime_id: str = "") -> dict[str, Any]:
    if not zip_path.is_file():
        raise SystemExit(f"client-setup zip がありません: {zip_path}")
    _prepare_out(out)

    with zipfile.ZipFile(zip_path) as zf:
        members = load_members(zf)
        chosen = selected_files(zf)
        if not chosen:
            raise SystemExit("runtime に含めるファイルがありません")
        pywin32_version = read_text_member(
            zf,
            members,
            RUNTIME_PREFIX + "Lib/site-packages/pywin32.version.txt",
        )
        if not pywin32_version:
            raise SystemExit("pywin32.version.txt を読めません")

        names: list[str] = []
        for name, info in chosen:
            # client-setup と同じ bin/python/python の並びを保つ。
            # 導入先では runtime/<id>/bin/python/python/python.exe になる。
            target = out.joinpath(*PurePosixPath(name).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            names.append(name)

    return _write_runtime(
        out,
        names,
        source="client-setup-zip",
        source_archive=zip_path.name,
        python_version=python_version,
        runtime_id=runtime_id,
        pywin32_version=pywin32_version,
    )


def build_from_dir(
    source: Path,
    out: Path,
    *,
    python_version: str = "",
    runtime_id: str = "",
    source_label: str = "installed-client-setup",
) -> dict[str, Any]:
    if not source.is_dir():
        raise SystemExit(f"Python home がありません: {source}")
    if not (source / "python.exe").is_file():
        raise SystemExit(f"python.exe がありません: {source}")

    chosen = selected_dir_files(source)
    if not chosen:
        raise SystemExit("runtime に含めるファイルがありません")
    pywin32_version = read_text_file(source, "Lib/site-packages/pywin32.version.txt")
    if not pywin32_version:
        raise SystemExit("pywin32.version.txt を読めません")

    _prepare_out(out)
    names: list[str] = []
    for name, path in chosen:
        target = out.joinpath(*PurePosixPath(name).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        names.append(name)

    return _write_runtime(
        out,
        names,
        source=source_label,
        source_archive="",
        python_version=python_version,
        runtime_id=runtime_id,
        pywin32_version=pywin32_version,
    )


def build_from_host_python(
    python_exe: Path,
    out: Path,
    *,
    staging: Path,
    wheel: str = "",
    refresh: bool = False,
    python_version: str = "",
    runtime_id: str = "",
) -> dict[str, Any]:
    staged = prepare_host_python(python_exe, staging, wheel=wheel, refresh=refresh)
    return build_from_dir(
        staged,
        out,
        python_version=python_version,
        runtime_id=runtime_id,
        source_label="installed-python",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SituationBoard の runtime を作る")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--client-setup-zip", help="client-setup の配布 zip")
    source.add_argument(
        "--source-dir",
        help="インストール済み client-setup の Python home（python.exe があるフォルダ）",
    )
    source.add_argument(
        "--from-python",
        help="ビルド機の python.exe。作業用の複製にだけ pywin32 を入れる",
    )
    parser.add_argument("--out", default="build/runtime", help="出力先。既定は build/runtime")
    parser.add_argument(
        "--staging-dir",
        default=DEFAULT_STAGING,
        help="--from-python の作業用複製。既定は build/runtime-src",
    )
    parser.add_argument(
        "--pywin32-wheel",
        default="",
        help="ネットワークのないビルド機で使う pywin32 の .whl",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="--from-python の作業用複製を作り直す",
    )
    parser.add_argument("--python-version", default="", help="表示用の Python 版数。既定は DLL 名から推定")
    parser.add_argument("--runtime-id", default="", help="runtime の識別子。既定は Python と pywin32 から作る")
    args = parser.parse_args(argv)

    out = Path(args.out).expanduser()
    if args.client_setup_zip:
        kind, value = "zip", Path(args.client_setup_zip).expanduser()
    elif args.source_dir:
        kind, value = "dir", Path(args.source_dir).expanduser()
    elif args.from_python:
        kind, value = "host", Path(args.from_python).expanduser()
    else:
        kind, value = discover_source()
        log(f"供給元: 自動検出（{kind}） {value}")

    if kind == "zip":
        manifest = build(value, out, python_version=args.python_version, runtime_id=args.runtime_id)
    elif kind == "dir":
        manifest = build_from_dir(value, out, python_version=args.python_version, runtime_id=args.runtime_id)
    else:
        if os.name != "nt":
            raise SystemExit(
                "--from-python は Windows でだけ使えます。"
                "runtime は Windows 用のため、Windows のビルド機で作ってください。"
            )
        if args.pywin32_wheel and not Path(args.pywin32_wheel).is_file():
            raise SystemExit(f"pywin32 の wheel がありません: {args.pywin32_wheel}")
        manifest = build_from_host_python(
            value,
            out,
            staging=Path(args.staging_dir).expanduser(),
            wheel=args.pywin32_wheel,
            refresh=args.refresh,
            python_version=args.python_version,
            runtime_id=args.runtime_id,
        )
    total = sum(item["size"] for item in manifest["files"])
    print(f"runtime: {out}")
    print(f"id:      {manifest['runtime_id']}")
    print(f"python:  {manifest['python_version']} ({manifest['runtime_id']})")
    print(f"pywin32: {manifest['pywin32_version']}")
    print(f"files:   {len(manifest['files'])}")
    print(f"size:    {total} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
