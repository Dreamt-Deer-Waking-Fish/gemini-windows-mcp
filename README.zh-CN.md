# Gemini Windows MCP

**直接用 Gemini 网页操作你自己的 Windows 电脑，可以跳过安装 Antigravity。**

在自己的电脑上启动 Windows MCP，再到 Gemini 的 **Connected Apps → Custom apps（自定义应用）** 添加连接。启用「完整桌面」后，你可以在网页里让 Gemini 打开记事本、截图、点击或输入，也可以指定一个文件夹，让它新建文件并读回内容。

连接后可以在 Gemini 聊天中使用。有 Task 入口的账号也可以在 Task 中调用。接入指南会带你检查账号条件、配置 HTTPS 地址和完成 GitHub 授权。

[下载 Windows 版](#下载-windows-版) · [Gemini 网页接入指南](README.gemini.zh-CN.md) · [English](README.md) · [MIT 许可证](LICENSE.md)

## Gemini 网页实测

在 Gemini 网页输入 `@`，选中 **Windows Desktop MCP**，请它在 Windows 上新建 `Gemini-Hello.txt`，写入一句问候，再读回原文。Gemini 弹出文件操作确认时，选择 **Allow once（仅允许一次）**。

![Gemini 网页回复中显示的测试文件读回内容](assets/gemini-file-readback.jpg)

截图是 Gemini 读回的问候。要自己试一次，请在 Windows MCP 中启用「完整桌面」，给 Gemini 一个空测试文件夹的路径，最后在 Windows 里打开新文件核对内容。[Gemini 网页接入指南](README.gemini.zh-CN.md)

## 下载 Windows 版

| 下载 | 适合谁 |
| --- | --- |
| [桌面版 ZIP](../../releases/latest/download/Windows-MCP-Desktop-win-x64.zip) | 想用中文窗口配置，想从 Gemini 网页连接，或想一键注册到本机的 Codex、Gemini CLI。 |
| [命令行版 ZIP](../../releases/latest/download/Windows-MCP-CLI-win-x64.zip) | 熟悉 PowerShell，想直接把工具加到 Codex、Gemini CLI 或其他本地 MCP 客户端。 |

两个下载包都自带 Python 和所需组件。适用于 64 位 Windows 10 或 11。Windows 11 ARM64 通过系统的 x64 兼容层运行。如果直链打不开，从仓库右侧的 **Releases（发布）** 进入最新版本，在 **Assets（文件）** 下按上表选 ZIP。GitHub 自动列出的 **Source code** 是源码包，需要另行安装依赖。

<details>
<summary>用 PowerShell 下载</summary>

在想保存 ZIP 的文件夹中运行下方命令，看到提示后粘贴本项目的 GitHub 仓库首页地址。要下载桌面版，把命令中的 `CLI` 换成 `Desktop`。

```powershell
$repo = (Read-Host 'GitHub repository URL').TrimEnd('/')
$file = 'Windows-MCP-CLI-win-x64.zip'
Invoke-WebRequest -Uri "$repo/releases/latest/download/$file" -OutFile $file
```

</details>

### 桌面版怎么用

![Windows MCP 桌面版界面，展示网关状态和配置入口](assets/desktop-preview.png)

1. 右键 ZIP，选择 **全部解压缩**，解压到你有写入权限的新文件夹，例如「文档」里的 `Windows MCP Desktop`。
2. 打开解压后的文件夹，双击 `Start-Windows-MCP.exe`。会出现 **Windows MCP** 窗口，无需打开命令行。如果 Windows 提示启动器未签名，先确认来自本项目发布页，并按下文核对 ZIP 的校验值。
3. 要接本机的 Codex 或 Gemini CLI，先安装对应客户端。打开 **本机控制**，点 **注册到 Codex** 或 **注册到 Gemini CLI**，确认后重开客户端。本机接入时，**启动网关** 可以留着不用。
4. 要接 Gemini 网页版，按照 [Gemini 网页接入指南](README.gemini.zh-CN.md) 操作。应用里的链接默认用 Chrome 打开。在 **Gemini 接入** 页底部的 **跳转浏览器** 也可以选 Edge 或系统默认浏览器，点 **保存配置** 后记住选择。

想以后直接从桌面打开，可以在解压后的文件夹中运行下方命令，创建带图标的 **Windows MCP** 快捷方式。打开 PowerShell 的方法是，在资源管理器的地址栏输入 `powershell` 并按回车。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-desktop-shortcut.ps1
```

### 命令行版怎么用

1. 把 ZIP 解压到独立文件夹，例如「文档」里的 `Windows MCP CLI`。进入解压后的文件夹，在资源管理器地址栏输入 `powershell` 并按回车。
2. 输入 `.\windows-mcp.cmd --help`，看到帮助信息就说明启动入口可用。
3. 先安装你要使用的客户端，然后在**同一个 PowerShell 窗口**执行对应命令。只需要选一组。

**Codex**

```powershell
codex mcp add windows-mcp -- "$PWD\runtime\python.exe" "$PWD\serve_local.py"
codex mcp list
```

**Gemini CLI**

```powershell
gemini mcp add --scope user windows-mcp "$PWD\runtime\python.exe" "$PWD\serve_local.py"
gemini mcp list
```

列表出现 `windows-mcp` 后，关闭再打开客户端。对其他本地客户端，连接方式选 **stdio**，意思是让客户端自己启动一个本地程序。启动命令填 `runtime\python.exe` 的完整路径，参数填 `serve_local.py` 的完整路径。单独运行 `windows-mcp.cmd` 后，程序会等待客户端发来 MCP 消息。 [Codex 官方配置说明](https://developers.openai.com/codex/mcp) · [Gemini CLI 官方配置说明](https://geminicli.com/docs/tools/mcp-server/)

### 先试一次

在刚刚重开的客户端里发送这句话。

> 请调用 Windows MCP 的 `DisplayInventory` 工具，告诉我 Windows 检测到了几块显示器，以及每块的分辨率。

调用成功后，你会在聊天里看到显示器列表。想试写文件，可以先建一个空的测试文件夹，从资源管理器复制这个文件夹的完整路径。请助手用 Windows MCP 在路径下新建 `hello-mcp.txt`，写一句问候语，设置 `overwrite=false`，再读回内容。最后在资源管理器打开文件，看看是否写对了。试键盘鼠标操作时，请让 Windows 保持登录和解锁。

## 接入 Gemini 网页版

[接入指南](README.gemini.zh-CN.md) 按顺序讲清楚 ngrok 的域名和密钥在哪里找、GitHub 的表单每一栏填什么，以及如何从 Gemini 发起一次只读测试。网页端需要你的账号能看到 **Custom apps（自定义应用）**。配置好后，Gemini 通过带认证的 HTTPS 地址连接你的电脑。使用期间需要让 Windows 和网关保持运行。 [Google 官方接入条件与说明](https://support.google.com/gemini/answer/17209137?hl=en)

## 常见问题

| 遇到什么 | 怎么处理 |
| --- | --- |
| 双击桌面版没有出现窗口 | 确认已经把整个 ZIP 解压，然后从解压后的文件夹运行。检查旁边 `runtime` 文件夹里是否有 `pythonw.exe`。 |
| 提示找不到 `codex` 或 `gemini` | 先安装对应客户端，打开新的 PowerShell，运行 `Get-Command codex` 或 `Get-Command gemini` 检查，再注册。 |
| 助手只回答文字，没有调用工具 | 运行 `codex mcp list` 或 `gemini mcp list`，然后重开客户端，在提示中明确写出 Windows MCP 和工具名。移动解压文件夹后，需要更新客户端保存的路径。 |
| 测试文件创建失败 | 检查填的是完整路径，且你对文件夹有写入权限。旧文件已经存在时，用一个新名字。 |
| 界面操作停了，或截图一片黑 | 解锁 Windows，确认目标窗口在桌面上可见。实际移动鼠标会把操作权交还给你，一次只运行一个要用鼠标键盘的任务。 |
| 拖动开始菜单磁贴或任务栏固定图标没有反应 | 这些界面使用 Windows 的 XAML 控件，可以改用点击或键盘快捷键操作。 |
| 重启后 Gemini 网页连不上 | 先看 **运行日志**，核对复制的 MCP 地址后缀和当前模式，再按 [接入指南](README.gemini.zh-CN.md) 重新授权。 |

要核对 ZIP 是否下载完整，把 [SHA256SUMS.txt](../../releases/latest/download/SHA256SUMS.txt) 下载到同一文件夹。在那里打开 PowerShell，运行下方命令，对照同名文件那一行的校验值。下载命令行版的用户把文件名换成对应 ZIP。

```powershell
Get-FileHash .\Windows-MCP-Desktop-win-x64.zip -Algorithm SHA256
```

## 文件权限和数据

工具沿用你当前 Windows 账号的权限。本机模式和网页「完整桌面」模式能读写文本和二进制文件，也能在当前桌面点击和输入。文件工具只有收到 `overwrite=true` 才会替换已有文件，并禁用删除、覆盖式复制及移动。客户端可以收到自己请求的文件内容和截图。第一次用请从测试文件开始，密钥和凭据留在本机配置里。

## 源码与贡献

[安装源码和运行测试](CONTRIBUTING.md) · [构建发布包](docs/RELEASING.md) · [本机工具参考](README.local.zh-CN.md) · [报告安全问题](SECURITY.md)

桌面软件使用 Python 和 Tkinter。FastMCP 负责连接，Windows UI Automation、pywin32 和 Pillow 提供窗口操作和截图支持。桌面与文件工具来自 [CursorTouch/Windows-MCP](https://github.com/CursorTouch/Windows-MCP)，基于上游 v0.9.1（`56c1a83`）。这个版本加入了解压可用的发布包、配置界面和可选的 Gemini 网页认证网关。 [MIT 许可证](LICENSE.md)
