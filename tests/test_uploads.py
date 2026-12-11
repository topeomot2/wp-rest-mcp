import os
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


@pytest.mark.parametrize(
    ("local_name", "sent_name"),
    [
        ('say "hi".png', "say hi.png"),
        ("line\nbreak.png", "linebreak.png"),
        ("back\\slash.png", "backslash.png"),
        ('"".png', "upload.png"),
    ],
)
def test_default_filename_is_cleaned(tmp_path: Path, local_name: str, sent_name: str) -> None:
    path = _write(tmp_path / local_name)

    upload = _read(path)

    assert upload.filename == sent_name
    assert "\n" not in content_disposition(upload.filename)


def test_file_that_grows_after_stat_is_capped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write(tmp_path / "growing.png", b"x" * 5000)
    real_fstat = os.fstat

    def small_fstat(fd: int) -> os.stat_result:
        # Pretend the file was small when checked, as if it grew while being read.
        info = list(real_fstat(fd))
        info[6] = 10
        return os.stat_result(info)

    monkeypatch.setattr("wp_rest_mcp.uploads.os.fstat", small_fstat)

    with pytest.raises(ToolError, match="WP_MAX_UPLOAD_MB"):
        _read(path, max_bytes=2000)


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="needs O_NOFOLLOW")
def test_file_swapped_for_symlink_after_checks_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = _write(tmp_path / ".ssh" / "key.png")
    path = _write(tmp_path / "photo.png")
    real_resolve = Path.resolve

    def resolve_then_swap(self: Path, strict: bool = False) -> Path:
        resolved = real_resolve(self, strict)
        if resolved == path:
            # Swap the checked file for a symlink before it is opened.
            path.unlink()
            path.symlink_to(secret)
        return resolved

    monkeypatch.setattr(Path, "resolve", resolve_then_swap)

    with pytest.raises(ToolError, match="Can't open"):
        _read(path)


def test_allowed_dir_inside_a_dot_folder(tmp_path: Path) -> None:
    allowed = tmp_path / ".local" / "share" / "wp-uploads"
    inside = _write(allowed / "a.png")

    assert _read(inside, allowed_dirs=[allowed]).filename == "a.png"
    with pytest.raises(ToolError, match="hidden"):
        _read(_write(allowed / ".cache" / "b.png"), allowed_dirs=[allowed])


def test_dot_folders_above_home_are_fine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / ".ecryptfs" / "me"
    monkeypatch.setenv("HOME", str(home))
    inside = _write(home / "Pictures" / "a.png")

    assert _read(inside).filename == "a.png"
    with pytest.raises(ToolError, match="hidden"):
        _read(_write(home / ".ssh" / "k.png"))


def test_allowed_dir_matches_same_folder_spelled_differently(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # On macOS "pictures" and "Pictures" are the same folder, but resolve() keeps the
    # spelling it was given. Simulate that with a link that resolve() leaves alone. The
    # link sits in another folder, because on a case-insensitive disk (macOS) a "pictures"
    # next to "Pictures" is the same name and the link can't be created.
    real = tmp_path / "Pictures"
    inside = _write(real / "a.png")
    other_spelling = tmp_path / "link" / "pictures"
    other_spelling.parent.mkdir()
    other_spelling.symlink_to(real)
    real_resolve = Path.resolve

    def keep_spelling(self: Path, strict: bool = False) -> Path:
        return self if self == other_spelling else real_resolve(self, strict)

    monkeypatch.setattr(Path, "resolve", keep_spelling)

    assert _read(inside, allowed_dirs=[other_spelling]).filename == "a.png"
    with pytest.raises(ToolError, match="WP_UPLOAD_DIRS"):
        _read(_write(tmp_path / "Other" / "b.png"), allowed_dirs=[other_spelling])
