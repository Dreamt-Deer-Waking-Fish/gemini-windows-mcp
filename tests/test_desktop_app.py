"""Windows desktop launcher tests using fixture credentials and a fake tunnel."""

import os
from queue import SimpleQueue
import socket
import subprocess
import sys

from desktop_service import ServiceSession, redact_log
from desktop_settings import Secrets, Settings, load_secrets, load_settings, save_secrets, save_settings
from windows_mcp.infrastructure.config import load_config


def test_desktop_settings_and_credentials_are_kept_separate(tmp_path):
    config = tmp_path / "desktop-app.toml"
    encrypted = tmp_path / "desktop-app.dpapi"
    absent = tmp_path / "legacy.clixml"
    settings = Settings(origin="https://connector.example.test", github_client_id="fixture-client",
                        github_user_id="42", control_policy="strict", idle_seconds=2.5)
    secrets = Secrets("fixture-github-secret", "fixture-ngrok-token")

    save_settings(settings, config)
    save_secrets(secrets, encrypted)

    assert load_settings(config) == settings
    assert load_config(config).control.policy == "strict"
    assert load_secrets(encrypted, absent) == secrets
    assert secrets.github.encode() not in config.read_bytes() + encrypted.read_bytes()
    assert secrets.ngrok.encode() not in config.read_bytes() + encrypted.read_bytes()
    assert redact_log(f"/authorize?code=fixture Bearer value {secrets.github}", secrets) == (
        "/authorize?[hidden] Bearer [hidden] [hidden]"
    )


def test_hidden_service_starts_and_stops_local_gateway(monkeypatch):
    gateway_processes = []
    environments = []
    create_process = subprocess.Popen

    def tracked_process(args, **kwargs):
        if args[0] == "taskkill.exe":
            return create_process(args, **kwargs)
        assert kwargs["creationflags"] == subprocess.CREATE_NO_WINDOW
        environments.append(kwargs["env"])
        if args[1] == "http":
            args = [sys.executable, "-c", "import time; time.sleep(30)"]
        process = create_process(args, **kwargs)
        gateway_processes.append(process)
        return process

    monkeypatch.setenv("WINDOWS_MCP_WATCHDOG", "off")
    monkeypatch.setattr("desktop_service.public_endpoint_ready", lambda _url: True)
    monkeypatch.setattr("desktop_service.subprocess.Popen", tracked_process)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]

    settings = Settings(origin="https://connector.example.test", github_client_id="fixture-client",
                        github_user_id="42", ngrok=os.fspath(sys.executable), port=port, profile="display")
    secrets = Secrets("fixture-github-secret", "fixture-ngrok-token")
    events = SimpleQueue()
    service = ServiceSession(events)
    service.start(settings, secrets)
    try:
        while True:
            event, text = events.get(timeout=20)
            assert event not in ("error", "stopped"), text
            if event == "online":
                break
        assert environments[0]["GEMINI_MCP_GITHUB_CLIENT_SECRET"] == secrets.github
        assert "NGROK_AUTHTOKEN" not in environments[0]
        assert environments[1]["NGROK_AUTHTOKEN"] == secrets.ngrok
        assert "GEMINI_MCP_GITHUB_CLIENT_SECRET" not in environments[1]
    finally:
        service.cancel.set()
        service.thread.join(timeout=10)

    assert not service.running
    assert all(process.poll() is not None for process in gateway_processes)
    with socket.socket() as probe:
        assert probe.connect_ex(("127.0.0.1", port)) != 0
