"""Writing files so that a crash or a power cut never leaves one half written.

A file replaced is written whole to a copy beside it, put on the disk, then renamed over
the old one, and the folder's entries are put on the disk too: a reader finds the old
file or the new one, never a part of it.
"""

import os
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
