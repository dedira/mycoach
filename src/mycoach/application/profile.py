"""Profile operation: what the coach reads about the athlete, by section.

Each private file is read once, with the model the coach reads it with. A file that
does not exist leaves its values missing; one that exists but cannot be read is logged
and named in its section, with the keys it lacks, and the other sections still show.
"""

import datetime as dt
import logging
from pathlib import Path

from pydantic import BaseModel, ValidationError

from mycoach.application.settings import (
    constraints_path,
    health_path,
    heart_rate_path,
    interaction_path,
    races_path,
    references_path,
    rules_directory,
    sports_path,
)
from mycoach.application.training import recorded_activities
from mycoach.athlete_health import AthleteHealth
from mycoach.athlete_interaction import AthleteInteraction
from mycoach.athlete_profile import (
    AthleteProfile,
    constraints_section,
    goals_section,
    morphology_section,
)
from mycoach.athlete_sports import AthleteSports
from mycoach.constraints import AthleteConstraints
from mycoach.errors import MyCoachError
from mycoach.heart_rate import HeartRateProfile
from mycoach.planning_rules import PlanningRules
from mycoach.profile_health import health_section
from mycoach.profile_interaction import interaction_section
from mycoach.profile_performance import performance_section
from mycoach.profile_reading import JsonObject, StoredFile
from mycoach.profile_sports import ProfileSection, profile_section, usual_running_km
from mycoach.races import TargetRaces
from mycoach.training_zones import ZoneReferences, ZoneRules, training_zones_section

LOGGER = logging.getLogger(__name__)

MISSING_KEY = "missing"
"""Type pydantic gives the error of a required key absent from a file."""


def athlete_profile() -> AthleteProfile:
    """Read every section of the profile from the athlete's private files.

    Returns:
        The sections, each saying what it could not show.

    Raises:
        ConfigurationError: A zone rule or planning rule file is missing or invalid.
    """
    references = _stored(references_path(), JsonObject)
    performance = performance_section(_stored(heart_rate_path(), HeartRateProfile), references)
    zone_references = ZoneReferences(
        resting_bpm=performance.resting_heart_rate_bpm,
        max_bpm=performance.max_heart_rate_bpm,
        maximal_aerobic_speed_kmh=performance.maximal_aerobic_speed_kmh,
        threshold_power_w=performance.threshold_power_w,
        lacking=[m.value for m in performance.missing] + performance.unreadable_values,
    )
    return AthleteProfile(
        profile=_profile_section(),
        morphology=morphology_section(references),
        performance=performance,
        training_zones=training_zones_section(zone_references, ZoneRules.load(rules_directory())),
        goals=goals_section(_stored(races_path(), TargetRaces)),
        constraints=constraints_section(_stored(constraints_path(), AthleteConstraints)),
        health=health_section(_stored(health_path(), AthleteHealth)),
        interaction=interaction_section(_stored(interaction_path(), AthleteInteraction)),
    )


def _stored[T: BaseModel](path: Path, model: type[T]) -> StoredFile[T]:
    """Read one private file into its model.

    Args:
        path: The file.
        model: The model the coach reads it with.

    Returns:
        The file read, empty when it does not exist or cannot be read.
    """
    if not path.exists():
        return StoredFile[T](name=path.name, content=None, is_unreadable=False)
    try:
        content = model.model_validate_json(path.read_bytes())
    except OSError as error:
        LOGGER.warning("The profile cannot read %s: %s", path, type(error).__name__)
        return StoredFile[T](name=path.name, content=None, is_unreadable=True)
    except ValidationError as error:
        LOGGER.warning("The profile cannot read %s: %s errors", path, error.error_count())
        lacking = [
            str(found["loc"][0])
            for found in error.errors()
            if found["type"] == MISSING_KEY and found["loc"]
        ]
        return StoredFile[T](name=path.name, content=None, is_unreadable=True, missing_keys=lacking)
    return StoredFile[T](name=path.name, content=content, is_unreadable=False)


def _profile_section() -> ProfileSection:
    """Build the Profile section, the running volume computed from the recorded activities.

    Activities that cannot be read are logged and leave the running volume unreadable,
    so the other values of the page still show.

    Returns:
        The section.

    Raises:
        ConfigurationError: The planning rules cannot be read.
    """
    rules = PlanningRules.load(rules_directory())
    sports = _stored(sports_path(), AthleteSports)
    try:
        activities = recorded_activities()
    except MyCoachError:
        LOGGER.exception("The profile cannot read the recorded activities")
        return profile_section(sports, None, is_volume_unreadable=True)
    volume = usual_running_km(activities, dt.datetime.now().astimezone().date(), rules)
    return profile_section(sports, volume, is_volume_unreadable=False)
