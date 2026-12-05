"""Where the product reads and writes, from the environment, with a default for each."""

import os
from pathlib import Path

from mycoach.errors import ConfigurationError
from mycoach.write_lock import WriteLock

DATA_DIR_ENV = "MYCOACH_DATA_DIR"
"""Environment variable overriding the data directory."""

DEFAULT_DATA_DIR = Path("data")
"""Data directory used when the environment variable is not set. Ignored by git."""

RULES_DIR_ENV = "MYCOACH_RULES_DIR"
"""Environment variable overriding the coaching rules folder."""

DEFAULT_RULES_DIR = Path("knowledge/rules")
"""Coaching rules folder used when the environment variable is not set."""

KNOWLEDGE_DIR_ENV = "MYCOACH_KNOWLEDGE_DIR"
"""Environment variable overriding the knowledge folder."""

DEFAULT_KNOWLEDGE_DIR = Path("knowledge")
"""Knowledge folder used when the environment variable is not set."""

HEART_RATE_ENV = "MYCOACH_HEART_RATE"
"""Environment variable overriding the heart rate profile file."""

DEFAULT_HEART_RATE = Path("private/heart_rate.json")
"""Heart rate profile used when the environment variable is not set."""

RACES_ENV = "MYCOACH_RACES"
"""Environment variable overriding the athlete's races file."""

DEFAULT_RACES = Path("private/races.json")
"""Races file used when the environment variable is not set."""

REFERENCES_ENV = "MYCOACH_TRAINING_REFERENCES"
"""Environment variable overriding the athlete's training references file."""

DEFAULT_REFERENCES = Path("private/training-references.json")
"""Training references file used when the environment variable is not set."""

CONSTRAINTS_ENV = "MYCOACH_CONSTRAINTS"
"""Environment variable overriding the athlete's constraints file."""

DEFAULT_CONSTRAINTS = Path("private/constraints.json")
"""Constraints file used when the environment variable is not set."""

SPORTS_ENV = "MYCOACH_SPORTS"
"""Environment variable overriding the athlete's sports file."""

DEFAULT_SPORTS = Path("private/sports.json")
"""Sports file used when the environment variable is not set."""

HEALTH_ENV = "MYCOACH_HEALTH"
"""Environment variable overriding the athlete's health file."""

DEFAULT_HEALTH = Path("private/health.json")
"""Health file used when the environment variable is not set."""

INTERACTION_ENV = "MYCOACH_INTERACTION"
"""Environment variable overriding the athlete's interaction file."""

DEFAULT_INTERACTION = Path("private/interaction.json")
"""Interaction file used when the environment variable is not set."""

API_HOST_ENV = "MYCOACH_API_HOST"
"""Environment variable overriding the interface the API server binds."""

DEFAULT_API_HOST = "127.0.0.1"
"""Interface bound when the variable is not set: this computer only."""

API_PORT_ENV = "MYCOACH_API_PORT"
"""Environment variable overriding the port the API server listens on."""

DEFAULT_API_PORT = 8000
"""Port used when the variable is not set."""

HIGHEST_PORT = 65535
"""Highest TCP port number."""

IDENTIFIERS_ENV = "MYCOACH_IDENTIFIERS"
"""Environment variable overriding the personal identifiers file."""

DEFAULT_IDENTIFIERS = Path("private/identifiers.json")
"""Personal identifiers file used when the environment variable is not set."""


def _path(variable: str, default: Path) -> Path:
    """Read a path from the environment.

    Args:
        variable: The environment variable.
        default: The path used when the variable is not set.

    Returns:
        The path.
    """
    return Path(os.environ.get(variable, default))


def data_directory() -> Path:
    """Locate the data directory.

    Returns:
        The directory named by `DATA_DIR_ENV`, or `DEFAULT_DATA_DIR`.
    """
    return _path(DATA_DIR_ENV, DEFAULT_DATA_DIR)


def write_lock() -> WriteLock:
    """Give the lock every write to the data takes, shared by every writer.

    Returns:
        The write lock of the data directory.
    """
    return WriteLock(data_directory())


def rules_directory() -> Path:
    """Locate the coaching rules folder.

    Returns:
        The folder named by `RULES_DIR_ENV`, or `DEFAULT_RULES_DIR`.
    """
    return _path(RULES_DIR_ENV, DEFAULT_RULES_DIR)


def knowledge_directory() -> Path:
    """Locate the knowledge folder.

    Returns:
        The folder named by `KNOWLEDGE_DIR_ENV`, or `DEFAULT_KNOWLEDGE_DIR`.
    """
    return _path(KNOWLEDGE_DIR_ENV, DEFAULT_KNOWLEDGE_DIR)


