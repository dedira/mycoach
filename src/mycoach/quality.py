"""Data quality checks that set aside activities whose measurements cannot be true.

A flagged activity is kept, but apart, so that no load or trend computation uses a
corrupted value. Checks only flag; they never correct a value.
"""

from enum import StrEnum

from mycoach.activities import Activity, SportFamily

LOWEST_PLAUSIBLE_ELEVATION_M = -100.0
"""Lowest elevation accepted. Land below it exists only around the Dead Sea (about -430 m);
anywhere else such a value comes from a barometric or terrain-model error."""

MAX_ELEVATION_GAIN_PER_KM = 200.0
"""Highest average elevation gain per kilometre accepted for a whole activity. The steepest
mountain races average about 100 to 150 m/km; only vertical-kilometre races exceed it."""

ELEVATION_GAIN_PER_EFFORT_KM = 100.0
"""Metres of elevation gain counted as one flat kilometre in the ITRA km-effort unit."""

MAX_FOOT_EFFORT_SPEED_KMH = 18.0
"""Highest km-effort speed accepted for a foot activity, in km-effort per moving hour.
Equivalent to a 33-minute flat 10 km, held throughout including every climb: out of reach
for amateur runners, so a higher value means the elevation gain is inflated."""

METRES_PER_KM = 1000.0
"""Metres in one kilometre."""

SECONDS_PER_HOUR = 3600.0
"""Seconds in one hour."""


class QualityIssue(StrEnum):
    """Reasons for setting an activity aside."""

    ELEVATION_BELOW_GROUND = "elevation_below_ground"
    ELEVATION_GAIN_TOO_STEEP = "elevation_gain_too_steep"
    EFFORT_SPEED_IMPOSSIBLE = "effort_speed_impossible"


def quality_issues(activity: Activity) -> list[QualityIssue]:
    """Find the implausible measurements of one activity.

    A check whose inputs are missing is skipped: a gap is reported elsewhere, not here.

    Args:
        activity: The activity to check.

    Returns:
        The issues found, empty when the activity looks plausible.
    """
    issues: list[QualityIssue] = []
    if _is_below_ground(activity):
        issues.append(QualityIssue.ELEVATION_BELOW_GROUND)
    if _is_too_steep(activity):
        issues.append(QualityIssue.ELEVATION_GAIN_TOO_STEEP)
    if _is_effort_speed_impossible(activity):
        issues.append(QualityIssue.EFFORT_SPEED_IMPOSSIBLE)
    return issues


def _is_below_ground(activity: Activity) -> bool:
    """Tell whether the lowest elevation is below any plausible ground level.

    Args:
        activity: The activity to check.

    Returns:
        True when the minimum elevation is known and implausibly low.
    """
    lowest = activity.min_elevation_m
    return lowest is not None and lowest < LOWEST_PLAUSIBLE_ELEVATION_M


def _is_too_steep(activity: Activity) -> bool:
    """Tell whether the average elevation gain per kilometre is implausible.

    Args:
        activity: The activity to check.

    Returns:
        True when distance and gain are known and the ratio is too high.
    """
    distance, gain = activity.distance_m, activity.elevation_gain_m
    if distance is None or distance <= 0 or gain is None:
        return False
    return gain / (distance / METRES_PER_KM) > MAX_ELEVATION_GAIN_PER_KM


def _is_effort_speed_impossible(activity: Activity) -> bool:
    """Tell whether a foot activity moved too fast for its elevation gain.

    Args:
        activity: The activity to check.

    Returns:
        True when the km-effort speed of a foot activity exceeds the plausible maximum.
    """
    distance, gain, moving = (
        activity.distance_m,
        activity.elevation_gain_m,
        activity.moving_duration_s,
    )
    is_foot = activity.sport_family is SportFamily.FOOT
    if not is_foot or distance is None or gain is None or moving is None or moving <= 0:
        return False
    effort_km = distance / METRES_PER_KM + gain / ELEVATION_GAIN_PER_EFFORT_KM
    return effort_km / (moving / SECONDS_PER_HOUR) > MAX_FOOT_EFFORT_SPEED_KMH
