"""The Constraints and availability section as the athlete saves it on the profile page.

The section is saved whole: every fixed commitment, weekly or dated, with the dates a
weekly one is skipped, the availability of each weekday, the facilities and the
preferred days. It is validated as the coach reads the constraints file, so a section
the planner could not read is refused naming its field. The memory writes the same file
when the athlete accepts a commitment told in the chat: each write holds the write lock,
and the last one wins.
"""

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict

from mycoach.constraints import (
    AthleteConstraints,
    Availability,
    DatedCommitment,
    Facilities,
    Preferences,
    WeeklyCommitment,
)

CONSTRAINTS_VERSION: Final[Literal[1]] = 1
"""Version of the constraints file the section writes."""


class ConstraintsEdit(BaseModel):
    """The Constraints and availability section as the athlete saves it.

    Attributes:
        weekly_commitments: Sessions fixed every week, with their skipped dates.
        dated_commitments: Sessions fixed on a date.
        availability: Usual availability of each weekday.
        facilities: Equipment and places.
        preferences: Preferred long-run and rest days.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    weekly_commitments: list[WeeklyCommitment]
    dated_commitments: list[DatedCommitment]
    availability: Availability
    facilities: Facilities
    preferences: Preferences


def constraints_of(edit: ConstraintsEdit) -> AthleteConstraints:
    """Give the constraints file as the section saves it, dated commitments soonest first.

    Args:
        edit: The section saved.

    Returns:
        The constraints file.
    """
    return AthleteConstraints(
        schema_version=CONSTRAINTS_VERSION,
        weekly_commitments=edit.weekly_commitments,
        dated_commitments=sorted(edit.dated_commitments, key=lambda commitment: commitment.date),
        availability=edit.availability,
        facilities=edit.facilities,
        preferences=edit.preferences,
    )
