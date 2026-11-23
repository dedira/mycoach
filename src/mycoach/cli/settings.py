"""Settings shared by the command line entry points, read from the environment."""

import os
from pathlib import Path

DATA_DIR_ENV = "MYCOACH_DATA_DIR"
"""Environment variable overriding the data directory."""

DEFAULT_DATA_DIR = Path("data")
"""Data directory used when the environment variable is not set. Ignored by git."""

EXIT_OK = 0
"""Process exit code of a successful command."""

EXIT_ERROR = 1
"""Process exit code of a failed command."""


def data_directory() -> Path:
    """Locate the data directory.

    Returns:
        The directory named by `DATA_DIR_ENV`, or `DEFAULT_DATA_DIR`.
    """
    return Path(os.environ.get(DATA_DIR_ENV, DEFAULT_DATA_DIR))


RULES_DIR_ENV = "MYCOACH_RULES_DIR"
"""Environment variable overriding the coaching rules folder."""

DEFAULT_RULES_DIR = Path("knowledge/rules")
"""Coaching rules folder used when the environment variable is not set."""


def rules_directory() -> Path:
    """Locate the coaching rules folder.

    Returns:
        The folder named by `RULES_DIR_ENV`, or `DEFAULT_RULES_DIR`.
    """
    return Path(os.environ.get(RULES_DIR_ENV, DEFAULT_RULES_DIR))
