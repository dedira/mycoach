"""Unit tests for reading recorded Garmin activity payloads."""

import pytest

from mycoach.activities import SportFamily
from mycoach.errors import ActivitySourceError
from mycoach.sources.garmin_personal_api import parse_activity
from tests.fixtures import load_garmin_payload


@pytest.mark.parametrize(
    ("fixture", "family"),
    [
        ("run_with_heart_rate", SportFamily.RUNNING),
        ("virtual_ride", SportFamily.CYCLING),
        ("pool_swim", SportFamily.SWIMMING),
    ],
)
def test_sport_family_is_derived_from_the_garmin_type(fixture: str, family: SportFamily) -> None:
    """Each Garmin type key lands in its sport family."""
    assert parse_activity(load_garmin_payload(fixture)).sport_family is family


def test_recorded_run_keeps_its_measurements() -> None:
    """The measurements of a complete run are read as recorded."""
    activity = parse_activity(load_garmin_payload("run_with_heart_rate"))

    assert activity.source_id == "900000001"
    assert activity.elevation_gain_m == 425.0
    assert activity.average_hr_bpm == 137.0
    assert activity.missing_fields() == []


def test_run_without_heart_rate_reports_the_gap() -> None:
    """A run recorded without a heart rate sensor has no heart rate, and says so."""
    activity = parse_activity(load_garmin_payload("run_without_heart_rate"))

    assert activity.average_hr_bpm is None
    assert "average_hr_bpm" in activity.missing_fields()


def test_payload_without_start_time_is_rejected() -> None:
    """A payload missing a required field is a source error, not a partial activity."""
    payload = load_garmin_payload("run_with_heart_rate")
    del payload["startTimeLocal"]

    with pytest.raises(ActivitySourceError):
        parse_activity(payload)
