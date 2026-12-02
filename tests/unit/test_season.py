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
