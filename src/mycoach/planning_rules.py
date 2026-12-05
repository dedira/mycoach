"""Coaching rules the weekly planner applies, read from `knowledge/rules/`.

Planned sessions carry a zone of the 7-zone table of
`principles/intensity-zones-and-session-types`; commitments carry an effort band. The
limits are written as bands, so both are compared on the same ordered scale.
"""

from pathlib import Path
from typing import Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt, model_validator

from mycoach.athlete_health import BodyArea
from mycoach.facts import INTENSITY_ORDER, Intensity, Sport
from mycoach.rules import Rule

Zone = Literal[1, 2, 3, 4, 5, 6, 7]
"""A zone of the 7-zone table."""

ZONES: tuple[Zone, ...] = get_args(Zone)
"""Every zone, the lightest first."""


def at_least(band: Intensity, threshold: Intensity) -> bool:
    """Tell whether a band is as hard as a threshold or harder.

    Args:
        band: The band of a session.
        threshold: The lightest band that counts.

    Returns:
        True when the band reaches the threshold.
    """
    return INTENSITY_ORDER.index(band) >= INTENSITY_ORDER.index(threshold)


class ZoneBand(BaseModel):
    """The effort band of one intensity zone.

    Attributes:
        zone: The zone.
        band: Its band.
    """

    model_config = ConfigDict(frozen=True)

    zone: Zone
    band: Intensity


class ZoneEffortBands(Rule):
    """Effort band of each zone, to estimate the effort of a planned session."""

    FILE_NAME = "zone-effort-bands"

    zone_1: Intensity
    zone_2: Intensity
    zone_3: Intensity
    zone_4: Intensity
    zone_5: Intensity
    zone_6: Intensity
    zone_7: Intensity

    @model_validator(mode="after")
    def _rising(self) -> Self:
        """Require bands that never get lighter as the zone rises.

        Returns:
            The rule, unchanged.

        Raises:
            ValueError: A zone has a lighter band than the zone below it.
        """
        bands = [self.band(zone) for zone in ZONES]
        steps = zip(bands, bands[1:], strict=False)
        if any(not at_least(upper, lower) for lower, upper in steps):
            raise ValueError("bands must not get lighter as the zone rises")
        return self

    def by_zone(self) -> list[ZoneBand]:
        """Give the effort band of every zone.

        Returns:
            Each zone, lightest first, with its band.
        """
        return [ZoneBand(zone=zone, band=self.band(zone)) for zone in ZONES]

    def band(self, zone: Zone) -> Intensity:
        """Find the effort band of a zone.

        Args:
            zone: The zone.

        Returns:
            Its band.
        """
        band: Intensity = getattr(self, f"zone_{zone}")
        return band


class HardSessionCap(Rule):
    """At most a number of hard sessions, all sports, in any window of days."""

    FILE_NAME = "hard-session-cap"

    max_hard_sessions: PositiveInt
    window_days: PositiveInt
    hard_from_band: Intensity


class WaterPoloMatchRecovery(Rule):
    """No hard run too soon after the end of a water-polo match."""

    FILE_NAME = "water-polo-match-recovery"

    hours_after_match: PositiveInt
    hard_running_from_band: Intensity


class WeeklyRunningVolume(Rule):
    """Running distance of a week at most a ratio of the recent weekly mean."""

    FILE_NAME = "weekly-running-volume"

    max_ratio: float = Field(ge=1)
    baseline_weeks: PositiveInt


class RestDays(Rule):
    """Days a week without any session."""

    FILE_NAME = "rest-days"

    min_rest_days: NonNegativeInt


class InjuryPreventionStrength(Rule):
    """Strength or mobility sessions a week for the injury areas."""

    FILE_NAME = "injury-prevention-strength"

    min_sessions: NonNegativeInt


class WeekAxisSessions(Rule):
    """Zones a week's coached sessions must reach for the energy system it is built on."""

    FILE_NAME = "week-axis-sessions"

    lactic_zone: Zone
    alactic_zone: Zone
    aerobic_top_zone: Zone

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        """Require the aerobic top below the lactic zone, itself below the alactic one.

        Returns:
            The rule, unchanged.

        Raises:
            ValueError: The zones are not in that order.
        """
        if not self.aerobic_top_zone < self.lactic_zone < self.alactic_zone:
            raise ValueError("zones must rise from aerobic top to lactic to alactic")
        return self


class ConservativeMode(Rule):
    """What a painful body area asks: no hard session that loads it, and a check-in."""

    FILE_NAME = "conservative-mode"

    check_in_every_days: PositiveInt
    loaded_by: dict[BodyArea, frozenset[Sport]]

    @model_validator(mode="after")
    def _every_area(self) -> Self:
        """Require the sports that load every body area, so none is left unchecked.

        Returns:
            The rule, unchanged.

        Raises:
            ValueError: A body area is not listed.
        """
        missing = [area.value for area in BodyArea if area not in self.loaded_by]
        if missing:
            raise ValueError(f"loaded_by lacks: {', '.join(missing)}")
        return self


class PlanningRules(BaseModel):
    """Every rule the weekly planner applies.

    Attributes:
        zone_bands: Effort band of each zone.
        hard_cap: Cap on hard sessions.
        match_recovery: Delay before a hard run after a water-polo match.
        weekly_volume: Cap on the running distance of a week.
        rest_days: Days without any session.
        strength: Strength or mobility sessions for the injury areas.
        axis: Zones the sessions must reach for the week's axis.
        conservative: What a painful body area asks of the week.
    """

    model_config = ConfigDict(frozen=True)

    zone_bands: ZoneEffortBands
    hard_cap: HardSessionCap
    match_recovery: WaterPoloMatchRecovery
    weekly_volume: WeeklyRunningVolume
    rest_days: RestDays
    strength: InjuryPreventionStrength
    axis: WeekAxisSessions
    conservative: ConservativeMode

    @classmethod
    def load(cls, rules_dir: Path) -> PlanningRules:
        """Read every planning rule.

        Args:
            rules_dir: Folder of the rule files.

        Returns:
            The rules.

        Raises:
            ConfigurationError: A rule file is missing or invalid.
        """
        return cls(
            zone_bands=ZoneEffortBands.load(rules_dir),
            hard_cap=HardSessionCap.load(rules_dir),
            match_recovery=WaterPoloMatchRecovery.load(rules_dir),
            weekly_volume=WeeklyRunningVolume.load(rules_dir),
            rest_days=RestDays.load(rules_dir),
            strength=InjuryPreventionStrength.load(rules_dir),
            axis=WeekAxisSessions.load(rules_dir),
            conservative=ConservativeMode.load(rules_dir),
        )
