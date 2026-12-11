from collections.abc import Sequence
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from wp_rest_mcp.uploads import UploadFile, content_disposition, read_upload

PNG = b"\x89PNG\r\n\x1a\nfake"
MB = 1_000_000


def _write(path: Path, content: bytes = PNG) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _read(
    path: Path | str,
    *,
    filename: str | None = None,
    max_bytes: int = MB,
    allowed_dirs: Sequence[Path] = (),
) -> UploadFile:
    return read_upload(str(path), filename=filename, max_bytes=max_bytes, allowed_dirs=allowed_dirs)


def test_reads_an_allowed_file(tmp_path: Path) -> None:
    path = _write(tmp_path / "Sunset.PNG")

    upload = read_upload(str(path), filename=None, max_bytes=MB, allowed_dirs=[])

    assert upload.content == PNG
    assert upload.filename == "Sunset.PNG"
    assert upload.content_type == "image/png"


def test_pdf_type(tmp_path: Path) -> None:
    path = _write(tmp_path / "menu.pdf", b"%PDF-1.7")

    upload = read_upload(str(path), filename=None, max_bytes=MB, allowed_dirs=[])

    assert upload.content_type == "application/pdf"


def test_expands_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    _write(tmp_path / "pics" / "a.jpg")

    upload = read_upload("~/pics/a.jpg", filename=None, max_bytes=MB, allowed_dirs=[])

    assert upload.content_type == "image/jpeg"


def test_filename_override_keeps_extension(tmp_path: Path) -> None:
    path = _write(tmp_path / "IMG_0001.png")

    upload = read_upload(str(path), filename='beach "day".png', max_bytes=MB, allowed_dirs=[])

    assert upload.filename == "beach day.png"


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("notes.txt", "only media files can be uploaded"),
        ("id_rsa", "only media files can be uploaded"),
        ("script.svg", "only media files can be uploaded"),
    ],
)
def test_refuses_types_that_are_not_media(tmp_path: Path, name: str, message: str) -> None:
    path = _write(tmp_path / name)

    with pytest.raises(ToolError, match=message):
        _read(path)


def test_refuses_relative_paths(tmp_path: Path) -> None:
    with pytest.raises(ToolError, match="absolute path"):
        _read("pics/a.png")


@pytest.mark.parametrize("relative", [".secret.png", ".ssh/key.png"])
def test_refuses_hidden_files_and_folders(tmp_path: Path, relative: str) -> None:
    path = _write(tmp_path / relative)

    with pytest.raises(ToolError, match="hidden"):
        _read(path)


def test_refuses_symlink_into_hidden_folder(tmp_path: Path) -> None:
    target = _write(tmp_path / ".ssh" / "key.png")
    link = tmp_path / "innocent.png"
    link.symlink_to(target)

    with pytest.raises(ToolError, match="hidden"):
        _read(link)


def test_refuses_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ToolError, match="File not found"):
        _read(tmp_path / "gone.png")


def test_refuses_directory(tmp_path: Path) -> None:
    (tmp_path / "album.png").mkdir()

    with pytest.raises(ToolError, match="Not a regular file"):
        _read(tmp_path / "album.png")


def test_refuses_empty_file(tmp_path: Path) -> None:
    path = _write(tmp_path / "blank.png", b"")

    with pytest.raises(ToolError, match="empty"):
        _read(path)


def test_refuses_file_over_size_cap(tmp_path: Path) -> None:
    path = _write(tmp_path / "big.png", b"x" * 2001)

    with pytest.raises(ToolError, match=r"over the 0\.002 MB upload limit"):
        _read(path, max_bytes=2000)


def test_allowed_dirs_limit_uploads(tmp_path: Path) -> None:
    allowed = tmp_path / "uploads"
    inside = _write(allowed / "nested" / "a.png")
    outside = _write(tmp_path / "other" / "b.png")

    assert _read(inside, allowed_dirs=[allowed])
    with pytest.raises(ToolError, match="WP_UPLOAD_DIRS"):
        _read(outside, allowed_dirs=[allowed])


def test_allowed_dirs_cannot_be_escaped_with_dotdot(tmp_path: Path) -> None:
    allowed = tmp_path / "uploads"
    allowed.mkdir()
    _write(tmp_path / "other" / "b.png")

    with pytest.raises(ToolError, match="WP_UPLOAD_DIRS"):
        _read(f"{allowed}/../other/b.png", allowed_dirs=[allowed])


@pytest.mark.parametrize("filename", ["photo.jpg", "photo", '"/\\"'])
def test_filename_override_must_keep_extension(tmp_path: Path, filename: str) -> None:
    path = _write(tmp_path / "a.png")

    with pytest.raises(ToolError, match="filename"):
        _read(path, filename=filename)


def test_content_disposition_ascii() -> None:
    assert content_disposition("sunset.png") == 'attachment; filename="sunset.png"'


def test_content_disposition_non_ascii_adds_encoded_name() -> None:
    assert content_disposition("café crème.jpg") == (
        "attachment; filename=\"cafe creme.jpg\"; filename*=UTF-8''caf%C3%A9%20cr%C3%A8me.jpg"
    )


def test_content_disposition_without_any_ascii() -> None:
    header = content_disposition("日本.png")

    assert header.startswith("attachment; filename=\"upload.png\"; filename*=UTF-8''")
