"""Bounded byte transfers for the FileSystem MCP tool."""

import base64
import binascii
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock


MAX_CHUNK = 64 * 1024
_append_lock = Lock()


def read_bytes(path: str, offset: int, limit: int) -> str:
    if offset < 0 or not 1 <= limit <= MAX_CHUNK:
        raise ValueError(f"Byte offset must be nonnegative and limit must be 1–{MAX_CHUNK}.")

    target = Path(path).resolve()
    if not target.is_file():
        raise ValueError(f"Expected a regular file: {target}")
    with target.open("rb") as stream:
        stream.seek(offset)
        data = stream.read(limit + 1)

    chunk = data[:limit]
    return json.dumps({
        "offset": offset,
        "next_offset": offset + len(chunk),
        "eof": len(data) <= limit,
        "content_base64": base64.b64encode(chunk).decode("ascii"),
    })


def write_bytes(
    path: str, content: str, *, append: bool, overwrite: bool, offset: int | None
) -> str:
    if len(content) > 4 * ((MAX_CHUNK + 2) // 3):
        raise ValueError(f"A binary chunk may contain at most {MAX_CHUNK} decoded bytes.")
    try:
        data = base64.b64decode(content, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("content must be standard Base64.") from exc
    if len(data) > MAX_CHUNK:
        raise ValueError(f"A binary chunk may contain at most {MAX_CHUNK} decoded bytes.")

    target = Path(path).resolve()
    if target.exists() and not target.is_file():
        raise ValueError(f"Expected a regular file: {target}")
    if append:
        if overwrite or offset is None or offset < 0:
            raise ValueError("Append requires the current byte length in offset and overwrite=false.")
        with _append_lock, target.open("r+b") as stream:
            current_size = stream.seek(0, os.SEEK_END)
            if current_size != offset:
                raise ValueError(f"Append offset mismatch. Current byte length: {current_size}.")
            stream.write(data)
            stream.flush()
            next_offset = current_size + len(data)
    else:
        if offset not in (None, 0):
            raise ValueError("Use offset=0 when creating or replacing a binary file.")
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
            temporary = Path(stream.name)
            try:
                stream.write(data)
                stream.close()
                if overwrite:
                    temporary.replace(target)
                else:
                    # On Windows rename fails if another writer created the destination.
                    temporary.rename(target)
            finally:
                stream.close()
                temporary.unlink(missing_ok=True)
        next_offset = len(data)

    return json.dumps({"bytes_written": len(data), "next_offset": next_offset})
