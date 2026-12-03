"""Check the release archives and exercise their actual runtime after extraction."""

import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import struct
import subprocess
import tempfile
from zipfile import ZipFile


ARCHIVES = {
    "Windows-MCP-Desktop-win-x64.zip": {"Start-Windows-MCP.exe", "desktop_app.py", "runtime/pythonw.exe"},
    "Windows-MCP-CLI-win-x64.zip": {"windows-mcp.cmd"},
}
COMMON_FILES = {"runtime/python.exe", "LICENSE.md", "serve_local.py", "serve_gemini.py", "start_gemini.py"}
PRIVATE_NAMES = {".git", ".runtime", ".venv", ".env"}
SMOKE_LOCAL = Path(__file__).with_name("smoke_local.py").resolve()


def assert_x64(path: Path) -> None:
    with path.open("rb") as executable:
        assert executable.read(2) == b"MZ", path
        executable.seek(0x3C)
        pe_offset, = struct.unpack("<I", executable.read(4))
        executable.seek(pe_offset)
        assert executable.read(6) == b"PE\0\0\x64\x86", f"{path.name} is not a Windows x64 executable"


def unpack(archive_path: Path, destination: Path, required: set[str]) -> None:
    with ZipFile(archive_path) as archive:
        names = archive.namelist()
        assert len(set(names)) == len(names), f"Duplicate entries in {archive_path.name}"
        assert not (missing := required - set(names)), f"Missing files in {archive_path.name}: {missing}"
        for entry in names:
            member = PurePosixPath(entry)
            assert not (member.is_absolute() or ".." in member.parts or ":" in entry or "\\" in entry), entry
            assert PRIVATE_NAMES.isdisjoint(part.casefold() for part in member.parts), entry
            assert member.suffix.casefold() not in {".dpapi", ".clixml", ".lnk", ".pfx"}, entry
            if member.suffix.casefold() == ".pem":
                assert entry == "runtime/Lib/site-packages/certifi/cacert.pem", entry
        archive.extractall(destination)


def verify(release_dir: Path, scratch: Path) -> None:
    checksums = {}
    for line in (release_dir / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines():
        digest, filename = line.split("  ", 1)
        assert filename not in checksums, f"Duplicate checksum for {filename}"
        checksums[filename] = digest.lower()
    assert set(checksums) == set(ARCHIVES), "Checksum file must cover both ZIPs"

    for name, files in ARCHIVES.items():
        archive = release_dir / name
        with archive.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == checksums[name], f"Checksum mismatch: {name}"

        destination = scratch / f"Extracted copy of {archive.stem}"
        unpack(archive, destination, files | COMMON_FILES)
        python = destination / "runtime" / "python.exe"
        assert_x64(python)
        subprocess.run(
            [str(python), "-E", "-s", str(SMOKE_LOCAL), "--scratch", str(scratch), "--files-only",
             "--server", str(destination / "serve_local.py")],
            cwd=scratch, check=True, timeout=120,
        )

        launcher = destination / "windows-mcp.cmd"
        if launcher.is_file():
            subprocess.run([os.environ["ComSpec"], "/d", "/c", str(launcher), "--help"],
                           cwd=scratch, check=True, timeout=30)
        else:
            assert_x64(destination / "Start-Windows-MCP.exe")
            assert_x64(destination / "runtime" / "pythonw.exe")
            subprocess.run(
                [str(python), "-E", "-s", "-c", "import tkinter, desktop_app, serve_gemini; "
                 "assert tkinter.Tcl().eval('info patchlevel')"],
                cwd=destination, check=True, timeout=60,
            )

        print(f"PASS: {name} (SHA-256, archive contents, x64 runtime, startup)", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-dir", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    args = parser.parse_args()
    args.work_dir.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="verify-", dir=args.work_dir.resolve()))
    verify(args.release_dir.resolve(), scratch)


if __name__ == "__main__":
    main()
