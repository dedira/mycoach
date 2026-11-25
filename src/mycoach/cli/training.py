"""What the training commands read: activities, recorded facts, rules and heart rate profile."""

import os
from datetime import datetime
from pathlib import Path

from mycoach.activities import Activity
from mycoach.cli.settings import data_directory, rules_directory
from mycoach.heart_rate import HeartRateProfile
from mycoach.journal import LocalJournal
from mycoach.load import LoadSummary, load_summary
from mycoach.rules import LoadRules
from mycoach.sources.garmin_personal_api import SOURCE_NAME, parse_activity
from mycoach.store import LocalActivityStore

HEART_RATE_ENV = "MYCOACH_HEART_RATE"
"""Environment variable overriding the heart rate profile file."""

DEFAULT_HEART_RATE = Path("private/heart_rate.json")
"""Heart rate profile used when the environment variable is not set."""

CONSTRAINTS_ENV = "MYCOACH_CONSTRAINTS"
"""Environment variable overriding the athlete's constraints file."""

DEFAULT_CONSTRAINTS = Path("private/constraints.json")
"""Constraints file used when the environment variable is not set."""

RACES_ENV = "MYCOACH_RACES"
"""Environment variable overriding the athlete's races file."""

DEFAULT_RACES = Path("private/races.json")
"""Races file used when the environment variable is not set."""


def heart_rate_path() -> Path:
    """Locate the heart rate profile.

    Returns:
        The file named by `HEART_RATE_ENV`, or `DEFAULT_HEART_RATE`.
    """
    return Path(os.environ.get(HEART_RATE_ENV, DEFAULT_HEART_RATE))


def constraints_path() -> Path:
    """Locate the athlete's constraints file.

    Returns:
        The file named by `CONSTRAINTS_ENV`, or `DEFAULT_CONSTRAINTS`.
    """
    return Path(os.environ.get(CONSTRAINTS_ENV, DEFAULT_CONSTRAINTS))


def races_path() -> Path:
    """Locate the athlete's races file.

    Returns:
        The file named by `RACES_ENV`, or `DEFAULT_RACES`.
    """
    return Path(os.environ.get(RACES_ENV, DEFAULT_RACES))


def recorded_activities() -> list[Activity]:
    """Read the plausible activities fetched from the activity source.

    Returns:
        The activities.

    Raises:
        MyCoachError: A stored payload cannot be read.
    """
    payloads = LocalActivityStore(data_directory(), SOURCE_NAME).plausible_payloads()
    return [parse_activity(payload) for payload in payloads]


def current_summary() -> LoadSummary:
    """Compute the load up to today from everything stored.

    Returns:
        The summary.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    return load_summary(
        recorded_activities(),
        LocalJournal(data_directory()).facts(),
        HeartRateProfile.load(heart_rate_path()),
        LoadRules.load(rules_directory()),
        datetime.now().astimezone().date(),
    )