def heart_rate_path() -> Path:
    """Locate the heart rate profile.

    Returns:
        The file named by `HEART_RATE_ENV`, or `DEFAULT_HEART_RATE`.
    """
    return _path(HEART_RATE_ENV, DEFAULT_HEART_RATE)


def races_path() -> Path:
    """Locate the athlete's races file.

    Returns:
        The file named by `RACES_ENV`, or `DEFAULT_RACES`.
    """
    return _path(RACES_ENV, DEFAULT_RACES)


def references_path() -> Path:
    """Locate the athlete's training references file.

    Returns:
        The file named by `REFERENCES_ENV`, or `DEFAULT_REFERENCES`.
    """
    return _path(REFERENCES_ENV, DEFAULT_REFERENCES)


def constraints_path() -> Path:
    """Locate the athlete's constraints file.

    Returns:
        The file named by `CONSTRAINTS_ENV`, or `DEFAULT_CONSTRAINTS`.
    """
    return _path(CONSTRAINTS_ENV, DEFAULT_CONSTRAINTS)


def identifiers_path() -> Path:
    """Locate the personal identifiers file.

    Returns:
        The file named by `IDENTIFIERS_ENV`, or `DEFAULT_IDENTIFIERS`.
    """
    return _path(IDENTIFIERS_ENV, DEFAULT_IDENTIFIERS)


def required_secret(variable: str, hint: str) -> str:
    """Read a secret the operation cannot run without.

    Args:
        variable: The environment variable holding it.
        hint: Where the athlete gets it, said when it is missing.

    Returns:
        The secret, stripped of surrounding whitespace.

    Raises:
        ConfigurationError: The variable is missing or empty.
    """
    secret = os.environ.get(variable, "").strip()
    if not secret:
        raise ConfigurationError(f"{variable} is not set: {hint}")
    return secret


def api_host() -> str:
    """Read the interface the API server binds.

    Returns:
        The interface named by `API_HOST_ENV`, or `DEFAULT_API_HOST`.
    """
    return os.environ.get(API_HOST_ENV, DEFAULT_API_HOST)


def api_port() -> int:
    """Read the port the API server listens on.

    Returns:
        The port named by `API_PORT_ENV`, or `DEFAULT_API_PORT`.

    Raises:
        ConfigurationError: The variable is not a port number.
    """
    value = os.environ.get(API_PORT_ENV, str(DEFAULT_API_PORT))
    is_port = value.isascii() and value.isdecimal() and 0 < int(value) <= HIGHEST_PORT
    if not is_port:
        raise ConfigurationError(f"{API_PORT_ENV} must be a port number, got {value!r}")
    return int(value)


WEB_DIR_ENV = "MYCOACH_WEB_DIR"
"""Environment variable overriding the folder of the built web app."""

DEFAULT_WEB_DIR = Path("web/dist")
"""Built web app used when the environment variable is not set, written by `mise run web:build`."""

WEB_ENTRY_PAGE = "index.html"
"""Page every path of the web app opens, the app choosing the screen from the path."""


def web_directory() -> Path:
    """Locate the built web app the API serves.

    Returns:
        The folder named by `WEB_DIR_ENV`, or `DEFAULT_WEB_DIR`.

    Raises:
        ConfigurationError: The folder holds no entry page: the app is not built.
    """
    directory = _path(WEB_DIR_ENV, DEFAULT_WEB_DIR)
    is_built = (directory / WEB_ENTRY_PAGE).is_file()
    if not is_built:
        raise ConfigurationError(
            f"{directory} holds no {WEB_ENTRY_PAGE}: build the web app with mise run web:build"
        )
    return directory


def sports_path() -> Path:
    """Locate the athlete's sports file.

    Returns:
        The file named by `SPORTS_ENV`, or `DEFAULT_SPORTS`.
    """
    return _path(SPORTS_ENV, DEFAULT_SPORTS)


def health_path() -> Path:
    """Locate the athlete's health file.

    Returns:
        The file named by `HEALTH_ENV`, or `DEFAULT_HEALTH`.
    """
    return _path(HEALTH_ENV, DEFAULT_HEALTH)


def interaction_path() -> Path:
    """Locate the athlete's interaction file.

    Returns:
        The file named by `INTERACTION_ENV`, or `DEFAULT_INTERACTION`.
    """
    return _path(INTERACTION_ENV, DEFAULT_INTERACTION)
