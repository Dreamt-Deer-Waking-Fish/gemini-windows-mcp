"""Local settings and protected credentials for the Windows desktop launcher."""

from dataclasses import dataclass
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import tomllib
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

import win32crypt


PROJECT = Path(__file__).resolve().parent
APP_CONFIG = PROJECT / ".runtime" / "desktop-app.toml"
APP_SECRETS = PROJECT / ".runtime" / "credentials" / "desktop-app.dpapi"
LEGACY_SECRETS = APP_SECRETS.with_name("gemini-desktop.clixml")
PROFILE_PATHS = {"display": "/mcp", "desktop": "/mcp/desktop"}
BROWSER_LABELS = {"chrome": "Google Chrome", "edge": "Microsoft Edge", "default": "系统默认"}


@dataclass(frozen=True)
class Settings:
    origin: str = ""
    github_client_id: str = ""
    github_user_id: str = ""
    github_login: str = ""
    browser: str = "chrome"
    ngrok: str = str(PROJECT / ".runtime" / "ngrok" / "ngrok.exe")
    port: int = 8765
    profile: str = "desktop"
    language: str = "zh-CN"
    screenshot_backend: str = "pillow"
    control_enabled: bool = True
    control_policy: str = "relaxed"
    idle_seconds: float = 10.0
    consent_seconds: int = 0
    takeover_units: int = 500

    @property
    def endpoint(self) -> str:
        return self.origin.rstrip("/") + PROFILE_PATHS[self.profile] if self.origin else ""

    def error(self) -> str | None:
        try:
            url = urlsplit(self.origin)
            if (url.scheme != "https" or not url.hostname or url.username is not None
                    or url.path not in ("", "/") or url.query or url.fragment):
                return "请填入完整的 HTTPS 域名，末尾无需加 /mcp。"
        except ValueError:
            return "HTTPS 域名格式不正确。"
        if not self.github_client_id:
            return "请输入 GitHub OAuth 应用的 Client ID。"
        if not self.github_user_id.isascii() or not self.github_user_id.isdecimal() or int(self.github_user_id) < 1:
            return "请输入 GitHub 账号的数字 ID，也可以从用户名查询。"
        if not Path(self.ngrok).is_file() or not self.ngrok.lower().endswith(".exe"):
            return "请选择已下载并解压的 ngrok.exe。"
        return None


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete_on_close=False) as file:
        file.write(data)
        temporary = Path(file.name)
        file.close()
        temporary.replace(path)


def load_settings(path: Path = APP_CONFIG, defaults: Settings = Settings()) -> Settings:
    selected = path if path.is_file() else PROJECT / "local.toml"
    raw = tomllib.loads(selected.read_text(encoding="utf-8-sig"))
    cloud = raw.get("gemini", {})
    if "profile" in cloud and cloud["profile"] not in PROFILE_PATHS:
        raise ValueError("Unknown MCP profile.")
    if "browser" in cloud and cloud["browser"] not in BROWSER_LABELS:
        raise ValueError("Unknown browser preference.")
    control = raw.get("control", {})
    return Settings(
        **{name: cloud.get(name, getattr(defaults, name)) for name in (
            "origin", "github_client_id", "github_user_id", "github_login", "browser", "ngrok", "port", "profile",
        )},
        language=raw.get("server", {}).get("language", defaults.language),
        screenshot_backend=raw.get("desktop", {}).get("screenshot_backend", defaults.screenshot_backend),
        control_enabled=control.get("enabled", defaults.control_enabled),
        control_policy=control.get("policy", defaults.control_policy),
        idle_seconds=control.get("idle_timeout_seconds", defaults.idle_seconds),
        consent_seconds=control.get("consent_countdown_seconds", defaults.consent_seconds),
        takeover_units=control.get("mouse_takeover_units", defaults.takeover_units),
    )


def save_settings(settings: Settings, path: Path = APP_CONFIG) -> None:
    sections = {
        "server": {"transport": "stdio", "language": settings.language},
        "control": {"enabled": settings.control_enabled, "policy": settings.control_policy,
                    "idle_timeout_seconds": settings.idle_seconds,
                    "consent_countdown_seconds": settings.consent_seconds,
                    "mouse_takeover_units": settings.takeover_units},
        "desktop": {"screenshot_backend": settings.screenshot_backend},
        "gemini": {name: getattr(settings, name) for name in (
            "origin", "github_client_id", "github_user_id", "github_login", "browser", "ngrok", "port", "profile",
        )},
    }
    text = "\n\n".join(f"[{name}]\n" + "\n".join(
        f"{key} = {json.dumps(value, ensure_ascii=False, allow_nan=False)}" for key, value in values.items()
    ) for name, values in sections.items())
    atomic_write(path, (text + "\n").encode("utf-8"))


@dataclass(frozen=True, repr=False)
class Secrets:
    github: str
    ngrok: str


def save_secrets(secrets: Secrets, path: Path = APP_SECRETS) -> None:
    if not secrets.github or not secrets.ngrok:
        raise ValueError("请输入两项密钥。")
    payload = json.dumps([secrets.github, secrets.ngrok]).encode("utf-8")
    encrypted = win32crypt.CryptProtectData(payload, "Windows MCP", None, None, None, 1)
    atomic_write(path, encrypted)


def load_secrets(path: Path = APP_SECRETS, legacy: Path = LEGACY_SECRETS) -> Secrets:
    if path.is_file():
        _, plaintext = win32crypt.CryptUnprotectData(path.read_bytes(), None, None, None, 1)
        return Secrets(*json.loads(plaintext))
    if legacy.is_file():
        stored = ET.parse(legacy)
        values = {node.attrib.get("N"): node.text for node in stored.iter()
                  if node.tag.rsplit("}", 1)[-1] == "SS"}
        try:
            github, ngrok = (win32crypt.CryptUnprotectData(bytes.fromhex(values[name]), None, None, None, 1)[1]
                             .decode("utf-16-le") for name in ("GitHub", "Ngrok"))
        except (KeyError, TypeError) as exc:
            raise ValueError("原启动器的密钥格式无法识别。请重新输入两项密钥。") from exc
        return Secrets(github, ngrok)
    raise ValueError("请先在「连接配置」中保存两项密钥。")
