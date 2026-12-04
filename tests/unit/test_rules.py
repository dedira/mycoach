"""Unit tests for reading coaching rules and the heart rate profile."""

from pathlib import Path

import pytest

from mycoach.errors import ConfigurationError
from mycoach.facts import Intensity
from mycoach.heart_rate import HeartRateProfile
from mycoach.load_rules import LoadRules
from mycoach.rules import CoefficientSet, LoadWindows, RpeCategoryAnchors

RULES_DIR = Path(__file__).parents[2] / "knowledge" / "rules"
"""The real coaching rules of the repository."""


def test_repository_rules_load_and_link_their_cards() -> None:
    """Every load rule of the repository is valid and names its knowledge card."""
    rules = LoadRules.load(RULES_DIR)

    for rule in (rules.anchors, rules.spike, rules.windows, rules.trimp):
        assert (RULES_DIR.parent / f"{rule.card}.md").is_file()
        assert rule.id == rule.FILE_NAME


def test_anchor_of_each_level_contains_its_effort() -> None:
    """Each level's effort lies in its range."""
    anchors = RpeCategoryAnchors.load(RULES_DIR)

    for intensity in Intensity:
        anchor = anchors.for_intensity(intensity)
        assert anchor.lowest_rpe <= anchor.rpe <= anchor.highest_rpe


def test_invalid_rule_stops_with_its_path(tmp_path: Path) -> None:
    """A window rule whose short window is not shorter is refused."""
    (tmp_path / "load-windows.toml").write_text(
        'id = "load-windows"\ncard = "c"\nevidence = "practice"\nsummary = "s"\n'
        "short_days = 28\nlong_days = 7\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="load-windows"):
        LoadWindows.load(tmp_path)


def test_missing_rule_file_stops(tmp_path: Path) -> None:
    """A rule never guesses its values when its file is missing."""
    with pytest.raises(ConfigurationError):
        LoadWindows.load(tmp_path)


def test_absent_profile_turns_the_cross_check_off(tmp_path: Path) -> None:
    """No profile file gives no profile, never default heart rates."""
    assert HeartRateProfile.load(tmp_path / "heart_rate.json") is None


def test_invalid_profile_is_refused_without_quoting_it(tmp_path: Path) -> None:
    """A resting heart rate above the maximum is refused, and the values are not quoted."""
    path = tmp_path / "heart_rate.json"
    path.write_text(
        '{"max_bpm": 150, "resting_bpm": 171, "coefficient_set": "male"}', encoding="utf-8"
    )

    with pytest.raises(ConfigurationError) as error:
        HeartRateProfile.load(path)

    assert "171" not in str(error.value)


def test_profile_reads_its_coefficient_set(tmp_path: Path) -> None:
    """A valid profile names its Banister coefficient set."""
    path = tmp_path / "heart_rate.json"
    path.write_text(
        '{"max_bpm": 190, "resting_bpm": 50, "coefficient_set": "female"}', encoding="utf-8"
    )

    profile = HeartRateProfile.load(path)

    assert profile is not None
    assert profile.coefficient_set is CoefficientSet.FEMALE


@pytest.mark.parametrize(
    ("effort", "band"),
    [
        (1, Intensity.EASY),
        (4, Intensity.MODERATE),
        (8, Intensity.HIGH),
        (10, Intensity.MAXIMAL),
        (0, None),
    ],
)
def test_an_effort_reads_as_its_band(effort: int, band: Intensity | None) -> None:
    """An effort falls in the band whose range holds it, none for 0."""
    anchors = RpeCategoryAnchors.load(Path(__file__).parents[2] / "knowledge" / "rules")

    assert anchors.band_of(effort) is band


def test_ranges_list_each_level_lightest_first_with_its_efforts() -> None:
    """Every client shows a level from the same ranges the coach counts with."""
    ranges = RpeCategoryAnchors.load(RULES_DIR).ranges()

    assert [r.band for r in ranges] == list(Intensity)
    assert all(r.lowest <= r.highest for r in ranges)
    assert all(a.highest + 1 == b.lowest for a, b in zip(ranges, ranges[1:], strict=False))
