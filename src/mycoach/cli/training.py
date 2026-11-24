"""What the training commands read: activities, recorded facts, rules and heart rate profile."""

import os
from datetime import datetime
from pathlib import Path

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


def heart_rate_path() -> Path:
    """Locate the heart rate profile.

    Returns:
        The file named by `HEART_RATE_ENV`, or `DEFAULT_HEART_RATE`.
    """
    return Path(os.environ.get(HEART_RATE_ENV, DEFAULT_HEART_RATE))


def current_summary() -> LoadSummary:
    """Compute the load up to today from everything stored.

    Returns:
        The summary.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    data_dir = data_directory()
    payloads = LocalActivityStore(data_dir, SOURCE_NAME).plausible_payloads()
    return load_summary(
        [parse_activity(payload) for payload in payloads],
        LocalJournal(data_dir).facts(),
        HeartRateProfile.load(heart_rate_path()),
        LoadRules.load(rules_directory()),
        datetime.now().astimezone().date(),
    )
