@echo off
rem Installs Abaqus-Lite on this PC and can be run again at any time to repair it.
rem
rem Double-click this file. It prepares a private Python and Node.js in .local,
rem the Python packages, the web UI and WebView2, adds the desktop shortcut and
rem ends by opening the window once as a test. No administrator rights needed.
rem Options are passed on, for example: install-abaqus-lite.cmd -NoShortcut
setlocal
cd /d "%~dp0"
title Abaqus-Lite - Install
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\install.ps1" %*
set "install_result=%ERRORLEVEL%"
echo.
rem Keep a double-clicked window readable. Calls with options return immediately.
if "%~1"=="" pause
exit /b %install_result%
