#!/usr/bin/env python3
"""実配布 zip のセットアップを E2E で確認する。

展開した zip の `install.cmd` と `setup.cmd` を cmd.exe から実行し、
一時領域だけへ導入して、記録と生成物を確かめる。
実データ、実メール、実 AI は使わない。

使い方:
    python scripts/e2e_setup.py --profile all
    python scripts/e2e_setup.py dist/situation-board-0.1.57-standalone.zip --keep

確認済みと未確認を分ける。このスクリプトが通っても、
Outlook の実メール取得とエアギャップ機での動作は未確認のままである。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
VERSION_RE = re.compile(r"(\d+(?:\.\d+)*)")


def version_key(path: Path) -> tuple[int, ...]:
    match = VERSION_RE.search(path.name)
    if match is None:
        return (0,)
    return tuple(int(part) for part in match.group(1).split("."))


def latest_zip(profile: str) -> Path:
    found = sorted(DIST.glob(f"situation-board-*-{profile}.zip"), key=version_key)
    if not found:
        raise SystemExit(f"{profile} の zip がありません: {DIST}")
    return found[-1]


HOSTILE_MARKER = "hostile-python-used.txt"


def sandbox_env(root: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["LOCALAPPDATA"] = str(root / "localappdata")
    env["EDGEAI_HOME"] = str(root / "edgeai")
    env["TEMP"] = str(root / "temp")
    env["TMP"] = str(root / "temp")
    env["SB_NO_PAUSE"] = "1"
    env.pop("SB_SKIP_PYTHON_PROBE", None)
    for name in ("LOCALAPPDATA", "EDGEAI_HOME", "TEMP", "TMP"):
        Path(env[name]).mkdir(parents=True, exist_ok=True)
    # インストーラが PATH 上の python を拾わないことを確かめる。
    # 拾うと、この .cmd が印を書いて失敗する。
    hostile = root / "hostile-path"
    hostile.mkdir(parents=True, exist_ok=True)
    (hostile / "python.cmd").write_text(
        f'@echo off\r\necho used> "{root / HOSTILE_MARKER}"\r\nexit /b 1\r\n',
        encoding="ascii",
        newline="",
    )
    env["PATH"] = str(hostile) + os.pathsep + env.get("PATH", "")
    return env


def run_cmd(args: list[str], cwd: Path, env: dict[str, str], timeout: int = 1800) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
        check=False,
    )


def extract(zip_path: Path, dest: Path) -> None:
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(dest)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def parse_json_output(text: str) -> dict:
    """Print 行が混ざった出力から最初の JSON オブジェクトを取り出す。"""
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return {}


def find_install_record(home: Path) -> dict:
    records = sorted((home / "logs").glob("install-*.json"))
    if not records:
        return {}
    return read_json(records[-1])


def check(checks: list[dict], name: str, ok: bool, value: object = None) -> None:
    entry = {"name": name, "ok": bool(ok)}
    if value is not None:
        entry["value"] = value
    checks.append(entry)


def run_profile(
    zip_path: Path,
    root: Path,
    *,
    label: str,
    edgeai: Path | None = None,
) -> dict:
    pkg = root / f"pkg-{label}"
    extract(zip_path, pkg)
    profile = str(read_json(pkg / "profile.json").get("profile") or "")
    version = str(read_json(pkg / "manifest.json").get("version") or "")
    env = sandbox_env(root / label)
    if edgeai is not None:
        env["EDGEAI_HOME"] = str(edgeai)
        Path(env["EDGEAI_HOME"]).mkdir(parents=True, exist_ok=True)
    home = Path(env["LOCALAPPDATA"]) / "SituationBoard"
    checks: list[dict] = []

    proc = run_cmd(["cmd.exe", "/d", "/c", "install.cmd"], pkg, env)
    out = proc.stdout + proc.stderr
    check(checks, "install.cmd が終了コード 0", proc.returncode == 0, proc.returncode)
    check(checks, "PATH 上の別 python を使わない", not (root / label / HOSTILE_MARKER).exists())
    check(checks, f"配布種別を表示する ({profile})", f"Package: {profile}" in out)
    check(checks, "配布種別を日本語で表示する", f"（{'Python 同梱' if profile == 'standalone' else '共有 Python を使う'}）" in out)
    check(checks, "完了の要約を出す", "SituationBoard" in out and "起動:" in out)
    check(checks, "current.txt を書く", (home / "current.txt").is_file())
    check(checks, "site/config.json を作る", (home / "site" / "config.json").is_file())

    if (home / "current.txt").is_file():
        check(checks, "版が zip と一致する", (home / "current.txt").read_text(encoding="utf-8").strip() == version, version)

    runtime = read_json(home / "runtime.json") if (home / "runtime.json").is_file() else {}
    expected_mode = "copied" if profile == "standalone" else "shared"
    if profile == "standalone" and not (Path(env["EDGEAI_HOME"]) / "bin/python/python/python.exe").is_file():
        checks.append({"name": "既存 Python の判定", "ok": False, "value": "missing"})
    check(checks, f"runtime.json の python_mode が {expected_mode}", runtime.get("python_mode") == expected_mode, runtime.get("python_mode"))
    if profile == "standalone":
        check(checks, "複写したファイル数を記録する", int(runtime.get("copied_files") or 0) > 0, runtime.get("copied_files"))
    else:
        check(checks, "client-setup は複写しない", int(runtime.get("copied_files") or 0) == 0, runtime.get("copied_files"))

    setup = home / "logs" / "airgap-setup.json"
    if setup.is_file():
        details = read_json(setup).get("details", {})
        check(checks, "airgap.setup に runtime_source を残す", details.get("runtime_source") == expected_mode, details.get("runtime_source"))
        check(checks, "airgap.setup に python_version を残す", bool(details.get("python_version")), details.get("python_version"))
    else:
        check(checks, "airgap-setup.json を書く", False)

    marker = home / ".needs-configure"
    check(checks, "初回は設定案内の印を残す", marker.is_file())
    marker.unlink(missing_ok=True)

    second = run_cmd(["cmd.exe", "/d", "/c", "setup.cmd", "--no-selftest"], pkg, env)
    second_out = second.stdout + second.stderr
    check(checks, "同じ版の setup.cmd が止まらず終わる", second.returncode == 0, second.returncode)
    check(checks, "同じ版の完了を表示する", "変更はありません" in second_out)

    if profile == "standalone":
        python_exe = str(runtime.get("python") or "")
        verify_ok = False
        verify_detail = ""
        if python_exe and Path(python_exe).is_file():
            verify = run_cmd(
                [python_exe, str(home / "tools" / "install.py"), "--home", str(home), "--verify"],
                home,
                env,
            )
            verify_result = parse_json_output(verify.stdout)
            verify_ok = verify.returncode == 0 and bool(verify_result.get("ok"))
            verify_detail = verify.stdout[-200:]
        check(checks, "導入した版の自己点検が通る", verify_ok, verify_detail if not verify_ok else None)
        if not verify_ok:
            check(checks, "導入した版の自己点検の出力", False, verify_detail)

    return {
        "profile": profile,
        "version": version,
        "zip": zip_path.name,
        "home": str(home),
        "checks": checks,
        "ok": all(item["ok"] for item in checks),
    }


def run_overlap_check(client_zip: Path, standalone_pkg: Path, root: Path, edgeai: Path) -> dict:
    """client-setup を、standalone の runtime が残るフォルダへ重ねて展開する。

    配布種別は profile.json で決め、残った runtime フォルダで決めないことを確かめる。
    """
    pkg = root / "pkg-overlap"
    extract(client_zip, pkg)
    shutil.copytree(standalone_pkg / "runtime", pkg / "runtime")
    env = sandbox_env(root / "overlap")
    env["EDGEAI_HOME"] = str(edgeai)
    home = Path(env["LOCALAPPDATA"]) / "SituationBoard"
    checks: list[dict] = []

    proc = run_cmd(["cmd.exe", "/d", "/c", "install.cmd", "--no-selftest"], pkg, env)
    out = proc.stdout + proc.stderr
    check(checks, "重ね展開でも終了コード 0", proc.returncode == 0, proc.returncode)
    check(checks, "重ね展開でも client-setup と表示する", "Package: client-setup" in out)
    check(checks, "重ね展開でも PATH 上の python を使わない", not (root / "overlap" / HOSTILE_MARKER).exists())
    runtime = read_json(home / "runtime.json") if (home / "runtime.json").is_file() else {}
    check(checks, "残った runtime を使わない", runtime.get("python_mode") == "shared", runtime.get("python_mode"))
    check(
        checks,
        "共有 Python を指す",
        Path(str(runtime.get("python") or "")).resolve() == (edgeai / "bin/python/python/python.exe").resolve(),
    )
    record = find_install_record(home)
    runtime_record = record.get("runtime", {}) if isinstance(record, dict) else {}
    check(checks, "install 記録も client-setup", runtime_record.get("source") == "client-setup")
    check(checks, "install 記録に runtime_id を入れない", runtime_record.get("runtime_id") is None)

    version = str(read_json(pkg / "manifest.json").get("version") or "")
    return {
        "profile": "overlap",
        "version": version,
        "zip": client_zip.name,
        "home": str(home),
        "checks": checks,
        "ok": all(item["ok"] for item in checks),
    }


def run_reuse_check(standalone_zip: Path, root: Path, edgeai: Path) -> dict:
    """既に共有 Python がある環境へ standalone を入れる。

    エアギャップ機の更新と同じ経路で、複写せず再利用することを確かめる。
    """
    pkg = root / "pkg-reuse"
    extract(standalone_zip, pkg)
    env = sandbox_env(root / "reuse")
    env["EDGEAI_HOME"] = str(edgeai)
    home = Path(env["LOCALAPPDATA"]) / "SituationBoard"
    checks: list[dict] = []

    proc = run_cmd(["cmd.exe", "/d", "/c", "install.cmd", "--no-selftest"], pkg, env)
    out = proc.stdout + proc.stderr
    check(checks, "既存 Python がある standalone も終了コード 0", proc.returncode == 0, proc.returncode)
    check(checks, "再利用でも PATH 上の python を使わない", not (root / "reuse" / HOSTILE_MARKER).exists())
    check(checks, "既存の Python を再利用すると表示する", "既存の" in out and "再利用します" in out)
    runtime = read_json(home / "runtime.json") if (home / "runtime.json").is_file() else {}
    check(checks, "runtime.json の python_mode が reused", runtime.get("python_mode") == "reused", runtime.get("python_mode"))
    check(checks, "再利用では複写しない", int(runtime.get("copied_files") or 0) == 0, runtime.get("copied_files"))
    setup = home / "logs" / "airgap-setup.json"
    details = read_json(setup).get("details", {}) if setup.is_file() else {}
    check(checks, "airgap.setup の runtime_source が reused", details.get("runtime_source") == "reused", details.get("runtime_source"))

    version = str(read_json(pkg / "manifest.json").get("version") or "")
    return {
        "profile": "reuse",
        "version": version,
        "zip": standalone_zip.name,
        "home": str(home),
        "checks": checks,
        "ok": all(item["ok"] for item in checks),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="実配布 zip のセットアップ E2E")
    parser.add_argument("zip", nargs="?", help="確認する zip。省略時は dist の最新を使う")
    parser.add_argument("--profile", choices=("standalone", "client-setup", "all"), default="all")
    parser.add_argument("--keep", action="store_true", help="一時領域を残す")
    args = parser.parse_args(argv)

    if args.zip:
        targets = [Path(args.zip).resolve()]
    elif args.profile == "all":
        targets = [latest_zip("standalone"), latest_zip("client-setup")]
    else:
        targets = [latest_zip(args.profile)]

    root = Path(tempfile.mkdtemp(prefix="situation-board-e2e-"))
    results: list[dict] = []
    shared_edgeai = root / "edgeai"
    try:
        for zip_path in targets:
            label = version_key(zip_path)
            name = f"{'-'.join(str(part) for part in label)}"
            kind = "standalone" if "standalone" in zip_path.name else "client-setup"
            result = run_profile(
                zip_path,
                root / f"{kind}-{name}",
                label=kind,
                edgeai=shared_edgeai,
            )
            results.append(result)
        standalone_zips = [path for path in targets if "standalone" in path.name]
        client_zips = [path for path in targets if "client-setup" in path.name]
        if standalone_zips and client_zips:
            source = root / "overlap-standalone"
            extract(standalone_zips[0], source)
            results.append(
                run_overlap_check(client_zips[0], source, root, shared_edgeai)
            )
            results.append(run_reuse_check(standalone_zips[0], root, shared_edgeai))
    finally:
        if not args.keep:
            shutil.rmtree(root, ignore_errors=True)

    for result in results:
        print(f"[{result['profile']}] {result['zip']} {result['version']}")
        for item in result["checks"]:
            mark = "OK" if item["ok"] else "NG"
            value = "" if item.get("value") is None else f" {item['value']}"
            print(f"  {mark} {item['name']}{value}")

    summary = {
        "profiles": [item["profile"] for item in results],
        "checks": sum(len(item["checks"]) for item in results),
        "failed": sum(1 for item in results for check in item["checks"] if not check["ok"]),
        "ok": all(item["ok"] for item in results),
        "kept": str(root) if args.keep else None,
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
