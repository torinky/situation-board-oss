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
