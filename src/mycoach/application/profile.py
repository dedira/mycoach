"""Profile operation: what the coach reads about the athlete, by section.

Each private file is read once, with the model the coach reads it with. A file that
does not exist leaves its values missing; one that exists but cannot be read is logged
and named in its section, with the keys it lacks, and the other sections still show.
"""

import logging
from pathlib import Path

from pydantic import BaseModel, ValidationError

from mycoach.application.settings import (
    constraints_path,
    heart_rate_path,
    races_path,
    references_path,
)
from mycoach.athlete_profile import (
    AthleteProfile,
    JsonObject,
    StoredFile,
    constraints_section,
    goals_section,
    morphology_section,
    performance_section,
)
from mycoach.constraints import AthleteConstraints
from mycoach.heart_rate import HeartRateProfile
from mycoach.races import TargetRaces

LOGGER = logging.getLogger(__name__)

MISSING_KEY = "missing"
"""Type pydantic gives the error of a required key absent from a file."""


def athlete_profile() -> AthleteProfile:
    """Read every section of the profile from the athlete's private files.

    Returns:
        The sections, each saying what it could not show.
    """
    references = _stored(references_path(), JsonObject)
    return AthleteProfile(
        morphology=morphology_section(references),
        performance=performance_section(_stored(heart_rate_path(), HeartRateProfile), references),
        goals=goals_section(_stored(races_path(), TargetRaces)),
        constraints=constraints_section(_stored(constraints_path(), AthleteConstraints)),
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
        content = model.model_validate_json(path.read_text(encoding="utf-8"))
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
