@echo off
setlocal
rem Development check entry for Windows.
rem Runs the same gates as CI, in the same order: unittest, check_mock, check_ui_text, check_ui_state, docs_check, check_retrospective, check_harness, check_windows_constraints.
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
"%SB_PY%" -m unittest discover -s tests
if errorlevel 1 goto :ng
"%SB_PY%" scripts\check_mock.py
if errorlevel 1 goto :ng
"%SB_PY%" scripts\check_ui_text.py
if errorlevel 1 goto :ng
"%SB_PY%" scripts\check_ui_state.py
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
popd
echo OK: unittest, check_mock, check_ui_text, check_ui_state, docs_check, check_release_notes, check_retrospective, check_harness, check_windows_constraints
exit /b 0

:ng
popd
echo NG: check stopped. Fix the output above and run again.
exit /b 1
