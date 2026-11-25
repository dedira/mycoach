"""The model gateway the command line entry points use, wired from the environment."""

import os
from pathlib import Path

from mycoach.cli.settings import data_directory
from mycoach.errors import ConfigurationError
from mycoach.model_gateway import ModelGateway
from mycoach.privacy import PersonalIdentifiers
from mycoach.providers.mistral import MistralLanguageModel
from mycoach.usage_log import LocalUsageLog

API_KEY_ENV = "MISTRAL_API_KEY"  # pragma: allowlist secret
"""Environment variable holding the Mistral API key."""

IDENTIFIERS_ENV = "MYCOACH_IDENTIFIERS"
"""Environment variable overriding the personal identifiers file."""

DEFAULT_IDENTIFIERS = Path("private/identifiers.json")
"""Personal identifiers file used when the environment variable is not set."""

USAGE_LOG = Path("usage/model_usage.jsonl")
"""Token usage log, under the data directory."""


def model_gateway() -> ModelGateway:
    """Wire the gateway to Mistral, with the athlete's identifiers and the usage log.

    Returns:
        The gateway.

    Raises:
        ConfigurationError: The API key is missing, or the identifiers file is invalid.
    """
    return ModelGateway(
        MistralLanguageModel(_read_api_key()),
        PersonalIdentifiers.load(_identifiers_path()),
        LocalUsageLog(data_directory() / USAGE_LOG),
    )


def _read_api_key() -> str:
    """Read the Mistral API key from the environment.

    Returns:
        The key, stripped of surrounding whitespace.

    Raises:
        ConfigurationError: The variable is missing or empty.
    """
    api_key = os.environ.get(API_KEY_ENV, "").strip()
    if not api_key:
        raise ConfigurationError(f"{API_KEY_ENV} is not set: put it in the .env file")
    return api_key


def _identifiers_path() -> Path:
    """Locate the personal identifiers file.

    Returns:
        The file named by `IDENTIFIERS_ENV`, or `DEFAULT_IDENTIFIERS`.
    """
    return Path(os.environ.get(IDENTIFIERS_ENV, DEFAULT_IDENTIFIERS))
