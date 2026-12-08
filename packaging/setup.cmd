@echo off
rem SituationBoard package entry. Configures only on first install or when requested.
call "%~dp0install.cmd" %*
if errorlevel 1 exit /b 1
set "SB_HOME=%LOCALAPPDATA%\SituationBoard"
if exist "%SB_HOME%\.needs-configure" (
  call "%SB_HOME%\configure.cmd"
  if errorlevel 1 exit /b 1
  del "%SB_HOME%\.needs-configure" >nul 2>nul
  exit /b 0
)
echo.
echo Settings can be changed from the app's Settings screen.
echo   Start:       "%SB_HOME%\launcher.cmd"
echo   Reconfigure: run setup.cmd --configure
exit /b 0
