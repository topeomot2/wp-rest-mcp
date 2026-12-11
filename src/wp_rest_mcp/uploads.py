"""Check and read a local file for a media upload.

The server runs on the user's machine, so an upload reads a local path. A model can be
steered into uploading the wrong file, so only media types are allowed, hidden files and
folders are refused, and ``WP_UPLOAD_DIRS`` can limit uploads to chosen folders.
"""

import os
import stat
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from mcp.server.mcpserver.exceptions import ToolError

# Extensions WordPress accepts by default, limited to media and office documents. Text
# formats (txt, csv, json, ...) are left out on purpose: they are where secrets live.
ALLOWED_TYPES: dict[str, str] = {
    # images
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "jpe": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "webp": "image/webp",
    "avif": "image/avif",
    "heic": "image/heic",
    "bmp": "image/bmp",
    "tif": "image/tiff",
    "tiff": "image/tiff",
    "ico": "image/x-icon",
    # audio
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "ogg": "audio/ogg",
    "oga": "audio/ogg",
    "wav": "audio/wav",
    "flac": "audio/flac",
    "aac": "audio/aac",
    # video
    "mp4": "video/mp4",
    "m4v": "video/mp4",
    "mov": "video/quicktime",
    "webm": "video/webm",
    "ogv": "video/ogg",
    "avi": "video/avi",
    "mpeg": "video/mpeg",
    "mpg": "video/mpeg",
    "3gp": "video/3gpp",
    # documents
    "pdf": "application/pdf",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "ppt": "application/vnd.ms-powerpoint",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "odt": "application/vnd.oasis.opendocument.text",
    "ods": "application/vnd.oasis.opendocument.spreadsheet",
    "odp": "application/vnd.oasis.opendocument.presentation",
}


@dataclass(frozen=True)
class UploadFile:
    """A checked local file, ready to send."""

    content: bytes
    filename: str
    content_type: str


def _extension(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _content_type(name: str) -> str:
    content_type = ALLOWED_TYPES.get(_extension(name))
    if content_type is None:
        allowed = ", ".join(sorted(ALLOWED_TYPES))
        raise ToolError(f"Can't upload '{name}': only media files can be uploaded ({allowed}).")
    return content_type


def _matching_dir(path: Path, allowed_dirs: Sequence[Path]) -> Path | None:
    """The folder among ``path``'s parents that is one of ``allowed_dirs``, if any.

    Compared with ``samefile`` so a folder spelled with different letter case still
    matches on case-insensitive file systems such as macOS's.
    """
    for folder in allowed_dirs:
        allowed = folder.expanduser().resolve()
        if path.is_relative_to(allowed):
            return allowed
        if not allowed.is_dir():
            continue
        for parent in path.parents:
            try:
                if parent.exists() and os.path.samefile(parent, allowed):
                    return parent
            except OSError:
                continue
    return None


def _check_location(path: Path, allowed_dirs: Sequence[Path]) -> None:
    """Enforce WP_UPLOAD_DIRS, and refuse hidden files and folders below the allowed root.

    Dot folders above that root (a WP_UPLOAD_DIRS entry inside ``~/.local``, or an
    encrypted home under ``/home/.ecryptfs``) were chosen by the user, so they are fine.
    """
    if allowed_dirs:
        root = _matching_dir(path, allowed_dirs)
        if root is None:
            raise ToolError(
                "Can't upload from that folder: WP_UPLOAD_DIRS only allows "
                + ", ".join(str(folder) for folder in allowed_dirs)
                + "."
            )
    else:
        home = Path.home().resolve()
        root = home if path.is_relative_to(home) else Path(path.anchor)
    if any(part.startswith(".") for part in path.relative_to(root).parts):
        raise ToolError("Can't upload hidden files or files inside hidden folders.")


def _clean_filename(name: str) -> str:
    cleaned = "".join(char for char in name if char.isprintable() and char not in '"\\/')
    return cleaned.strip()


def _too_big(size: int, max_bytes: int) -> ToolError:
    return ToolError(
        f"File is {size / 1_000_000:.1f} MB, over the {max_bytes / 1_000_000:g} MB upload "
        "limit (WP_MAX_UPLOAD_MB)."
    )


def _read_checked(path: Path, file_path: str, max_bytes: int) -> bytes:
    """Open ``path`` once and size-check and read that same open file.

    Checking one open handle (instead of checking the path, then opening it again) means
    the file can't be swapped for a symlink or grow past the cap in between.
    """
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        raise ToolError(f"File not found: {file_path}") from None
    except OSError:
        # ELOOP (now a symlink), EISDIR, permissions, ...
        raise ToolError(f"Can't open {file_path} as a regular file.") from None
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode):
        os.close(fd)
        raise ToolError(f"Not a regular file: {file_path}")
    with os.fdopen(fd, "rb") as handle:
        if info.st_size > max_bytes:
            raise _too_big(info.st_size, max_bytes)
        content = handle.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise _too_big(len(content), max_bytes)
    if not content:
        raise ToolError(f"File is empty: {file_path}")
    return content


def read_upload(
    file_path: str,
    *,
    filename: str | None,
    max_bytes: int,
    allowed_dirs: Sequence[Path],
) -> UploadFile:
    """Check ``file_path`` against the upload rules and read it. Blocking: run in a thread."""
    given = Path(file_path).expanduser()
    if not given.is_absolute():
        raise ToolError("file_path must be an absolute path (or start with ~).")
    # Resolve symlinks first so a harmless-looking link can't point at a private file.
    path = given.resolve()
    _check_location(path, allowed_dirs)
    content_type = _content_type(path.name)
    extension = _extension(path.name)

    if filename is not None:
        name = _clean_filename(filename)
        if not name:
            raise ToolError("filename is empty after removing quotes, slashes and control chars.")
        if _extension(name) != extension:
            raise ToolError(f"filename must keep the file's extension '.{extension}'.")
    else:
        # Local names may hold quotes, backslashes or control characters that would break
        # the Content-Disposition header.
        name = _clean_filename(path.name)
        if not name or name.startswith(".") or _extension(name) != extension:
            name = f"upload.{extension}"

    content = _read_checked(path, file_path, max_bytes)
    return UploadFile(content=content, filename=name, content_type=content_type)


def content_disposition(filename: str) -> str:
    """``attachment`` with an ASCII ``filename`` and, for other names, ``filename*``."""
    ascii_name = unicodedata.normalize("NFKD", filename).encode("ascii", "ignore").decode().strip()
    if not ascii_name or ascii_name.startswith("."):
        ascii_name = f"upload.{_extension(filename)}"
    header = f'attachment; filename="{ascii_name}"'
    if ascii_name != filename:
        header += f"; filename*=UTF-8''{quote(filename, safe='')}"
    return header
