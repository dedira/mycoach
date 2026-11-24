"""Unit tests for the rules of the weekly planner."""

from pathlib import Path

import pytest

from mycoach.errors import ConfigurationError
from mycoach.facts import Intensity
from mycoach.planning_rules import HardSessionCap, PlanningRules

RULES_DIR = Path(__file__).parents[2] / "knowledge" / "rules"
"""The real coaching rules of the repository."""


def test_the_repository_rules_load() -> None:
    """Every planning rule of the repository matches its shape."""
    rules = PlanningRules.load(RULES_DIR)

    assert rules.zone_bands.band(1) is Intensity.EASY
    assert rules.zone_bands.band(7) is Intensity.MAXIMAL
    assert rules.hard_cap.hard_from_zone <= rules.match_recovery.hard_running_from_zone


def test_a_zone_outside_the_table_is_refused(tmp_path: Path) -> None:
    """A hard zone beyond the 7-zone table stops the planner."""
    text = (RULES_DIR / "hard-session-cap.toml").read_text(encoding="utf-8")
    (tmp_path / "hard-session-cap.toml").write_text(
        text.replace("hard_from_zone = 3", "hard_from_zone = 8"), encoding="utf-8"
    )

    with pytest.raises(ConfigurationError):
        HardSessionCap.load(tmp_path)
