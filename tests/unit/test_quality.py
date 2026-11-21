"""Unit tests for the data quality checks, on recorded payloads."""

import pytest

from mycoach.quality import QualityIssue, quality_issues
from mycoach.sources.garmin_personal_api import parse_activity
from tests.fixtures import load_garmin_payload


@pytest.mark.parametrize(
    "fixture", ["run_with_heart_rate", "run_without_heart_rate", "virtual_ride", "pool_swim"]
)
def test_plausible_activities_have_no_issue(fixture: str) -> None:
    """Ordinary recorded activities pass every check."""
    assert quality_issues(parse_activity(load_garmin_payload(fixture))) == []


def test_elevation_spike_is_flagged() -> None:
    """A 9 km run with 12,600 m of gain is too steep and impossibly fast."""
    activity = parse_activity(load_garmin_payload("run_elevation_spike"))

    assert quality_issues(activity) == [
        QualityIssue.ELEVATION_GAIN_TOO_STEEP,
        QualityIssue.EFFORT_SPEED_IMPOSSIBLE,
    ]


def test_elevation_below_ground_is_flagged() -> None:
    """A minimum elevation of -163 m away from the Dead Sea is a sensor error."""
    activity = parse_activity(load_garmin_payload("run_elevation_below_ground"))

    assert quality_issues(activity) == [QualityIssue.ELEVATION_BELOW_GROUND]
