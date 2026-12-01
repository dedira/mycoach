"""Tests of the effort estimated from a ride's power or a flat run's speed."""

import json
from pathlib import Path

import pytest

from mycoach.activities import Activity, SportFamily
from mycoach.effort_estimate import (
    EffortEstimate,
    EstimateBasis,
    estimate_effort,
    power_band,
    speed_band,
)
from mycoach.errors import ConfigurationError
from mycoach.facts import Intensity
from mycoach.load import EffortSource, load_summary
from mycoach.performance_references import PerformanceReferences
from mycoach.rules import AerobicSpeedEffortBands, ThresholdPowerEffortBands
from mycoach.sources.garmin_personal_api import parse_activity
from tests.fixtures import load_garmin_payload
from tests.unit.test_load import PROFILE, RULES, TODAY, _activity

REFERENCES = PerformanceReferences(ftp_w=250, vma_kmh=15)
"""Invented threshold power and maximal aerobic speed."""

WITH_THRESHOLD = PROFILE.model_copy(update={"lactate_threshold_bpm": 162})
"""The invented heart rate profile, with a lactate threshold at 80 % of its reserve."""

MODERATE_HEART_RATE = 120.0
"""Average heart rate at 50 % of the invented profile's reserve, a moderate one."""

FLAT_KM = 10.0
"""Distance of the flat runs of the tests."""


def _ride(power: float | None, average_hr: float | None = None) -> Activity:
    """Build a ride.

    Args:
        power: Normalized power, None without a power meter.
        average_hr: Average heart rate, None without a sensor.

    Returns:
        The ride.
    """
    ride = _activity(TODAY, SportFamily.CYCLING, km=None, average_hr=average_hr)
    return ride.model_copy(update={"normalized_power_w": power})


def _run(kmh: float, gain_m: float | None = 50.0, average_hr: float | None = None) -> Activity:
    """Build a 10 km run at a moving speed.

    Args:
        kmh: Average moving speed.
        gain_m: Elevation gain, None when not recorded.
        average_hr: Average heart rate, None without a sensor.

    Returns:
        The run.
    """
    run = _activity(TODAY, km=FLAT_KM, average_hr=average_hr)
    moving = FLAT_KM / kmh * 3600
    return run.model_copy(update={"moving_duration_s": moving, "elevation_gain_m": gain_m})


@pytest.mark.parametrize(
    ("power", "band"),
    [
        (187.5, Intensity.EASY),
        (188.0, Intensity.MODERATE),
        (225.0, Intensity.MODERATE),
        (226.0, Intensity.HIGH),
        (262.5, Intensity.HIGH),
        (263.0, Intensity.MAXIMAL),
    ],
)
def test_normalized_power_falls_in_its_band(power: float, band: Intensity) -> None:
    """Easy up to 75 % of threshold power, then moderate, high above 90 %, maximal above 105 %."""
    assert power_band(_ride(power), REFERENCES, RULES.power_bands) is band


@pytest.mark.parametrize(
    "references", [None, PerformanceReferences(vma_kmh=15), PerformanceReferences(ftp_w=250)]
)
def test_no_power_band_without_threshold_power(references: PerformanceReferences | None) -> None:
    """Without the athlete's threshold power, power places nothing."""
    expected = None if references is None or references.ftp_w is None else Intensity.MODERATE
    assert power_band(_ride(200.0), references, RULES.power_bands) is expected


def test_no_power_band_without_power() -> None:
    """A ride without a power meter has no power band."""
    assert power_band(_ride(None), REFERENCES, RULES.power_bands) is None


@pytest.mark.parametrize(
    ("kmh", "band"),
    [
        (9.7, Intensity.EASY),
        (9.75, Intensity.MODERATE),
        (12.7, Intensity.MODERATE),
        (12.75, Intensity.HIGH),
        (14.2, Intensity.HIGH),
        (14.25, Intensity.MAXIMAL),
    ],
)
def test_flat_speed_falls_in_its_band(kmh: float, band: Intensity) -> None:
    """Easy below 65 % of maximal aerobic speed, moderate from it, high from 85 %, maximal 95 %."""
    assert speed_band(_run(kmh), REFERENCES, RULES.speed_bands) is band


@pytest.mark.parametrize(
    ("gain", "band"), [(100.0, Intensity.MODERATE), (101.0, None), (None, None)]
)
def test_only_a_flat_run_is_placed_by_its_speed(gain: float | None, band: Intensity | None) -> None:
    """Up to 10 m of climbing a kilometre, a run is flat; past it, or unknown, no band."""
    assert speed_band(_run(11.0, gain_m=gain), REFERENCES, RULES.speed_bands) is band


