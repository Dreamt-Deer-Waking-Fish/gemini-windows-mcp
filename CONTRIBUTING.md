# Contributing to Windows MCP

For everyday use, start with the [English guide](README.md) or [简体中文使用指南](README.zh-CN.md). This page is for editing the source code. Build or test it on a Windows machine you control.

## Set up a checkout

1. Fork this repository on GitHub and clone your fork, or extract the source archive to a writable folder.
2. Install `uv`, or make sure the Windows Python `py` launcher can run pip. The setup script uses the locked dependencies and installs an x64 Python 3.14 in this checkout. [uv installation](https://docs.astral.sh/uv/getting-started/installation/)
3. Open PowerShell in the checkout and run the command below.

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\install-local.ps1 -Dev
   ```

Open the desktop app with `.\.venv\Scripts\pythonw.exe .\desktop_app.py`. When following the client registration instructions, use `.venv\Scripts\python.exe` in place of `runtime\python.exe`.

## Test a change

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe .\scripts\smoke_local.py --scratch .\.runtime\smoke --files-only
```

The smoke test checks the local MCP handshake and reads back text and bytes from a new test directory. For desktop changes, remove `--files-only` and run on an unlocked desktop. This starts a test window and uses the shared mouse and keyboard to interact with it.

For changes to the downloadable packages, see [the release build guide](docs/RELEASING.md).

## Send a useful report or pull request

- Report a setup or runtime problem in **Issues** on this GitHub repository. Include the release version, your Windows version and architecture, the package and client you used, and the shortest set of steps that reproduces the issue. Review pasted logs and screenshots for secrets or personal data.
- For a pull request, describe the user-visible change and include the checks you ran. Keep sample paths, domains, and accounts clearly fictional.
- Report security problems privately using the [security reporting guide](SECURITY.md).

The Windows automation engine is adapted from [CursorTouch/Windows-MCP](https://github.com/CursorTouch/Windows-MCP). Contributions follow the project's [MIT license](LICENSE.md).
