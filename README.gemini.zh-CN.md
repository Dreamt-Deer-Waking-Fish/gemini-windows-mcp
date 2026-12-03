# 把 Windows MCP 接到 Gemini 网页

[English](README.gemini.md) · [返回项目首页](README.zh-CN.md)

用 **gemini.google.com** 操作你自己的 Windows 电脑，可以跳过安装 Antigravity。按本文设置 Windows MCP 并在 Gemini 网页完成连接后，就可以在聊天里使用。有 Task 入口的账号也可以在 Task 中调用。

使用本机 **Gemini CLI** 的用户可以按[首页的命令行步骤](README.zh-CN.md#命令行版怎么用)注册。

先打开 Gemini 网页，在 **Settings → Connected Apps** 找 **Custom apps（自定义应用）**。有些账号要先点 **Personal Intelligence**。按 Google 当前说明，这项功能要求美国地区、已满 18 岁、个人 Google 账号、开启 History，并且入口仅提供英文。你的界面里还要能看到 Task，才可以在 Task 中使用。 [Gemini 官方接入条件](https://support.google.com/gemini/answer/17209137?hl=en)

## 1. 在 ngrok 取域名和 Authtoken

ngrok 给你的电脑分配一个 Gemini 能访问的 HTTPS 地址。登录 ngrok 后完成以下三项。Windows MCP 应用的 **连接配置** 页也有对应按钮。

1. 打开 **Domains**，复制分配给你的域名。粘贴到 **HTTPS 域名** 一栏时，写成 `https://你的域名`，到域名为止。 [查看域名](https://dashboard.ngrok.com/domains)
2. 打开 **Your Authtoken**，复制 Authtoken 到同名输入框。它相当于登录 ngrok 的密钥，留在本机。 [获取 Authtoken](https://dashboard.ngrok.com/get-started/your-authtoken)
3. 下载 Windows 版 ngrok，解压。回到应用，在 **ngrok 程序路径** 旁点 **选择文件…**，选中解压后的 `ngrok.exe`。 [下载 ngrok](https://ngrok.com/download/windows)

免费方案提供一个分配好的域名，带有流量和请求额度。 [ngrok 免费方案说明](https://ngrok.com/docs/pricing-limits/free-plan-limits)

## 2. 在 GitHub 创建登录用的 OAuth App

这一步让网关知道应该放行哪个 GitHub 账号。你不需要为此创建代码仓库。

1. 进入 **Settings → Developer settings → OAuth Apps**，点 **New OAuth App** 或 **Register a new application**。 [打开 OAuth Apps](https://github.com/settings/developers)
2. 照着下面的表填。这里的域名只是示例，全部换成你在上一步获得的真实域名。 [GitHub 表单说明](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/creating-an-oauth-app)

   | 表单栏位 | 填什么 |
   | --- | --- |
   | Application name | `Windows Display Check`，或者你一眼能认出来的名字 |
   | Homepage URL | 你的 HTTPS 域名，例如 `https://your-assigned-name.ngrok-free.app` |
   | Authorization callback URL | 同一个域名后加 `/auth/callback`。可以直接粘贴应用 **复制 OAuth 回调** 给你的结果。 |
   | Application description | 可以留空 |
   | Enable Device Flow | 保持未勾选 |

3. 注册后，复制详情页上的 **Client ID**。点 **Generate a new client secret** 生成 **Client Secret**，分别填入应用的同名输入框。
4. 在应用填入你要授权的 **GitHub 用户名**，点 **查询数字 ID**。这里填 GitHub 个人主页地址的最后一段用户名。查询失败时，可以在 PowerShell 运行下方命令。把 `YOUR-USERNAME` 换成真实用户名，把输出的数字填进 **GitHub 数字用户 ID**。

   ```powershell
   (Invoke-RestMethod 'https://api.github.com/users/YOUR-USERNAME').id
   ```

网页上用 Google 账号登录 Gemini，网关认证时用你配置的 GitHub 账号。这两个账号可以使用不同邮箱。Client Secret 和 Authtoken 留在 Windows MCP 的本机配置。保存后，Windows 会把这两项加密给当前 Windows 账号使用。

## 3. 启动网关，复制连接地址

在应用的 **连接配置** 页先选 **仅显示器查询**，点 **保存配置**。进入 **概览**，点 **启动网关**，等状态变为 **HTTPS 已上线**，然后点 **复制 MCP 地址**。

| 开放模式 | 地址结尾 | 能做什么 |
| --- | --- | --- |
| 仅显示器查询 | `/mcp` | 查询有几块屏幕、分辨率和主屏标记 |
| 完整桌面 | `/mcp/desktop` | 在 Windows 账号权限内操作窗口、截图、输入和读写文件 |

应用一次运行一种模式。改域名、端口或模式时，先保存配置，再停止并重启网关。改域名还要同步修改 GitHub 的回调地址。两种模式因为地址不同，在 Gemini 中各添加一次。

### 用 PowerShell 启动也可以

已经解压**命令行版**或**桌面版**时，在解压目录打开 PowerShell。下面四个值换成自己的，运行后按提示输入两个密钥，屏幕不会显示它们。源码安装的用户把 `.\runtime\python.exe` 换成 `.\.venv\Scripts\python.exe`。

```powershell
$origin = 'https://your-assigned-name.ngrok-free.app'
$clientId = 'YOUR-CLIENT-ID'
$userId = 'YOUR-NUMERIC-USER-ID'
$ngrokExe = 'C:\Tools\ngrok.exe'

.\runtime\python.exe .\start_gemini.py --profile display --origin $origin --github-client-id $clientId --github-user-id $userId --ngrok $ngrokExe
```

看到网关与 ngrok 启动后，用你的域名加 `/mcp` 接入。要切到完整桌面，按 `Ctrl+C` 停止再用 `--profile desktop` 启动，地址改用 `/mcp/desktop`。

## 4. 在 Gemini 里添加并测试

1. 在 Windows MCP 的 **Gemini 接入** 页点 **打开连接器**，或直接打开 Gemini 的 **Connected Apps**。先核对网页右上角的 Google 账号。 [打开连接器页面](https://gemini.google.com/customize/connectors)
2. 找到 **Custom apps** 的新增入口，粘贴第 3 步的完整 MCP 地址，点 **Next**。
3. 按网页提示连接。若先看到 ngrok 的 **Visit Site** 页面，确认上面显示的是你自己的域名，再继续。选择第 2 步配置的 GitHub 账号，完成授权，返回 Gemini 保存应用。
4. 打开 Gemini。要在 Task 中使用，先切到 **Task**。输入 `@` 后从列表选择刚保存的应用，再发送下方提示。 [Google 的连接与调用说明](https://support.google.com/gemini/answer/17209137?hl=en)

   > 请调用 `get_display_inventory`，告诉我 Windows 检测到了几块显示器，以及它们的分辨率。

5. 核对回复里有实际的屏幕数据。想试写文件时，切到「完整桌面」，用新的地址添加应用。先建一个空测试文件夹，把它的完整路径给 Gemini，请它调用 `access_file_system`，在这个文件夹新建 `hello-mcp.txt`、写入一句问候并读回，要求 `overwrite=false`。若 Gemini 弹出确认，核对文件路径后允许这次操作。用资源管理器打开文件检查结果。

运行时保持电脑开机、客户端可连。涉及窗口和鼠标键盘时，Windows 要保持解锁。用完可以在应用里点 **停止**，也可以通过 Gemini **Connected Apps** 断开连接。 [Google 的断开与移除步骤](https://support.google.com/gemini/answer/17209137?hl=en)

## 连不上时先检查这些

| 现象 | 检查什么 |
| --- | --- |
| 找不到自定义应用入口 | 确认登录的账号符合本页开头的条件，并在 Gemini 网页操作。可以改用本机 Gemini CLI。 |
| 应用显示无法启动网关 | 打开 **运行日志**。核对 `ngrok.exe` 位置、认证信息和域名。如果端口被占用，在 **连接配置** 选一个空闲端口，保存后重试。 |
| GitHub 登录被拒绝 | 比对 **GitHub 数字用户 ID** 与浏览器登录的 GitHub 账号。确认 OAuth 回调准确以 `/auth/callback` 结尾。 |
| Gemini 说没有文件工具 | 核对网关是完整桌面模式，添加的地址以 `/mcp/desktop` 结尾，并在新会话用 `@` 选对应用。 |
| 重启后一度能用的应用突然失效 | OAuth 会话保存在运行中的网关里。重启后如果 Gemini 提示授权过期，从 **Connected Apps** 断开并重新授权。 |
