"""Unit tests for the load engine: matching, effort, heart rate cross-check, spikes, sums."""

import math
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from mycoach.activities import Activity, SportFamily
from mycoach.facts import Fact, Intensity, SessionFact, SessionStatus, Sport, WaterPoloKind
from mycoach.heart_rate import HeartRateProfile
from mycoach.load import EffortSource, LoadOrigin, load_summary, session_loads
from mycoach.load_rules import LoadRules
from mycoach.report_matching import UnassignedReason, reports_reaching
from mycoach.rules import CoefficientSet

RULES = LoadRules.load(Path(__file__).parents[2] / "knowledge" / "rules")
"""The real coaching rules of the repository."""

PROFILE = HeartRateProfile(max_bpm=190, resting_bpm=50, coefficient_set=CoefficientSet.MALE)
"""Invented heart rate parameters."""

TODAY = date(2030, 1, 31)
"""Day of the summaries."""

RATED_EFFORT = 6
"""Effort the athlete rates in the tests."""


def _activity(
    day: date,
    family: SportFamily = SportFamily.RUNNING,
    minutes: float = 60,
    km: float | None = 10,
    average_hr: float | None = 120,
    identifier: str = "1",
) -> Activity:
    """Build an activity.

    Args:
        day: Day.
        family: Sport family.
        minutes: Duration.
        km: Distance.
        average_hr: Average heart rate.
        identifier: Activity identifier.

    Returns:
        The activity.
    """
    return Activity(
        source="test",
        source_id=identifier,
        name=None,
        sport=family.value,
        sport_family=family,
        start_local=datetime.combine(day, datetime.min.time()).replace(hour=8),
        duration_s=minutes * 60,
        moving_duration_s=None,
        distance_m=None if km is None else km * 1000,
        elevation_gain_m=100,
        elevation_loss_m=90,
        min_elevation_m=None,
        max_elevation_m=None,
        average_hr_bpm=average_hr,
        max_hr_bpm=None,
        normalized_power_w=None,
    )


def _fact(
    day: date | None,
    sport: Sport | None = Sport.RUNNING,
    status: SessionStatus = SessionStatus.REPORTED,
    effort: int | None = None,
    intensity: Intensity | None = None,
    minutes: int | None = None,
) -> SessionFact:
    """Build a session fact.

    Args:
        day: Day.
        sport: Sport named.
        status: Announced or reported.
        effort: Rated effort.
        intensity: Level.
        minutes: Duration.

    Returns:
        The fact.
    """
    return SessionFact(
        message_id="m",
        status=status,
        day=day,
        sport=sport,
        label=None,
        duration_minutes=minutes,
        intensity=intensity,
        effort=effort,
        in_group=None,
    )


def test_rated_effort_gives_srpe_and_wins_over_a_level() -> None:
    """A reported rating on the activity's day and sport makes its sRPE, before a level."""
    facts: list[Fact] = [
        _fact(TODAY, effort=RATED_EFFORT),
        _fact(TODAY, intensity=Intensity.EASY),
    ]

    (load,) = session_loads([_activity(TODAY)], facts, None, None, RULES)

    assert load.effort == RATED_EFFORT
    assert load.effort_source is EffortSource.RATED
    assert load.systemic_load == 60 * RATED_EFFORT


def test_announced_level_never_becomes_an_effort() -> None:
    """What the athlete expected adds no effort to the imported activity."""
    facts: list[Fact] = [
        _fact(TODAY, status=SessionStatus.ANNOUNCED, intensity=Intensity.HIGH, minutes=180)
    ]

    (load,) = session_loads([_activity(TODAY, minutes=150)], facts, None, None, RULES)

    assert load.effort_source is EffortSource.UNKNOWN
    assert load.systemic_load is None
    assert load.duration_minutes == 150


