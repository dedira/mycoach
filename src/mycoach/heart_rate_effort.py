"""Effort estimated from a session's average heart rate, when the athlete gave none.

The average heart rate is placed in the athlete's heart rate reserve, then in one of
the four effort bands: easy, moderate, high from the athlete's lactate threshold, and
maximal near the maximum heart rate. The bounds are rules from a sourced card; the band
counts at its middle, with its range, as a level the athlete gives does.
"""

from mycoach.facts import Intensity
from mycoach.heart_rate import HeartRateProfile
from mycoach.rules import HeartRateReserveEffortBands


def estimated_band(
    average_bpm: float | None,
    profile: HeartRateProfile | None,
    bands: HeartRateReserveEffortBands,
) -> Intensity | None:
    """Place a session's average heart rate in an effort band.

    Args:
        average_bpm: Average heart rate of the session, None when not recorded.
        profile: The athlete's heart rate parameters, None when unknown.
        bands: Bounds of each band, as fractions of heart rate reserve.

    Returns:
        The band, or None when no effort can be estimated: no average heart rate, no
        profile, an average outside the athlete's reserve, or, without a known lactate
        threshold, an average in the range where the band depends on it.
    """
    if average_bpm is None or profile is None:
        return None
    reserve = profile.reserve_fraction(average_bpm)
    is_inside_profile = 0 <= reserve <= 1
    if not is_inside_profile:
        return None
    if reserve >= bands.maximal_from_reserve_fraction:
        return Intensity.MAXIMAL
    threshold_bpm = profile.lactate_threshold_bpm
    if threshold_bpm is not None and reserve >= profile.reserve_fraction(threshold_bpm):
        return Intensity.HIGH
    is_threshold_dependent = (
        threshold_bpm is None and reserve >= bands.unknown_without_threshold_from_reserve_fraction
    )
    if is_threshold_dependent:
        return None
    if reserve >= bands.moderate_from_reserve_fraction:
        return Intensity.MODERATE
    return Intensity.EASY
