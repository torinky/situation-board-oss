@echo off
setlocal
rem Enable the repository Git hooks. Safe to run more than once.
for %%I in ("%~dp0..") do set "SB_ROOT=%%~fI"
set "SB_PY=%SB_ROOT%\.venv\Scripts\python.exe"
if not exist "%SB_PY%" set "SB_PY=python"
set "PYTHONUTF8=1"
pushd "%SB_ROOT%"
"%SB_PY%" scripts\install_git_hooks.py
set "CODE=%ERRORLEVEL%"
popd
exit /b %CODE%