def test_report_of_another_sport_does_not_match() -> None:
    """A swim reported on the day of a run is its own session, not the run's effort."""
    facts: list[Fact] = [_fact(TODAY, sport=Sport.SWIMMING, effort=4, minutes=30)]

    loads = session_loads([_activity(TODAY)], facts, None, None, RULES)

    assert [load.origin for load in loads] == [LoadOrigin.RECORDED, LoadOrigin.REPORTED]
    assert loads[0].effort is None


def test_report_without_sport_matches_only_a_single_activity() -> None:
    """A rating without sport goes to the only activity of the day, never to one of two."""
    facts: list[Fact] = [_fact(TODAY, sport=None, effort=RATED_EFFORT)]
    alone = session_loads([_activity(TODAY)], facts, None, None, RULES)
    two = session_loads(
        [_activity(TODAY), _activity(TODAY, SportFamily.CYCLING, identifier="2")],
        facts,
        None,
        None,
        RULES,
    )

    assert alone[0].effort == RATED_EFFORT
    assert [load.origin for load in two] == [LoadOrigin.RECORDED, LoadOrigin.RECORDED]
    assert [load.effort for load in two] == [None, None]


def test_reported_level_without_activity_is_estimated_with_its_range() -> None:
    """A match reported with a level counts on the level's anchor, with its range."""
    facts: list[Fact] = [_fact(TODAY, sport=Sport.WATER_POLO, intensity=Intensity.HIGH, minutes=90)]
    anchor = RULES.anchors.high

    (load,) = session_loads([], facts, None, None, RULES)

    assert load.origin is LoadOrigin.REPORTED
    assert load.effort_source is EffortSource.LEVEL
    assert load.systemic_load == 90 * anchor.rpe
    assert (load.lowest_effort, load.highest_effort) == (anchor.lowest_rpe, anchor.highest_rpe)
    assert not load.on_foot


def test_trimp_follows_banister_and_needs_profile_and_heart_rate() -> None:
    """The cross-check uses the reserve fraction; without profile or heart rate it is off."""
    reserve = (120 - 50) / (190 - 50)
    coefficients = RULES.trimp.male
    expected = 60 * reserve * coefficients.weight * math.exp(coefficients.exponent * reserve)

    (with_profile,) = session_loads([_activity(TODAY)], [], PROFILE, None, RULES)
    (without_profile,) = session_loads([_activity(TODAY)], [], None, None, RULES)
    (without_hr,) = session_loads([_activity(TODAY, average_hr=None)], [], PROFILE, None, RULES)
    (below_rest,) = session_loads([_activity(TODAY, average_hr=40)], [], PROFILE, None, RULES)

    assert with_profile.trimp == pytest.approx(expected)
    assert without_profile.trimp is None
    assert without_hr.trimp is None
    assert below_rest.trimp is None


def test_only_activities_on_foot_carry_distance_and_elevation() -> None:
    """A ride has duration and heart rate, but no mechanical exposure."""
    (ride,) = session_loads([_activity(TODAY, SportFamily.CYCLING, km=40)], [], None, None, RULES)
    (hike,) = session_loads([_activity(TODAY, SportFamily.HIKING, km=12)], [], None, None, RULES)

    assert ride.distance_km is None
    assert ride.elevation_loss_m is None
    assert hike.on_foot
    assert hike.distance_km == 12
    assert not hike.is_run


def test_spike_is_a_run_longer_than_ratio_times_longest_recent_run() -> None:
    """A run over 110 % of the longest run of the previous 30 days is flagged."""
    activities = [
        _activity(TODAY - timedelta(days=10), km=20, identifier="old"),
        _activity(TODAY - timedelta(days=40), km=40, identifier="too-old"),
        _activity(TODAY - timedelta(days=2), SportFamily.HIKING, km=30, identifier="hike"),
        _activity(TODAY, km=23, identifier="new"),
    ]

    summary = load_summary(activities, [], None, None, RULES, TODAY)

    assert [(spike.activity_id, spike.previous_longest_km) for spike in summary.spikes] == [
        ("new", 20)
    ]


