"""Unit tests for the source-neutral activity record."""

from datetime import datetime

from mycoach.activities import Activity, SportFamily


def _activity(**overrides: object) -> Activity:
    """Build a complete activity, with some fields replaced.

    Args:
        **overrides: Field values replacing the defaults.

    Returns:
        The activity.
    """
    fields: dict[str, object] = {
        "source": "test",
        "source_id": "1",
        "name": "Morning run",
        "sport": "trail_running",
        "sport_family": SportFamily.RUNNING,
        "start_local": datetime(2026, 11, 15, 8, 0),
        "duration_s": 3600.0,
        "moving_duration_s": 3500.0,
        "distance_m": 10000.0,
        "elevation_gain_m": 300.0,
        "elevation_loss_m": 290.0,
        "min_elevation_m": 50.0,
        "max_elevation_m": 200.0,
        "average_hr_bpm": 140.0,
        "max_hr_bpm": 170.0,
        "normalized_power_w": 210.0,
    }
    fields.update(overrides)
    return Activity.model_validate(fields)


def test_complete_activity_has_no_missing_field() -> None:
    """A fully measured activity reports no gap."""
    assert _activity().missing_fields() == []


def test_missing_measurements_are_reported_not_filled() -> None:
    """Absent measurements stay None and are listed as gaps."""
    activity = _activity(distance_m=None, average_hr_bpm=None)

    assert activity.distance_m is None
    assert activity.missing_fields() == ["distance_m", "average_hr_bpm"]


def test_power_is_never_reported_missing() -> None:
    """Most activities have no power meter: a missing power is not a gap."""
    assert "normalized_power_w" not in _activity(normalized_power_w=None).missing_fields()
