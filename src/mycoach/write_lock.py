"""The lock every write to the stores takes, so that two writers never interleave.

The server writes the files from several threads, and another process may write them at
the same time, such as a second server started by mistake, a test or a script. Every
write holds one lock: a lock file in the data directory, locked with the operating
system's own lock through filelock (`flock` on Linux and macOS, `LockFileEx` on
Windows), and a lock between the threads of this process, since the lock of the
operating system does not exclude threads of one process everywhere. Both are reentrant
for the thread that holds them, so an operation can hold the lock across a read and a
write while the stores it calls take it again.

Readers do not take the lock. The lock file is never read as data.
"""

import os
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from filelock import FileLock, Timeout

from mycoach.errors import ConfigurationError, WriteLockTimeoutError

LOCK_FILE = ".write.lock"
"""Name of the lock file in the data directory."""

DEFAULT_TIMEOUT_SECONDS = 30.0
"""How long a write waits for the lock. Writes hold it for milliseconds, and the final
check of a week proposal, which reads the inputs again, for about a second at most, so
waiting this long means another process stopped while holding it, or hangs."""

TRY_ONCE = 0.0
"""Timeout that makes filelock try to take its lock once, without waiting."""


@dataclass(frozen=True)
class _ProcessLocks:
    """The two locks of one lock file in this process.

    Attributes:
        threads: Excludes the other threads of this process.
        file: Excludes the other processes; reentrant, shared by the threads.
    """

    threads: threading.RLock
    file: FileLock


_LOCKS: dict[Path, _ProcessLocks] = {}
"""The locks of each lock file used by this process, by absolute path."""

_LOCKS_GUARD = threading.Lock()
"""Guards `_LOCKS` while a lock file is first used."""

if sys.platform != "win32":
    os.register_at_fork(after_in_child=_LOCKS.clear)


class WriteLock:
    """The write lock of one data directory."""

    def __init__(self, data_dir: Path, timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS) -> None:
        """Set the lock file and how long to wait for it.

        Args:
            data_dir: Data directory, such as `data/`; the lock file is created in it.
            timeout_seconds: How long to wait before giving up.
        """
        self._path = data_dir.resolve() / LOCK_FILE
        self._timeout_seconds = timeout_seconds

    @property
    def path(self) -> Path:
        """Give the lock file.

        Returns:
            Its absolute path.
        """
        return self._path

    @contextmanager
    def held(self) -> Iterator[None]:
        """Hold the lock while the block runs, waiting for it if another writer has it.

        Yields:
            Nothing; the lock is held until the block ends.

        Raises:
            WriteLockTimeoutError: Another writer held the lock for the whole timeout.
            ConfigurationError: The lock file or its folder cannot be created.
        """
        deadline = time.monotonic() + self._timeout_seconds
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise ConfigurationError(
                f"Cannot create the folder of the write lock {self._path}: {error}"
            ) from error
        locks = self._locks()
        if not locks.threads.acquire(timeout=self._timeout_seconds):
            raise self._timeout()
        try:
            try:
                locks.file.acquire(timeout=max(deadline - time.monotonic(), TRY_ONCE))
            except Timeout:
                raise self._timeout() from None
            except OSError as error:
                raise ConfigurationError(
                    f"Cannot create the write lock {self._path}: {error}"
                ) from error
            try:
                yield
            finally:
                locks.file.release()
        finally:
            locks.threads.release()

    def _locks(self) -> _ProcessLocks:
        """Find the locks of this lock file, creating them on first use.

        Returns:
            The locks.
        """
        with _LOCKS_GUARD:
            locks = _LOCKS.get(self._path)
            if locks is None:
                locks = _ProcessLocks(
                    threads=threading.RLock(),
                    file=FileLock(self._path, thread_local=False, fallback_to_soft=False),
                )
                _LOCKS[self._path] = locks
            return locks

    def _timeout(self) -> WriteLockTimeoutError:
        """Build the error raised when the lock stays taken.

        Returns:
            The error, naming the lock file.
        """
        return WriteLockTimeoutError(
            f"Another MyCoach process or request is still writing after "
            f"{self._timeout_seconds:g} s (lock {LOCK_FILE} in the data folder): try again, "
            f"and stop it if it hangs"
        )
