@echo off
setlocal
rem Development check entry for Windows.
rem Runs the same gates as CI: ruff, unittest, check_mock, check_ui_text, check_ui_state,
rem build_mock, docs_check, check_release_notes, check_retrospective, check_harness,
rem check_windows_constraints, issue_audit.
rem Also enables the repository Git hooks (see scripts\install_git_hooks.py).
rem Uses the project virtual environment when it exists.
for %%I in ("%~dp0..") do set "SB_ROOT=%%~fI"
set "SB_PY=%SB_ROOT%\.venv\Scripts\python.exe"
if not exist "%SB_PY%" set "SB_PY=python"
set "PYTHONUTF8=1"
set "PYTHONPATH=%SB_ROOT%\src"
pushd "%SB_ROOT%"
"%SB_PY%" scripts\install_git_hooks.py
if errorlevel 1 goto :ng
where ruff >nul 2>nul
if errorlevel 1 (
  echo WARN: ruff not found; skipping lint.
) else (
  ruff check .
  if errorlevel 1 goto :ng
)
"%SB_PY%" -m unittest discover -s tests
if errorlevel 1 goto :ng
"%SB_PY%" scripts\check_mock.py
if errorlevel 1 goto :ng
"%SB_PY%" scripts\check_ui_text.py
if errorlevel 1 goto :ng
"%SB_PY%" scripts\check_ui_state.py
if errorlevel 1 goto :ng
"%SB_PY%" scripts\check_design_system.py
if errorlevel 1 goto :ng
"%SB_PY%" scripts\build_mock.py
if errorlevel 1 goto :ng
"%SB_PY%" scripts\docs_check.py
if errorlevel 1 goto :ng
"%SB_PY%" scripts\check_release_notes.py
if errorlevel 1 goto :ng
"%SB_PY%" scripts\check_retrospective.py --latest --names
if errorlevel 1 goto :ng
"%SB_PY%" scripts\check_harness.py
if errorlevel 1 goto :ng
"%SB_PY%" scripts\check_windows_constraints.py
if errorlevel 1 goto :ng
where gh >nul 2>nul
if errorlevel 1 (
  echo WARN: gh not found; skipping issue audit.
) else (
  git rev-parse --abbrev-ref --symbolic-full-name "@{upstream}" >nul 2>nul
  if errorlevel 1 (
    echo WARN: no upstream; auditing with --local. Recheck after push.
    "%SB_PY%" scripts\issue_audit.py --strict --local --days 7
  ) else (
    set "SB_AHEAD=0"
    for /f %%A in ('git rev-list --count "@{upstream}..HEAD" 2^>nul') do set "SB_AHEAD=%%A"
    if "%SB_AHEAD%"=="0" (
      "%SB_PY%" scripts\issue_audit.py --strict --require-pushed --days 7
    ) else (
      echo WARN: unpushed commits; auditing with --local. Recheck after push.
      "%SB_PY%" scripts\issue_audit.py --strict --local --days 7
    )
  )
  if errorlevel 1 goto :ng
)
popd
echo OK: ruff, unittest, check_mock, check_ui_text, check_ui_state, check_design_system, build_mock, docs_check, check_release_notes, check_retrospective, check_harness, check_windows_constraints, issue_audit
exit /b 0

:ng
popd
echo NG: check stopped. Fix the output above and run again.
exit /b 1
