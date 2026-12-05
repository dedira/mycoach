"""The Goals section as the athlete saves it on the profile page: every target race.

The section is saved whole, so a race left out is removed, the last A race included: the
season then has no phases until another A race is added. A race may not be added or
changed to a day before today; one already recorded and kept unchanged stays, as a race
just run stays in the file until the athlete removes it.
"""

import datetime as dt
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict

from mycoach.races import TargetRace, TargetRaces

RACES_VERSION: Final[Literal[1]] = 1
"""Version of the races file the section writes."""


class GoalsEdit(BaseModel):
    """The Goals section as the athlete saves it.

    Attributes:
        races: Every race of the season, in any order; none to remove them all.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    races: list[TargetRace]

    def new_races_before(self, today: dt.date, recorded: list[TargetRace]) -> list[str]:
        """Name the races added or changed to a day before today, which cannot be goals.

        Args:
            today: The athlete's today.
            recorded: The races recorded before the save.

        Returns:
            The field of each, such as `races.2.date`, in the order of the section.
        """
        return [
            f"races.{index}.date"
            for index, race in enumerate(self.races)
            if race.date < today and race not in recorded
        ]


def races_of(edit: GoalsEdit) -> TargetRaces:
    """Give the races file as the Goals section saves it, soonest race first.

    Args:
        edit: The section saved.

    Returns:
        The races file.
    """
    return TargetRaces(
        schema_version=RACES_VERSION, races=sorted(edit.races, key=lambda race: race.date)
    )
