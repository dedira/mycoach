"""The athlete's training zones, computed from the performance references and the rules.

Each zone has a heart rate range for running and one for cycling, from the heart rate
reserve, a running speed range from the maximal aerobic speed, shown also as pace, and a
cycling power range from the threshold power, where its system defines one. A system
whose references are missing has no range at all and names what it needs; nothing is
estimated in its place.
"""

from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, NonNegativeFloat, PositiveFloat, model_validator

from mycoach.planning_rules import ZONES, Zone
from mycoach.profile_value import ProfileValue
from mycoach.rules import Rule

SECONDS_PER_HOUR = 3600
"""Seconds in an hour, to turn a speed in km/h into a pace in seconds per kilometre."""

BPM_DIGITS = 0
"""Heart rates are shown in whole beats per minute, as a watch shows them."""

SPEED_DIGITS = 1
"""Speeds are shown to a tenth of a kilometre per hour, as a watch shows them."""

PACE_DIGITS = 0
"""Paces are shown in whole seconds per kilometre, as a watch shows them."""

POWER_DIGITS = 0
"""Powers are shown in whole watts, as a watch shows them."""


class ZoneName(StrEnum):
    """The name of each zone, one word per zone."""

    RECOVERY = "recovery"
    ENDURANCE = "endurance"
    TEMPO = "tempo"
    THRESHOLD = "threshold"
    VO2MAX = "vo2max"
    ANAEROBIC = "anaerobic"
    SPRINT = "sprint"


ZONE_NAMES: dict[Zone, ZoneName] = dict(zip(ZONES, ZoneName, strict=True))
"""The name of each zone, from the lightest."""


class ZoneSystem(StrEnum):
    """A system of ranges, each anchored on its own references."""

    RUNNING_HEART_RATE = "running_heart_rate"
    CYCLING_HEART_RATE = "cycling_heart_rate"
    SPEED = "speed"
    POWER = "power"


class ZoneFractions(Rule):
    """Fractions of one reference bounding the athlete's zones in one system.

    Attributes:
        zone_floor_fractions: The lower bound of each zone with a range, from zone 1;
            the first is included in its zone, the others belong to the zone below.
        top_zone_up_to_fraction: The upper bound of the last zone with a range; None
            when that zone has no upper bound.
        zones_without_range: The zones the system gives no range, after the others.
    """

    zone_floor_fractions: list[NonNegativeFloat] = Field(min_length=1)
    top_zone_up_to_fraction: PositiveFloat | None = None
    zones_without_range: list[Zone]

    @model_validator(mode="after")
    def _every_zone_once(self) -> Self:
        """Require zone 1 from zero, rising bounds, then the zones without range, each zone once.

        Returns:
            The rule, unchanged.

        Raises:
            ValueError: Zone 1 does not start from zero, a bound does not rise, or the zones
                are not covered once in order.
        """
        if self.zone_floor_fractions[0] != 0:
            raise ValueError("zone 1 starts from zero")
        if len(self.zone_floor_fractions) > len(ZONES):
            raise ValueError("there are only seven zones")
        bounds = list(self.zone_floor_fractions)
        if self.top_zone_up_to_fraction is not None:
            bounds.append(self.top_zone_up_to_fraction)
        if bounds != sorted(set(bounds)):
            raise ValueError("the zone bounds must rise")
        with_range = len(self.zone_floor_fractions)
        if list(self.zones_without_range) != list(ZONES[with_range:]):
            raise ValueError("the zones without range must follow the others, up to zone 7")
        return self

    def zone_of(self, fraction: float) -> Zone | None:
        """Find the zone of a fraction of the reference.

        Args:
            fraction: The fraction, zero or more.

        Returns:
            The zone it is in, a bound belonging to the zone below; None above the last
            zone's upper bound.
        """
        top = self.top_zone_up_to_fraction
        is_above_top = top is not None and fraction > top
        if is_above_top:
            return None
        above = sum(1 for floor in self.zone_floor_fractions[1:] if fraction > floor)
        return ZONES[above]

    def bounds(self, zone: Zone) -> ZoneRange | None:
        """Give the fractions bounding one zone.

        Args:
            zone: The zone.

        Returns:
            Its lower and upper fractions, or None when the system gives it no range.
        """
        index = ZONES.index(zone)
        floors = self.zone_floor_fractions
        if index >= len(floors):
            return None
        is_top = index == len(floors) - 1
        high = self.top_zone_up_to_fraction if is_top else floors[index + 1]
        return ZoneRange(low=floors[index], high=high)


class RunningHeartRateReserveZones(ZoneFractions):
    """Fractions of heart rate reserve bounding the running heart rate zones."""

    FILE_NAME = "running-heart-rate-reserve-zones"


