# Security policy

## Report a vulnerability privately

Open the **Security** tab on this repository and choose **Report a vulnerability** if private reporting is available. Otherwise contact the repository owner privately through the channels on their GitHub profile. For a problem confined to the original Windows-MCP engine, see [upstream reporting instructions](https://github.com/CursorTouch/Windows-MCP/blob/main/SECURITY.md).

Include the affected release or commit, the package and client type, steps that reproduce the problem, and its impact. Use a local test machine and sample data. Keep access tokens, OAuth secrets, real file contents, and identifying screenshots out of the report.

## How Windows MCP runs

- The local MCP client starts a program on your PC using stdio. The optional Gemini web gateway is a separate process and uses an authenticated HTTPS tunnel while it runs.
- Gemini web mode checks the authenticated GitHub account against the configured numeric GitHub ID. The Gemini gateway offers a display-only mode and a full desktop mode. The desktop application stores the OAuth secret and ngrok token using Windows DPAPI for its current user.
- The full desktop tools use your Windows user's permissions. A client can receive file contents and screenshots. Desktop apps operated through the tools can make their own changes. Keep the gateway stopped when you are done, and use the display-only mode for the first browser test.

For setup, disconnecting, and local alternatives, see the [Gemini web guide](README.gemini.md).
