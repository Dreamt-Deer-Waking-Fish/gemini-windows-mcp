"""A Windows UI for configuring and running the MCP project without a terminal."""

import argparse
from dataclasses import fields
import json
import math
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import re
import shutil
import subprocess
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from urllib.request import Request, urlopen
import webbrowser
import winreg

from PIL import Image, ImageTk

from desktop_service import ServiceSession, console_python
from desktop_settings import APP_SECRETS, BROWSER_LABELS, LEGACY_SECRETS, PROJECT, Secrets, Settings
from desktop_settings import load_secrets, load_settings, save_secrets, save_settings


BACKGROUND = "#edf2f0"
SURFACE = "#ffffff"
INK = "#142724"
MUTED = "#506460"
ACCENT = "#136654"
ICON = PROJECT / "assets" / "windows-mcp.ico"
GEMINI_SETTINGS = "https://gemini.google.com/customize/connectors"
GEMINI_TASK = "https://gemini.google.com/app"
GEMINI_DEVELOPER = "https://gemini.google.com/devmode"
GEMINI_HELP = "https://support.google.com/gemini/answer/17209137?hl=en"
GEMINI_TEST = "请调用已连接的 Windows MCP 查询显示器，报告活动显示器数量、分辨率和主屏。"


def chrome_executable() -> Path | None:
    app_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (0, winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(root, app_path, 0, winreg.KEY_READ | view) as key:
                    value, _kind = winreg.QueryValueEx(key, "")
                registered = Path(os.path.expandvars(value.strip('"')))
                if registered.is_file():
                    return registered
            except (OSError, AttributeError):
                continue
    if executable := shutil.which("chrome.exe"):
        return Path(executable)
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if directory := os.environ.get(variable):
            candidate = Path(directory) / "Google" / "Chrome" / "Application" / "chrome.exe"
            if candidate.is_file():
                return candidate
    return None


class DesktopApp:
    def __init__(self, root: tk.Tk, settings: Settings):
        self.root = root
        self.settings = settings
        self.events = SimpleQueue()
        self.session = ServiceSession(self.events)
        self.running_endpoint = ""
        self.last_error = False
        self.closing = False
        self.vars = {field.name: tk.StringVar(value=str(getattr(settings, field.name)))
                     for field in fields(settings) if field.name != "control_enabled"}
        self.control_enabled = tk.BooleanVar(value=settings.control_enabled)
        self.github_secret = tk.StringVar()
        self.ngrok_token = tk.StringVar()
        self.status = tk.StringVar(value="网关已停止")
        self.notice = tk.StringVar()
        self.endpoint = tk.StringVar()
        self.credential_note = tk.StringVar()
        self.setup_window()
        self.refresh_summary()
        root.after(150, self.drain_events)

    def setup_window(self) -> None:
        root = self.root
        root.title("Windows MCP")
        root.geometry("880x700")
        root.minsize(790, 680)
        root.configure(background=BACKGROUND)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        if ICON.is_file():
            root.iconbitmap(default=str(ICON))
        root.protocol("WM_DELETE_WINDOW", self.close)

        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", font=("Microsoft YaHei UI", 10), foreground=INK, background=SURFACE)
        style.configure("TButton", padding=(10, 6))
        style.configure("Primary.TButton", background=ACCENT, foreground="white", bordercolor=ACCENT)
        style.map("Primary.TButton", background=[("active", "#0c5847"), ("disabled", "#c5d1ce")])
        style.map("Primary.TButton", foreground=[("disabled", MUTED)])
        style.configure("TEntry", padding=6, fieldbackground="#f8fbfa", bordercolor="#d4dfdc")
        style.configure("TCombobox", padding=5, fieldbackground="#f8fbfa")
        style.configure("TNotebook", background=BACKGROUND, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(20, 9), background=BACKGROUND, foreground=MUTED)
        style.map("TNotebook.Tab", background=[("selected", SURFACE)], foreground=[("selected", ACCENT)])

        header = tk.Frame(root, bg=BACKGROUND)
        header.grid(row=0, column=0, sticky="ew", padx=29, pady=(22, 16))
        if ICON.is_file():
            with Image.open(ICON) as icon:
                self.header_icon = ImageTk.PhotoImage(icon.resize((47, 47), Image.Resampling.LANCZOS))
            tk.Label(header, image=self.header_icon, bg=BACKGROUND, borderwidth=0).pack(side="left", padx=(0, 12))
        title = tk.Frame(header, bg=BACKGROUND)
        title.pack(side="left", fill="both", expand=True)
        tk.Label(title, text="Windows MCP", font=("Segoe UI", 24, "bold"), bg=BACKGROUND,
                 fg=INK, anchor="w").pack(fill="x")
        tk.Label(title, text="配置并运行这台电脑的 MCP 连接", bg=BACKGROUND,
                 fg=MUTED, anchor="w", font=("Microsoft YaHei UI", 10)).pack(fill="x", pady=(3, 0))

        self.tabs = ttk.Notebook(root)
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=28)
        self.home = self.make_tab("概览")
        self.connection = self.make_tab("连接配置")
        self.gemini = self.make_tab("Gemini 接入")
        self.control = self.make_tab("本机控制")
        logs = self.make_tab("运行日志")
        self.build_home()
        self.build_connection()
        self.build_gemini()
        self.build_control()
        self.log_text = tk.Text(logs, wrap="word", state="disabled", bg="#f5f8f7", fg=INK,
                                relief="flat", font=("Consolas", 10), padx=10, pady=10)
        scroll = ttk.Scrollbar(logs, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log_text.pack(fill="both", expand=True)

        footer = tk.Frame(root, bg=BACKGROUND)
        footer.grid(row=2, column=0, sticky="ew", padx=29, pady=15)
        ttk.Button(footer, text="保存配置", command=self.save, style="Primary.TButton").pack(side="right")
        tk.Label(footer, textvariable=self.notice, bg=BACKGROUND, fg=MUTED, anchor="w",
                 wraplength=580, justify="left").pack(side="left", fill="x", expand=True)

    def make_tab(self, label: str) -> ttk.Frame:
        tab = ttk.Frame(self.tabs, padding=(20, 16))
        self.tabs.add(tab, text=label)
        return tab

    def build_home(self) -> None:
        status_card = tk.Frame(self.home, bg="#e7f2ee", padx=18, pady=14)
        status_card.pack(fill="x", pady=(0, 16))
        tk.Label(status_card, textvariable=self.status, anchor="w", bg="#e7f2ee", fg=ACCENT,
                 font=("Microsoft YaHei UI", 16, "bold")).pack(fill="x")
        tk.Label(status_card, textvariable=self.endpoint, anchor="w", bg="#e7f2ee", fg=INK,
                 font=("Segoe UI", 10)).pack(fill="x", pady=(5, 10))
        actions = tk.Frame(status_card, bg="#e7f2ee")
        actions.pack(fill="x")
        self.start_button = ttk.Button(actions, text="启动网关", command=self.start, style="Primary.TButton")
        self.start_button.pack(side="left")
        self.stop_button = ttk.Button(actions, text="停止", command=self.stop, state="disabled")
        self.stop_button.pack(side="left", padx=6)
        ttk.Button(actions, text="复制 MCP 地址", command=lambda: self.copy(self.endpoint.get())).pack(side="right")
        ttk.Button(actions, text="Gemini 接入指引", command=lambda: self.tabs.select(self.gemini)).pack(side="right", padx=6)

        steps = (
            ("获取 ngrok 域名与 Authtoken", "在 ngrok 控制台找到免费域名和 Authtoken。", "打开 ngrok", "https://dashboard.ngrok.com/domains"),
            ("配置 GitHub OAuth", "创建 OAuth 应用，使用「连接配置」里的回调地址，并保存两项密钥。", "打开 GitHub", "https://github.com/settings/developers"),
            ("在 Gemini 添加连接器", "启动网关后，将上方地址添加为自定义应用，再到 Task 中使用。", "", ""),
        )
        for title, text, action, url in steps:
            row = ttk.Frame(self.home, padding=(0, 8))
            row.pack(fill="x")
            if action:
                ttk.Button(row, text=action, command=lambda url=url: self.open_link(url)).pack(side="right")
            ttk.Label(row, text=title, font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w")
            ttk.Label(row, text=text, foreground=MUTED).pack(anchor="w", pady=(3, 0))

    def add_field(self, frame, row, label, name, *, choices=(), action=None, secret=None) -> None:
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", padx=(0, 13), pady=4)
        variable = self.vars[name] if secret is None else secret
        widget = (ttk.Combobox(frame, textvariable=variable, values=choices, state="readonly") if choices
                  else ttk.Entry(frame, textvariable=variable, show="•" if secret is not None else ""))
        widget.grid(row=row, column=1, sticky="ew", pady=4)
        if action:
            ttk.Button(frame, text=action[0], command=action[1]).grid(row=row, column=2, padx=(8, 0), sticky="ew")

    def build_connection(self) -> None:
        frame = self.connection
        frame.columnconfigure(1, weight=1)
        self.add_field(frame, 0, "HTTPS 域名", "origin", action=("获取域名", lambda: self.open_link("https://dashboard.ngrok.com/domains")))
        self.add_field(frame, 1, "GitHub Client ID", "github_client_id", action=("打开 OAuth 应用", lambda: self.open_link("https://github.com/settings/developers")))
        self.add_field(frame, 2, "GitHub 用户名", "github_login", action=("查询数字 ID", self.lookup_user))
        self.add_field(frame, 3, "GitHub 数字用户 ID", "github_user_id", action=("复制 OAuth 回调", self.copy_callback))
        self.add_field(frame, 4, "GitHub Client Secret", "", secret=self.github_secret)
        self.add_field(frame, 5, "ngrok Authtoken", "", secret=self.ngrok_token,
                       action=("获取 Authtoken", lambda: self.open_link("https://dashboard.ngrok.com/get-started/your-authtoken")))
        self.add_field(frame, 6, "ngrok 程序路径", "ngrok", action=("选择文件…", self.select_ngrok))
        self.add_field(frame, 7, "本机网关端口", "port", action=("下载 ngrok", lambda: self.open_link("https://ngrok.com/download/windows")))
        self.add_field(frame, 8, "开放模式", "profile", choices=("完整桌面", "仅显示器查询"))
        self.vars["profile"].set("完整桌面" if self.settings.profile == "desktop" else "仅显示器查询")
        ttk.Label(frame, textvariable=self.credential_note, foreground=MUTED).grid(
            row=9, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Label(frame, text="端口、模式或密钥变更后，停止并重新启动网关。", foreground=MUTED).grid(
            row=10, column=0, columnspan=3, sticky="w", pady=(4, 0))

    def build_control(self) -> None:
        frame = self.control
        frame.columnconfigure(1, weight=1)
        self.add_field(frame, 0, "工具提示语言", "language", choices=("zh-CN", "en", "auto", "zh-TW", "ja", "ko", "es", "fr", "de", "pt", "ru"))
        self.add_field(frame, 1, "截图后端", "screenshot_backend", choices=("pillow", "auto", "dxcam", "mss"))
        ttk.Checkbutton(frame, text="启用桌面接管保护", variable=self.control_enabled).grid(
            row=2, column=1, sticky="w", pady=8)
        self.add_field(frame, 3, "接管策略", "control_policy", choices=("relaxed", "balanced", "strict"))
        self.add_field(frame, 4, "空闲等待（秒）", "idle_seconds")
        self.add_field(frame, 5, "授权倒计时（秒）", "consent_seconds")
        self.add_field(frame, 6, "鼠标接管阈值", "takeover_units")
        ttk.Label(frame, text="保存后重启相关 MCP 会话。Codex 和 Gemini CLI 可直接启动本机工具。",
                  foreground=MUTED).grid(row=7, column=0, columnspan=3, sticky="w", pady=(15, 10))
        links = ttk.Frame(frame)
        links.grid(row=8, column=0, columnspan=3, sticky="w")
        ttk.Button(links, text="注册到 Codex", command=lambda: self.register_cli("codex")).pack(side="left")
        ttk.Button(links, text="注册到 Gemini CLI", command=lambda: self.register_cli("gemini")).pack(side="left", padx=8)

    def build_gemini(self) -> None:
        frame = self.gemini
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)
        ttk.Label(frame, text="Gemini 网页连接", font=("Microsoft YaHei UI", 14, "bold")).grid(row=0, sticky="w")
        ttk.Label(frame, textvariable=self.endpoint, foreground=ACCENT).grid(row=1, sticky="w", pady=(4, 8))
        actions = ttk.Frame(frame)
        actions.grid(row=2, sticky="ew", pady=(0, 10))
        ttk.Button(actions, text="复制 MCP 地址", command=lambda: self.copy(self.endpoint.get()),
                   style="Primary.TButton").pack(side="left")
        for label, url in (("打开连接器", GEMINI_SETTINGS), ("开发者模式", GEMINI_DEVELOPER),
                           ("打开 Gemini Task", GEMINI_TASK), ("官方帮助", GEMINI_HELP)):
            ttk.Button(actions, text=label, command=lambda url=url: self.open_link(url)).pack(side="left", padx=(7, 0))

        body = ttk.Frame(frame)
        body.grid(row=3, sticky="nsew")
        guide = tk.Text(body, wrap="word", bg="#f5f8f7", fg=INK, relief="flat",
                        font=("Microsoft YaHei UI", 10), padx=13, pady=9)
        side = ttk.Scrollbar(body, command=guide.yview)
        side.pack(side="right", fill="y")
        guide.configure(yscrollcommand=side.set)
        guide.pack(fill="both", expand=True)
        guide.tag_configure("heading", font=("Microsoft YaHei UI", 10, "bold"), spacing1=5)
        guide.tag_configure("text", spacing3=5)
        steps = (
            ("首次配置网关", "在「连接配置」打开 ngrok 的 Domains 和 Authtoken 页面并填入对应值。到 GitHub OAuth Apps 创建应用，Homepage URL 填 HTTPS 域名，Redirect URI 粘贴「复制 OAuth 回调」得到的地址。填入 Client ID 和 Client Secret，查询 GitHub 数字用户 ID，点击「保存配置」。已有加密密钥可以留空。"),
            ("启动并复制正确的地址", "从「概览」启动网关，等到显示 HTTPS 已上线。完整桌面地址以 /mcp/desktop 结尾，显示器地址以 /mcp 结尾。"),
            ("在指定 Gemini 账号添加连接器", "点「打开连接器」，确认网页右上角是你要使用的 Google 账号。点 Create custom app，粘贴地址，点 Next。若找不到入口，可从「开发者模式」检查该账号是否有此功能。"),
            ("完成 OAuth 授权", "按网页提示确认 Connect 和 Agree and continue。若出现 ngrok 提示页，确认域名确实是上方显示的域名后，由你点击 Visit Site。继续用配置中的 GitHub 账号登录并授权。回到 Gemini，核对工具列表并保存应用。"),
            ("从 Task 测试一次", "点「打开 Gemini Task」，切换到 Task，输入 @ 选中刚保存的应用，粘贴下方只读测试提示。若 Gemini 请求允许操作，核对工具和参数后选 Allow once。"),
            ("排查连接问题", "保持本程序和网关运行。出现连接或授权过期提示时，检查日志、URL 后缀及当前账号，再从网页重新授权。截图和键鼠操作还需要 Windows 桌面保持解锁。"),
        )
        for title, details in steps:
            guide.insert("end", title + "\n", "heading")
            guide.insert("end", details + "\n", "text")
        guide.configure(state="disabled")
        footer = ttk.Frame(frame)
        footer.grid(row=4, sticky="ew", pady=(8, 0))
        copy_test = ttk.Button(footer, text="复制只读测试提示",
                               command=lambda: self.copy_text(GEMINI_TEST, "已复制测试提示。"))
        copy_test.pack(side="left")
        self.vars["browser"].set(BROWSER_LABELS[self.settings.browser])
        ttk.Combobox(footer, textvariable=self.vars["browser"], values=list(BROWSER_LABELS.values()),
                     width=14, state="readonly").pack(side="right")
        ttk.Label(footer, text="跳转浏览器", foreground=MUTED).pack(side="right", padx=8)

    def refresh_summary(self) -> None:
        self.endpoint.set(self.running_endpoint or self.settings.endpoint or "请先在「连接配置」中填写 HTTPS 域名")
        saved = APP_SECRETS.is_file() or LEGACY_SECRETS.is_file()
        self.credential_note.set("已有加密密钥。留空保留原值，输入可替换对应密钥。" if saved
                                 else "密钥仅在此设备上加密保存。首次配置请填入两项。")

    def get_settings(self) -> Settings:
        values = {name: variable.get().strip() for name, variable in self.vars.items()}
        try:
            for key in ("port", "consent_seconds", "takeover_units"):
                values[key] = int(values[key])
            values["idle_seconds"] = float(values["idle_seconds"])
        except ValueError as exc:
            raise ValueError("请在端口、等待时间和鼠标阈值中输入有效数字。") from exc
        if not 1 <= values["port"] <= 65535 or not 0 <= values["consent_seconds"] <= 60:
            raise ValueError("端口范围为 1–65535，授权倒计时范围为 0–60 秒。")
        if values["takeover_units"] < 1 or not math.isfinite(values["idle_seconds"]) or values["idle_seconds"] <= 0:
            raise ValueError("空闲等待时间和鼠标接管阈值必须大于零。")
        values["origin"] = values["origin"].rstrip("/")
        values["profile"] = "desktop" if values["profile"] == "完整桌面" else "display"
        values["browser"] = next(key for key, label in BROWSER_LABELS.items() if label == values["browser"])
        return Settings(**values, control_enabled=self.control_enabled.get())

    def save(self) -> bool:
        try:
            settings = self.get_settings()
            github, ngrok = self.github_secret.get().strip(), self.ngrok_token.get().strip()
            if github or ngrok:
                if not github or not ngrok:
                    if not APP_SECRETS.is_file() and not LEGACY_SECRETS.is_file():
                        raise ValueError("首次配置请填入两项密钥。")
                    old = load_secrets()
                    github, ngrok = github or old.github, ngrok or old.ngrok
                save_secrets(Secrets(github, ngrok))
                self.github_secret.set("")
                self.ngrok_token.set("")
            save_settings(settings)
        except Exception as exc:
            self.notice.set(str(exc) if isinstance(exc, ValueError) else "配置保存失败，请检查项目目录写入权限。")
            return False
        self.settings = settings
        self.refresh_summary()
        self.notice.set("配置已保存。重启网关后生效。" if self.session.running else "配置已保存。")
        return True

    def select_ngrok(self) -> None:
        path = filedialog.askopenfilename(parent=self.root, title="选择 ngrok.exe", filetypes=[("程序", "*.exe")])
        if path:
            self.vars["ngrok"].set(path)

    def copy(self, value: str) -> None:
        if value.startswith("https://"):
            self.copy_text(value, "已复制地址。")
        else:
            self.notice.set("请先填写 HTTPS 域名。")

    def copy_text(self, value: str, status: str) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.notice.set(status)

    def copy_callback(self) -> None:
        self.copy(self.vars["origin"].get().strip().rstrip("/") + "/auth/callback")

    def open_link(self, url: str) -> None:
        browser = self.vars["browser"].get()
        try:
            if browser == BROWSER_LABELS["chrome"]:
                if chrome := chrome_executable():
                    subprocess.Popen([str(chrome), url], creationflags=subprocess.CREATE_NO_WINDOW)
                    return
                self.notice.set("未找到 Chrome，已改用系统默认浏览器。")
            elif browser == BROWSER_LABELS["edge"]:
                os.startfile(f"microsoft-edge:{url}")
                return
        except OSError:
            self.notice.set(f"{browser} 无法启动，已改用系统默认浏览器。")
        if not webbrowser.open(url):
            self.notice.set("浏览器未能打开。请检查浏览器安装或默认浏览器设置。")

    def lookup_user(self) -> None:
        name = self.vars["github_login"].get().strip()
        if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", name):
            self.notice.set("请填写 GitHub 用户名，例如账号主页地址最后一段。")
            return
        self.notice.set("正在查询 GitHub 账号…")

        def lookup() -> None:
            try:
                request = Request(f"https://api.github.com/users/{name}", headers={"User-Agent": "Windows-MCP"})
                with urlopen(request, timeout=8) as response:
                    result = json.load(response)
                self.events.put(("github_id", str(int(result["id"]))))
            except Exception:
                self.events.put(("notice", "查询失败。请核对用户名和网络，也可手动填入数字 ID。"))

        Thread(target=lookup, daemon=True).start()

    def register_cli(self, client: str) -> None:
        executable = shutil.which(f"{client}.exe") or shutil.which(f"{client}.cmd")
        if not executable:
            self.notice.set(f"未在 PATH 中找到 {client}，请先安装对应客户端。")
            return
        if not messagebox.askyesno("确认注册", f"将 Windows MCP 添加到 {client} 的用户配置？", parent=self.root):
            return
        server = [str(console_python()), str(PROJECT / "serve_local.py")]
        options = ["windows-mcp-app", "--"] if client == "codex" else ["--scope", "user", "windows-mcp-app"]

        def register() -> None:
            try:
                result = subprocess.run([executable, "mcp", "add", *options, *server], cwd=PROJECT,
                                        stdin=subprocess.DEVNULL, capture_output=True, timeout=25,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
                success = result.returncode == 0
            except (subprocess.SubprocessError, OSError):
                success = False
            self.events.put(("notice", f"已注册到 {client}。重新打开客户端即可使用。" if success
                             else f"注册 {client} 失败。请检查安装、权限及同名配置。"))

        Thread(target=register, daemon=True).start()

    def start(self) -> None:
        if self.session.running or not self.save():
            return
        if error := self.settings.error():
            self.tabs.select(self.connection)
            self.notice.set(error)
            return
        try:
            secrets = load_secrets()
        except Exception:
            self.tabs.select(self.connection)
            self.notice.set("请先填入并保存 GitHub Client Secret 和 ngrok Authtoken。")
            return
        self.last_error = False
        self.running_endpoint = self.settings.endpoint
        self.refresh_summary()
        self.status.set("正在启动网关…")
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.session.start(self.settings, secrets)

    def stop(self) -> None:
        self.session.cancel.set()
        self.status.set("正在停止…")
        self.stop_button.configure(state="disabled")

    def close(self) -> None:
        if self.session.running:
            self.closing = True
            self.stop()
        else:
            self.root.destroy()

    def drain_events(self) -> None:
        try:
            for _ in range(70):
                kind, value = self.events.get_nowait()
                if kind in ("status", "online"):
                    self.status.set(value)
                    if kind == "online":
                        self.notice.set("可复制 MCP 地址，前往 Gemini 添加连接器。")
                elif kind == "github_id":
                    self.vars["github_user_id"].set(value)
                    self.notice.set("已填入 GitHub 数字用户 ID。")
                elif kind in ("notice", "error"):
                    if kind == "error":
                        self.last_error = True
                        self.status.set("未能启动网关")
                    self.notice.set(value)
                elif kind == "stopped":
                    self.running_endpoint = ""
                    self.refresh_summary()
                    if self.closing:
                        self.root.destroy()
                        return
                    if not self.last_error:
                        self.status.set("网关已停止")
                    self.start_button.configure(state="normal")
                    self.stop_button.configure(state="disabled")
                elif kind == "log":
                    self.log_text.configure(state="normal")
                    self.log_text.insert("end", value + "\n")
                    if int(self.log_text.index("end-1c").split(".")[0]) > 160:
                        self.log_text.delete("1.0", "2.0")
                    self.log_text.see("end")
                    self.log_text.configure(state="disabled")
        except Empty:
            pass
        self.root.after(150, self.drain_events)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="")
    parser.add_argument("--github-client-id", default="")
    parser.add_argument("--github-user-id", default="")
    parser.add_argument("--github-login", default="")
    args = parser.parse_args()
    defaults = Settings(origin=args.origin, github_client_id=args.github_client_id,
                        github_user_id=args.github_user_id, github_login=args.github_login)
    root = tk.Tk()
    try:
        settings = load_settings(defaults=defaults)
    except (OSError, ValueError):
        settings = defaults
    DesktopApp(root, settings)
    root.mainloop()


if __name__ == "__main__":
    main()