class CyclingHeartRateReserveZones(ZoneFractions):
    """Fractions of heart rate reserve bounding the cycling heart rate zones."""

    FILE_NAME = "cycling-heart-rate-reserve-zones"


class AerobicSpeedZones(ZoneFractions):
    """Fractions of maximal aerobic speed bounding the running speed zones."""

    FILE_NAME = "aerobic-speed-zones"


class ThresholdPowerZones(ZoneFractions):
    """Fractions of threshold power bounding the cycling power zones."""

    FILE_NAME = "threshold-power-zones"


class ZoneRules(BaseModel):
    """Every rule bounding the athlete's zones.

    Attributes:
        running_heart_rate: Running heart rate zones.
        cycling_heart_rate: Cycling heart rate zones.
        speed: Running speed zones.
        power: Cycling power zones.
    """

    model_config = ConfigDict(frozen=True)

    running_heart_rate: RunningHeartRateReserveZones
    cycling_heart_rate: CyclingHeartRateReserveZones
    speed: AerobicSpeedZones
    power: ThresholdPowerZones

    @classmethod
    def load(cls, rules_dir: Path) -> ZoneRules:
        """Read every zone rule.

        Args:
            rules_dir: Folder of the rule files.

        Returns:
            The rules.

        Raises:
            ConfigurationError: A rule file is missing or invalid.
        """
        return cls(
            running_heart_rate=RunningHeartRateReserveZones.load(rules_dir),
            cycling_heart_rate=CyclingHeartRateReserveZones.load(rules_dir),
            speed=AerobicSpeedZones.load(rules_dir),
            power=ThresholdPowerZones.load(rules_dir),
        )


class ZoneRange(BaseModel):
    """The range of one zone in one unit.

    Attributes:
        low: Its lower bound; 0 when the zone starts from a stop.
        high: Its upper bound; None when the zone has none.
    """

    model_config = ConfigDict(frozen=True)

    low: NonNegativeFloat
    high: NonNegativeFloat | None


class PaceRange(BaseModel):
    """The pace range of one speed zone, in seconds per kilometre.

    Attributes:
        fastest_s_per_km: The fastest pace; None when the zone has no upper speed.
        slowest_s_per_km: The slowest pace; None when the zone starts from a stop.
    """

    model_config = ConfigDict(frozen=True)

    fastest_s_per_km: PositiveFloat | None
    slowest_s_per_km: PositiveFloat | None


class TrainingZone(BaseModel):
    """One zone, with its range in each system that defines one.

    Attributes:
        zone: The zone.
        name: Its name.
        running_heart_rate_bpm: Running heart rate range.
        cycling_heart_rate_bpm: Cycling heart rate range.
        speed_kmh: Running speed range, in kilometres per hour.
        pace: The same range as a pace.
        power_w: Cycling power range, in watts.
    """

    model_config = ConfigDict(frozen=True)

    zone: Zone
    name: ZoneName
    running_heart_rate_bpm: ZoneRange | None
    cycling_heart_rate_bpm: ZoneRange | None
    speed_kmh: ZoneRange | None
    pace: PaceRange | None
    power_w: ZoneRange | None


class MissingRanges(BaseModel):
    """A system without ranges, and the references it needs that are missing.

    Attributes:
        ranges: The system.
        needs: The references it lacks.
    """

    model_config = ConfigDict(frozen=True)

    ranges: ZoneSystem
    needs: list[ProfileValue]


class TrainingZonesSection(BaseModel):
    """The athlete's training zones.

    Attributes:
        zones: Every zone, from the lightest.
        missing: The systems without ranges, with what they need.
    """

    model_config = ConfigDict(frozen=True)

    zones: list[TrainingZone]
    missing: list[MissingRanges]


class ZoneReferences(BaseModel):
    """The references the zones are computed from; None when not shown.

    Attributes:
        resting_bpm: Resting heart rate.
        max_bpm: Maximal heart rate.
        maximal_aerobic_speed_kmh: Maximal aerobic speed, in kilometres per hour.
        threshold_power_w: Functional threshold power, in watts.
        lacking: The references the Performance section says missing or not readable.
    """

    model_config = ConfigDict(frozen=True)

    resting_bpm: PositiveFloat | None
    max_bpm: PositiveFloat | None
    maximal_aerobic_speed_kmh: PositiveFloat | None
    threshold_power_w: PositiveFloat | None
    lacking: list[ProfileValue]


