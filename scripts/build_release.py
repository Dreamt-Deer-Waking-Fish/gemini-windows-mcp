"""Build the portable Windows x64 desktop and CLI downloads."""

import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


PROJECT = Path(__file__).resolve().parents[1]
PYTHON_TARGET = "cpython-3.14.10-windows-x86_64-none"
UV_VERSION = "0.13.12"
COMMON_FILES = (
    "CONTRIBUTING.md",
    "LICENSE.md",
    "README.md",
    "README.zh-CN.md",
    "README.gemini.md",
    "README.gemini.zh-CN.md",
    "README.local.md",
    "README.local.zh-CN.md",
    "SECURITY.md",
    "assets/desktop-preview.png",
    "assets/gemini-file-readback.jpg",
    "docs/RELEASING.md",
    "local.toml",
    "serve_local.py",
    "serve_gemini.py",
    "start_gemini.py",
)
DESKTOP_FILES = (
    "desktop_app.py",
    "desktop_service.py",
    "desktop_settings.py",
    "install-desktop-shortcut.ps1",
    "assets/windows-mcp.ico",
)
RUNTIME_ROOT_FILES = (
    "LICENSE.txt",
    "python.exe",
    "pythonw.exe",
    "python3.dll",
    "python314.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
)
ZIP_TIMESTAMP = (2024, 1, 1, 0, 0, 0)


def run_uv(uv: str, *args: str, env: dict[str, str]) -> None:
    subprocess.run([uv, *args], cwd=PROJECT, env=env, check=True)


def collect_tree(directory: Path, target: str) -> dict[str, Path]:
    files = {}
    for current, dirs, names in os.walk(directory):
        dirs[:] = sorted(name for name in dirs if name != "__pycache__" and name != "site-packages")
        for name in sorted(names):
            if name == "direct_url.json" or name.endswith((".pyc", ".pyo")):
                continue
            file = Path(current) / name
            entry = PurePosixPath(target, file.relative_to(directory).as_posix())
            files[str(entry)] = file
    return files


def provision_runtime(uv: str, work: Path) -> dict[str, Path]:
    env = os.environ.copy()
    env["UV_CACHE_DIR"] = str(work / "uv-cache")
    env["UV_PYTHON_INSTALL_DIR"] = str(work / "python")
    # Keep the managed interpreter untouched and install into a fresh build environment.
    build_venv = work / f"dependencies-{uuid4().hex[:12]}"
    env["UV_PROJECT_ENVIRONMENT"] = str(build_venv)
    run_uv(uv, "python", "install", PYTHON_TARGET, "--no-bin", "--no-registry", env=env)
    runtime = work / "python" / PYTHON_TARGET
    run_uv(
        uv, "sync", "--locked", "--no-dev", "--no-editable", "--refresh-package", "windows-mcp",
        "--python",
        str(runtime / "python.exe"), env=env,
    )
    files = {f"runtime/{name}": runtime / name for name in RUNTIME_ROOT_FILES}
    for subdir in ("DLLs", "Lib", "tcl"):
        files.update(collect_tree(runtime / subdir, f"runtime/{subdir}"))
    files.update(collect_tree(build_venv / "Lib" / "site-packages", "runtime/Lib/site-packages"))
    for needed in ("runtime/Lib/site-packages/windows_mcp/__main__.py",
                   "runtime/Lib/site-packages/pywin32.pth", "runtime/DLLs/_tkinter.pyd"):
        if needed not in files:
            raise RuntimeError(f"The bundled runtime is missing {needed}.")
    return files


def build_desktop_launcher(work: Path) -> Path:
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework/v4.0.30319/csc.exe"
    if not compiler.is_file():
        raise RuntimeError("The Windows .NET Framework C# compiler is required to build the launcher.")
    staging = work / f"launcher-{uuid4().hex[:12]}"
    staging.mkdir()
    output = staging / "Start-Windows-MCP.exe"
    subprocess.run(
        [str(compiler), "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
         f"/out:{output}", f"/win32icon:{PROJECT / 'assets/windows-mcp.ico'}",
         "/reference:System.Windows.Forms.dll",
         str(PROJECT / "scripts/release/DesktopLauncher.cs")],
        cwd=PROJECT,
        check=True,
    )
    return output


def write_archive(output: Path, entries: dict[str, Path]) -> None:
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        for name, file in sorted(entries.items()):
            entry = ZipInfo(name, date_time=ZIP_TIMESTAMP)
            entry.compress_type = ZIP_DEFLATED
            with file.open("rb") as source, archive.open(entry, "w") as destination:
                shutil.copyfileobj(source, destination)
    print(f"{output.name} ({output.stat().st_size / 1024**2:.1f} MiB)", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=PROJECT / "dist")
    parser.add_argument("--work-dir", type=Path, default=PROJECT / "build" / "release")
    parser.add_argument("--uv", default=shutil.which("uv"), help=f"Path to uv {UV_VERSION}")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Build these downloads on Windows.")
    if not args.uv:
        parser.error(f"Install uv {UV_VERSION} or supply --uv.")
    uv = str(Path(args.uv).resolve()) if Path(args.uv).is_file() else args.uv
    reported_version = subprocess.check_output([uv, "--version"], text=True).split()[1]
    if reported_version != UV_VERSION:
        parser.error(f"Use uv {UV_VERSION} for this release (found {reported_version}).")

    output = args.output_dir.resolve()
    work = args.work_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    common = provision_runtime(uv, work)
    common.update({name: PROJECT / name for name in COMMON_FILES})
    desktop = common | {name: PROJECT / name for name in DESKTOP_FILES}
    desktop["Start-Windows-MCP.exe"] = build_desktop_launcher(work)
    cli = common | {"windows-mcp.cmd": PROJECT / "scripts/release/windows-mcp.cmd"}

    downloads = {
        "Windows-MCP-Desktop-win-x64.zip": desktop,
        "Windows-MCP-CLI-win-x64.zip": cli,
    }
    stage = work / f"archives-{uuid4().hex[:12]}"
    stage.mkdir()
    hashes = []
    for name, entries in downloads.items():
        path = stage / name
        write_archive(path, entries)
        with path.open("rb") as archive:
            hashes.append(f"{hashlib.file_digest(archive, 'sha256').hexdigest()}  {name}\n")
    checksums = "SHA256SUMS.txt"
    (stage / checksums).write_text("".join(hashes), encoding="ascii", newline="\n")
    staged = {}
    for name in (*downloads, checksums):
        staged[name] = output / f".{name}.{uuid4().hex[:12]}.partial"
        shutil.move(stage / name, staged[name])
    # Keep the previous files until both replacement archives and hashes are ready.
    for name, temporary in staged.items():
        temporary.replace(output / name)


if __name__ == "__main__":
    main()
