# Local Windows desktop and file MCP

[Download and connect](README.md) · [简体中文](README.local.zh-CN.md) · [Gemini web setup](README.gemini.md)

This adaptation of [CursorTouch Windows-MCP](https://github.com/CursorTouch/Windows-MCP) starts from v0.9.1 (`56c1a83`). It exposes 16 desktop and filesystem tools through stdio with telemetry disabled. It reuses upstream Windows UI Automation, screenshot capture, input handling, and desktop control handoff.

## Windows desktop launcher

The desktop ZIP starts with `Start-Windows-MCP.exe`. From a source checkout, you can run `install-desktop-shortcut.ps1` after source setup and open **Windows MCP** from the desktop. The app guides you through credential setup and lets you edit the public URL, OAuth identifiers, credentials, tunnel executable, port, tool profile, and local input/capture preferences. Start and stop the gateway and tunnel from the overview. Windows DPAPI protects credentials at rest.

The local profile adds Base64 binary file reads and writes, guards text and binary replacement with an explicit overwrite flag, and disables deletion and overwrite-based copying and moving through `FileSystem`. Binary transfers use byte offsets and up to 65,536 bytes per call. For multi-chunk writes, use `append=true` with the previous `next_offset`. Use an absolute Windows path for files outside the desktop folder. Operations run with the permissions of the current user.

## Install and connect from source

Windows 10 or 11 is required. The PowerShell installer uses uv, or installs a project-local uv with the Windows `py` launcher and pip. It places Python 3.14 x64 in `.runtime` and installs the locked dependencies in `.venv`. On Windows ARM64 the x64 runtime uses Windows compatibility support.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-local.ps1 -Dev
codex mcp add windows-desktop -- "$PWD\.venv\Scripts\python.exe" "$PWD\serve_local.py"
codex mcp list
```

For another stdio client, set the command to the absolute `.venv\Scripts\python.exe` path and the sole argument to the absolute `serve_local.py` path.

## Verify

```powershell
.\.venv\Scripts\python.exe .\scripts\smoke_local.py --scratch .\.runtime\smoke
```

The smoke test initializes the MCP session, verifies the tool list, round-trips a Chinese text file and raw bytes, and exercises window launch, screenshot, typing, and a button click using a small test app. The app writes its result only under `--scratch`. Pass `--files-only` for the protocol and file tests alone.

The desktop must be unlocked. UI Automation coverage depends on the application. Capture and input remain subject to Windows desktop and integrity-level restrictions. To demonstrate a workflow, use `Screenshot` with a `region` containing the relevant application and a test `save_path` you control.

See [the upstream documentation](https://github.com/CursorTouch/Windows-MCP) and [MIT license](LICENSE.md) for attribution and background.

## Gemini web Task

The optional `serve_gemini.py` gateway uses FastMCP and GitHub OAuth. It listens on Windows loopback and checks the authenticated GitHub user against a numeric account ID. The `/mcp` route exposes the monitor-status tool. Start with `--profile desktop` and add `/mcp/desktop` as a separate Gemini connector to use all 16 local tools. A public HTTPS endpoint such as an ngrok development domain is required for Gemini to reach it. See the full walkthrough. [English](README.gemini.md) · [简体中文](README.gemini.zh-CN.md)
