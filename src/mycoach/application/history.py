"""Activities operation: every recorded activity, newest first, a page at a time.

Each activity comes with the effort the load counts for it and where that effort comes
from, and whether a rating can reach it, so the athlete can rate or correct any of them.
"""

import datetime as dt
import math

from pydantic import BaseModel, ConfigDict

from mycoach.activities import METRES_PER_KILOMETRE, SportFamily
from mycoach.application.training import session_history
from mycoach.debrief import rateable_activities
from mycoach.heart_rate_effort import HeartRateEffort
from mycoach.load import SECONDS_PER_MINUTE, EffortSource
from mycoach.rules import EffortRange

PAGE_SIZE = 20
"""Activities on one page, about three weeks of training."""


class ListedActivity(BaseModel):
    """One recorded activity, as the activities list shows it.

    Attributes:
        activity_id: Identifier of the activity, the one a rating names.
        start_local: When it started, in the athlete's time.
        name: Its name on the activity platform, None when it has none.
        sport: Sport key of the activity.
        sport_family: Broad sport group of that sport.
        duration_minutes: Its duration.
        distance_km: Its distance, None when the platform gave none.
        effort: Effort on the 0 to 10 scale the load counts, None when unknown.
        effort_source: Rated by the athlete, taken from a verbal level, estimated from a
            measure, or unknown.
        lowest_effort: Lowest effort a verbal level or the estimated band may mean,
            None otherwise.
        highest_effort: Highest effort a verbal level or the estimated band may mean,
            None otherwise.
        heart_rate_effort: The effort its average heart rate gives, shown beside the one
            that counts when another measure or the athlete's rating counts; None when no
            band its heart rate can place it in.
        rateable: True when a rating can reach it: it is alone of its family that day,
            in a family of one kind.
    """

    model_config = ConfigDict(frozen=True)

    activity_id: str
    start_local: dt.datetime
    name: str | None
    sport: str
    sport_family: SportFamily
    duration_minutes: float
    distance_km: float | None
    effort: int | None
    effort_source: EffortSource
    lowest_effort: int | None
    highest_effort: int | None
    heart_rate_effort: HeartRateEffort | None
    rateable: bool


class ActivityPage(BaseModel):
    """One page of the recorded activities, newest first.

    Attributes:
        activities: The activities of the page.
        page: Number of the page, the newest activities on page 1.
        page_count: Pages in all, at least 1.
        total: Recorded activities in all.
        first_day: Day of the oldest recorded activity, None when there is none.
        effort_bands: The efforts of the 0 to 10 scale each level covers, so a client
            shows an effort's level as the coach counts it.
    """

    model_config = ConfigDict(frozen=True)

    activities: list[ListedActivity]
    page: int
    page_count: int
    total: int
    first_day: dt.date | None
    effort_bands: list[EffortRange]


def activity_page(page: int) -> ActivityPage:
    """List one page of the recorded activities, newest first.

    Args:
        page: Number of the page, from 1; a page past the last one is empty.

    Returns:
        The page.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    history = session_history()
    recorded = sorted(history.recorded, key=lambda r: r.activity.start_local, reverse=True)
    rateable = {s.activity_id for s in rateable_activities(history.sessions)}
    first = (page - 1) * PAGE_SIZE
    listed = []
    for session in recorded[first : first + PAGE_SIZE]:
        activity, load = session.activity, session.load
        distance = activity.distance_m
        listed.append(
            ListedActivity(
                activity_id=activity.source_id,
                start_local=activity.start_local,
                name=activity.name,
                sport=activity.sport,
                sport_family=activity.sport_family,
                duration_minutes=activity.duration_s / SECONDS_PER_MINUTE,
                distance_km=None if distance is None else distance / METRES_PER_KILOMETRE,
                effort=load.effort,
                effort_source=load.effort_source,
                lowest_effort=load.lowest_effort,
                highest_effort=load.highest_effort,
                heart_rate_effort=load.heart_rate_effort,
                rateable=activity.source_id in rateable,
            )
        )
    return ActivityPage(
        activities=listed,
        page=page,
        page_count=max(1, math.ceil(len(recorded) / PAGE_SIZE)),
        total=len(recorded),
        first_day=recorded[-1].activity.start_local.date() if recorded else None,
        effort_bands=history.effort_bands,
    )
