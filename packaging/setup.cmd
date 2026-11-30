@echo off
rem SituationBoard package entry. Installs, then asks for basic settings.
call "%~dp0install.cmd" %*
if errorlevel 1 exit /b 1
if exist "%LOCALAPPDATA%\SituationBoard\configure.cmd" (
  call "%LOCALAPPDATA%\SituationBoard\configure.cmd"
)
