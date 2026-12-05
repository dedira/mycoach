"""Writing files so that a crash or a power cut never leaves one half written.

A file replaced is written whole to a copy beside it, put on the disk, then renamed over
the old one, and the folder's entries are put on the disk too: a reader finds the old
file or the new one, never a part of it.
"""

import os
import stat
import tempfile
from pathlib import Path
from typing import IO

from mycoach.errors import ConfigurationError

REPLACEMENT_SUFFIX = ".new"
"""Suffix of the copy a file is written to before it replaces the file."""


def to_disk(file: IO[str]) -> None:
    """Write what an open file holds to the disk, so it survives a power cut.

    Args:
        file: The open file.
    """
    file.flush()
    os.fsync(file.fileno())


def to_disk_folder(folder: Path) -> None:
    """Write a folder's entries to the disk, so a file replaced in it stays replaced.

    Args:
        folder: The folder.
    """
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_whole(path: Path, text: str) -> None:
    """Replace a file with a text, all at once.

    Callers hold the write lock, so the copy's fixed name is never written twice at once.

    Args:
        path: The file, whose folder exists.
        text: Its new content.

    Raises:
        ConfigurationError: The file cannot be written; it is left as it was, and the
            copy is removed.
    """
    copy = path.with_name(path.name + REPLACEMENT_SUFFIX)
    try:
        with copy.open("w", encoding="utf-8") as written:
            written.write(text)
            to_disk(written)
        copy.replace(path)
        to_disk_folder(path.parent)
    except OSError as error:
        copy.unlink(missing_ok=True)
        raise ConfigurationError(f"Cannot write {path}: {error}") from error


PRIVATE_FILE_MODE = 0o600
"""Permissions of a private file the coach writes for the first time: its owner only."""


def replace_private(path: Path, text: str) -> None:
    """Replace a private file with a text, all at once, keeping its permissions.

    The text is written to a private copy beside the file a link points to, put on the
    disk, then renamed over it, with the permissions of the file it replaces, or the
    owner's only for a new file. Callers hold the write lock.

    Args:
        path: The file, or a link to it; its folder exists.
        text: Its new content, written with its line endings as they are.

    Raises:
        ConfigurationError: The file cannot be written; it is left as it was, and the
            copy is removed.
    """
    target = path.resolve()
    try:
        mode = stat.S_IMODE(target.stat().st_mode) if target.exists() else PRIVATE_FILE_MODE
        descriptor, name = tempfile.mkstemp(
            dir=target.parent, prefix=target.name, suffix=REPLACEMENT_SUFFIX
        )
    except OSError as error:
        raise ConfigurationError(f"Cannot write {path}: {error}") from error
    copy = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as written:
            os.fchmod(written.fileno(), mode)
            written.write(text)
            to_disk(written)
        copy.replace(target)
        to_disk_folder(target.parent)
    except OSError as error:
        copy.unlink(missing_ok=True)
        raise ConfigurationError(f"Cannot write {path}: {error}") from error
