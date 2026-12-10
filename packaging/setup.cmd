@echo off
rem SituationBoard package entry. Configures only on first install or when requested.
rem Reconfigure: setup.cmd --configure
call "%~dp0install.cmd" %*
if errorlevel 1 exit /b 1
set "SB_HOME=%LOCALAPPDATA%\SituationBoard"
if exist "%SB_HOME%\.needs-configure" (
  call "%SB_HOME%\configure.cmd"
  if errorlevel 1 exit /b 1
  del "%SB_HOME%\.needs-configure" >nul 2>nul
  call :hold
  exit /b 0
)
call :hold
exit /b 0

:hold
rem Keep the summary visible when started from Explorer. Set SB_NO_PAUSE=1 to skip.
if not defined SB_NO_PAUSE pause
exit /b 0
