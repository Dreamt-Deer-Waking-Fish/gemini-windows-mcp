"""Local-only entry point used by MCP clients on this Windows session."""

import os
from pathlib import Path
import tomllib


LOCAL_TOOL_NAMES = (
    "App", "Click", "Clipboard", "ControlStatus", "DisplayInventory", "FileSystem", "Move",
    "MultiEdit", "MultiSelect", "Screenshot", "Scroll", "Shortcut", "Snapshot", "Type", "Wait",
    "WaitFor",
)


def local_config() -> Path:
    project = Path(__file__).resolve().parent
    app_config = project / ".runtime" / "desktop-app.toml"
    return app_config if app_config.is_file() else project / "local.toml"


def main() -> None:
    os.environ["ANONYMIZED_TELEMETRY"] = "false"
    os.environ["WINDOWS_MCP_LOCAL_PROFILE"] = "1"
    config = local_config()
    options = tomllib.loads(config.read_text(encoding="utf-8-sig"))
    os.environ.setdefault("WINDOWS_MCP_SCREENSHOT_BACKEND",
                          options.get("desktop", {}).get("screenshot_backend", "pillow"))

    from windows_mcp.__main__ import main as cli

    cli(["serve", "--transport", "stdio", "--config", str(config),
         "--tools", ",".join(LOCAL_TOOL_NAMES)])


if __name__ == "__main__":
    main()
