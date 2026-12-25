#!/usr/bin/env python3
"""リポジトリの Git フックを有効にする。

`core.hooksPath` を `.githooks` に向ける。Git リポジトリでない場所では
何もせず終了する。Windows と POSIX の両方で同じ設定になる。

実行: python3 scripts/install_git_hooks.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOKS_DIR = ".githooks"


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            ["git", *args],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None


def main() -> int:
    probe = _git(ROOT, "rev-parse", "--show-toplevel")
    if probe is None:
        print("Git hooks: git が見つからないため、設定しません。")
        return 0
    if probe.returncode != 0:
        print("Git hooks: Git リポジトリではないため、設定しません。")
        return 0

    hooks = [ROOT / HOOKS_DIR / name for name in ("pre-commit", "commit-msg", "pre-push")]
    missing = [hook for hook in hooks if not hook.is_file()]
    if missing:
        print(f"Git hooks: {missing[0]} がないため、設定しません。", file=sys.stderr)
        return 1

    if os.name != "nt":
        for hook in hooks:
            hook.chmod(hook.stat().st_mode | 0o111)

    current = _git(ROOT, "config", "--local", "--get", "core.hooksPath")
    if current is not None and current.returncode == 0:
        value = current.stdout.strip()
        if value == HOOKS_DIR:
            print(f"Git hooks: {HOOKS_DIR} は設定済みです。")
            return 0
        print(f"Git hooks: core.hooksPath を {HOOKS_DIR} に変更します（元: {value}）。")

    result = _git(ROOT, "config", "--local", "core.hooksPath", HOOKS_DIR)
    if result is None or result.returncode != 0:
        print("Git hooks: core.hooksPath を設定できませんでした。", file=sys.stderr)
        return 1
    print(f"Git hooks: {HOOKS_DIR}/pre-commit, commit-msg, pre-push を有効にしました。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
