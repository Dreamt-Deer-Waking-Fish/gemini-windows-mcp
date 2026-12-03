"""Local integration coverage for the Gemini HTTP gateway."""

from fastmcp.server.auth import AccessToken
from fastmcp.server.auth.providers.github import GitHubProvider
from fastmcp.server.auth.providers.jwt import StaticTokenVerifier
from starlette.testclient import TestClient

from serve_gemini import DESKTOP_NAMES, create_desktop_gateway, create_gateway, github_auth


def test_gemini_gateway_auth_and_real_windows_read():
    auth = StaticTokenVerifier({"test-token": {"client_id": "test-client", "scopes": []}})
    app = create_gateway(auth).http_app(path="/mcp", stateless_http=True, json_response=True)
    headers = {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"}
    with TestClient(app) as client:
        initialize = {
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                       "clientInfo": {"name": "gemini-compatibility-test", "version": "1"}},
        }
        assert client.post("/mcp", json=initialize, headers=headers).status_code == 401
        headers["Authorization"] = "Bearer test-token"
        response = client.post("/mcp", json=initialize, headers=headers)
        assert response.json()["result"]["protocolVersion"] == "2025-11-25"

        listing = client.post("/mcp", headers=headers, json={
            "jsonrpc": "2.0", "id": 2, "method": "tools/list",
        })
        assert [tool["name"] for tool in listing.json()["result"]["tools"]] == ["get_display_inventory"]
        call = client.post("/mcp", headers=headers, json={
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "get_display_inventory", "arguments": {}},
        })
        result = call.json()["result"]
        assert not result.get("isError"), result
        assert len(result["structuredContent"]["displays"]) == result["structuredContent"]["count"]


async def test_github_owner_boundary_and_oauth_discovery(monkeypatch):
    monkeypatch.setenv("GEMINI_MCP_PUBLIC_ORIGIN", "https://connector.example.test")
    monkeypatch.setenv("GEMINI_MCP_GITHUB_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GEMINI_MCP_GITHUB_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("GEMINI_MCP_GITHUB_USER_ID", "42")

    async def verified_token(_self, token):
        return AccessToken(token=token, client_id="test-client", scopes=[], subject=token)

    monkeypatch.setattr(GitHubProvider, "load_access_token", verified_token)
    auth = github_auth()
    assert await auth.load_access_token("42") is not None
    assert await auth.load_access_token("43") is None

    app = create_gateway(auth).http_app(path="/mcp", stateless_http=True, json_response=True)
    with TestClient(app, base_url="https://connector.example.test") as client:
        issuer = client.get("/.well-known/oauth-authorization-server").json()
        assert issuer["issuer"] == "https://connector.example.test/"
        assert "S256" in issuer["code_challenge_methods_supported"]
        assert issuer["registration_endpoint"].startswith("https://connector.example.test/")
        resource = client.get("/.well-known/oauth-protected-resource/mcp").json()
        assert resource["resource"] == "https://connector.example.test/mcp"


def test_desktop_profile_proxies_all_tools_and_windows_file_io(tmp_path):
    auth = StaticTokenVerifier({"test-token": {"client_id": "test-client", "scopes": []}})
    app = create_desktop_gateway(auth).http_app(
        path="/mcp/desktop", stateless_http=True, json_response=True,
    )
    path = tmp_path / "问候.txt"
    headers = {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"}
    with TestClient(app) as client:
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        assert client.post("/mcp/desktop", json=request, headers=headers).status_code == 401
        headers["Authorization"] = "Bearer test-token"
        response = client.post("/mcp/desktop", json=request, headers=headers)
        assert response.status_code == 200, response.text
        tools = {item["name"]: item for item in response.json()["result"]["tools"]}
        assert set(tools) == set(DESKTOP_NAMES.values())
        filesystem = tools["access_file_system"]
        assert filesystem["annotations"]["destructiveHint"]
        assert filesystem["annotations"]["openWorldHint"]
        assert {"mode", "path", "content"} <= filesystem["inputSchema"]["properties"].keys()

        def call(name, **arguments):
            return client.post("/mcp/desktop", headers=headers, json={
                "jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            }).json()["result"]

        written = call("access_file_system", mode="write", path=str(path), content="你好，Gemini。")
        assert not written.get("isError"), written
        assert path.read_text(encoding="utf-8") == "你好，Gemini。"
        read = call("access_file_system", mode="read", path=str(path))
        assert not read.get("isError"), read
        assert "你好，Gemini。" in read["content"][0]["text"]
        status = call("control_desktop")
        assert status["structuredContent"]["enabled"] is True

        captured = call("take_screenshot", region=[0, 0, 16, 16])
        assert not captured.get("isError"), captured
        assert any(item["type"] == "image" for item in captured["content"])
