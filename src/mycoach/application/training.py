"""What the training operations read: activities, recorded facts, rules and heart rate profile."""

from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, JsonValue, TypeAdapter, ValidationError

from mycoach.activities import Activity
from mycoach.application.settings import (
    data_directory,
    heart_rate_path,
    references_path,
    rules_directory,
    write_lock,
)
from mycoach.errors import ConfigurationError
from mycoach.heart_rate import HeartRateProfile
from mycoach.journal import LocalJournal
from mycoach.load import LoadSummary, load_summary
from mycoach.rules import LoadRules
from mycoach.sources.garmin_personal_api import SOURCE_NAME, parse_activity
from mycoach.store import LocalActivityStore

REFERENCES_ADAPTER: TypeAdapter[dict[str, JsonValue]] = TypeAdapter(dict[str, JsonValue])
"""Reads the training references as a JSON object, whatever its keys."""


class LoadOverview(BaseModel):
    """The load up to today, and where the heart rate profile is read from.

    Attributes:
        summary: The load.
        heart_rate_profile: The profile file, named when the profile is missing.
    """

    model_config = ConfigDict(frozen=True)

    summary: LoadSummary
    heart_rate_profile: Path


def load_overview() -> LoadOverview:
    """Compute the load up to today.

    Returns:
        The load and the profile file.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    return LoadOverview(summary=current_summary(), heart_rate_profile=heart_rate_path())


def training_references() -> dict[str, JsonValue] | None:
    """Read the athlete's training references, as they wrote them.

    Returns:
        The references, None when the athlete has not written the file.

    Raises:
        ConfigurationError: The file is not a JSON object.
    """
    path = references_path()
    if not path.is_file():
        return None
    try:
        return REFERENCES_ADAPTER.validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as error:
        raise ConfigurationError(f"Invalid training references {path}: {error}") from error


def recorded_activities() -> list[Activity]:
    """Read the plausible activities fetched from the activity source.

    Returns:
        The activities.

    Raises:
        MyCoachError: A stored payload cannot be read.
    """
    payloads = LocalActivityStore(data_directory(), SOURCE_NAME, write_lock()).plausible_payloads()
    return [parse_activity(payload) for payload in payloads]


def current_summary() -> LoadSummary:
    """Compute the load up to today from everything stored.

    Returns:
        The summary.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    return load_summary(
        recorded_activities(),
        LocalJournal(data_directory(), write_lock()).facts(),
        HeartRateProfile.load(heart_rate_path()),
        LoadRules.load(rules_directory()),
        datetime.now().astimezone().date(),
    )
