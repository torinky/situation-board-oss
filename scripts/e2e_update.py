#!/usr/bin/env python3
"""実配布 zip 2版で、手動更新の E2E を確認する。

現在の木から client-setup の zip を2版作り、1版目を一時領域へ導入する。
2版目と `latest.json` を一時的な共有フォルダに置き、導入先の `update.cmd` を
cmd.exe から実行して、成功、同版、失敗、戻すところを確かめる。
別の導入先で旧版を起動し、画面の更新 API から新版の応答までを確かめる。
実データ、実メール、実 AI、実ネットワークは使わない。

使い方:
    python scripts/e2e_update.py
    python scripts/e2e_update.py --base-version 0.1.900 --target-version 0.1.901 --keep

確認済みと未確認を分ける。このスクリプトが通っても、実際の共有フォルダ、
Outlook、エアギャップ機での動作は未確認のままである。
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packaging"))
import app_control  # noqa: E402

HOSTILE_MARKER = "hostile-python-used.txt"


def run_cmd(
    args: list[str],
    cwd: Path,
    env: dict[str, str],
    timeout: int = 1800,
) -> subprocess.CompletedProcess[str]:
    """pause で止まらないよう、標準入力を閉じて実行する。"""
    return subprocess.run(
        args,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
        check=False,
    )


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def extract(zip_path: Path, dest: Path) -> None:
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(dest)


def check(checks: list[dict], name: str, ok: bool, value: object = None) -> None:
    entry = {"name": name, "ok": bool(ok)}
    if value is not None:
        entry["value"] = value
    checks.append(entry)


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
    # update.cmd が PATH 上の python を拾わないことを確かめる。
    hostile = root / "hostile-path"
    hostile.mkdir(parents=True, exist_ok=True)
    (hostile / "python.cmd").write_text(
        f'@echo off\r\necho used> "{root / HOSTILE_MARKER}"\r\nexit /b 1\r\n',
        encoding="ascii",
        newline="",
    )
    env["PATH"] = str(hostile) + os.pathsep + env.get("PATH", "")
    return env


def build_package(version: str, out_dir: Path) -> Path:
    """現在の木から client-setup の zip を作る。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    proc = run_cmd(
        [
            sys.executable,
            str(ROOT / "scripts" / "package.py"),
            "--version",
            version,
            "--profile",
            "client-setup",
            "--out-dir",
            str(out_dir),
            "--skip-tests",
            "--skip-retrospective",
        ],
        ROOT,
        os.environ.copy(),
    )
    if proc.returncode != 0:
        tail = (proc.stdout + proc.stderr)[-2000:]
        raise SystemExit(f"package.py が失敗しました ({version}):\n{tail}")
    zip_path = out_dir / f"situation-board-{version}-client-setup.zip"
    if not zip_path.is_file():
        raise SystemExit(f"zip がありません: {zip_path}")
    return zip_path


