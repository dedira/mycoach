"""The model gateway every operation uses, wired from the environment."""

from pathlib import Path

from mycoach.application.settings import (
    data_directory,
    identifiers_path,
    required_secret,
    write_lock,
)
from mycoach.model_gateway import ModelGateway
from mycoach.privacy import PersonalIdentifiers
from mycoach.providers.mistral import MistralLanguageModel
from mycoach.usage_log import LocalUsageLog

API_KEY_ENV = "MISTRAL_API_KEY"  # pragma: allowlist secret
"""Environment variable holding the Mistral API key."""

ENV_FILE_HINT = "put it in the .env file"
"""Where the athlete puts the key."""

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
        MistralLanguageModel(required_secret(API_KEY_ENV, ENV_FILE_HINT)),
        PersonalIdentifiers.load(identifiers_path()),
        LocalUsageLog(data_directory() / USAGE_LOG, write_lock()),
    )
