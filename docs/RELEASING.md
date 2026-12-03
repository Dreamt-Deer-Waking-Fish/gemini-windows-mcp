# Build and release Windows MCP

Both downloads include a Windows x64 Python runtime and the dependencies recorded in `uv.lock`. Build on Windows with [uv](https://docs.astral.sh/uv/getting-started/installation/) on `PATH`. Use the same uv version as the release workflow when comparing builds. The desktop launcher is compiled using the Windows .NET Framework C# compiler.

## Build and verify locally

Run these commands from the repository root in PowerShell:

```powershell
uv run --no-project --python 3.14.10 scripts/build_release.py --output-dir dist --work-dir build/release
uv run --no-project --python 3.14.10 scripts/verify_release.py --release-dir dist --work-dir build/verify
```

`dist` contains the desktop ZIP, the CLI ZIP, and `SHA256SUMS.txt`. Verification checks the hashes, extracts both ZIPs into fresh directories with spaces in their names, and runs the bundled Python. It launches the local MCP server from both copies, lists its tools, and round-trips text and binary files. It also checks that Tcl/Tk can load and that the CLI wrapper prints its help. On an unlocked Windows desktop, double-click the extracted `Start-Windows-MCP.exe` and check the Overview and Gemini setup screens before publishing.

The download build takes files from a fixed list and installs dependencies into a fresh Windows runtime. Keep local configuration, logs, `.runtime`, exported credentials, and the ngrok executable out of release assets. ZIP and executable contents may differ between builds, so keep each pair of ZIPs with its own `SHA256SUMS.txt`.

## Publish on GitHub

1. Use a GitHub repository you control. If you cloned the upstream project, check `git remote -v` before publishing. Use an upstream fork or first fetch the full upstream history if the checkout is shallow.
2. Push the reviewed source to that repository. Enable workflows in the **Actions** tab if GitHub prompts you. You can run **Windows downloads** manually for a trial build and download its artifacts from the run summary.
3. Tag the reviewed commit with a version such as `v1.0.0` and push that tag to your repository. The same workflow builds and verifies the ZIPs, then creates a draft release with the three assets attached.
4. Open the draft under **Releases**. Check the version, release notes and assets, then select **Publish release**. Confirm the desktop and CLI download links from the repository homepage. If a rerun says the release already exists, open the existing draft and check its attachments.

The GitHub download version uses the release tag. The Python package metadata tracks the upstream code version. The workflow prepares GitHub release assets only.

## 中文发布步骤

1. 在 Windows 上安装 uv，从项目目录运行上面的两条命令。第一条生成下载包，第二条在独立文件夹解压并实际启动它们。
2. 在解压后的桌面版里双击 `Start-Windows-MCP.exe`，确认窗口和 Gemini 指引能打开。命令行版可以运行 `windows-mcp.cmd --help` 查看入口。
3. 检查 `git remote -v`，把审查过的代码推到自己控制的仓库。想先试打包，可以在 GitHub 的 **Actions → Windows downloads** 中手动运行。
4. 推送指向所需提交的版本标签，例如 `v1.0.0`。通过验证后，GitHub 会生成带有两个 ZIP 和校验文件的发布草稿。
5. 到仓库的 **Releases** 检查草稿并发布。用项目首页的两个下载链接分别下载一次，确认访问正常。
