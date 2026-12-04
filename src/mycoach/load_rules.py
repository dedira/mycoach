"""Every rule the load engine applies, read together from `knowledge/rules/`.

A ride's power and a flat run's speed are placed in a training zone, and the zone gives
the effort band, so the load estimates an effort as the profile shows its zone.
"""

from pathlib import Path

from pydantic import BaseModel, ConfigDict

from mycoach.planning_rules import ZoneEffortBands
from mycoach.rules import (
    BanisterTrimp,
    FlatRun,
    HeartRateReserveEffortBands,
    LoadWindows,
    RpeCategoryAnchors,
    RunningSessionSpike,
)
from mycoach.training_zones import AerobicSpeedZones, ThresholdPowerZones


class LoadRules(BaseModel):
    """Every rule the load engine applies.

    Attributes:
        anchors: Efforts of verbal levels.
        spike: Flag on runs.
        windows: Summing windows.
        trimp: Banister coefficients.
        heart_rate_bands: Effort bands of an average heart rate.
        power_zones: Power zones, placing a ride's normalized power.
        speed_zones: Speed zones, placing a flat run's speed.
        flat_run: The climbing a run may have for its speed to tell its effort.
        zone_bands: Effort band of each zone.
    """

    model_config = ConfigDict(frozen=True)

    anchors: RpeCategoryAnchors
    spike: RunningSessionSpike
    windows: LoadWindows
    trimp: BanisterTrimp
    heart_rate_bands: HeartRateReserveEffortBands
    power_zones: ThresholdPowerZones
    speed_zones: AerobicSpeedZones
    flat_run: FlatRun
    zone_bands: ZoneEffortBands

    @classmethod
    def load(cls, rules_dir: Path) -> LoadRules:
        """Read every load rule.

        Args:
            rules_dir: Folder of the rule files.

        Returns:
            The rules.

        Raises:
            ConfigurationError: A rule file is missing or invalid.
        """
        return cls(
            anchors=RpeCategoryAnchors.load(rules_dir),
            spike=RunningSessionSpike.load(rules_dir),
            windows=LoadWindows.load(rules_dir),
            trimp=BanisterTrimp.load(rules_dir),
            heart_rate_bands=HeartRateReserveEffortBands.load(rules_dir),
            power_zones=ThresholdPowerZones.load(rules_dir),
            speed_zones=AerobicSpeedZones.load(rules_dir),
            flat_run=FlatRun.load(rules_dir),
            zone_bands=ZoneEffortBands.load(rules_dir),
        )
