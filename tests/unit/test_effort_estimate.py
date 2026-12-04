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
        (300.0, Intensity.HIGH),
        (301.0, Intensity.MAXIMAL),
    ],
)
def test_normalized_power_falls_in_its_band(power: float, band: Intensity) -> None:
    """Zones 1 and 2 of threshold power are easy, 3 moderate, 4 and 5 high, 6 maximal."""
    assert power_band(_ride(power), REFERENCES, RULES) is band


@pytest.mark.parametrize(
    "references", [None, PerformanceReferences(vma_kmh=15), PerformanceReferences(ftp_w=250)]
)
def test_no_power_band_without_threshold_power(references: PerformanceReferences | None) -> None:
    """Without the athlete's threshold power, power places nothing."""
    expected = None if references is None or references.ftp_w is None else Intensity.MODERATE
    assert power_band(_ride(200.0), references, RULES) is expected


def test_no_power_band_without_power() -> None:
    """A ride without a power meter has no power band."""
    assert power_band(_ride(None), REFERENCES, RULES) is None


@pytest.mark.parametrize(
    ("kmh", "band"),
    [
        (10.15, Intensity.EASY),
        (10.25, Intensity.MODERATE),
        (11.8, Intensity.MODERATE),
        (11.9, Intensity.HIGH),
        (15.7, Intensity.HIGH),
        (15.8, Intensity.MAXIMAL),
    ],
)
def test_flat_speed_falls_in_its_band(kmh: float, band: Intensity) -> None:
    """Zones 1 and 2 of maximal aerobic speed are easy, 3 moderate, 4 and 5 high, 6 maximal."""
    assert speed_band(_run(kmh), REFERENCES, RULES) is band


@pytest.mark.parametrize(
    ("gain", "band"), [(100.0, Intensity.MODERATE), (101.0, None), (None, None)]
)
def test_only_a_flat_run_is_placed_by_its_speed(gain: float | None, band: Intensity | None) -> None:
    """Up to 10 m of climbing a kilometre, a run is flat; past it, or unknown, no band."""
    assert speed_band(_run(11.0, gain_m=gain), REFERENCES, RULES) is band


def test_no_speed_band_without_moving_time_or_reference() -> None:
    """Without moving time or maximal aerobic speed, speed places nothing."""
    no_moving = _run(11.0).model_copy(update={"moving_duration_s": None})
    assert speed_band(no_moving, REFERENCES, RULES) is None
    assert speed_band(_run(11.0), PerformanceReferences(ftp_w=250), RULES) is None
    assert speed_band(_run(11.0), None, RULES) is None


def test_power_comes_before_heart_rate_on_a_ride() -> None:
    """A ride's power wins over its heart rate; heart rate counts when power is missing."""
    with_power = _ride(310.0, average_hr=MODERATE_HEART_RATE)
    without_power = _ride(None, average_hr=MODERATE_HEART_RATE)

    assert estimate_effort(with_power, PROFILE, REFERENCES, RULES) == EffortEstimate(
        band=Intensity.MAXIMAL, basis=EstimateBasis.POWER
    )
    assert estimate_effort(without_power, PROFILE, REFERENCES, RULES) == EffortEstimate(
        band=Intensity.MODERATE, basis=EstimateBasis.HEART_RATE
    )


def test_heart_rate_comes_before_pace_on_a_run() -> None:
    """A run's heart rate wins over its pace; pace counts when heart rate places nothing."""
    with_heart_rate = _run(16.0, average_hr=MODERATE_HEART_RATE)
    without = _run(16.0)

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
    summary = load_summary([_ride(310.0)], [], None, REFERENCES, RULES, TODAY)
    session = summary.sessions[0]
    anchor = RULES.anchors.for_intensity(Intensity.MAXIMAL)

    assert session.effort_source is EffortSource.POWER
    assert (session.effort, session.lowest_effort, session.highest_effort) == (
        anchor.rpe,
        anchor.lowest_rpe,
        anchor.highest_rpe,
    )
    assert summary.short.estimated_load == session.systemic_load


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


@pytest.mark.parametrize(
    ("fraction", "band"),
    [(0.68, Intensity.EASY), (0.79, Intensity.MODERATE), (1.05, Intensity.HIGH)],
)
def test_a_speed_on_a_zone_bound_takes_the_band_of_the_zone_below(
    fraction: float, band: Intensity
) -> None:
    """A run at exactly a bound of the speed zones is in the zone below it."""
    zone = RULES.speed_zones.zone_of(fraction)
    assert zone is not None
    assert RULES.zone_bands.band(zone) is band


def test_power_and_speed_zones_place_every_ride_and_run() -> None:
    """The top power and speed zones are open, so no ride or run falls outside them."""
    assert RULES.power_zones.top_zone_up_to_fraction is None
    assert RULES.speed_zones.top_zone_up_to_fraction is None