def prepare_runtime(root: Path) -> Path:
    """client-setup が使う共有 Python を、一時領域へ用意する。"""
    source = ROOT / "build" / "runtime"
    target = root / "edgeai"
    exe = target / "bin/python/python/python.exe"
    if not exe.is_file():
        if not (source / "bin/python/python/python.exe").is_file():
            raise SystemExit(f"runtime がありません: {source}")
        shutil.copytree(
            source,
            target,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    return target


def install_base(zip_path: Path, root: Path, edgeai: Path) -> tuple[Path, dict[str, str], subprocess.CompletedProcess[str]]:
    pkg = root / "pkg-base"
    extract(zip_path, pkg)
    env = sandbox_env(root / "install")
    env["EDGEAI_HOME"] = str(edgeai)
    # 通常の導入先を避ける。更新時にも実ユーザーのショートカットを作らせない。
    home = root / "board"
    proc = run_cmd(
        ["cmd.exe", "/d", "/c", "install.cmd", "--home", str(home), "--no-shortcuts", "--no-selftest"],
        pkg, env,
    )
    return home, env, proc


def make_share(zip_path: Path, dist_dir: Path, root: Path) -> Path:
    share = root / "share"
    share.mkdir(parents=True, exist_ok=True)
    shutil.copy2(zip_path, share / zip_path.name)
    latest = read_json(dist_dir / "latest.json")
    latest_path = share / "latest.json"
    latest_path.write_text(json.dumps(latest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return latest_path


def set_manifest(home: Path, value: str) -> None:
    path = home / "site" / "config.json"
    config = read_json(path)
    update = config.get("update") if isinstance(config.get("update"), dict) else {}
    update["manifest"] = value
    config["update"] = update
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_update(home: Path, env: dict[str, str], *extra: str) -> subprocess.CompletedProcess[str]:
    return run_cmd(
        ["cmd.exe", "/d", "/c", str(home / "update.cmd"), "--yes", "--no-restart", *extra],
        home,
        env,
    )


def newest_update_log(home: Path) -> dict:
    logs = sorted((home / "logs").glob("update-*.json"), key=lambda item: item.stat().st_mtime)
    if not logs:
        return {}
    return read_json(logs[-1])


def airgap_latest(home: Path) -> dict:
    path = home / "logs" / "airgap-latest.json"
    return read_json(path) if path.is_file() else {}


def current_version(home: Path) -> str:
    path = home / "current.txt"
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


def check_running_update(
    checks: list[dict], root: Path, edgeai: Path, base_zip: Path, latest: Path,
) -> None:
    """旧版の Job が閉じた後に新版だけが応答することを確認する。"""
    home, env, proc = install_base(base_zip, root, edgeai)
    check(checks, "起動中更新のための初回導入", proc.returncode == 0)
    if proc.returncode:
        return
    before = current_version(home)
    target = read_json(latest)["version"]
    path = home / "site/config.json"
    config = read_json(path)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    config["app"].update(open_browser_on_start=False, bind="127.0.0.1", port=port)
    config["sources"]["outlook"].update(mode="dummy", enabled=False)
    config["ai"] = {"enabled": False, "organize_enabled": False}
    config["update"] = {"enabled": True, "manifest": str(latest)}
    path.write_text(json.dumps(config), encoding="utf-8")
    # 共有版と単体版のどちらでも、初回導入が実際に選んだ Python で起動する。
    python = home / read_json(home / "runtime.json")["python"]
    launcher = subprocess.Popen(
        [str(python), str(home / "tools/launcher.py"), "--home", str(home), "--no-dialog", "--dummy"],
        cwd=home, env=env, creationflags=subprocess.CREATE_NO_WINDOW,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline and launcher.poll() is None:
            if app_control._restart_ready(home, before):
                break
            time.sleep(0.2)
        else:
            state = app_control.inspect(home)
            check(checks, "旧版が起動する", False, {
                "running": state["running"], "version_match": state["version"] == before,
                "responding": bool(app_control._server_version(state["url"])),
            })
            return
        old = app_control.inspect(home)
        previous_log = newest_update_log(home)
        parsed = urlsplit(old["url"])
        conn = http.client.HTTPConnection("127.0.0.1", parsed.port, timeout=15)
        try:
            conn.request("POST", "/api/update/apply", b'{"confirm":true}', {
                "Content-Type": "application/json",
                "Origin": f"http://127.0.0.1:{parsed.port}",
                "X-SituationBoard-Token": parse_qs(parsed.query)["token"][0],
            })
            response = conn.getresponse()
            accepted = response.status == 200 and json.load(response).get("started") is True
        finally:
            conn.close()
        check(checks, "画面の更新 API が要求を受け付ける", accepted)
        if not accepted:
            return
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            try:
                log = newest_update_log(home)
            except (OSError, ValueError):
                log = {}
            # 連続更新では前の更新結果が残る。今回の記録が出るまで新版を止めない。
            if log and log != previous_log and launcher.poll() is not None:
                break
            time.sleep(0.25)
        check(checks, "旧ランチャーと旧サーバが終了する",
              launcher.poll() == 0 and not app_control.pid_alive(old["pid"]))
        restart = (log.get("app_lifecycle") or {}).get("restart") or {}
        check(checks, "更新ログが新版の再起動を記録する",
              restart.get("result") == "started" and restart.get("to_version") == target)
        check(checks, "更新処理の終了後も新版が応答する",
              current_version(home) == target and app_control._restart_ready(home, target))
    finally:
        app_control.stop(home)
        try:
            launcher.wait(timeout=10)
        except subprocess.TimeoutExpired:
            launcher.terminate()
            launcher.wait(timeout=5)
        deadline = time.monotonic() + 10
        while (home / "data/launcher.lock").exists() and time.monotonic() < deadline:
            time.sleep(0.2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="実配布 zip 2版の更新 E2E")
    parser.add_argument("--base-version", default="0.1.900", help="導入する版")
    parser.add_argument("--target-version", default="0.1.901", help="更新先の版")
    parser.add_argument("--keep", action="store_true", help="一時領域を残す")
    args = parser.parse_args(argv)

    if os.name != "nt":
        raise SystemExit("この E2E は Windows の cmd.exe で実行してください。")

    root = Path(tempfile.mkdtemp(prefix="situation-board-update-e2e-"))
    checks: list[dict] = []
    try:
        dist_a = root / "dist-a"
        dist_b = root / "dist-b"
        zip_a = build_package(args.base_version, dist_a)
        zip_b = build_package(args.target_version, dist_b)
        check(checks, "2版の zip を作る", zip_a.is_file() and zip_b.is_file())

        edgeai = prepare_runtime(root)
        home, env, install = install_base(zip_a, root, edgeai)
        install_out = install.stdout + install.stderr
        check(checks, "install.cmd が終了コード 0", install.returncode == 0, install.returncode)
        check(checks, "PATH 上の別 python を使わない", not (root / "install" / HOSTILE_MARKER).exists())
        check(checks, "1版目を導入する", current_version(home) == args.base_version, current_version(home))
        check(checks, "update.cmd がある", (home / "update.cmd").is_file())
        if install.returncode != 0:
            check(checks, "install.cmd の出力", False, install_out[-500:])

        latest_b = make_share(zip_b, dist_b, root)
        set_manifest(home, str(latest_b))

        updated = run_update(home, env)
        out = updated.stdout + updated.stderr
        check(checks, "update.cmd が終了コード 0", updated.returncode == 0, updated.returncode)
        check(checks, "更新した版を表示する", f"更新しました: {args.base_version} -> {args.target_version}" in out)
        check(checks, "current.txt が更新先になる", current_version(home) == args.target_version, current_version(home))
        check(checks, "更新先の app を置く", (home / "releases" / args.target_version / "app").is_dir())
        log = newest_update_log(home)
        check(checks, "update ログが ok", log.get("result") == "ok" and log.get("reason") == "installed", log.get("reason"))
        check(checks, "update ログに前後の版を残す", log.get("from_version") == args.base_version and log.get("to_version") == args.target_version)
        latest = airgap_latest(home)
        check(checks, "airgap.update を残す", latest.get("last_update", {}).get("reason") == "installed")
        check(checks, "checks.update_ok が true", latest.get("checks", {}).get("update_ok") is True)
        backups = list((home / "site").glob("config.json.bak-*"))
        check(checks, "更新前に site/config.json を退避する", bool(backups))
        if updated.returncode != 0:
            check(checks, "update.cmd の出力", False, out[-500:])

        same = run_update(home, env)
        same_out = same.stdout + same.stderr
        check(checks, "同じ版でも終了コード 0", same.returncode == 0, same.returncode)
        check(checks, "同じ版を表示する", f"同じ版です: {args.target_version}" in same_out)
        same_log = newest_update_log(home)
        check(checks, "同じ版のログ", same_log.get("result") == "same" and same_log.get("reason") == "same_version", same_log.get("reason"))

        failures = [
            (
                "未設定",
                "",
                "場所が設定されていません",
                "manifest_missing",
                (),
            ),
            (
                "存在しないファイル",
                str(root / "share" / "missing" / "latest.json"),
                "見つかりません: latest.json",
                "manifest_missing",
                (),
            ),
        ]
        broken_dir = root / "share" / "broken"
        broken_dir.mkdir(parents=True)
        (broken_dir / "latest.json").write_text("{", encoding="utf-8")
        failures.append(
            ("壊れた JSON", str(broken_dir / "latest.json"), "JSON ではありません", "manifest_invalid", ())
        )

        bad_dir = root / "share" / "badhash"
        bad_dir.mkdir(parents=True)
        shutil.copy2(zip_b, bad_dir / zip_b.name)
        bad_latest = read_json(latest_b)
        for entry in bad_latest.get("profiles", {}).values():
            if isinstance(entry, dict):
                entry["sha256"] = "0" * 64
        bad_latest["sha256"] = "0" * 64
        (bad_dir / "latest.json").write_text(
            json.dumps(bad_latest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        # 同じ版の短絡を外して、ハッシュ照合まで進める。
        failures.append(
            ("ハッシュ不一致", str(bad_dir / "latest.json"), "SHA-256 が一致しません", "archive_hash", ("--force",))
        )

        for label, manifest, message, reason, extra in failures:
            set_manifest(home, manifest)
            proc = run_update(home, env, *extra)
            text = proc.stdout + proc.stderr
            check(checks, f"{label} は終了コード 1", proc.returncode == 1, proc.returncode)
            check(checks, f"{label} は理由を表示する", message in text)
            check(checks, f"{label} は current.txt を変えない", current_version(home) == args.target_version, current_version(home))
            failed = newest_update_log(home)
            check(checks, f"{label} の理由コード", failed.get("reason") == reason, failed.get("reason"))
            check(checks, f"{label} は current_unchanged", failed.get("current_unchanged") is True)
            check(
                checks,
                f"{label} は checks.update_ok を false にする",
                airgap_latest(home).get("checks", {}).get("update_ok") is False,
            )

        logs_text = "".join(
            path.read_text(encoding="utf-8", errors="replace")
            for path in (home / "logs").glob("*.json*")
        )
        check(checks, "ログに実パスを残さない", str(root) not in logs_text)

        rollback = run_cmd(["cmd.exe", "/d", "/c", str(home / "rollback.cmd")], home, env)
        check(checks, "rollback.cmd が終了コード 0", rollback.returncode == 0, rollback.returncode)
        check(checks, "前の版へ戻す", current_version(home) == args.base_version, current_version(home))
        check(checks, "rollback ログを残す", bool(list((home / "logs").glob("rollback-*.json"))))
        if rollback.returncode != 0:
            check(checks, "rollback.cmd の出力", False, (rollback.stdout + rollback.stderr)[-500:])
        check_running_update(checks, root / "active board", edgeai, zip_a, latest_b)
    finally:
        if not args.keep:
            shutil.rmtree(root, ignore_errors=True)

    for item in checks:
        mark = "OK" if item["ok"] else "NG"
        value = "" if item.get("value") is None else f" {item['value']}"
        print(f"  {mark} {item['name']}{value}")

    summary = {
        "checks": len(checks),
        "failed": sum(1 for item in checks if not item["ok"]),
        "ok": all(item["ok"] for item in checks),
        "kept": str(root) if args.keep else None,
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
