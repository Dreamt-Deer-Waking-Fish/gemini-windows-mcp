"""Manage hidden gateway and tunnel processes for the Windows launcher."""

import os
from pathlib import Path
from queue import SimpleQueue
import re
import socket
import subprocess
import sys
from threading import Event, Thread
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

import win32api
import win32con
import win32job

from desktop_settings import PROFILE_PATHS, PROJECT, Secrets, Settings
from start_gemini import stop, wait_for_gateway


def console_python() -> Path:
    return Path(sys.executable).with_name("python.exe")


def redact_log(line: str, secrets: Secrets) -> str:
    for value in (secrets.github, secrets.ngrok):
        if value:
            line = line.replace(value, "[hidden]")
    line = re.sub(r"(?i)(bearer\s+)\S+", r"\1[hidden]", line)
    line = re.sub(r"\?[^\s\"']+", "?[hidden]", line)
    return line.strip()[:600]


class ServiceSession:
    """Own the child processes for one interactive Windows session."""

    def __init__(self, events: SimpleQueue):
        self.events = events
        self.cancel = Event()
        self.thread: Thread | None = None

    @property
    def running(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def start(self, settings: Settings, secrets: Secrets) -> None:
        self.cancel.clear()
        self.thread = Thread(target=self.run, args=(settings, secrets), daemon=True)
        self.thread.start()

    def run(self, settings: Settings, secrets: Secrets) -> None:
        children: list[subprocess.Popen] = []
        job = None

        def spawn(args: list[str], env: dict[str, str], label: str) -> subprocess.Popen:
            process = subprocess.Popen(args, cwd=PROJECT, env=env, creationflags=subprocess.CREATE_NO_WINDOW,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            children.append(process)
            try:
                handle = win32api.OpenProcess(win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE,
                                              False, process.pid)
                try:
                    win32job.AssignProcessToJobObject(job, handle)
                finally:
                    handle.Close()
            except Exception:
                self.events.put(("log", "使用兼容模式管理后台进程。"))

            def capture() -> None:
                with process.stdout as stream:
                    for line in stream:
                        clean = redact_log(line, secrets)
                        if clean:
                            self.events.put(("log", f"{label}  {clean}"))

            Thread(target=capture, daemon=True).start()
            return process

        try:
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", settings.port)) == 0:
                    raise RuntimeError("端口已被占用。请停止旧网关，或在连接配置中更换端口。")
            job = win32job.CreateJobObject(None, f"Local\\WindowsMcpLauncher-{uuid4().hex}")
            limits = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
            limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, limits)
            env = os.environ.copy()
            env.pop("GEMINI_MCP_GITHUB_CLIENT_SECRET", None)
            env.pop("NGROK_AUTHTOKEN", None)
            gateway_env = env | {
                "GEMINI_MCP_PUBLIC_ORIGIN": settings.origin, "GEMINI_MCP_GITHUB_CLIENT_ID": settings.github_client_id,
                "GEMINI_MCP_GITHUB_USER_ID": settings.github_user_id, "GEMINI_MCP_GITHUB_CLIENT_SECRET": secrets.github,
                "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1",
            }
            self.events.put(("status", "正在启动本机网关…"))
            gateway = spawn([str(console_python()), str(PROJECT / "serve_gemini.py"),
                             "--port", str(settings.port), "--profile", settings.profile], gateway_env, "网关")
            wait_for_gateway(gateway, settings.origin, settings.port, PROFILE_PATHS[settings.profile])
            if self.cancel.is_set():
                return
            self.events.put(("status", "本机网关已就绪，正在连接 HTTPS…"))
            tunnel = spawn([str(Path(settings.ngrok).resolve()), "http", f"http://127.0.0.1:{settings.port}",
                            "--url", settings.origin, "--inspect=false", "--log", "stdout"],
                           env | {"NGROK_AUTHTOKEN": secrets.ngrok}, "隧道")
            for _ in range(16):
                if self.cancel.is_set():
                    return
                if tunnel.poll() is not None:
                    raise RuntimeError("ngrok 启动失败。请查看「运行日志」。")
                if public_endpoint_ready(settings.endpoint):
                    self.events.put(("online", "HTTPS 已上线 · OAuth 验证已启用"))
                    break
                self.cancel.wait(0.6)
            else:
                raise RuntimeError("未验证到公开 HTTPS 入口。请查看日志和 ngrok 域名。")
            while not self.cancel.wait(0.5):
                if gateway.poll() is not None or tunnel.poll() is not None:
                    raise RuntimeError("后台进程已退出。请查看「运行日志」。")
        except Exception as exc:
            if not self.cancel.is_set():
                self.events.put(("error", redact_log(str(exc), secrets)))
        finally:
            for child in reversed(children):
                if child.poll() is None:
                    # A Windows venv redirector may have started its real Python
                    # child before assignment to the job. Stop its tree first.
                    try:
                        subprocess.run(["taskkill.exe", "/PID", str(child.pid), "/T", "/F"],
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, timeout=4,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
                    except (OSError, subprocess.SubprocessError):
                        pass
            if job is not None:
                job.Close()
            for child in reversed(children):
                stop(child)
            self.events.put(("stopped", "已停止"))


def public_endpoint_ready(url: str) -> bool:
    probe = Request(url, data=b"{}", headers={"Content-Type": "application/json",
                                               "Accept": "application/json, text/event-stream",
                                               "User-Agent": "Windows-MCP-Launcher/1"})
    try:
        with build_opener(ProxyHandler({})).open(probe, timeout=2):
            return False
    except HTTPError as error:
        return error.code == 401 and "oauth-protected-resource" in error.headers.get("WWW-Authenticate", "")
    except (URLError, TimeoutError):
        return False
