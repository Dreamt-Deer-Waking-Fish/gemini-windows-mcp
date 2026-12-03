"""Prompt for credentials and run the selected Gemini gateway and HTTPS tunnel."""

import argparse
from getpass import getpass
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener


HERE = Path(__file__).resolve().parent


def wait_for_gateway(process: subprocess.Popen, origin: str, port: int, path: str = "/mcp") -> None:
    opener = build_opener(ProxyHandler({}))
    endpoint = f"http://127.0.0.1:{port}/.well-known/oauth-protected-resource{path}"
    for _ in range(50):
        if process.poll() is not None:
            raise RuntimeError("The local gateway stopped before it started listening.")
        try:
            with opener.open(endpoint, timeout=0.5) as response:
                metadata = json.load(response)
        except (URLError, TimeoutError):
            time.sleep(0.2)
            continue
        if metadata.get("resource") != f"{origin}{path}":
            raise RuntimeError("The listening service does not match the configured gateway.")
        return
    raise RuntimeError("The local gateway did not become ready.")


def stop(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True, help="Public HTTPS origin without /mcp")
    parser.add_argument("--github-client-id", required=True)
    parser.add_argument("--github-user-id", required=True)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--profile", choices=("display", "desktop"), default="display")
    parser.add_argument("--ngrok", type=Path, default=HERE / ".runtime" / "ngrok" / "ngrok.exe")
    args = parser.parse_args()
    if not args.ngrok.is_file():
        parser.error("The ngrok executable was not found. Pass its path with --ngrok.")

    github_secret = os.environ.pop("GEMINI_MCP_GITHUB_CLIENT_SECRET", "").strip()
    ngrok_token = os.environ.pop("NGROK_AUTHTOKEN", "").strip()
    if (not github_secret or not ngrok_token) and not sys.stdin.isatty():
        parser.error("Run this command in an interactive PowerShell window to enter credentials.")
    github_secret = github_secret or getpass("GitHub OAuth Client Secret: ").strip()
    ngrok_token = ngrok_token or getpass("ngrok Authtoken: ").strip()
    if not github_secret or not ngrok_token:
        parser.error("Both credentials are required.")

    origin = args.origin.rstrip("/")
    path = "/mcp/desktop" if args.profile == "desktop" else "/mcp"
    gateway_env = os.environ.copy()
    tunnel_env = os.environ.copy()
    gateway_env.update({
        "GEMINI_MCP_PUBLIC_ORIGIN": origin,
        "GEMINI_MCP_GITHUB_CLIENT_ID": args.github_client_id,
        "GEMINI_MCP_GITHUB_USER_ID": args.github_user_id,
        "GEMINI_MCP_GITHUB_CLIENT_SECRET": github_secret,
    })
    tunnel_env["NGROK_AUTHTOKEN"] = ngrok_token

    print(f"Starting the authenticated {args.profile} endpoint at {origin}{path}. Press Ctrl+C to stop.",
          flush=True)
    workers = []
    try:
        gateway = subprocess.Popen(
            [sys.executable, str(HERE / "serve_gemini.py"), "--port", str(args.port),
             "--profile", args.profile],
            env=gateway_env,
        )
        workers.append(gateway)
        wait_for_gateway(gateway, origin, args.port, path)
        tunnel = subprocess.Popen(
            [str(args.ngrok.resolve()), "http", f"http://127.0.0.1:{args.port}",
             "--url", origin, "--inspect=false", "--log", "stdout"],
            env=tunnel_env,
        )
        workers.append(tunnel)
        while all(worker.poll() is None for worker in workers):
            time.sleep(0.5)
        print("A process stopped. Review its output above before restarting.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        for worker in reversed(workers):
            stop(worker)


if __name__ == "__main__":
    sys.exit(main())