def test_run_without_earlier_run_is_reported_not_flagged() -> None:
    """A first run after a break has no reference: shown as not checked."""
    summary = load_summary(
        [_activity(TODAY, km=30, identifier="first")], [], None, None, RULES, TODAY
    )

    assert summary.spikes == []
    assert summary.runs_without_reference == ["first"]


def test_windows_sum_each_channel_and_count_what_is_unknown() -> None:
    """Short and long windows end today; unknown loads are counted, not guessed."""
    activities = [
        _activity(TODAY, identifier="today"),
        _activity(TODAY - timedelta(days=10), SportFamily.CYCLING, identifier="ride"),
        _activity(TODAY - timedelta(days=40), identifier="outside"),
    ]
    facts: list[Fact] = [_fact(TODAY, effort=RATED_EFFORT)]

    summary = load_summary(activities, facts, None, None, RULES, TODAY)

    assert summary.short.days == RULES.windows.short_days
    assert summary.short.sessions == 1
    assert summary.short.rated_load == 60 * RATED_EFFORT
    assert summary.long.sessions == 2
    assert summary.long.sessions_without_load == 1
    assert summary.long.foot_distance_km == 10
    assert not summary.heart_rate_profile_known


def test_session_told_twice_counts_once_with_the_latest_values() -> None:
    """A match reported, then rated later, is one session with the rated effort."""
    facts: list[Fact] = [
        _fact(TODAY, sport=Sport.WATER_POLO, intensity=Intensity.MODERATE, minutes=60),
        _fact(TODAY, sport=Sport.WATER_POLO, effort=RATED_EFFORT),
    ]

    (load,) = session_loads([], facts, None, None, RULES)

    assert load.duration_minutes == 60
    assert load.effort == RATED_EFFORT
    assert load.systemic_load == 60 * RATED_EFFORT


def test_report_fitting_two_runs_counts_nowhere_and_is_listed() -> None:
    """One rating for a day with two runs is not copied to both: it is listed instead."""
    activities = [_activity(TODAY, identifier="am"), _activity(TODAY, identifier="pm")]
    facts: list[Fact] = [_fact(TODAY, effort=RATED_EFFORT)]

    summary = load_summary(activities, facts, None, None, RULES, TODAY)

    assert [s.effort for s in summary.sessions] == [None, None]
    assert [(r.day, r.candidates) for r in summary.unassigned_reports] == [(TODAY, 2)]


def test_reported_session_without_day_is_counted_as_undated() -> None:
    """A session the athlete did not date adds nothing, and is counted."""
    summary = load_summary(
        [], [_fact(None, effort=RATED_EFFORT, minutes=30)], None, None, RULES, TODAY
    )

    assert summary.sessions == []
    assert summary.undated_reports == 1


def test_unknown_values_on_foot_are_counted_not_summed_as_zero() -> None:
    """A reported run has no distance: the total counts it as unknown."""
    facts: list[Fact] = [_fact(TODAY - timedelta(days=1), minutes=40, effort=RATED_EFFORT)]

    summary = load_summary([_activity(TODAY, km=None)], facts, None, None, RULES, TODAY)

    assert summary.short.foot_sessions == 2
    assert summary.short.foot_distance_km == 0
    assert summary.short.foot_sessions_without_distance == 2
    assert summary.short.foot_sessions_without_elevation == 1
    assert summary.short.foot_minutes == 100


def test_trimp_outside_the_profile_is_flagged() -> None:
    """An average heart rate below rest points to a wrong profile."""
    (load,) = session_loads([_activity(TODAY, average_hr=40)], [], PROFILE, None, RULES)

    assert load.trimp is None
    assert load.heart_rate_outside_profile


