"""The values of the athlete's profile the coach reads, each of which may be missing."""

from enum import StrEnum


class ProfileValue(StrEnum):
    """A value of the profile the coach reads, which may be missing."""

    WEIGHT = "weight"
    WEIGHT_SET_ON = "weight_set_on"
    TESTED_ON = "tested_on"
    MAX_HEART_RATE = "max_heart_rate"
    RESTING_HEART_RATE = "resting_heart_rate"
    LACTATE_THRESHOLD_HEART_RATE = "lactate_threshold_heart_rate"
    THRESHOLD_POWER = "threshold_power"
    MAXIMAL_AEROBIC_SPEED = "maximal_aerobic_speed"
    THRESHOLD_POWER_TESTED_ON = "threshold_power_tested_on"
    MAXIMAL_AEROBIC_SPEED_TESTED_ON = "maximal_aerobic_speed_tested_on"
    SPORTS = "sports"
    RUNNING_VOLUME = "running_volume"
    RACES = "races"
    CONSTRAINTS = "constraints"
    HEALTH = "health"
    INTERACTION = "interaction"
