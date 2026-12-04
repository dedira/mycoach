"""Profile operation: what the coach reads about the athlete, by section.

Each private file is read once and validated into its typed model. A file that does not
exist leaves its values missing; one that exists but cannot be read is logged and named
in its section, and the other sections still show.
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
    HeartRateReferences,
    ProfileReferences,
    StoredFile,
    constraints_section,
    goals_section,
    morphology_section,
    performance_section,
)
from mycoach.constraints import AthleteConstraints
from mycoach.races import TargetRaces

LOGGER = logging.getLogger(__name__)


def athlete_profile() -> AthleteProfile:
    """Read every section of the profile from the athlete's private files.

    Returns:
        The sections, each saying what it could not show.
    """
    references = _stored(references_path(), ProfileReferences)
    return AthleteProfile(
        morphology=morphology_section(references),
        performance=performance_section(
            _stored(heart_rate_path(), HeartRateReferences), references
        ),
        goals=goals_section(_stored(races_path(), TargetRaces)),
        constraints=constraints_section(_stored(constraints_path(), AthleteConstraints)),
    )


def _stored[T: BaseModel](path: Path, model: type[T]) -> StoredFile[T]:
    """Read one private file into its model.

    Args:
        path: The file.
        model: The model its content must match.

    Returns:
        The file read, empty when it does not exist or cannot be read.
    """
    if not path.is_file():
        return StoredFile[T](name=path.name, content=None, is_unreadable=False)
    try:
        content = model.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as error:
        LOGGER.warning("The profile cannot read %s: %s", path, type(error).__name__)
        return StoredFile[T](name=path.name, content=None, is_unreadable=True)
    return StoredFile[T](name=path.name, content=content, is_unreadable=False)
