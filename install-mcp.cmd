@echo off
rem Installs the Abaqus-Lite tools for AI assistants (MCP) and shows how to connect one.
rem Safe to run again. It changes no settings of other programs.
setlocal
cd /d "%~dp0"
set "BASE=%~dp0.venv\Scripts\python.exe"
set "TOOLS=%~dp0.local\mcp-venv\Scripts\python.exe"
set "SERVER=%~dp0integrations\mcp\server.py"
if not exist "%BASE%" (
    echo Install Abaqus-Lite first: double-click install-abaqus-lite.cmd.
    goto :failed
)
if not exist "%TOOLS%" "%BASE%" -m venv "%~dp0.local\mcp-venv" || goto :failed
"%TOOLS%" -m pip install --disable-pip-version-check -q -r "%~dp0integrations\mcp\requirements.txt" || goto :failed
"%TOOLS%" "%~dp0integrations\mcp\connect.py" || goto :failed
if not defined ABAQUS_LITE_NO_PAUSE pause
exit /b 0
:failed
echo.
echo The assistant tools were not installed. See the message above.
if not defined ABAQUS_LITE_NO_PAUSE pause
exit /b 1
