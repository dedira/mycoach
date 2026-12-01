"""What the training operations read: activities, recorded facts, rules and heart rate profile."""

from datetime import datetime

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
from mycoach.facts import Fact
from mycoach.heart_rate import HeartRateProfile
from mycoach.journal import LocalJournal
from mycoach.load import LoadSummary, SessionLoad, load_summary, session_loads
from mycoach.performance_references import PerformanceReferences
from mycoach.rules import LoadRules
from mycoach.sources.garmin_personal_api import SOURCE_NAME, parse_activity
from mycoach.store import LocalActivityStore

REFERENCES_ADAPTER: TypeAdapter[dict[str, JsonValue]] = TypeAdapter(dict[str, JsonValue])
"""Reads the training references as a JSON object, whatever its keys."""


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


class LoadReading(LoadSummary):
    """The load up to today, with where the heart rate profile is looked for.

    Attributes:
        heart_rate_profile_missing_at: The file the heart rate profile is read from, when
            it does not exist and the cross-check is off; None when the profile was read.
    """

    heart_rate_profile_missing_at: str | None


def current_load() -> LoadReading:
    """Compute the load up to today, naming the heart rate profile file when it is missing.

    Returns:
        The load.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    summary = current_summary()
    missing = None if summary.heart_rate_profile_known else str(heart_rate_path())
    return LoadReading(**dict(summary), heart_rate_profile_missing_at=missing)


def current_summary() -> LoadSummary:
    """Compute the load up to today from everything stored.

    Returns:
        The summary.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    stored = _stored_inputs()
    return load_summary(
        stored.activities,
        stored.facts,
        stored.profile,
        stored.references,
        stored.rules,
        datetime.now().astimezone().date(),
    )


def every_session() -> list[SessionLoad]:
    """Compute the load of every session stored up to today, recorded or only reported.

    Returns:
        The loads, oldest first, none after today on the server's clock.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    stored = _stored_inputs()
    today = datetime.now().astimezone().date()
    loads = session_loads(
        stored.activities, stored.facts, stored.profile, stored.references, stored.rules
    )
    return [load for load in loads if load.day <= today]


class _StoredInputs(BaseModel):
    """What the load is computed from, as stored.

    Attributes:
        activities: The plausible recorded activities.
        facts: The facts recorded from the athlete, oldest first.
        profile: The heart rate profile, None when the athlete wrote none.
        references: The performance references, None when the athlete wrote none.
        rules: The coaching rules.
    """

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    activities: list[Activity]
    facts: list[Fact]
    profile: HeartRateProfile | None
    references: PerformanceReferences | None
    rules: LoadRules


def _stored_inputs() -> _StoredInputs:
    """Read what the load is computed from.

    Returns:
        The inputs.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    return _StoredInputs(
        activities=recorded_activities(),
        facts=LocalJournal(data_directory(), write_lock()).facts(),
        profile=HeartRateProfile.load(heart_rate_path()),
        references=PerformanceReferences.load(references_path()),
        rules=LoadRules.load(rules_directory()),
    )
