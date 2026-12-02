"""Unit tests for writing a file whole."""

import os
from pathlib import Path

import pytest

from mycoach.disk import REPLACEMENT_SUFFIX, write_whole
from mycoach.errors import ConfigurationError


def test_a_file_is_replaced_by_its_new_text(tmp_path: Path) -> None:
    """The new text replaces the old, and no copy is left beside it."""
    path = tmp_path / "file.json"
    path.write_text("old", encoding="utf-8")

    write_whole(path, "new")

    assert path.read_text(encoding="utf-8") == "new"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["file.json"]


def test_a_write_cut_before_the_disk_leaves_the_old_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The disk refuses the copy: the old file stays whole and the copy is removed."""
    path = tmp_path / "file.json"
    path.write_text("old", encoding="utf-8")

    def refuse(descriptor: int) -> None:
        """Fail like a full disk.

        Args:
            descriptor: The file, unused.

        Raises:
            OSError: Always.
        """
        raise OSError(28, os.strerror(28))

    monkeypatch.setattr(os, "fsync", refuse)

    with pytest.raises(ConfigurationError, match="file.json"):
        write_whole(path, "new")

    assert path.read_text(encoding="utf-8") == "old"
    assert not (tmp_path / f"file.json{REPLACEMENT_SUFFIX}").exists()
