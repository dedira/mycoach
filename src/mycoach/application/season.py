"""Season outline operation: where today sits between the athlete's A races."""

import datetime as dt

from mycoach.application.settings import races_path, rules_directory
from mycoach.races import TargetRaces
from mycoach.season import SeasonOutline, SeasonPhases, season_outline


def current_season() -> SeasonOutline:
    """Outline the season from today, around the races of the athlete's races file.

    Returns:
        The phases from today on, the current one and the next A race.

    Raises:
        MyCoachError: The races file or the phase rule cannot be read.
    """
    today = dt.datetime.now().astimezone().date()
    races = TargetRaces.load(races_path()).races
    return season_outline(races, SeasonPhases.load(rules_directory()), today)
