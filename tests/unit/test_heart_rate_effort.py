"""Tests of the effort estimated from a session's average heart rate."""

from datetime import date

import pytest

from mycoach.facts import Intensity
from mycoach.heart_rate import HeartRateProfile
from mycoach.heart_rate_effort import HeartRateEffort, estimated_band, heart_rate_effort
from mycoach.load import EffortSource, load_summary
from mycoach.rules import CoefficientSet, HeartRateReserveEffortBands
from tests.unit.test_load import PROFILE, RATED_EFFORT, RULES, TODAY, _activity, _fact

BANDS = RULES.heart_rate_bands
"""The real bounds of the repository."""

WITH_THRESHOLD = PROFILE.model_copy(update={"lactate_threshold_bpm": 162})
"""The invented profile, with a lactate threshold at 80 % of its reserve."""

RIDE_DAY = date(2030, 1, 30)
"""Day of the activities of the load tests."""


def _bpm(reserve_fraction: float) -> float:
    """Name the heart rate at a fraction of the invented profile's reserve.

    Args:
        reserve_fraction: The fraction.

    Returns:
        The heart rate.
    """
    return PROFILE.resting_bpm + reserve_fraction * (PROFILE.max_bpm - PROFILE.resting_bpm)


@pytest.mark.parametrize(
    ("fraction", "band"),
    [
        (0.2, Intensity.EASY),
        (0.39, Intensity.EASY),
        (0.40, Intensity.MODERATE),
        (0.79, Intensity.MODERATE),
        (0.80, Intensity.HIGH),
        (0.89, Intensity.HIGH),
        (0.90, Intensity.MAXIMAL),
        (1.0, Intensity.MAXIMAL),
    ],
)
def test_an_average_falls_in_its_band(fraction: float, band: Intensity) -> None:
    """Easy, moderate, high from the lactate threshold, maximal near the maximum."""
    assert estimated_band(_bpm(fraction), WITH_THRESHOLD, BANDS) is band


@pytest.mark.parametrize(
    ("fraction", "band"),
    [(0.59, Intensity.MODERATE), (0.6, None), (0.89, None), (0.9, Intensity.MAXIMAL)],
)
def test_without_a_threshold_the_dependent_range_is_not_estimated(
    fraction: float, band: Intensity | None
) -> None:
    """Where the band depends on the lactate threshold, an unknown one gives no estimate."""
    assert estimated_band(_bpm(fraction), PROFILE, BANDS) is band


@pytest.mark.parametrize(
    ("average", "profile"), [(None, PROFILE), (120.0, None), (45.0, PROFILE), (195.0, PROFILE)]
)
def test_no_estimate_without_heart_rate_profile_or_inside_reserve(
    average: float | None, profile: HeartRateProfile | None
) -> None:
    """No average, no profile, or an average outside the reserve: nothing is invented."""
    assert estimated_band(average, profile, BANDS) is None


def test_a_threshold_outside_the_reserve_is_refused() -> None:
    """The lactate threshold lies between the resting and maximum heart rates."""
    with pytest.raises(ValueError, match="lactate_threshold_bpm"):
        HeartRateProfile(
            max_bpm=190,
            resting_bpm=50,
            coefficient_set=CoefficientSet.MALE,
            lactate_threshold_bpm=195,
        )


def test_bounds_out_of_order_are_refused() -> None:
    """The rule's bounds rise from the lightest band to the hardest."""
    with pytest.raises(ValueError, match="increase"):
        HeartRateReserveEffortBands.model_validate(
            {
                **BANDS.model_dump(),
                "moderate_from_reserve_fraction": 0.7,
            }
        )


def test_an_unrated_activity_counts_its_estimated_band_with_its_range() -> None:
    """The load counts the middle of the band, marked as estimated from heart rate."""
    activity = _activity(RIDE_DAY, average_hr=_bpm(0.5))
    session = load_summary([activity], [], PROFILE, None, RULES, TODAY).sessions[0]
    moderate = RULES.anchors.moderate

    assert session.effort_source is EffortSource.HEART_RATE
    assert session.effort == moderate.rpe
    assert (session.lowest_effort, session.highest_effort) == (
        moderate.lowest_rpe,
        moderate.highest_rpe,
    )


def test_the_athletes_effort_replaces_the_estimate() -> None:
    """A rated effort, even given for an activity with heart rate, wins."""
    activity = _activity(RIDE_DAY, average_hr=_bpm(0.5))
    reports = [_fact(RIDE_DAY, effort=RATED_EFFORT)]
    session = load_summary([activity], reports, PROFILE, None, RULES, TODAY).sessions[0]

    assert session.effort_source is EffortSource.RATED
    assert session.effort == RATED_EFFORT


def test_a_level_given_by_the_athlete_replaces_the_estimate() -> None:
    """A level the athlete felt wins over a level read from heart rate."""
    activity = _activity(RIDE_DAY, average_hr=_bpm(0.5))
    reports = [_fact(RIDE_DAY, intensity=Intensity.HIGH)]
    session = load_summary([activity], reports, PROFILE, None, RULES, TODAY).sessions[0]

    assert session.effort_source is EffortSource.LEVEL


def test_a_threshold_outside_the_moderate_bounds_counts_as_unknown() -> None:
    """A threshold below the moderate bound, as a typo would give, never makes all high."""
    low_threshold = PROFILE.model_copy(update={"lactate_threshold_bpm": int(_bpm(0.3))})

    assert estimated_band(_bpm(0.5), low_threshold, BANDS) is Intensity.MODERATE
    assert estimated_band(_bpm(0.7), low_threshold, BANDS) is None


def test_the_window_totals_count_the_estimated_loads_apart() -> None:
    """Estimated loads are summed with their highest value, never lost nor mixed with ratings."""
    activity = _activity(RIDE_DAY, average_hr=_bpm(0.5))
    summary = load_summary([activity], [], PROFILE, None, RULES, TODAY)
    session = summary.sessions[0]
    moderate = RULES.anchors.moderate
    assert session.duration_minutes is not None

    assert summary.short.estimated_load == session.systemic_load
    assert summary.short.estimated_load_highest == session.duration_minutes * moderate.highest_rpe
    assert summary.short.rated_load == 0
    assert summary.short.sessions_without_load == 0


def test_the_heart_rate_effort_is_read_whatever_counts() -> None:
    """A rated ride with heart rate keeps the athlete's effort and carries its heart rate one."""
    ride = _activity(TODAY, average_hr=_bpm(0.5))
    rated = [_fact(TODAY, sport=None, effort=RATED_EFFORT)]

    [session] = load_summary([ride], rated, PROFILE, None, RULES, TODAY).sessions

    anchor = RULES.anchors.for_intensity(Intensity.MODERATE)
    assert (session.effort, session.effort_source) == (RATED_EFFORT, EffortSource.RATED)
    assert session.heart_rate_effort == HeartRateEffort(
        band=Intensity.MODERATE,
        effort=anchor.rpe,
        lowest=anchor.lowest_rpe,
        highest=anchor.highest_rpe,
    )


def test_no_heart_rate_effort_without_a_profile() -> None:
    """Without the athlete's heart rate profile, no band can be read."""
    assert heart_rate_effort(_bpm(0.5), None, RULES) is None
