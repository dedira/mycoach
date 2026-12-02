"""Steps of onboarding and the first plan, through the API.

The season outline is counted by code around the A races of the races file; the
invented athlete is the one of the planning scenarios, with the two races of the
scenario written in place of its own.
"""

import datetime as dt
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import given, parsers, then, when

from mycoach.facts import Sport
from mycoach.races import RacePriority, TargetRace, TargetRaces
from mycoach.season import PhaseKind
from tests.fixtures.planning_scenario import prepare
from tests.functional.product import Product

BUILT_SCENARIOS = frozenset({"AC-002"})
"""Scenarios fully built and verified here."""

SEASON = "/season"
"""Route of the season outline."""

OUTLINED_ON = dt.date(2029, 12, 3)
"""The day the season is outlined: a Monday before the first build."""


@pytest.fixture
def season() -> dict[str, Any]:
    """Share the outline the API answered between the steps of a scenario.

    Returns:
        An empty holder.
    """
    return {}


def _trail(name: str, day: str, distance_km: int) -> TargetRace:
    """Build a trail race of the scenario, of the highest priority.

    Args:
        name: Its name.
        day: Race day, as `YYYY-MM-DD`.
        distance_km: Its distance.

    Returns:
        The race.
    """
    return TargetRace(
        name=name,
        sport=Sport.TRAIL_RUNNING,
        date=dt.date.fromisoformat(day),
        start=None,
        distance_km=distance_km,
        climb_m=None,
        priority=RacePriority.A,
    )


@given(
    parsers.parse(
        'the goals are "trail {first_km:d} km on {first_day}" and '
        '"trail {second_km:d} km on {second_day}" with equal priority'
    )
)
def two_equal_goals(
    first_km: int,
    first_day: str,
    second_km: int,
    second_day: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    freeze_day: Callable[[dt.date], None],
) -> None:
    """Write the invented athlete with the two races of the scenario, both A races.

    Args:
        first_km: Distance of the first race.
        first_day: Day of the first race.
        second_km: Distance of the second race.
        second_day: Day of the second race.
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    races = TargetRaces(
        schema_version=1,
        races=[
            _trail("First trail", first_day, first_km),
            _trail("Second trail", second_day, second_km),
        ],
    )
    (tmp_path / "races.json").write_text(races.model_dump_json(), encoding="utf-8")
    freeze_day(OUTLINED_ON)


@when("the season is outlined around the target races")
def outlined(product: Product, season: dict[str, Any]) -> None:
    """Read the season outline through the API.

    Args:
        product: The product's API.
        season: Holder of the answer.
    """
    season.update(product.get(SEASON))


def _phases(season: dict[str, Any], kind: PhaseKind) -> list[dict[str, Any]]:
    """Keep the phases of one kind.

    Args:
        season: The outline.
        kind: The kind.

    Returns:
        Those phases, in order.
    """
    return [p for p in season["phases"] if p["kind"] == kind]


@then(parsers.parse("the plan contains a taper ending on {day}"))
def taper_ends_on(day: str, season: dict[str, Any]) -> None:
    """A taper ends on race day.

    Args:
        day: Race day.
        season: The outline.
    """
    assert day in [p["end"] for p in _phases(season, PhaseKind.TAPER)]


@then(parsers.parse("the plan contains a recovery phase after {day}"))
def recovery_after(day: str, season: dict[str, Any]) -> None:
    """A recovery starts the day after the race.

    Args:
        day: Race day.
        season: The outline.
    """
    after = f"{dt.date.fromisoformat(day) + dt.timedelta(days=1):%Y-%m-%d}"
    assert after in [p["start"] for p in _phases(season, PhaseKind.RECOVERY)]
