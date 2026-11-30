@echo off
setlocal
rem Build entry for Windows. The build machine is outside the airgap.
rem This wrapper calls build.ps1 with -ExecutionPolicy Bypass.
set "SB_PS=powershell"
where pwsh >nul 2>nul
if not errorlevel 1 set "SB_PS=pwsh"
"%SB_PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0build.ps1" %*
exit /b %ERRORLEVEL%