@pytest.mark.parametrize(
    ("days_ago", "in_short", "in_long"),
    [(6, True, True), (7, False, True), (27, False, True), (28, False, False)],
)
def test_windows_end_today_and_include_it(days_ago: int, in_short: bool, in_long: bool) -> None:
    """The 7 day window covers today and the 6 days before; the 28 day one, 27 before."""
    summary = load_summary(
        [_activity(TODAY - timedelta(days=days_ago))], [], None, None, RULES, TODAY
    )

    assert summary.short.sessions == int(in_short)
    assert summary.long.sessions == int(in_long)


@pytest.mark.parametrize(("days_ago", "flagged"), [(30, True), (31, False)])
def test_spike_looks_back_exactly_the_rule_window(days_ago: int, flagged: bool) -> None:
    """A run 30 days before is the reference; 31 days before is too old."""
    activities = [
        _activity(TODAY - timedelta(days=days_ago), km=10, identifier="old"),
        _activity(TODAY, km=12, identifier="new"),
    ]

    summary = load_summary(activities, [], None, None, RULES, TODAY)

    assert bool(summary.spikes) is flagged
    assert summary.runs_without_reference == ([] if flagged else ["new"])


def test_unnamed_report_folds_into_the_only_named_session_of_the_day() -> None:
    """A rating without sport, then the same session named, is one run with the latest rating."""
    facts: list[Fact] = [
        _fact(TODAY, sport=None, effort=RATED_EFFORT, minutes=60),
        _fact(TODAY, sport=Sport.RUNNING, effort=RATED_EFFORT + 1),
    ]

    (load,) = session_loads([], facts, None, None, RULES)

    assert load.sport == Sport.RUNNING
    assert load.on_foot
    assert load.duration_minutes == 60
    assert load.effort == RATED_EFFORT + 1


def test_unnamed_report_with_two_named_sessions_is_unassigned() -> None:
    """With a run and a swim reported that day, a rating without sport fits neither."""
    facts: list[Fact] = [
        _fact(TODAY, sport=Sport.RUNNING, minutes=40),
        _fact(TODAY, sport=Sport.SWIMMING, minutes=30),
        _fact(TODAY, sport=None, effort=RATED_EFFORT),
    ]

    summary = load_summary([], facts, None, None, RULES, TODAY)

    assert len(summary.sessions) == 2
    assert [r.candidates for r in summary.unassigned_reports] == [2]


def test_report_of_mixed_family_never_takes_an_activity() -> None:
    """A water-polo report is not tied to another activity of the mixed family."""
    facts: list[Fact] = [_fact(TODAY, sport=Sport.WATER_POLO, effort=8, minutes=90)]
    other = _activity(TODAY, SportFamily.OTHER, km=None)

    summary = load_summary([other], facts, None, None, RULES, TODAY)

    assert [s.effort for s in summary.sessions] == [None]
    assert [r.sport for r in summary.unassigned_reports] == [Sport.WATER_POLO]


def test_reported_hike_is_the_recorded_hike() -> None:
    """A hike told by the athlete rates the recorded hike, not a second session."""
    facts: list[Fact] = [_fact(TODAY, sport=Sport.HIKING, effort=4, minutes=180)]

    (load,) = session_loads([_activity(TODAY, SportFamily.HIKING)], facts, None, None, RULES)

    assert load.origin is LoadOrigin.RECORDED
    assert load.effort == 4


def test_latest_rating_wins_across_groups() -> None:
    """Ratings with and without sport for the same activity apply in message order."""
    facts: list[Fact] = [
        _fact(TODAY, sport=None, effort=6),
        _fact(TODAY, sport=Sport.RUNNING, effort=7),
        _fact(TODAY, sport=None, effort=8),
    ]

    (load,) = session_loads([_activity(TODAY)], facts, None, None, RULES)

    assert load.effort == 8


def test_announcement_fitting_two_runs_is_not_listed_as_unassigned() -> None:
    """An announcement adds nothing anyway, so it is not reported as not counted."""
    activities = [_activity(TODAY, identifier="am"), _activity(TODAY, identifier="pm")]
    facts: list[Fact] = [_fact(TODAY, status=SessionStatus.ANNOUNCED, minutes=60)]

    assert load_summary(activities, facts, None, None, RULES, TODAY).unassigned_reports == []


