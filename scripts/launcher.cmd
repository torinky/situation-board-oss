@echo off
setlocal
rem Development helper. For the distribution zip, use packaging\launcher.
set "SB_HOME=%~dp0.."
if not defined EDGEAI_HOME set "EDGEAI_HOME=%LOCALAPPDATA%\EdgeAI"
set "PY=%EDGEAI_HOME%\bin\python\python\python.exe"
if not exist "%PY%" (
  echo No client-setup Python was found.
  exit /b 1
)

set "CFG=%SB_HOME%\config\config.example.json"
if exist "%SB_HOME%\site\config.json" set "CFG=%SB_HOME%\site\config.json"

set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUNBUFFERED=1"
set "PYTHONNOUSERSITE=1"
set "SB_RUNTIME_SOURCE=client-setup"
set "PYTHONPATH=%SB_HOME%\src"
"%PY%" -m situation_board serve --config "%CFG%" %*
endlocal
