"""Coaching rules the weekly planner applies, read from `knowledge/rules/`."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from mycoach.facts import Intensity
from mycoach.rules import Rule

LOWEST_ZONE = 1
"""First zone of the 7-zone table of `principles/intensity-zones-and-session-types`."""

HIGHEST_ZONE = 7
"""Last zone of that table."""

Zone = Literal[1, 2, 3, 4, 5, 6, 7]
"""A zone of the 7-zone table."""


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
    hard_from_zone: int = Field(ge=LOWEST_ZONE, le=HIGHEST_ZONE)


class WaterPoloMatchRecovery(Rule):
    """No hard run too soon after the start of a water-polo match."""

    FILE_NAME = "water-polo-match-recovery"

    hours_after_match: PositiveInt
    hard_running_from_zone: int = Field(ge=LOWEST_ZONE, le=HIGHEST_ZONE)


class PlanningRules(BaseModel):
    """Every rule the weekly planner applies.

    Attributes:
        zone_bands: Effort band of each zone.
        hard_cap: Cap on hard sessions.
        match_recovery: Delay before a hard run after a water-polo match.
    """

    model_config = ConfigDict(frozen=True)

    zone_bands: ZoneEffortBands
    hard_cap: HardSessionCap
    match_recovery: WaterPoloMatchRecovery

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
        )
