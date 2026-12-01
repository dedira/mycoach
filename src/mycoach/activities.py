"""Source-neutral activity records."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class SportFamily(StrEnum):
    """Broad sport groups used across sources. Each source adapter maps its own keys."""

    RUNNING = "running"
    HIKING = "hiking"
    CYCLING = "cycling"
    STRENGTH = "strength"
    SWIMMING = "swimming"
    OTHER = "other"


METRES_PER_KILOMETRE = 1000
"""Metres in a kilometre."""

ALWAYS_OPTIONAL = frozenset({"normalized_power_w"})
"""Measurements only some equipment records, never reported as a gap: most activities
have no power meter."""

ON_FOOT = frozenset({SportFamily.RUNNING, SportFamily.HIKING})
"""Sport families on foot: their distance and elevation load the legs."""


class Activity(BaseModel):
    """One recorded training activity, independent of the platform it came from.

    Optional fields are `None` when the source did not provide them. They are never
    filled with a guessed value: callers use `missing_fields` to report the gap.

    Attributes:
        source: Name of the platform the activity was read from.
        source_id: Identifier of the activity on that platform.
        name: Title given to the activity, if any.
        sport: Sport key as given by the source.
        sport_family: Broad sport group derived from `sport`.
        start_local: Start time in the athlete's local time.
        duration_s: Elapsed duration in seconds.
        moving_duration_s: Duration in motion in seconds.
        distance_m: Distance in metres.
        elevation_gain_m: Positive elevation gain in metres.
        elevation_loss_m: Elevation loss in metres, as a positive number.
        min_elevation_m: Lowest recorded elevation in metres.
        max_elevation_m: Highest recorded elevation in metres.
        average_hr_bpm: Average heart rate in beats per minute.
        max_hr_bpm: Maximum heart rate in beats per minute.
        normalized_power_w: Normalized power in watts, from a power meter.
    """

    model_config = ConfigDict(frozen=True)

    source: str
    source_id: str
    name: str | None
    sport: str
    sport_family: SportFamily
    start_local: datetime
    duration_s: float
    moving_duration_s: float | None
    distance_m: float | None
    elevation_gain_m: float | None
    elevation_loss_m: float | None
    min_elevation_m: float | None
    max_elevation_m: float | None
    average_hr_bpm: float | None
    max_hr_bpm: float | None
    normalized_power_w: float | None

    def missing_fields(self) -> list[str]:
        """List the optional measurements the source did not provide.

        Returns:
            Names of the fields whose value is `None`, in declaration order, apart from
            those only some equipment records.
        """
        return [field for field, value in self if value is None and field not in ALWAYS_OPTIONAL]
