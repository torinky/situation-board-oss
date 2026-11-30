@echo off
setlocal
rem Development helper. Installs into %LOCALAPPDATA%\SituationBoard without admin rights.
rem For distribution, use packaging\install.cmd.
set "SRC=%~dp0.."
set "DEST=%LOCALAPPDATA%\SituationBoard"

if not defined EDGEAI_HOME set "EDGEAI_HOME=%LOCALAPPDATA%\EdgeAI"
set "PY=%EDGEAI_HOME%\bin\python\python\python.exe"
if not exist "%PY%" (
  echo No client-setup Python was found.
  echo Use the packaged client-setup or standalone package.
  exit /b 1
)

if not exist "%DEST%" mkdir "%DEST%"
if not exist "%DEST%\app" mkdir "%DEST%\app"
if not exist "%DEST%\data" mkdir "%DEST%\data"
if not exist "%DEST%\site" mkdir "%DEST%\site"

xcopy "%SRC%\src" "%DEST%\app\src" /E /I /Y >nul
xcopy "%SRC%\config" "%DEST%\app\config" /E /I /Y >nul
xcopy "%SRC%\fixtures" "%DEST%\app\fixtures" /E /I /Y >nul
copy "%SRC%\README.md" "%DEST%\app\README.md" >nul

if not exist "%DEST%\site\config.json" (
  copy "%DEST%\app\config\site.example.json" "%DEST%\site\config.json" >nul
)

> "%DEST%\launcher.cmd" echo @echo off
>> "%DEST%\launcher.cmd" echo setlocal
>> "%DEST%\launcher.cmd" echo set "SB_HOME=%DEST%\app"
>> "%DEST%\launcher.cmd" echo set "PYTHONUTF8=1"
>> "%DEST%\launcher.cmd" echo set "PYTHONIOENCODING=utf-8"
>> "%DEST%\launcher.cmd" echo set "PYTHONUNBUFFERED=1"
>> "%DEST%\launcher.cmd" echo set "PYTHONNOUSERSITE=1"
>> "%DEST%\launcher.cmd" echo if not defined EDGEAI_HOME set "EDGEAI_HOME=%LOCALAPPDATA%\EdgeAI"
>> "%DEST%\launcher.cmd" echo set "PY=%EDGEAI_HOME%\bin\python\python\python.exe"
>> "%DEST%\launcher.cmd" echo set "SB_RUNTIME_SOURCE=client-setup"
>> "%DEST%\launcher.cmd" echo set "PYTHONPATH=%DEST%\app\src"
>> "%DEST%\launcher.cmd" echo "%PY%" -m situation_board serve --config "%DEST%\site\config.json" %%*
>> "%DEST%\launcher.cmd" echo endlocal

echo.
echo Installed: %DEST%
echo Run: %DEST%\launcher.cmd
echo Config: %DEST%\site\config.json
endlocal
