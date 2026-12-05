"""The check-ins on the body areas the athlete said painful.

The pain card asks for a check-in within 48 hours of the pain, then every 48 hours
while it lasts. The coach counts the days from the area's last episode; an area said
painful without that day, or with a day still to come, is checked in on every day.
"""

import datetime as dt

from pydantic import BaseModel, ConfigDict

from mycoach.athlete_health import AthleteHealth, BodyArea, HealthStatus
from mycoach.planning_rules import ConservativeMode


class PainCheckIn(BaseModel):
    """A painful body area the coach asks about today.

    Attributes:
        area: The body area.
        since: Its last episode, None when the athlete did not say it.
    """

    model_config = ConfigDict(frozen=True)

    area: BodyArea
    since: dt.date | None


def due_check_ins(
    health: AthleteHealth | None, today: dt.date, rule: ConservativeMode
) -> list[PainCheckIn]:
    """List the painful areas whose check-in falls today.

    Args:
        health: The health file, None when not saved.
        today: The athlete's current date.
        rule: The conservative mode rule, for the days between check-ins.

    Returns:
        One check-in per painful area due today, in the order of the file.
    """
    if health is None:
        return []
    return [
        PainCheckIn(area=entry.area, since=entry.last_episode)
        for entry in health.areas
        if entry.status is HealthStatus.PAINFUL
        and _is_check_in_day(entry.last_episode, today, rule)
    ]


def _is_check_in_day(episode: dt.date | None, today: dt.date, rule: ConservativeMode) -> bool:
    """Tell whether today is a check-in day of a painful area.

    Args:
        episode: Its last episode, None when not said.
        today: The athlete's current date.
        rule: The conservative mode rule.

    Returns:
        True every day when the episode is not said or still to come, which cannot be
        counted from; otherwise True on the episode's day and every few days after it.
    """
    if episode is None or episode > today:
        return True
    return (today - episode).days % rule.check_in_every_days == 0
