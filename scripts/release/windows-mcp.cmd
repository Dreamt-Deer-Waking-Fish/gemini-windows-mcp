@echo off
setlocal
if "%~1"=="" goto serve
if /I "%~1"=="--help" goto help
if /I "%~1"=="-h" goto help
>&2 echo Unknown option. Run windows-mcp.cmd --help.
exit /b 2

:help
echo Windows MCP
echo   windows-mcp.cmd          Start the local MCP server over stdio.
echo   windows-mcp.cmd --help   Show this help.
echo.
echo See README.md for instructions to connect an MCP client.
exit /b 0

:serve
if not exist "%~dp0runtime\python.exe" (
    >&2 echo Extract the full Windows MCP CLI ZIP before starting.
    exit /b 1
)
"%~dp0runtime\python.exe" -E -s "%~dp0serve_local.py"
exit /b %errorlevel%
