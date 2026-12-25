#!/usr/bin/env bash
# macOS / Linux 用の開発チェック。CI と同じ検査をローカルで回す。
# Windows は scripts\check.cmd を使う。
#
# 使い方:
#   scripts/check.sh          # 全検査（コミット前、リリース前）
#   scripts/check.sh --fast   # push 前の快速検査
#
# 環境変数:
#   SB_PYTHON  使う Python。省略時は .venv/bin/python、python3、python の順。
set -u

ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT" || exit 1

if [ -n "${SB_PYTHON:-}" ]; then
  PY=$SB_PYTHON
elif [ -x "$ROOT/.venv/bin/python" ]; then
  PY="$ROOT/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo "NG: Python が見つかりません。" >&2
  exit 1
fi

export PYTHONUTF8=1
export PYTHONPATH="$ROOT/src"

FAST=0
case "${1:-}" in
  "") ;;
  --fast) FAST=1 ;;
  *)
    echo "使い方: scripts/check.sh [--fast]" >&2
    exit 2
    ;;
esac

step() {
  label=$1
  shift
  echo "==> $label"
  if ! "$@"; then
    echo "NG: $label で止まりました。上の出力を直して、もう一度実行してください。" >&2
    exit 1
  fi
}

run_ruff() {
  if command -v ruff >/dev/null 2>&1; then
    ruff check .
  elif "$PY" -m ruff --version >/dev/null 2>&1; then
    "$PY" -m ruff check .
  else
    echo "WARN: ruff が無いため Lint を飛ばします。"
  fi
}

run_issue_audit() {
  if ! command -v gh >/dev/null 2>&1; then
    echo "WARN: gh が無いため issue 監査を飛ばします。"
    return 0
  fi
  if ! gh auth status >/dev/null 2>&1; then
    echo "WARN: gh が認証されていないため issue 監査を飛ばします。"
    return 0
  fi
  if ! git rev-parse --abbrev-ref --symbolic-full-name '@{upstream}' >/dev/null 2>&1; then
    echo "WARN: upstream が無いため --local で監査します。push 後に再確認してください。"
    "$PY" scripts/issue_audit.py --strict --local --days 7
    return
  fi
  ahead=$(git rev-list --count '@{upstream}..HEAD' 2>/dev/null || echo 0)
  if [ "$ahead" -gt 0 ]; then
    echo "WARN: 未 push が $ahead 件あるため --local で監査します。push 後に --require-pushed で再確認してください。"
    "$PY" scripts/issue_audit.py --strict --local --days 7
  else
    "$PY" scripts/issue_audit.py --strict --require-pushed --days 7
  fi
}

if [ "$FAST" -eq 0 ]; then
  step "Git hooks を有効にする" "$PY" scripts/install_git_hooks.py
fi

step "Lint" run_ruff
step "Unit tests" "$PY" -m unittest discover -s tests

if [ "$FAST" -eq 0 ]; then
  step "Check mock" "$PY" scripts/check_mock.py
  step "Check UI text" "$PY" scripts/check_ui_text.py
  step "Check UI state" "$PY" scripts/check_ui_state.py
  step "Check design system" "$PY" scripts/check_design_system.py
  step "Build mock" "$PY" scripts/build_mock.py
fi

step "Check docs" "$PY" scripts/docs_check.py

if [ "$FAST" -eq 0 ]; then
  step "Check release notes" "$PY" scripts/check_release_notes.py
  step "Check retrospective" "$PY" scripts/check_retrospective.py --latest --names
fi

step "Check AI harness" "$PY" scripts/check_harness.py
step "Check Windows constraints" "$PY" scripts/check_windows_constraints.py
step "Audit issues" run_issue_audit

if [ "$FAST" -eq 0 ]; then
  echo "OK: Lint, unittest, mock, UI text, UI state, design system, build mock, docs, release notes, retrospective, harness, Windows constraints, issue audit"
else
  echo "OK: Lint, unittest, docs, harness, Windows constraints, issue audit"
fi
