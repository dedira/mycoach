"""Unit tests for the rules of the weekly planner."""

from pathlib import Path

import pytest

from mycoach.errors import ConfigurationError
from mycoach.facts import Intensity
from mycoach.planning_rules import ZONES, PlanningRules, WeekAxisSessions, ZoneEffortBands, at_least

RULES_DIR = Path(__file__).parents[2] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

HARD_ZONES = (3, 4, 5, 6, 7)
"""Zones the intensity distribution card calls hard: zone 2 or 3 of the three-zone model."""

HARD_RUNNING_ZONES = (4, 5, 6, 7)
"""Zones the water-polo card calls hard running: threshold and above."""


def test_the_repository_rules_say_what_their_cards_say() -> None:
    """Hard sessions start at zone 3, hard running at zone 4, through the zone bands."""
    rules = PlanningRules.load(RULES_DIR)

    hard = tuple(
        z for z in ZONES if at_least(rules.zone_bands.band(z), rules.hard_cap.hard_from_band)
    )
    hard_running = tuple(
        z
        for z in ZONES
        if at_least(rules.zone_bands.band(z), rules.match_recovery.hard_running_from_band)
    )
    assert hard == HARD_ZONES
    assert hard_running == HARD_RUNNING_ZONES


@pytest.mark.parametrize(
    ("band", "threshold", "expected"),
    [
        (Intensity.HIGH, Intensity.MODERATE, True),
        (Intensity.MODERATE, Intensity.MODERATE, True),
        (Intensity.EASY, Intensity.MODERATE, False),
        (Intensity.MAXIMAL, Intensity.HIGH, True),
    ],
)
def test_bands_compare_on_their_order(
    band: Intensity, threshold: Intensity, expected: bool
) -> None:
    """Bands are ordered from easy to maximal."""
    assert at_least(band, threshold) is expected


def test_bands_that_get_lighter_with_the_zone_are_refused(tmp_path: Path) -> None:
    """A zone lighter than the zone below it stops the planner."""
    text = (RULES_DIR / "zone-effort-bands.toml").read_text(encoding="utf-8")
    (tmp_path / "zone-effort-bands.toml").write_text(
        text.replace('zone_5 = "high"', 'zone_5 = "easy"'), encoding="utf-8"
    )

    with pytest.raises(ConfigurationError):
        ZoneEffortBands.load(tmp_path)


def test_every_zone_has_its_band() -> None:
    """A client shows a planned session's effort from the zone's band."""
    bands = ZoneEffortBands.load(RULES_DIR).by_zone()

    assert [(b.zone, b.band) for b in bands] == [
        (1, Intensity.EASY),
        (2, Intensity.EASY),
        (3, Intensity.MODERATE),
        (4, Intensity.HIGH),
        (5, Intensity.HIGH),
        (6, Intensity.MAXIMAL),
        (7, Intensity.MAXIMAL),
    ]


def test_axis_zones_out_of_order_are_refused(tmp_path: Path) -> None:
    """An aerobic top as high as the lactic zone stops the planner."""
    text = (RULES_DIR / "week-axis-sessions.toml").read_text(encoding="utf-8")
    (tmp_path / "week-axis-sessions.toml").write_text(
        text.replace("aerobic_top_zone = 5", "aerobic_top_zone = 6"), encoding="utf-8"
    )

    with pytest.raises(ConfigurationError):
        WeekAxisSessions.load(tmp_path)
