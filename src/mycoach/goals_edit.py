"""The Goals section as the athlete saves it on the profile page: every target race.

The section is saved whole, so a race left out is removed, the last A race included: the
season then has no phases until another A race is added. A race may not be added or
moved to a day before today; a race recorded on a past day stays, and may still be
renamed or reprioritised, as a race just run stays in the file until the athlete removes
it.
"""

import datetime as dt
from typing import Final, Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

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

    @model_validator(mode="after")
    def _each_once(self) -> Self:
        """Refuse a race listed twice: the same name on the same day.

        Returns:
            The section, unchanged.

        Raises:
            ValueError: A race is listed twice; the second listing is named.
        """
        seen: set[tuple[str, dt.date]] = set()
        for index, race in enumerate(self.races):
            key = (race.name, race.date)
            if key in seen:
                raise ValueError(f"races.{index}: the same race is listed twice")
            seen.add(key)
        return self

    def new_races_before(self, today: dt.date, recorded: list[TargetRace]) -> list[str]:
        """Name the races added or moved to a day before today, which cannot be goals.

        A race on a past day is kept when a recorded race holds that day: it is the race
        just run, whatever else the athlete changed about it.

        Args:
            today: The athlete's today.
            recorded: The races recorded before the save.

        Returns:
            The field of each, such as `races.2.date`, in the order of the section.
        """
        recorded_days = {race.date for race in recorded}
        return [
            f"races.{index}.date"
            for index, race in enumerate(self.races)
            if race.date < today and race.date not in recorded_days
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
