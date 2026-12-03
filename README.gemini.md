# Connect Windows MCP to Gemini on the web

[简体中文](README.gemini.zh-CN.md) · [Project home](README.md)

Use **gemini.google.com** to control your own Windows PC through Windows MCP. You can skip installing Antigravity. Set up the connection in Gemini, then use it in chat or in Task if your account offers it.

For **Gemini CLI** on this PC, follow the [local setup guide](README.md#command-line-package).

Check your account before downloading anything extra. In Gemini on the web, open **Settings → Connected Apps**, sometimes under **Personal Intelligence**, and look for **Custom apps**. In Google's current documentation, custom apps are in English and require a personal account, age 18 or over, US availability, and History turned on. [Gemini's eligibility and setup help](https://support.google.com/gemini/answer/17209137?hl=en)

## 1. Get the address, token, and program from ngrok

ngrok gives Gemini an HTTPS address that reaches your PC. The desktop app has links for each step in **连接配置** (Connection settings).

1. Open **Domains** and copy the domain assigned to your account. In **HTTPS 域名** (HTTPS domain), enter the address with `https://` and end it at the domain. [Open ngrok Domains](https://dashboard.ngrok.com/domains)
2. Copy **Your Authtoken** into the app's **ngrok Authtoken** field. This token stays on your PC. [Get your ngrok Authtoken](https://dashboard.ngrok.com/get-started/your-authtoken)
3. Download and extract ngrok for Windows. Under **ngrok 程序路径** (ngrok program), browse to the extracted `ngrok.exe`. [Download ngrok for Windows](https://ngrok.com/download/windows)

ngrok's free plan includes an assigned domain and has transfer and request limits. [ngrok free plan](https://ngrok.com/docs/pricing-limits/free-plan-limits)

## 2. Create a GitHub OAuth App for sign-in

The gateway checks your GitHub account at sign-in. Begin at **Settings → Developer settings → OAuth Apps**, then choose **New OAuth App** or **Register a new application**. [Open GitHub OAuth Apps](https://github.com/settings/developers)

| GitHub field | What to enter |
| --- | --- |
| Application name | A name you will recognize, such as `Windows Display Check`. |
| Homepage URL | Your ngrok HTTPS address. A sample is `https://your-assigned-name.ngrok-free.app`. |
| Authorization callback URL | The same address plus `/auth/callback`. The app can copy it with **复制 OAuth 回调** (Copy OAuth callback). |
| Application description | Leave blank or enter a short description. |
| Enable Device Flow | Leave unchecked. |

Use your actual ngrok address in both URL fields. [GitHub's OAuth App instructions](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/creating-an-oauth-app)

After registering, copy **Client ID** from the app details. Select **Generate a new client secret** and fill in **GitHub Client ID** and **GitHub Client Secret** in Windows MCP. Enter the GitHub username from the end of your profile URL and click **查询数字 ID** (Look up numeric ID). If lookup fails, replace `YOUR-USERNAME` in this PowerShell command and paste the returned number into **GitHub 数字用户 ID** (GitHub numeric user ID).

```powershell
(Invoke-RestMethod 'https://api.github.com/users/YOUR-USERNAME').id
```

Sign in to Gemini with the Google account that will use the app. Authorize the gateway with the configured GitHub account. These accounts can use different email addresses. In the desktop app, Windows encrypts the GitHub Client Secret and ngrok Authtoken for the current Windows user when you save.

## 3. Start the gateway

In the desktop app, choose **仅显示器查询** (Display check only) in **连接配置** (Connection settings) for the first run. Click **保存配置** (Save). In **概览** (Overview), click **启动网关** (Start gateway). Wait for **HTTPS 已上线** (HTTPS online), then click **复制 MCP 地址** (Copy MCP URL).

| Mode | URL suffix | What Gemini can do |
| --- | --- | --- |
| Display check only | `/mcp` | Report monitor count, resolutions, and the primary display. |
| Full desktop | `/mcp/desktop` | Operate Windows apps, take screenshots, send input, and work with files your Windows user can access. |

The gateway runs one mode at a time. Save changes and restart it after you edit the domain, port, or mode. If you change the domain, update the GitHub callback too. Add the two URLs as separate custom apps if you want to switch between modes later.

### Start it from PowerShell

Open PowerShell in the extracted desktop or command-line folder. Replace the four values below. The command asks for the two secrets interactively and hides what you type. For a source checkout, use `.\.venv\Scripts\python.exe` in place of `.\runtime\python.exe`.

```powershell
$origin = 'https://your-assigned-name.ngrok-free.app'
$clientId = 'YOUR-CLIENT-ID'
$userId = 'YOUR-NUMERIC-USER-ID'
$ngrokExe = 'C:\Tools\ngrok.exe'

.\runtime\python.exe .\start_gemini.py --profile display --origin $origin --github-client-id $clientId --github-user-id $userId --ngrok $ngrokExe
```

When ngrok and the gateway start, use your domain plus `/mcp` in Gemini. To use full desktop mode, press `Ctrl+C` and start again with `--profile desktop`, then use `/mcp/desktop`.

## 4. Connect in Gemini and test

1. Select **打开连接器** (Open connectors) in the app's **Gemini 接入** (Gemini setup) tab, or open Gemini's **Connected Apps** in your browser. Check the Google account shown at the top right. [Open Connected Apps](https://gemini.google.com/customize/connectors)
2. Under **Custom apps**, use the add option, paste the full MCP URL from step 3, and choose **Next**.
3. Follow the connection and consent prompts. If ngrok shows a **Visit Site** page, check that it displays your assigned domain before continuing. Sign in to GitHub with the configured account, authorize, then save the app in Gemini.
4. Open Gemini and switch to **Task** if available and desired. Type `@` and select the app you just saved. [Google's setup and tool selection instructions](https://support.google.com/gemini/answer/17209137?hl=en)

   > Use `get_display_inventory` to tell me how many monitors Windows sees and their resolutions.

5. Check that the reply includes actual display data. For a file test, switch the gateway to full desktop mode and add its URL. Create an empty test folder. Ask Gemini to call `access_file_system` to create `hello-mcp.txt` in that exact folder, write a greeting with `overwrite=false`, and read it back. If Gemini asks for approval, check the path before confirming. Open the file in File Explorer to verify it.

Keep the PC and gateway running while Gemini uses the tools, and leave Windows unlocked for UI work. When you're done, click **停止** (Stop) to close the gateway or disconnect the app in Gemini. [Google's disconnect and remove instructions](https://support.google.com/gemini/answer/17209137?hl=en)

## Common connection problems

| What you see | What to check |
| --- | --- |
| The Custom apps section is missing | Check the account requirements above. Add the app from Gemini on the web, or use local Gemini CLI. |
| The gateway does not start | Open **运行日志** (Logs). Check the executable path, credentials, and assigned domain. If the port is busy, set a free port in **连接配置** (Connection settings) and retry. |
| GitHub rejects authorization | Check the numeric user ID against the GitHub account signed in to the browser. Verify the callback ends in `/auth/callback`. |
| Gemini only sees the monitor tool | Start in full desktop mode and add the URL ending in `/mcp/desktop`. Select the matching app with `@` in a fresh chat or task. |
| The app stops working after a gateway restart | The running gateway keeps OAuth sessions in memory. If authorization expires after a restart, disconnect and reconnect in **Connected Apps**. |
