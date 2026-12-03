"""Serve a scoped, OAuth-protected MCP endpoint for Gemini on Windows."""

import argparse
from contextlib import asynccontextmanager
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from fastmcp import Client, FastMCP
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AccessToken, AuthProvider
from fastmcp.server.auth.providers.github import GitHubProvider
from fastmcp.server.middleware import Middleware, MiddlewareContext
from fastmcp.server.providers.proxy import ProxyProvider
from fastmcp.server.transforms import ToolTransform
from fastmcp.server.transforms.tool_transform import ToolTransformConfig
from key_value.aio.stores.memory import MemoryStore
from mcp.types import ToolAnnotations

from serve_local import LOCAL_TOOL_NAMES, local_config


HERE = Path(__file__).resolve().parent
PROFILE_PATHS = {"display": "/mcp", "desktop": "/mcp/desktop"}
DESKTOP_NAMES = dict(zip(LOCAL_TOOL_NAMES, (
    "manage_app", "click_pointer", "access_clipboard", "control_desktop", "get_display_inventory",
    "access_file_system", "move_pointer", "edit_controls", "select_controls", "take_screenshot",
    "scroll_window", "send_shortcut", "inspect_desktop", "type_text", "wait_seconds",
    "wait_for_desktop",
), strict=True))
GEMINI_CALLBACKS = [
    f"https://{host}/{prefix}/*"
    for host in (
        "oauth-redirect.googleusercontent.com",
        "oauth-redirect-sandbox.googleusercontent.com",
        "oauth-redirect-test.googleusercontent.com",
    )
    for prefix in ("r", "a")
]


class OwnerOnlyGitHub(GitHubProvider):
    """Reject tokens whose verified GitHub subject is not the configured owner."""

    def __init__(self, *, owner_id: str, **kwargs):
        if not owner_id.isascii() or not owner_id.isdecimal() or int(owner_id) < 1:
            raise ValueError("Set GEMINI_MCP_GITHUB_USER_ID to your numeric GitHub user ID.")
        super().__init__(**kwargs)
        self.owner_id = owner_id

    async def load_access_token(self, token: str) -> AccessToken | None:
        verified = await super().load_access_token(token)
        if verified is not None and verified.subject == self.owner_id:
            return verified
        return None


class DesktopAnnotations(Middleware):
    """Mark mutations so Gemini can ask for approval before executing them."""

    async def on_list_tools(self, context: MiddlewareContext, call_next):
        tools = await call_next(context)
        advertised = []
        for tool in tools:
            hints = tool.annotations or ToolAnnotations()
            if not hints.read_only_hint or tool.name in {"take_screenshot", "inspect_desktop"}:
                hints = hints.model_copy(update={
                    "read_only_hint": False, "open_world_hint": True, "destructive_hint": True,
                })
            advertised.append(tool.model_copy(update={"annotations": hints}))
        return advertised


def create_desktop_gateway(auth: AuthProvider) -> FastMCP:
    worker = Client(StdioTransport(
        command=sys.executable,
        args=[str(HERE / "serve_local.py")],
        cwd=str(HERE),
        env={"ANONYMIZED_TELEMETRY": "false"},
    ), timeout=90)

    @asynccontextmanager
    async def keep_desktop_session(_server):
        async with worker:
            yield

    return FastMCP(
        "Windows Desktop MCP",
        auth=auth,
        lifespan=keep_desktop_session,
        providers=[ProxyProvider(lambda: worker)],
        transforms=[ToolTransform({original: ToolTransformConfig(name=alias)
                                   for original, alias in DESKTOP_NAMES.items()})],
        middleware=[DesktopAnnotations()],
        instructions=(
            "Use these tools only for the account owner's requested desktop task. Confirm before "
            "overwriting existing files, making system changes, or submitting anything externally. "
            "Keep credentials and files containing secrets out of tool calls. Inspect the target window "
            "immediately before acting, and call control_desktop with release=true when finished. "
            "Keep one task active when operating the mouse or keyboard. For creating a new file, use "
            "access_file_system with mode=write and overwrite=false."
        ),
    )


def create_gateway(auth: AuthProvider) -> FastMCP:
    gateway = FastMCP("Windows Display Check", auth=auth)

    @gateway.tool(annotations=ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
    ))
    async def get_display_inventory() -> dict:
        """Report active Windows monitor count, resolution, and primary status."""
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "windows_mcp", "serve", "--config", str(local_config()),
                  "--tools", "DisplayInventory", "--no-control"],
            env={"ANONYMIZED_TELEMETRY": "false", "WINDOWS_MCP_WATCHDOG": "off"},
            cwd=str(HERE),
        )
        try:
            async with Client(transport, timeout=20) as worker:
                result = await worker.call_tool("DisplayInventory", {})
            displays = [
                {"resolution": item["resolution"], "primary": item["primary"]}
                for item in result.data
            ]
        except Exception as exc:
            raise ToolError("Unable to read display information from the Windows session.") from exc
        return {"count": len(displays), "displays": displays}

    return gateway


def github_auth() -> OwnerOnlyGitHub:
    required = ("GEMINI_MCP_PUBLIC_ORIGIN", "GEMINI_MCP_GITHUB_CLIENT_ID",
                "GEMINI_MCP_GITHUB_CLIENT_SECRET", "GEMINI_MCP_GITHUB_USER_ID")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise ValueError(f"Set the required environment variables: {', '.join(missing)}.")

    origin = os.environ[required[0]].rstrip("/")
    parsed = urlsplit(origin)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.path or parsed.query or parsed.fragment):
        raise ValueError("GEMINI_MCP_PUBLIC_ORIGIN must be an HTTPS origin without /mcp.")

    return OwnerOnlyGitHub(
        owner_id=os.environ[required[3]],
        client_id=os.environ[required[1]],
        client_secret=os.environ[required[2]],
        base_url=origin,
        required_scopes=[],
        allowed_client_redirect_uris=GEMINI_CALLBACKS,
        client_storage=MemoryStore(),
        fastmcp_access_token_expiry_seconds=3600,
        enable_cimd=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--profile", choices=PROFILE_PATHS, default="display")
    args = parser.parse_args()
    try:
        auth = github_auth()
    except ValueError as exc:
        parser.error(str(exc))
    host = urlsplit(str(auth.base_url)).hostname
    gateway = create_desktop_gateway(auth) if args.profile == "desktop" else create_gateway(auth)
    gateway.run(
        transport="streamable-http", host="127.0.0.1", port=args.port,
        path=PROFILE_PATHS[args.profile], stateless_http=True, json_response=True, show_banner=False,
        uvicorn_config={"access_log": False},
        allowed_hosts=[host, "127.0.0.1:*", "localhost:*"],
    )


if __name__ == "__main__":
    main()
