"""Exercise the local profile over stdio on an unlocked Windows desktop."""

import argparse
import asyncio
import base64
import ctypes
import json
import os
import sys
from pathlib import Path
from uuid import uuid4


PROJECT = Path(__file__).resolve().parents[1]
SAMPLE = "Windows MCP 中文测试"


def enable_physical_coordinates() -> None:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))


def run_fixture(directory: Path) -> None:
    enable_physical_coordinates()
    import tkinter as tk

    root = tk.Tk()
    root.title("Windows MCP smoke test")
    root.geometry("460x150+100+100")
    root.attributes("-topmost", True)
    entry = tk.Entry(root, width=48)
    entry.pack(padx=15, pady=18)

    def submit() -> None:
        (directory / "gui-result.txt").write_text(entry.get(), encoding="utf-8")
        root.destroy()

    button = tk.Button(root, text="Verify input", command=submit)
    button.pack()
    root.update()

    def center(widget: tk.Widget) -> list[int]:
        return [widget.winfo_rootx() + widget.winfo_width() // 2,
                widget.winfo_rooty() + widget.winfo_height() // 2]

    x, y = root.winfo_rootx(), root.winfo_rooty()
    ready = directory / "gui-ready.json"
    temporary = ready.with_suffix(".tmp")
    temporary.write_text(json.dumps({
        "pid": os.getpid(), "entry": center(entry), "button": center(button),
        "region": [x, y, x + root.winfo_width(), y + root.winfo_height()],
    }), encoding="utf-8")
    temporary.rename(ready)
    root.after(90000, root.destroy)
    root.mainloop()


async def wait_for(path: Path) -> Path:
    async with asyncio.timeout(20):
        while not path.is_file():
            await asyncio.sleep(0.1)
    return path


async def verify(directory: Path, *, server: Path, gui: bool) -> None:
    from fastmcp import Client
    from fastmcp.client.transports import StdioTransport

    transport = StdioTransport(
        command=sys.executable, args=["-E", "-s", str(server)], env=dict(os.environ)
    )
    async with Client(transport, timeout=40) as client:
        names = {tool.name for tool in await client.list_tools()}
        assert len(names) == 16 and {"App", "FileSystem", "Type", "Screenshot"} <= names, names
        assert not {"PowerShell", "Registry", "Process", "Scrape"} & names
        print("PASS: MCP stdio handshake and local tool list", flush=True)

        async def file(mode: str, path: Path, **kwargs: object) -> str:
            result = await client.call_tool(
                "FileSystem", {"mode": mode, "path": str(path), **kwargs}
            )
            assert isinstance(result.content[0].text, str)
            return result.content[0].text

        async def reject(mode: str, path: Path, **kwargs: object) -> None:
            result = await client.call_tool(
                "FileSystem", {"mode": mode, "path": str(path), **kwargs}, raise_on_error=False
            )
            assert result.is_error or result.content[0].text.startswith("Error"), result

        text_path = directory / "中文路径" / "text.txt"
        await file("write", text_path, content=SAMPLE)
        assert SAMPLE in await file("read", text_path, offset=1, limit=1)
        await reject("write", text_path, content="unexpected overwrite")
        assert text_path.read_text(encoding="utf-8") == SAMPLE
        await file("write", text_path, content="updated", overwrite=True)
        assert text_path.read_text(encoding="utf-8") == "updated"
        await reject("delete", text_path)
        assert text_path.exists()
        print("PASS: Unicode text round trip, overwrite opt-in, and delete guard", flush=True)

        byte_path = directory / "file.bin"
        await file("write_bytes", byte_path, content="AP8=")
        await reject("write_bytes", byte_path, content="YQ==", append=True, offset=0)
        await file("write_bytes", byte_path, content="gGE=", append=True, offset=2)
        first = json.loads(await file("read_bytes", byte_path, limit=2))
        last = json.loads(await file("read_bytes", byte_path, offset=first["next_offset"], limit=2))
        assert first["eof"] is False and last["eof"] is True
        assert base64.b64decode(first["content_base64"]) + base64.b64decode(last["content_base64"]) == b"\x00\xff\x80a"
        print("PASS: binary round trip and stale append offset rejection", flush=True)

        if not gui:
            return
        enable_physical_coordinates()
        import win32gui
        import win32process

        launched = await client.call_tool("App", {
            "mode": "launch_executable", "executable": sys.executable,
            "args": [str(Path(__file__).resolve()), "--fixture", str(directory)],
        })
        assert json.loads(launched.content[0].text)["pid"] > 0
        ready = await wait_for(directory / "gui-ready.json")
        layout = json.loads(ready.read_text(encoding="utf-8"))

        def check_target(point: list[int]) -> None:
            hwnd = win32gui.WindowFromPoint(tuple(point))
            assert win32process.GetWindowThreadProcessId(hwnd)[1] == layout["pid"], (
                f"The smoke test window is no longer at {point}."
            )

        try:
            screenshot = await client.call_tool("Screenshot", {"region": layout["region"]})
            image = next(item for item in screenshot.content if item.type == "image")
            assert len(base64.b64decode(image.data)) > 100
            async with asyncio.timeout(40):
                while True:
                    status = (await client.call_tool("ControlStatus", {})).data
                    if status["state"] != "user":
                        break
                    await asyncio.sleep(min(max(status["wait_seconds"], 0.1), 1))
            check_target(layout["entry"])
            typed = await client.call_tool("Type", {"text": SAMPLE, "loc": layout["entry"]})
            check_target(layout["button"])
            clicked = await client.call_tool("Click", {"loc": layout["button"]})
            print(f"Desktop responses: {typed.content[0].text} {clicked.content[0].text}", flush=True)
            receipt = await wait_for(directory / "gui-result.txt")
            assert receipt.read_text(encoding="utf-8") == SAMPLE
            print("PASS: launched test app, captured its window, typed Chinese, and clicked its button", flush=True)
        finally:
            await client.call_tool("ControlStatus", {"release": True})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", type=Path)
    parser.add_argument("--server", type=Path, default=PROJECT / "serve_local.py")
    parser.add_argument("--fixture", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--files-only", action="store_true")
    args = parser.parse_args()
    if args.fixture:
        run_fixture(args.fixture)
        return
    if not args.scratch:
        parser.error("--scratch is required")
    directory = args.scratch.resolve() / f"windows-mcp-{uuid4().hex[:10]}"
    directory.mkdir(parents=True)
    asyncio.run(verify(directory, server=args.server.resolve(), gui=not args.files_only))


if __name__ == "__main__":
    main()
