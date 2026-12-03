# Windows 桌面与文件 MCP

[下载与快速开始](README.zh-CN.md) · [English](README.local.md) · [Gemini 网页接入](README.gemini.zh-CN.md)

基于 MIT 许可的 [CursorTouch Windows-MCP](https://github.com/CursorTouch/Windows-MCP) `0.9.1`（`56c1a83`）。本地入口通过 stdio 提供 16 个工具。可以打开或切换桌面软件、截图、检查控件、点击和输入中文，也可以按绝对路径读写 Windows 账号有权限访问的文本和二进制文件。适用于桌面软件测试和需要在本地文件与桌面应用之间切换的人工工作流。

## Windows 桌面应用

解压桌面版后双击 `Start-Windows-MCP.exe`，打开包含「概览」「连接配置」「Gemini 接入」「本机控制」「运行日志」的窗口。向导链接可打开 ngrok 域名和 Authtoken 页面、GitHub OAuth 应用设置及 Gemini 连接器页面。填写或更新配置后点「保存配置」。

如果旧的 PowerShell 网关仍在运行，先用 `Ctrl+C` 停止它。点「启动网关」后，Python 网关和 ngrok 都在后台运行。等状态显示「HTTPS 已上线」，打开「Gemini 接入」。此页提供「复制 MCP 地址」「打开连接器」「开发者模式」「打开 Gemini Task」和「复制只读测试提示」，并说明选账号、OAuth 授权、保存应用及 Task 验收。网页默认在 Chrome 打开，页底可改选 Edge 或系统默认浏览器，点「保存配置」记住选择。点「停止」或关闭应用会结束这次启动的后台进程。另见 [Gemini 接入与验收](README.gemini.zh-CN.md)。

安装到其他电脑后，可以用 `install-desktop-shortcut.ps1` 创建默认的 **Windows MCP** 桌面快捷方式。应用支持修改 HTTPS 域名、OAuth 参数、密钥、网关端口、开放模式、ngrok 路径，以及本机语言、截图和接管设置。配置保存在项目的 `.runtime/desktop-app.toml`，密钥使用 Windows DPAPI 单独加密保存。

## 接入 Codex

完成下方的源码安装后，在项目目录打开 PowerShell，运行以下命令。命令会更新用户的 Codex MCP 配置。用 `codex mcp list` 查看注册项，再重新打开 Codex。

```powershell
codex mcp add windows-desktop -- "$PWD\.venv\Scripts\python.exe" "$PWD\serve_local.py"
codex mcp list
```

其他支持本地 stdio 的客户端使用同样的 `command` 和 `args`，即 `.venv\Scripts\python.exe` 的绝对路径，以及唯一参数 `serve_local.py` 的绝对路径。

## 从源码安装

需要 Windows 10 或 11，以及 `uv` 或带 `pip` 的 Python 启动器 `py`。安装脚本将 Python 3.14 x64 放在项目内的 `.runtime`，并按 `uv.lock` 安装依赖。Windows 11 ARM64 使用系统的 x64 应用兼容层。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-local.ps1 -Dev
```

## 工具示例

| 目标 | 工具与参数 |
| --- | --- |
| 打开桌面软件 | `App`，`mode="launch"`，`name="计算器"`。也可用 `launch_executable` 和可执行文件的绝对路径。 |
| 查看和操作软件 | 先用 `Screenshot` 或 `Snapshot`，再用 `Click`、`Type` 或 `Shortcut`。工作完成时调用 `ControlStatus` 并设置 `release=true`。 |
| 读取文本 | `FileSystem`，`mode="read"`，`path="D:\\Reports\\summary.txt"`。`offset` 从第 1 行开始。 |
| 写入文本 | `FileSystem`，`mode="write"`，提供 `path` 和 `content`。替换已有文件需设置 `overwrite=true`。 |
| 读写二进制 | `read_bytes` 和 `write_bytes` 使用 Base64。分块最多 65,536 字节，从 `offset=0` 开始。写入首块后，后续用 `append=true` 和上一块返回的 `next_offset`。新建文件的示例内容 `AP8=` 表示字节 `00 FF`。 |

普通用户权限、文件占用和 Windows 的安全桌面限制仍然适用。窗口操作需要已登录且解锁的交互会话。应用缺少 UI Automation 控件时，可以通过截图和坐标控制。键鼠由当前桌面共享，上游接管机制会在检测到用户操作后暂停自动输入。本地入口关闭遥测，文件工具的删除和覆盖式复制或移动已禁用。按任务授权访问文件，凭据和包含真实密钥的 `.env` 应由用户自行保管。

## 运行验收

```powershell
.\.venv\Scripts\python.exe .\scripts\smoke_local.py --scratch .\.runtime\smoke
```

验收会启动一个临时测试窗口，对它截图、输入中文，并点击按钮读取回传值。测试文件写入 `--scratch` 指定的目录。只验证协议和文件时加 `--files-only`。

完整项目说明见 [中文主页](README.zh-CN.md)。上游资料与许可见 [CursorTouch/Windows-MCP](https://github.com/CursorTouch/Windows-MCP) · [MIT 许可证](LICENSE.md)。
