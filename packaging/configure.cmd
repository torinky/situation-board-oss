@echo off
setlocal
rem Interactive setup. Writes only site\config.json and keeps a backup.
set "SB_HOME=%~dp0"
if "%SB_HOME:~-1%"=="\" set "SB_HOME=%SB_HOME:~0,-1%"
set "SB_STANDALONE="
if exist "%~dp0runtime" set "SB_STANDALONE=1"
if not defined EDGEAI_HOME set "EDGEAI_HOME=%LOCALAPPDATA%\EdgeAI"
set "PY="
if defined SB_STANDALONE (
  if exist "%~dp0runtime\bin\python\python\python.exe" set "PY=%~dp0runtime\bin\python\python\python.exe"
) else (
  if exist "%EDGEAI_HOME%\bin\python\python\python.exe" set "PY=%EDGEAI_HOME%\bin\python\python\python.exe"
)
if not defined PY (
  echo.
  echo No Python runtime was found.
  echo Extract the zip again, or install client-setup.
  pause
  exit /b 1
)
"%PY%" "%SB_HOME%\tools\configure.py" --home "%SB_HOME%" %*
if errorlevel 1 (
  echo.
  echo Configuration failed. See the message above.
  pause
)
endlocal
