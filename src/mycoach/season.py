"""The season outline: where each day sits between the athlete's A races.

The phases are counted around each A race with the lengths of `rules/season-phases`: a
specific build, then a taper ending on race day, then a recovery, or a transition after
the last race. The base fills the days before a build. When two races are too close for
every phase, the later phase starts once the earlier one ends, so phases never overlap.
B and C races shape no phase.
"""

import datetime as dt
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, PositiveInt

from mycoach.days import DAYS_IN_WEEK
from mycoach.races import RacePriority, TargetRace
from mycoach.rules import Rule

ONE_DAY = dt.timedelta(days=1)
"""The step between two days."""


class SeasonPhases(Rule):
    """Lengths of the phases around an A race, in weeks."""

    FILE_NAME = "season-phases"

    build_weeks: PositiveInt
    taper_weeks: PositiveInt
    recovery_weeks: PositiveInt
    transition_weeks: PositiveInt


class PhaseKind(StrEnum):
    """What a phase of the season is for."""

    BASE = "base"
    BUILD = "build"
    TAPER = "taper"
    RECOVERY = "recovery"
    TRANSITION = "transition"


class SeasonPhase(BaseModel):
    """One phase of the season.

    Attributes:
        kind: What it is for.
        start: Its first day.
        end: Its last day.
        race: The race it leads to, or follows for a recovery or a transition.
    """

    model_config = ConfigDict(frozen=True)

    kind: PhaseKind
    start: dt.date
    end: dt.date
    race: str


class RaceAhead(BaseModel):
    """The next A race.

    Attributes:
        name: The athlete's name for it.
        date: Race day.
        weeks_until: Whole weeks from today to race day.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    date: dt.date
    weeks_until: int


class SeasonOutline(BaseModel):
    """Where today sits in the season.

    Attributes:
        today: The athlete's current date.
        next_race: The next A race, None once none is ahead.
        current: The phase today is in, None once the season is over.
        phases: The phases from today on, the current one first.
    """

    model_config = ConfigDict(frozen=True)

    today: dt.date
    next_race: RaceAhead | None
    current: SeasonPhase | None
    phases: list[SeasonPhase]


def _weeks(count: int) -> dt.timedelta:
    """Turn weeks into a length of days.

    Args:
        count: Weeks.

    Returns:
        The length.
    """
    return dt.timedelta(days=DAYS_IN_WEEK * count)


def _phases_of(
    race: TargetRace, free_from: dt.date, rules: SeasonPhases, follows: dt.date | None
) -> list[SeasonPhase]:
    """Lay out the base, the build, the taper and what follows one race.

    Args:
        race: The A race.
        free_from: The first day no earlier phase holds.
        rules: The phase lengths.
        follows: The day of the next A race, None for the last one.

    Returns:
        Its phases, the empty ones left out.
    """
    taper_start = max(race.date - _weeks(rules.taper_weeks) + ONE_DAY, free_from)
    build_start = max(taper_start - _weeks(rules.build_weeks), free_from)
    is_last = follows is None
    after = rules.transition_weeks if is_last else rules.recovery_weeks
    after_end = race.date + _weeks(after)
    if follows is not None:
        after_end = min(after_end, follows - ONE_DAY)
    spans = [
        (PhaseKind.BASE, free_from, build_start - ONE_DAY),
        (PhaseKind.BUILD, build_start, taper_start - ONE_DAY),
        (PhaseKind.TAPER, taper_start, race.date),
        (PhaseKind.TRANSITION if is_last else PhaseKind.RECOVERY, race.date + ONE_DAY, after_end),
    ]
    return [
        SeasonPhase(kind=kind, start=start, end=end, race=race.name)
        for kind, start, end in spans
        if start <= end
    ]


def season_outline(
    races: Sequence[TargetRace], rules: SeasonPhases, today: dt.date
) -> SeasonOutline:
    """Outline the season from today, around the A races.

    Args:
        races: Every target race, past ones included, since a recovery follows them.
        rules: The phase lengths.
        today: The athlete's current date.

    Returns:
        The phases from today on, the current one and the next A race.
    """
    peaks = sorted((r for r in races if r.priority is RacePriority.A), key=lambda r: r.date)
    phases: list[SeasonPhase] = []
    free_from = min([today, *(r.date for r in peaks)])
    for index, race in enumerate(peaks):
        follows = peaks[index + 1].date if index + 1 < len(peaks) else None
        laid = _phases_of(race, free_from, rules, follows)
        phases.extend(laid)
        free_from = laid[-1].end + ONE_DAY if laid else free_from
    ahead = [p for p in phases if p.end >= today]
    current = next((p for p in ahead if p.start <= today), None)
    upcoming = [r for r in peaks if r.date >= today]
    next_race = (
        None
        if not upcoming
        else RaceAhead(
            name=upcoming[0].name,
            date=upcoming[0].date,
            weeks_until=upcoming[0].weeks_until(today),
        )
    )
    return SeasonOutline(today=today, next_race=next_race, current=current, phases=ahead)