def training_zones_section(references: ZoneReferences, rules: ZoneRules) -> TrainingZonesSection:
    """Compute every zone from the references the athlete gave.

    Args:
        references: The athlete's references.
        rules: The zone rules.

    Returns:
        The zones, and the systems that lack a reference.
    """
    resting, maximum = references.resting_bpm, references.max_bpm
    heart_rate_given = {
        ProfileValue.RESTING_HEART_RATE: resting,
        ProfileValue.MAX_HEART_RATE: maximum,
    }
    named = [value for value in heart_rate_given if value in references.lacking]
    unshown = [value for value, given in heart_rate_given.items() if given is None]
    heart_rate_needs = named or unshown
    speed = references.maximal_aerobic_speed_kmh
    power = references.threshold_power_w
    needs = {
        ZoneSystem.RUNNING_HEART_RATE: heart_rate_needs,
        ZoneSystem.CYCLING_HEART_RATE: heart_rate_needs,
        ZoneSystem.SPEED: [] if speed is not None else [ProfileValue.MAXIMAL_AEROBIC_SPEED],
        ZoneSystem.POWER: [] if power is not None else [ProfileValue.THRESHOLD_POWER],
    }
    zones = []
    for zone in ZONES:
        zones.append(
            TrainingZone(
                zone=zone,
                name=ZONE_NAMES[zone],
                running_heart_rate_bpm=_heart_rate(
                    rules.running_heart_rate, zone, resting, maximum
                ),
                cycling_heart_rate_bpm=_heart_rate(
                    rules.cycling_heart_rate, zone, resting, maximum
                ),
                speed_kmh=_scaled(rules.speed, zone, speed, SPEED_DIGITS),
                pace=_pace(rules.speed, zone, speed),
                power_w=_scaled(rules.power, zone, power, POWER_DIGITS),
            )
        )
    return TrainingZonesSection(
        zones=zones,
        missing=[
            MissingRanges(ranges=system, needs=lacking)
            for system, lacking in needs.items()
            if lacking
        ],
    )


def _heart_rate(
    rule: ZoneFractions, zone: Zone, resting: float | None, maximum: float | None
) -> ZoneRange | None:
    """Place a zone in the heart rate reserve.

    Args:
        rule: The fractions of heart rate reserve.
        zone: The zone.
        resting: Resting heart rate.
        maximum: Maximal heart rate.

    Returns:
        Its heart rate range, or None when the rule gives it none or a reference is missing.
    """
    if resting is None or maximum is None:
        return None
    reserve = maximum - resting
    return _mapped(rule, zone, lambda fraction: resting + fraction * reserve, BPM_DIGITS)


def _scaled(
    rule: ZoneFractions, zone: Zone, reference: float | None, digits: int
) -> ZoneRange | None:
    """Scale a zone's fractions by a reference.

    Args:
        rule: The fractions.
        zone: The zone.
        reference: The reference, None when missing.
        digits: Digits the range is shown with.

    Returns:
        The range, or None when the rule gives it none or the reference is missing.
    """
    if reference is None:
        return None
    return _mapped(rule, zone, lambda fraction: fraction * reference, digits)


def _mapped(
    rule: ZoneFractions, zone: Zone, value: Callable[[float], float], digits: int
) -> ZoneRange | None:
    """Turn a zone's fractions into values of a unit.

    Args:
        rule: The fractions.
        zone: The zone.
        value: The value of a fraction in the unit.
        digits: Digits the range is shown with.

    Returns:
        The range, or None when the rule gives the zone none.
    """
    bounds = rule.bounds(zone)
    if bounds is None:
        return None
    high = None if bounds.high is None else _shown(value(bounds.high), digits)
    return ZoneRange(low=_shown(value(bounds.low), digits), high=high)


def _pace(rule: ZoneFractions, zone: Zone, speed: float | None) -> PaceRange | None:
    """Give a speed zone as a pace, from the unrounded speeds.

    Args:
        rule: The fractions of maximal aerobic speed.
        zone: The zone.
        speed: Maximal aerobic speed in km/h, None when missing.

    Returns:
        The pace range, or None when the rule gives the zone none or the speed is missing.
    """
    bounds = None if speed is None else rule.bounds(zone)
    if speed is None or bounds is None:
        return None
    fastest = None if bounds.high is None else _seconds_per_km(bounds.high * speed)
    slowest = None if bounds.low == 0 else _seconds_per_km(bounds.low * speed)
    return PaceRange(fastest_s_per_km=fastest, slowest_s_per_km=slowest)


def _seconds_per_km(speed_kmh: float) -> float:
    """Turn a speed into a pace.

    Args:
        speed_kmh: A speed above zero, in kilometres per hour.

    Returns:
        The pace in whole seconds per kilometre.
    """
    return _shown(SECONDS_PER_HOUR / speed_kmh, PACE_DIGITS)


def _shown(value: float, digits: int) -> float:
    """Round a value as a watch shows it, a half always up.

    Args:
        value: The value.
        digits: Digits it is shown with.

    Returns:
        The value rounded, as it is written in decimal.
    """
    step = Decimal(1).scaleb(-digits)
    return float(Decimal(str(value)).quantize(step, rounding=ROUND_HALF_UP))
