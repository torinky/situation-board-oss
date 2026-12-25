@echo off
setlocal
rem No admin. Verify manifest.json, then install under %LOCALAPPDATA%\SituationBoard.
rem Args: --no-selftest / --force / --version VERSION

rem Use the bundled runtime when this is the standalone package.
rem Otherwise use client-setup's Python. Do not use bare "python".
rem Decide from profile.json, not from a runtime folder. A client-setup zip
rem extracted over an old standalone folder can leave a stale runtime folder.
set "SB_STANDALONE="
if not exist "%~dp0profile.json" goto :package_known
findstr /r /c:"profile.*standalone" "%~dp0profile.json" >nul 2>nul
if not errorlevel 1 set "SB_STANDALONE=1"
:package_known
if defined SB_STANDALONE (
  echo Package: standalone - Python bundled
) else (
  echo Package: client-setup - shared Python
)
if not defined EDGEAI_HOME set "EDGEAI_HOME=%LOCALAPPDATA%\EdgeAI"
set "PY="
if defined SB_STANDALONE (
  if exist "%~dp0runtime\bin\python\python\python.exe" set "PY=%~dp0runtime\bin\python\python\python.exe"
  goto :python_done
)
set "SB_PTR=%EDGEAI_HOME%\edgeai-common-v1\python-path.txt"
if not exist "%SB_PTR%" goto :pointer_done
rem The kit writes one relative path. Anything else is ignored.
for /f "usebackq delims=" %%P in (`findstr /r /x /c:"edgeai-common-v1/[0-9a-z/-]*/python[.]exe" "%SB_PTR%"`) do if not defined PY if exist "%EDGEAI_HOME%\%%P" for %%Q in ("%EDGEAI_HOME%\%%P") do set "PY=%%~fQ"
if not defined PY goto :pointer_done
"%PY%" -B -c "import pythoncom, win32com.client" >nul 2>nul
if errorlevel 1 set "PY="
if defined PY set "PYTHONPYCACHEPREFIX=%LOCALAPPDATA%\SituationBoard\pycache"
:pointer_done
if not defined PY if exist "%EDGEAI_HOME%\bin\python\python\python.exe" set "PY=%EDGEAI_HOME%\bin\python\python\python.exe"
:python_done

if not defined PY (
  echo.
  echo No Python runtime was found.
  echo   Expected: "%EDGEAI_HOME%\bin\python\python\python.exe"
  if defined SB_STANDALONE (
    echo The bundled runtime is incomplete. Extract the zip again.
  ) else (
    echo Use the standalone package, or install client-setup.
  )
  echo See README.md for the two package types.
  pause
  exit /b 1
)

"%PY%" "%~dp0install.py" --source "%~dp0." --home "%LOCALAPPDATA%\SituationBoard" --edgeai-home "%EDGEAI_HOME%" --python "%PY%" %*
if errorlevel 1 (
  echo.
  echo Install failed. Show the NG line and the logs folder to the operator.
  pause
  exit /b 1
)
endlocal
exit /b 0