def test_no_speed_band_without_moving_time_or_reference() -> None:
    """Without moving time or maximal aerobic speed, speed places nothing."""
    no_moving = _run(11.0).model_copy(update={"moving_duration_s": None})
    assert speed_band(no_moving, REFERENCES, RULES.speed_bands) is None
    assert speed_band(_run(11.0), PerformanceReferences(ftp_w=250), RULES.speed_bands) is None
    assert speed_band(_run(11.0), None, RULES.speed_bands) is None


def test_power_comes_before_heart_rate_on_a_ride() -> None:
    """A ride's power wins over its heart rate; heart rate counts when power is missing."""
    with_power = _ride(300.0, average_hr=MODERATE_HEART_RATE)
    without_power = _ride(None, average_hr=MODERATE_HEART_RATE)

    assert estimate_effort(with_power, PROFILE, REFERENCES, RULES) == EffortEstimate(
        band=Intensity.MAXIMAL, basis=EstimateBasis.POWER
    )
    assert estimate_effort(without_power, PROFILE, REFERENCES, RULES) == EffortEstimate(
        band=Intensity.MODERATE, basis=EstimateBasis.HEART_RATE
    )


def test_heart_rate_comes_before_pace_on_a_run() -> None:
    """A run's heart rate wins over its pace; pace counts when heart rate places nothing."""
    with_heart_rate = _run(14.5, average_hr=MODERATE_HEART_RATE)
    without = _run(14.5)

    assert estimate_effort(with_heart_rate, WITH_THRESHOLD, REFERENCES, RULES) == EffortEstimate(
        band=Intensity.MODERATE, basis=EstimateBasis.HEART_RATE
    )
    assert estimate_effort(without, WITH_THRESHOLD, REFERENCES, RULES) == EffortEstimate(
        band=Intensity.MAXIMAL, basis=EstimateBasis.PACE
    )


def test_other_sports_are_estimated_from_heart_rate_only() -> None:
    """A swim with a speed and no heart rate gets no estimate."""
    swim = _activity(TODAY, SportFamily.SWIMMING, km=1, average_hr=None)
    assert estimate_effort(swim, PROFILE, REFERENCES, RULES) is None


def test_the_load_counts_an_estimate_from_power_apart() -> None:
    """The ride counts the middle of its band, marked as estimated from power."""
    summary = load_summary([_ride(300.0)], [], None, REFERENCES, RULES, TODAY)
    session = summary.sessions[0]
    anchor = RULES.anchors.for_intensity(Intensity.MAXIMAL)

    assert session.effort_source is EffortSource.POWER
    assert (session.effort, session.lowest_effort, session.highest_effort) == (
        anchor.rpe,
        anchor.lowest_rpe,
        anchor.highest_rpe,
    )
    assert summary.short.estimated_load == session.systemic_load


def test_bounds_out_of_order_are_refused() -> None:
    """Each rule's bounds rise from the lightest band to the hardest."""
    with pytest.raises(ValueError, match="increase"):
        ThresholdPowerEffortBands.model_validate(
            {**RULES.power_bands.model_dump(), "high_above_threshold_fraction": 0.7}
        )
    with pytest.raises(ValueError, match="increase"):
        AerobicSpeedEffortBands.model_validate(
            {**RULES.speed_bands.model_dump(), "maximal_from_speed_fraction": 0.8}
        )


def test_references_are_read_among_the_other_keys(tmp_path: Path) -> None:
    """The two references are read from the athlete's file; its other keys are left."""
    path = tmp_path / "training-references.json"
    path.write_text(json.dumps({"ftp_w": 240, "vma_kmh": 16.5, "zones": []}), encoding="utf-8")

    assert PerformanceReferences.load(path) == PerformanceReferences(ftp_w=240, vma_kmh=16.5)
    assert PerformanceReferences.load(tmp_path / "absent.json") is None


def test_invalid_references_are_refused_without_quoting_them(tmp_path: Path) -> None:
    """A reference that is not a positive number stops the program, its value unsaid."""
    path = tmp_path / "training-references.json"
    path.write_text(json.dumps({"ftp_w": -999}), encoding="utf-8")

    with pytest.raises(ConfigurationError) as error:
        PerformanceReferences.load(path)
    assert "-999" not in str(error.value)


def test_a_zero_garmin_reading_means_no_sensor() -> None:
    """Garmin writes 0 for a heart rate no sensor recorded: it is read as missing."""
    activity = parse_activity(load_garmin_payload("virtual_ride_without_heart_rate"))

    assert activity.average_hr_bpm is None
    assert activity.max_hr_bpm is None
    assert activity.normalized_power_w is not None
