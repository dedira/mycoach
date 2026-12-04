"""Unit tests for the athlete's training zones, computed from the references and the rules."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from mycoach.profile_value import ProfileValue
from mycoach.training_zones import (
    AerobicSpeedZones,
    MissingRanges,
    PaceRange,
    ZoneName,
    ZoneRange,
    ZoneReferences,
    ZoneRules,
    ZoneSystem,
    training_zones_section,
)

RULES = ZoneRules.load(Path(__file__).parents[2] / "knowledge" / "rules")
"""The zone rules of the repository."""

REFERENCES = ZoneReferences(
    resting_bpm=50, max_bpm=190, maximal_aerobic_speed_kmh=16, threshold_power_w=230, lacking=[]
)
"""Invented references, every one given."""


def test_each_zone_has_its_name_and_its_ranges_from_the_references() -> None:
    """Zone 4 is placed in the reserve, as fractions of VMA and FTP, and as a pace."""
    zone = training_zones_section(REFERENCES, RULES).zones[3]

    assert (zone.zone, zone.name) == (4, ZoneName.THRESHOLD)
    assert zone.running_heart_rate_bpm == ZoneRange(low=168, high=180)
    assert zone.cycling_heart_rate_bpm == ZoneRange(low=169, high=182)
    assert zone.speed_kmh == ZoneRange(low=12.6, high=14.9)
    assert zone.pace == PaceRange(fastest_s_per_km=242, slowest_s_per_km=285)
    assert zone.power_w == ZoneRange(low=207, high=242)


def test_zone_1_starts_from_rest_and_from_a_stop() -> None:
    """The heart rate starts at the resting heart rate, the speed and power at zero."""
    zone = training_zones_section(REFERENCES, RULES).zones[0]

    assert zone.running_heart_rate_bpm == ZoneRange(low=50, high=140)
    assert zone.cycling_heart_rate_bpm == ZoneRange(low=50, high=137)
    assert (zone.speed_kmh, zone.power_w) == (
        ZoneRange(low=0, high=9.0),
        ZoneRange(low=0, high=127),
    )
    assert zone.pace == PaceRange(fastest_s_per_km=402, slowest_s_per_km=None)


def test_the_top_zones_are_open_or_have_no_range() -> None:
    """Heart rate stops at its maximum in zone 5; speed and power are open in zone 6."""
    zones = training_zones_section(REFERENCES, RULES).zones

    assert zones[4].running_heart_rate_bpm == ZoneRange(low=180, high=190)
    assert zones[5].running_heart_rate_bpm is None
    assert zones[5].speed_kmh == ZoneRange(low=16.8, high=None)
    assert zones[5].pace == PaceRange(fastest_s_per_km=None, slowest_s_per_km=214)
    assert zones[5].power_w == ZoneRange(low=276, high=None)
    assert (zones[6].name, zones[6].speed_kmh, zones[6].power_w) == (ZoneName.SPRINT, None, None)


def test_a_missing_reference_leaves_its_system_empty_and_names_what_it_needs() -> None:
    """Without a VMA, no speed or pace shows, and the other systems still do."""
    references = REFERENCES.model_copy(update={"maximal_aerobic_speed_kmh": None})

    section = training_zones_section(references, RULES)

    assert all(zone.speed_kmh is None and zone.pace is None for zone in section.zones)
    assert section.zones[3].power_w == ZoneRange(low=207, high=242)
    assert section.missing == [
        MissingRanges(ranges=ZoneSystem.SPEED, needs=[ProfileValue.MAXIMAL_AEROBIC_SPEED])
    ]


def test_heart_rate_zones_need_both_heart_rates() -> None:
    """Without a resting heart rate, neither heart rate system shows."""
    references = REFERENCES.model_copy(update={"resting_bpm": None})

    section = training_zones_section(references, RULES)

    assert all(zone.running_heart_rate_bpm is None for zone in section.zones)
    assert all(zone.cycling_heart_rate_bpm is None for zone in section.zones)
    assert [m.ranges for m in section.missing] == [
        ZoneSystem.RUNNING_HEART_RATE,
        ZoneSystem.CYCLING_HEART_RATE,
    ]
    assert section.missing[0].needs == [ProfileValue.RESTING_HEART_RATE]


def test_a_half_is_rounded_up_as_a_watch_shows_it() -> None:
    """The top of power zone 2 at 172.5 W shows 173 W, where zone 3 starts."""
    zones = training_zones_section(REFERENCES, RULES).zones

    assert zones[1].power_w == ZoneRange(low=127, high=173)
    assert zones[2].power_w == ZoneRange(low=173, high=207)


def test_the_heart_rate_zones_need_what_the_performance_section_says_missing() -> None:
    """A refused heart rate file shows neither heart rate, but only the resting one is needed."""
    references = REFERENCES.model_copy(
        update={
            "resting_bpm": None,
            "max_bpm": None,
            "lacking": [ProfileValue.RESTING_HEART_RATE],
        }
    )

    section = training_zones_section(references, RULES)

    assert section.missing[0].needs == [ProfileValue.RESTING_HEART_RATE]


@pytest.mark.parametrize(
    ("fraction", "zone"), [(0.0, 1), (0.75, 2), (0.7501, 3), (1.2, 5), (1.21, 6), (3.0, 6)]
)
def test_a_fraction_falls_in_the_zone_whose_bounds_hold_it(fraction: float, zone: int) -> None:
    """A bound belongs to the zone below; the open top zone holds every higher fraction."""
    assert RULES.power.zone_of(fraction) == zone


def test_above_the_maximum_heart_rate_is_in_no_zone() -> None:
    """The heart rate zones stop at the maximum heart rate."""
    assert RULES.running_heart_rate.zone_of(1.0) == 5
    assert RULES.running_heart_rate.zone_of(1.01) is None


@pytest.mark.parametrize(
    ("floors", "without"),
    [
        ([0.0, 0.5, 0.5], [4, 5, 6, 7]),
        ([0.0, 0.5], [4, 5, 6, 7]),
        ([0.0, 0.5], [3, 4, 5, 6]),
        ([0.1, 0.5], [3, 4, 5, 6, 7]),
        ([0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7], []),
    ],
)
def test_a_rule_that_does_not_cover_every_zone_once_in_order_is_refused(
    floors: list[float], without: list[int]
) -> None:
    """Bounds must rise, and every zone has a range or is listed without one, in order."""
    with pytest.raises(ValidationError):
        AerobicSpeedZones.model_validate(
            {
                "id": "aerobic-speed-zones",
                "card": "principles/intensity-zones-and-session-types",
                "evidence": "limited",
                "summary": "Invented.",
                "zone_floor_fractions": floors,
                "zones_without_range": without,
            }
        )
