"""Tests of the write lock, run on Linux in CI, and on macOS and Windows when the lock changes.

Another process is a real Python process started from the test, so the lock of the
operating system is what excludes it.
"""

import os
import subprocess
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from mycoach.errors import WriteLockTimeoutError
from mycoach.write_lock import LOCK_FILE, WriteLock

SHORT_SECONDS = 0.2
"""A timeout the other holder outlasts."""

LONG_SECONDS = 20.0
"""A timeout long enough for the other holder to finish on a slow CI runner."""

HELD = "held"
"""What the other process prints once it holds the lock."""

RELEASING = "releasing"
"""What the other process prints just before it releases the lock."""

HOLDER = """
import sys
from pathlib import Path

from mycoach.write_lock import WriteLock

with WriteLock(Path(sys.argv[1])).held():
    print("held", flush=True)
    sys.stdin.readline()
    print("releasing", flush=True)
"""
"""Program of the other process: holds the lock until it reads a line."""


@contextmanager
def _held_by_another_process(data_dir: Path) -> Iterator[subprocess.Popen[str]]:
    """Start a process that holds the lock, and stop it at the end of the block.

    Args:
        data_dir: Data directory of the lock.

    Yields:
        The process, holding the lock; writing a line to it releases the lock.
    """
    holder = subprocess.Popen(  # noqa: S603
        [sys.executable, "-c", HOLDER, str(data_dir)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert holder.stdin is not None
    assert holder.stdout is not None
    try:
        assert holder.stdout.readline().strip() == HELD
        yield holder
    finally:
        holder.stdin.close()
        holder.wait(timeout=LONG_SECONDS)


def _release(holder: subprocess.Popen[str]) -> None:
    """Make the other process release the lock.

    Args:
        holder: The process.
    """
    assert holder.stdin is not None
    holder.stdin.write("\n")
    holder.stdin.flush()


def test_a_process_waits_while_another_process_writes(tmp_path: Path) -> None:
    """The lock of the operating system excludes another process until it releases it."""
    with _held_by_another_process(tmp_path) as holder:
        with (
            pytest.raises(WriteLockTimeoutError, match=LOCK_FILE),
            WriteLock(tmp_path, SHORT_SECONDS).held(),
        ):
            pytest.fail("the lock was taken while another process held it")

        releaser = threading.Timer(SHORT_SECONDS, _release, [holder])
        releaser.start()
        with WriteLock(tmp_path, LONG_SECONDS).held():
            assert holder.stdout is not None
            assert holder.stdout.readline().strip() == RELEASING
        releaser.join()


def test_a_thread_waits_while_another_thread_writes(tmp_path: Path) -> None:
    """Threads of one process exclude each other, whatever the operating system does."""
    taken, done = threading.Event(), threading.Event()

    def hold() -> None:
        """Hold the lock until the test is done."""
        with WriteLock(tmp_path).held():
            taken.set()
            done.wait(LONG_SECONDS)

    holder = threading.Thread(target=hold)
    holder.start()
    assert taken.wait(LONG_SECONDS)
    try:
        with (
            pytest.raises(WriteLockTimeoutError),
            WriteLock(tmp_path, SHORT_SECONDS).held(),
        ):
            pytest.fail("the lock was taken while another thread held it")
    finally:
        done.set()
        holder.join()

    with WriteLock(tmp_path, SHORT_SECONDS).held():
        pass


def test_the_holder_may_take_the_lock_again(tmp_path: Path) -> None:
    """An operation holding the lock calls stores that take it too, then releases it all."""
    with WriteLock(tmp_path, SHORT_SECONDS).held(), WriteLock(tmp_path, SHORT_SECONDS).held():
        pass

    with _held_by_another_process(tmp_path) as holder:
        _release(holder)


def test_the_lock_folder_is_created(tmp_path: Path) -> None:
    """A data directory that does not exist yet is created for the lock."""
    data_dir = tmp_path / "data"

    with WriteLock(data_dir).held():
        assert data_dir.is_dir()


def test_two_spellings_of_the_folder_are_one_lock(tmp_path: Path) -> None:
    """A folder named through `..` is the same lock, so its holder does not wait on itself."""
    data_dir = tmp_path / "data"
    other_spelling = data_dir / ".." / "data"

    with WriteLock(data_dir, SHORT_SECONDS).held(), WriteLock(other_spelling, SHORT_SECONDS).held():
        pass


@pytest.mark.skipif(sys.platform == "win32", reason="Windows does not fork")
def test_a_forked_process_takes_the_lock_afresh(tmp_path: Path) -> None:
    """A child forked after the lock was used takes it with its own locks."""
    with WriteLock(tmp_path, SHORT_SECONDS).held():
        pass

    child = os.fork()
    if child == 0:
        try:
            with WriteLock(tmp_path, SHORT_SECONDS).held():
                os._exit(0)
        except BaseException:
            os._exit(1)
    _, status = os.waitpid(child, 0)

    assert os.waitstatus_to_exitcode(status) == 0
