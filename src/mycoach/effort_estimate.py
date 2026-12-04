"""Effort estimated for an activity the athlete did not rate, from what it recorded.

Three measures can place an activity in one of the four effort bands: its average heart
rate against the athlete's heart rate reserve, a ride's normalized power against the
athlete's threshold power, and a flat run's average moving speed against the athlete's
maximal aerobic speed. On a ride, power comes first: it follows the surges an average
heart rate smooths out. On a run, heart rate comes first: terrain and wind change the
speed an effort gives. Every other sport is estimated from heart rate only. Power and
speed are placed in the athlete's training zones, and each zone gives its effort band, so
a ride or a run is estimated as the profile shows its zone; heart rate keeps bands of its
own, as an average hides the intervals of a session. The bounds are rules from sourced
cards.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from mycoach.activities import METRES_PER_KILOMETRE, Activity, SportFamily
from mycoach.facts import Intensity
from mycoach.heart_rate import HeartRateProfile
from mycoach.heart_rate_effort import estimated_band
from mycoach.load_rules import LoadRules
from mycoach.performance_references import PerformanceReferences
from mycoach.planning_rules import ZoneEffortBands
from mycoach.training_zones import ZoneFractions

KMH_PER_METRE_PER_SECOND = 3.6
"""Kilometres per hour in one metre per second."""


class EstimateBasis(StrEnum):
    """The measure an estimated effort comes from."""

    HEART_RATE = "heart_rate"
    POWER = "power"
    PACE = "pace"


class EffortEstimate(BaseModel):
    """The band an activity's measures place it in.

    Attributes:
        band: The effort band.
        basis: The measure that placed it.
    """

    model_config = ConfigDict(frozen=True)

    band: Intensity
    basis: EstimateBasis


def estimate_effort(
    activity: Activity,
    profile: HeartRateProfile | None,
    references: PerformanceReferences | None,
    rules: LoadRules,
) -> EffortEstimate | None:
    """Place an activity in an effort band from the first measure that can.

    Args:
        activity: The activity.
        profile: The athlete's heart rate parameters, None when unknown.
        references: The athlete's threshold power and maximal aerobic speed, None when
            unknown.
        rules: Coaching rules, for the bounds of each measure.

    Returns:
        The band and the measure behind it, or None when no measure can place it.
    """
    heart_rate = estimated_band(activity.average_hr_bpm, profile, rules.heart_rate_bands)
    by_heart_rate = (heart_rate, EstimateBasis.HEART_RATE)
    if activity.sport_family is SportFamily.CYCLING:
        power = power_band(activity, references, rules)
        candidates = [(power, EstimateBasis.POWER), by_heart_rate]
    elif activity.sport_family is SportFamily.RUNNING:
        pace = speed_band(activity, references, rules)
        candidates = [by_heart_rate, (pace, EstimateBasis.PACE)]
    else:
        candidates = [by_heart_rate]
    for band, basis in candidates:
        if band is not None:
            return EffortEstimate(band=band, basis=basis)
    return None


def power_band(
    activity: Activity,
    references: PerformanceReferences | None,
    rules: LoadRules,
) -> Intensity | None:
    """Place a ride's normalized power in a power zone, and give that zone's effort band.

    Args:
        activity: The ride.
        references: The athlete's references, None when unknown.
        rules: The power zones and the band of each zone.

    Returns:
        The band, None without normalized power or threshold power.
    """
    power = activity.normalized_power_w
    if power is None or references is None or references.ftp_w is None:
        return None
    return _zone_band(power / references.ftp_w, rules.power_zones, rules.zone_bands)


def speed_band(
    activity: Activity,
    references: PerformanceReferences | None,
    rules: LoadRules,
) -> Intensity | None:
    """Place a flat run's average moving speed in a speed zone, and give its effort band.

    Args:
        activity: The run.
        references: The athlete's references, None when unknown.
        rules: The speed zones, the band of each zone and the climbing a run may have
            to count as flat.

    Returns:
        The band, None without distance, moving time, elevation gain or maximal aerobic
        speed, or when the run climbs too much for its speed to tell its effort.
    """
    distance, moving = activity.distance_m, activity.moving_duration_s
    gain = activity.elevation_gain_m
    if distance is None or moving is None or gain is None:
        return None
    if references is None or references.vma_kmh is None:
        return None
    has_moved = distance > 0 and moving > 0
    if not has_moved:
        return None
    is_flat = gain / (distance / METRES_PER_KILOMETRE) <= rules.flat_run.flat_up_to_gain_m_per_km
    if not is_flat:
        return None
    fraction = distance / moving * KMH_PER_METRE_PER_SECOND / references.vma_kmh
    return _zone_band(fraction, rules.speed_zones, rules.zone_bands)


def _zone_band(fraction: float, zones: ZoneFractions, bands: ZoneEffortBands) -> Intensity | None:
    """Give the effort band of the zone a fraction of a reference falls in.

    Args:
        fraction: The fraction of the reference.
        zones: The zones of the reference.
        bands: The band of each zone.

    Returns:
        The band, None when the fraction is in no zone.
    """
    zone = zones.zone_of(fraction)
    return None if zone is None else bands.band(zone)
