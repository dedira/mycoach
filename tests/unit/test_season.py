"""Unit tests for the season outline around the A races."""

import datetime as dt
from pathlib import Path

from mycoach.facts import Sport
from mycoach.races import RacePriority, TargetRace
from mycoach.season import PhaseKind, SeasonPhases, season_outline

RULES = SeasonPhases.load(Path(__file__).parents[2] / "knowledge" / "rules")
"""The real phase lengths: 8 weeks of build, 2 of taper, 2 of recovery or transition."""

SPRING = dt.date(2030, 4, 7)
"""Day of the invented spring race, a Sunday."""

SUMMER = dt.date(2030, 6, 30)
"""Day of the invented summer race, twelve weeks later."""


def _race(day: dt.date, name: str, priority: RacePriority = RacePriority.A) -> TargetRace:
    """Build an invented trail race.

    Args:
        day: Race day.
        name: Its name.
        priority: How much it matters.

    Returns:
        The race.
    """
    return TargetRace(
        name=name,
        sport=Sport.TRAIL_RUNNING,
        date=day,
        start=None,
        distance_km=43,
        climb_m=None,
        priority=priority,
    )


RACES = [_race(SPRING, "Spring"), _race(SUMMER, "Summer")]
"""Two A races twelve weeks apart."""

DECEMBER = dt.date(2029, 12, 3)
"""A Monday in the base, before the spring build."""


def test_a_double_peak_season_has_a_taper_ending_on_each_race_and_a_recovery_between() -> None:
    """Base, build, taper to spring, recovery, build, taper to summer, transition."""
    phases = [(p.kind, p.start, p.end) for p in season_outline(RACES, RULES, DECEMBER).phases]

    assert phases == [
        (PhaseKind.BASE, DECEMBER, dt.date(2030, 1, 27)),
        (PhaseKind.BUILD, dt.date(2030, 1, 28), dt.date(2030, 3, 24)),
        (PhaseKind.TAPER, dt.date(2030, 3, 25), SPRING),
        (PhaseKind.RECOVERY, dt.date(2030, 4, 8), dt.date(2030, 4, 21)),
        (PhaseKind.BUILD, dt.date(2030, 4, 22), dt.date(2030, 6, 16)),
        (PhaseKind.TAPER, dt.date(2030, 6, 17), SUMMER),
        (PhaseKind.TRANSITION, dt.date(2030, 7, 1), dt.date(2030, 7, 14)),
    ]


def test_the_build_starts_once_the_recovery_ends_when_the_races_are_close() -> None:
    """Six weeks apart, the second build is cut to start the day after the recovery."""
    close = [_race(SPRING, "Spring"), _race(SPRING + dt.timedelta(weeks=6), "Close")]

    phases = season_outline(close, RULES, SPRING).phases

    assert [p.kind for p in phases] == [
        PhaseKind.TAPER,
        PhaseKind.RECOVERY,
        PhaseKind.BUILD,
        PhaseKind.TAPER,
        PhaseKind.TRANSITION,
    ]
    recovery, build = phases[1], phases[2]
    assert build.start == recovery.end + dt.timedelta(days=1)
    assert build.end - build.start == dt.timedelta(days=13)


def test_today_in_the_build_says_the_phase_and_the_weeks_left() -> None:
    """Twelve weeks before the spring race, today is in its specific build."""
    today = SPRING - dt.timedelta(weeks=8)

    outline = season_outline(RACES, RULES, today)

    assert outline.current is not None
    assert (outline.current.kind, outline.current.race) == (PhaseKind.BUILD, "Spring")
    assert outline.next_race is not None
    assert (outline.next_race.name, outline.next_race.weeks_until) == ("Spring", 8)
    assert outline.next_race.days_until == 56


def test_b_and_c_races_shape_no_phase() -> None:
    """A B race in between changes nothing to the outline."""
    with_b = [*RACES, _race(dt.date(2030, 5, 18), "Local", RacePriority.B)]
    assert season_outline(with_b, RULES, DECEMBER) == season_outline(RACES, RULES, DECEMBER)


def test_once_the_last_race_and_its_transition_are_past_the_season_is_over() -> None:
    """No phase, no current one and no race ahead."""
    outline = season_outline(RACES, RULES, dt.date(2030, 8, 1))

    assert (outline.phases, outline.current, outline.next_race) == ([], None, None)


def test_the_transition_follows_the_last_race() -> None:
    """The day after the summer race, the transition runs for two weeks."""
    outline = season_outline(RACES, RULES, SUMMER + dt.timedelta(days=1))

    assert outline.current is not None
    assert outline.current.kind is PhaseKind.TRANSITION
    assert outline.current.end == SUMMER + dt.timedelta(weeks=2)
    assert outline.next_race is None


def test_a_phase_starts_on_its_own_first_day_even_before_today() -> None:
    """Inside the spring build, the build still starts eight weeks before the taper."""
    outline = season_outline(RACES, RULES, dt.date(2030, 3, 1))

    assert outline.current is not None
    assert (outline.current.kind, outline.current.start) == (PhaseKind.BUILD, dt.date(2030, 1, 28))


def test_on_race_day_the_taper_ends_and_no_week_is_left() -> None:
    """On race day, today is the taper's last day and the race is less than a week away."""
    outline = season_outline(RACES, RULES, SPRING)

    assert outline.current is not None
    assert (outline.current.kind, outline.current.end) == (PhaseKind.TAPER, SPRING)
    assert outline.next_race is not None
    assert (outline.next_race.weeks_until, outline.next_race.days_until) == (0, 0)


def test_a_close_second_race_keeps_its_whole_taper_and_the_recovery_ends_early() -> None:
    """Three weeks apart, the second taper keeps two weeks; the recovery gets one."""
    close = [_race(SPRING, "Spring"), _race(SPRING + dt.timedelta(weeks=3), "Close")]

    phases = season_outline(close, RULES, SPRING).phases

    assert [(p.kind, p.end - p.start + dt.timedelta(days=1)) for p in phases] == [
        (PhaseKind.TAPER, dt.timedelta(weeks=2)),
        (PhaseKind.RECOVERY, dt.timedelta(weeks=1)),
        (PhaseKind.TAPER, dt.timedelta(weeks=2)),
        (PhaseKind.TRANSITION, dt.timedelta(weeks=2)),
    ]


def test_two_races_on_the_same_day_end_the_season_once() -> None:
    """The second race of the day adds no phase but its transition."""
    twin = [_race(SPRING, "Spring"), _race(SPRING, "Twin")]

    phases = season_outline(twin, RULES, SPRING).phases

    assert [p.kind for p in phases] == [PhaseKind.TAPER, PhaseKind.TRANSITION]


def test_a_race_a_season_before_the_next_ends_with_a_transition() -> None:
    """A race a year before the next is followed by a transition, then a base."""
    seasons = [_race(SPRING - dt.timedelta(weeks=52), "Last year"), _race(SPRING, "Spring")]

    outline = season_outline(seasons, RULES, SPRING - dt.timedelta(weeks=51))

    assert [p.kind for p in outline.phases[:2]] == [PhaseKind.TRANSITION, PhaseKind.BASE]


def test_in_the_last_week_no_whole_week_is_left_and_the_days_are_counted() -> None:
    """Three days before the race, zero whole weeks and three days are left."""
    outline = season_outline(RACES, RULES, SPRING - dt.timedelta(days=3))

    assert outline.next_race is not None
    assert (outline.next_race.weeks_until, outline.next_race.days_until) == (0, 3)