def test_level_reported_afterwards_rates_a_recorded_activity() -> None:
    """A level given after a recorded run estimates its effort, with the band's range."""
    facts: list[Fact] = [_fact(TODAY, intensity=Intensity.EASY)]

    (load,) = session_loads([_activity(TODAY)], facts, None, None, RULES)

    anchor = RULES.anchors.for_intensity(Intensity.EASY)
    assert load.effort_source is EffortSource.LEVEL
    assert load.effort == anchor.rpe
    assert (load.lowest_effort, load.highest_effort) == (anchor.lowest_rpe, anchor.highest_rpe)


def test_session_without_sport_is_counted_apart() -> None:
    """A reported session with no sport cannot count on foot, and is counted as such."""
    facts: list[Fact] = [_fact(TODAY, sport=None, effort=RATED_EFFORT, minutes=30)]

    summary = load_summary([], facts, None, None, RULES, TODAY)

    assert summary.short.sessions_without_sport == 1
    assert summary.short.foot_sessions == 0


def test_unnamed_report_with_an_activity_and_a_reported_session_is_unassigned() -> None:
    """A rating without sport fits the ride and the run without watch: it is listed."""
    facts: list[Fact] = [
        _fact(TODAY, sport=Sport.RUNNING, effort=4, minutes=30),
        _fact(TODAY, sport=None, effort=7),
    ]

    summary = load_summary(
        [_activity(TODAY, SportFamily.CYCLING, km=None)], facts, None, None, RULES, TODAY
    )

    assert [s.effort for s in summary.sessions] == [None, 4]
    assert [r.candidates for r in summary.unassigned_reports] == [2]


def test_two_sports_of_the_mixed_family_stay_two_sessions() -> None:
    """Water-polo and another sport of the same day are not merged."""
    facts: list[Fact] = [
        _fact(TODAY, sport=Sport.WATER_POLO, effort=8, minutes=90),
        _fact(TODAY, sport=Sport.OTHER, effort=3, minutes=45),
    ]

    loads = session_loads([], facts, None, None, RULES)

    assert sorted(load.systemic_load or 0 for load in loads) == [135, 720]


def test_unnamed_rating_among_announcements_counts_without_sport() -> None:
    """Announcements are no candidates: a rated session without sport still counts."""
    facts: list[Fact] = [
        _fact(TODAY, sport=Sport.RUNNING, status=SessionStatus.ANNOUNCED),
        _fact(TODAY, sport=Sport.SWIMMING, status=SessionStatus.ANNOUNCED),
        _fact(TODAY, sport=None, effort=RATED_EFFORT, minutes=60),
    ]

    summary = load_summary([], facts, None, None, RULES, TODAY)

    (load,) = summary.sessions
    assert load.sport is None
    assert not load.on_foot
    assert load.systemic_load == 60 * RATED_EFFORT
    assert summary.unassigned_reports == []


def test_rating_without_sport_on_a_day_with_an_unassigned_report_is_unassigned() -> None:
    """A later rating without sport does not land on the activity a match was kept from."""
    facts: list[Fact] = [
        _fact(TODAY, sport=Sport.WATER_POLO, effort=8, minutes=90),
        _fact(TODAY, sport=None, effort=5),
    ]
    other = _activity(TODAY, SportFamily.OTHER, km=None)

    summary = load_summary([other], facts, None, None, RULES, TODAY)

    assert [s.effort for s in summary.sessions] == [None]
    assert [r.reason for r in summary.unassigned_reports] == [
        UnassignedReason.MIXED_SPORT,
        UnassignedReason.SEVERAL_SESSIONS,
    ]


