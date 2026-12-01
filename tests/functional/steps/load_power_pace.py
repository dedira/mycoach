"""Steps of `acceptance/load-management.feature` about the effort estimated from power or pace.

The athlete's threshold power and maximal aerobic speed are written into the training
references of the test's directory, the recorded activities are stored as a fetch stores
them, and the load is read from the API.
"""

import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

from pytest_bdd import given, parsers, then

from mycoach.facts import Intensity
from mycoach.load import EffortSource
from tests.functional.steps.load import REFERENCES_FILE, LoadRun, import_recorded
from tests.functional.steps.load_heart_rate import is_estimated, only_session

BUILT_SCENARIOS = frozenset({"AC-211", "AC-212", "AC-213", "AC-214", "AC-215"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

FTP_KEY = "ftp_w"
"""Key of the threshold power in the athlete's training references."""

VMA_KEY = "vma_kmh"
"""Key of the maximal aerobic speed in the athlete's training references."""

VIRTUAL_RIDE_WITHOUT_HEART_RATE = "virtual_ride_without_heart_rate"
"""Recorded virtual ride of Saturday 12 January 2030 (shifted date), with power only."""

HILLY_RUN_WITHOUT_HEART_RATE = "hilly_run_without_heart_rate"
"""Recorded run of Sunday 13 January 2030 (shifted date), climbing about 24 m a km."""

FLAT_RUN_WITH_HEART_RATE = "flat_run_with_heart_rate"
"""Recorded run of Monday 14 January 2030 (shifted date), flat, with heart rate."""

DAY_AFTER = {
    VIRTUAL_RIDE_WITHOUT_HEART_RATE: date(2030, 1, 13),
    HILLY_RUN_WITHOUT_HEART_RATE: date(2030, 1, 14),
    FLAT_RUN_WITH_HEART_RATE: date(2030, 1, 15),
}
"""Day the load is read after each recorded activity."""

BANDS = {
    "an easy": Intensity.EASY,
    "a moderate": Intensity.MODERATE,
    "a high": Intensity.HIGH,
    "a maximal": Intensity.MAXIMAL,
}
"""Band each estimated effort a scenario names stands for."""

SOURCES = {
    "heart rate": EffortSource.HEART_RATE,
    "power": EffortSource.POWER,
    "pace": EffortSource.PACE,
}
"""Measure each estimated effort a scenario names comes from."""

ESTIMATED_EFFORT = (
    r"the (?:run|ride) counts with (?P<band>an easy|a moderate|a high|a maximal) effort"
    r" estimated from its (?P<source>heart rate|power|pace)"
)
"""A step naming the estimated effort of the single session, without its range."""


def _write_reference(load_dir: Path, key: str, value: float) -> None:
    """Add one value to the athlete's training references of the test's directory.

    Args:
        load_dir: Data directory, whose parent holds the references.
        key: Key of the value.
        value: The value.
    """
    path = load_dir.parent / REFERENCES_FILE
    references = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    path.write_text(json.dumps({**references, key: value}), encoding="utf-8")


def _has_no_reference(load_dir: Path, key: str) -> None:
    """Check the athlete's training references do not give a value.

    Args:
        load_dir: Data directory, whose parent holds the references.
        key: Key of the value.
    """
    path = load_dir.parent / REFERENCES_FILE
    references = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    assert key not in references


@given("the athlete wrote no threshold power")
def no_threshold_power(load_dir: Path) -> None:
    """The athlete's training references give no threshold power.

    Args:
        load_dir: Data directory.
    """
    _has_no_reference(load_dir, FTP_KEY)


@given("the athlete wrote no maximal aerobic speed")
def no_maximal_aerobic_speed(load_dir: Path) -> None:
    """The athlete's training references give no maximal aerobic speed.

    Args:
        load_dir: Data directory.
    """
    _has_no_reference(load_dir, VMA_KEY)


@given(parsers.parse("the athlete's threshold power is {watts:d} watts"))
def threshold_power(load_dir: Path, watts: int) -> None:
    """Write the athlete's threshold power.

    Args:
        load_dir: Data directory.
        watts: The threshold power.
    """
    _write_reference(load_dir, FTP_KEY, watts)


@given(parsers.parse("the athlete's maximal aerobic speed is {speed:d} km/h"))
def maximal_aerobic_speed(load_dir: Path, speed: int) -> None:
    """Write the athlete's maximal aerobic speed.

    Args:
        load_dir: Data directory.
        speed: The speed in kilometres per hour.
    """
    _write_reference(load_dir, VMA_KEY, speed)


def _import_and_freeze(
    load_dir: Path, load_run: LoadRun, freeze_day: Callable[[date], None], name: str
) -> None:
    """Store one recorded activity, the load read the day after.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
        freeze_day: Freezes the clock.
        name: Fixture name.
    """
    freeze_day(DAY_AFTER[name])
    import_recorded(load_dir, load_run, name)


@given("a virtual ride with power and without heart rate was imported for Saturday")
def virtual_ride_without_heart_rate(
    load_dir: Path, load_run: LoadRun, freeze_day: Callable[[date], None]
) -> None:
    """Store the recorded virtual ride with power and without heart rate.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
        freeze_day: Freezes the clock.
    """
    _import_and_freeze(load_dir, load_run, freeze_day, VIRTUAL_RIDE_WITHOUT_HEART_RATE)


@given("a hilly run without heart rate was imported for Sunday")
def hilly_run_without_heart_rate(
    load_dir: Path, load_run: LoadRun, freeze_day: Callable[[date], None]
) -> None:
    """Store the recorded hilly run without heart rate.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
        freeze_day: Freezes the clock.
    """
    _import_and_freeze(load_dir, load_run, freeze_day, HILLY_RUN_WITHOUT_HEART_RATE)


@given("a flat run with heart rate was imported for Monday")
def flat_run_with_heart_rate(
    load_dir: Path, load_run: LoadRun, freeze_day: Callable[[date], None]
) -> None:
    """Store the recorded flat run with heart rate.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
        freeze_day: Freezes the clock.
    """
    _import_and_freeze(load_dir, load_run, freeze_day, FLAT_RUN_WITH_HEART_RATE)


@then(parsers.re(ESTIMATED_EFFORT))
def counts_with_estimate(load_run: LoadRun, band: str, source: str) -> None:
    """The session's effort is the middle and range of the band the scenario names.

    Args:
        load_run: Run of the scenario.
        band: The band named.
        source: The measure named.
    """
    is_estimated(only_session(load_run.result()), BANDS[band], SOURCES[source])


@then(parsers.re(r"the (?:run|ride) counts with an unknown effort"))
def counts_unknown(load_run: LoadRun) -> None:
    """The session's effort is unknown.

    Args:
        load_run: Run of the scenario.
    """
    session = only_session(load_run.result())
    assert session.effort_source is EffortSource.UNKNOWN
    assert session.effort is None
