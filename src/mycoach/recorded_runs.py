"""The recorded runs and the first day of the recorded history, read one way for all.

The planner's look-back windows and the profile's usual running volume both read the
runs from the recorded activities and the day the recorded history starts; reading them
here keeps the volume the profile shows the one the planner caps the week with.
"""

import datetime as dt
from collections.abc import Sequence

from mycoach.activities import METRES_PER_KILOMETRE, Activity, SportFamily
from mycoach.run_spikes import DatedRun


def recorded_runs(
    activities: Sequence[Activity], until: dt.date, since: dt.date = dt.date.min
) -> list[DatedRun]:
    """List the recorded runs with a distance, from one day to another.

    Args:
        activities: Every recorded activity.
        until: The last day, included.
        since: The first day, included; the first recorded by default.

    Returns:
        Each run, labelled by its activity identifier, in the order recorded.
    """
    return [
        DatedRun(
            day=a.start_local.date(),
            distance_km=a.distance_m / METRES_PER_KILOMETRE,
            label=a.source_id,
        )
        for a in activities
        if a.sport_family is SportFamily.RUNNING
        and a.distance_m
        and since <= a.start_local.date() <= until
    ]


def history_start(activities: Sequence[Activity], today: dt.date) -> dt.date | None:
    """Find the first day of the recorded history, up to today.

    Args:
        activities: Every recorded activity.
        today: The athlete's current date.

    Returns:
        The day of the first activity recorded up to today, None without any.
    """
    days = [a.start_local.date() for a in activities if a.start_local.date() <= today]
    return min(days) if days else None