def test_the_reports_reaching_an_activity_are_found_by_day_and_sport() -> None:
    """A rating and a report without sport of its day reach the run; another day's do not."""
    run = _activity(TODAY, identifier="run")
    facts: list[Fact] = [
        _fact(TODAY, effort=RATED_EFFORT),
        _fact(TODAY - timedelta(days=1), effort=RATED_EFFORT),
        _fact(TODAY, sport=None, intensity=Intensity.EASY),
    ]

    assert reports_reaching([run], facts, "run") == [0, 2]


def test_a_report_that_fits_two_activities_reaches_neither() -> None:
    """Two runs that day: a rating cannot tell them apart, so neither has it."""
    runs = [_activity(TODAY, identifier="first"), _activity(TODAY, identifier="second")]
    facts: list[Fact] = [_fact(TODAY, effort=RATED_EFFORT)]

    assert reports_reaching(runs, facts, "first") == []


ADDED = uuid.UUID("00000000-0000-4000-8000-000000000001")
"""A water-polo session added from the activities table."""

ADDED_TOO = uuid.UUID("00000000-0000-4000-8000-000000000002")
"""Another one, the same day."""


def _added(session_id: uuid.UUID, minutes: int, effort: int, kind: WaterPoloKind | None) -> Fact:
    """Build a report of a water-polo session added from the table.

    Args:
        session_id: The session.
        minutes: Duration.
        effort: Rated effort.
        kind: Practice or match, None for a correction.

    Returns:
        The fact.
    """
    return _fact(TODAY, sport=Sport.WATER_POLO, effort=effort, minutes=minutes).model_copy(
        update={"session_id": session_id, "water_polo_kind": kind}
    )


def test_sessions_added_from_the_table_count_apart_from_any_other_report() -> None:
    """A practice and a match added the same day, and one told in the chat, are three."""
    facts: list[Fact] = [
        _fact(TODAY, sport=Sport.WATER_POLO, intensity=Intensity.HIGH, minutes=60),
        _added(ADDED, 90, RATED_EFFORT, WaterPoloKind.PRACTICE),
        _added(ADDED_TOO, 60, RATED_EFFORT, WaterPoloKind.MATCH),
    ]

    loads = session_loads([], facts, None, None, RULES)

    assert [(s.session_id, s.water_polo_kind, s.duration_minutes) for s in loads] == [
        (None, None, 60),
        (ADDED, WaterPoloKind.PRACTICE, 90),
        (ADDED_TOO, WaterPoloKind.MATCH, 60),
    ]


def test_a_correction_of_an_added_session_wins_and_keeps_its_kind() -> None:
    """The latest duration and effort count; the kind said when it was added stays."""
    facts: list[Fact] = [
        _added(ADDED, 90, 6, WaterPoloKind.PRACTICE),
        _added(ADDED, 75, 7, None),
    ]

    (load,) = session_loads([], facts, None, None, RULES)

    assert (load.water_polo_kind, load.systemic_load) == (WaterPoloKind.PRACTICE, 75 * 7)


def test_a_report_without_sport_still_rates_the_run_beside_an_added_session() -> None:
    """A session added from the table neither takes a rating without sport nor blurs it."""
    facts: list[Fact] = [
        _fact(TODAY, sport=None, effort=8),
        _added(ADDED, 90, RATED_EFFORT, WaterPoloKind.PRACTICE),
    ]

    loads = session_loads([_activity(TODAY)], facts, None, None, RULES)

    assert [(s.activity_id, s.session_id, s.effort) for s in loads] == [
        ("1", None, 8),
        (None, ADDED, RATED_EFFORT),
    ]


def test_a_report_without_sport_never_joins_an_added_session_alone() -> None:
    """Without another session that day, a rating without sport counts apart."""
    facts: list[Fact] = [
        _added(ADDED, 90, RATED_EFFORT, WaterPoloKind.PRACTICE),
        _fact(TODAY, sport=None, effort=9, minutes=30),
    ]

    loads = session_loads([], facts, None, None, RULES)

    assert sorted((str(s.session_id), s.effort) for s in loads) == [
        (str(ADDED), RATED_EFFORT),
        ("None", 9),
    ]
