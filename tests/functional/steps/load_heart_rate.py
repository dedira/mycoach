"""Steps of `acceptance/load-management.feature` about the effort estimated from heart rate.

The recorded activities are stored as a fetch stores them, with the invented heart rate
profile of the load steps, and the load is read from the API.
"""

from collections.abc import Callable
from datetime import date
from pathlib import Path

from pytest_bdd import given, parsers, then

from mycoach.facts import Intensity
from mycoach.load import EffortSource, LoadSummary, SessionLoad
from mycoach.rules import LoadRules
from tests.functional.steps.load import (
    RULES_DIR,
    TEST_PROFILE,
    LoadRun,
    _import,
)

BUILT_SCENARIOS = frozenset({"AC-208", "AC-209", "AC-210"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

RUN_WITH_HEART_RATE = "run_with_heart_rate"
"""Recorded run of Wednesday 2 January 2030 (shifted date), with an average heart rate."""

RUN_WITHOUT_HEART_RATE = "run_without_heart_rate"
"""Recorded run of Thursday 3 January 2030 (shifted date), without heart rate."""

DAY_AFTER_RUN_WITH_HEART_RATE = date(2030, 1, 3)
"""Day the load is read after the run with heart rate."""

DAY_AFTER_RUN_WITHOUT_HEART_RATE = date(2030, 1, 4)
"""Day the load is read after the run without heart rate."""

UNKNOWN_THRESHOLD = "unknown"
"""How a scenario says the athlete wrote no lactate threshold."""

ESTIMATED_EFFORTS = {
    "a high effort estimated from its heart rate": Intensity.HIGH,
    "a moderate effort estimated from its heart rate": Intensity.MODERATE,
}
"""Band each estimated effort a scenario names stands for."""

UNKNOWN_EFFORT = "an unknown effort"
"""How a scenario says no effort is known."""


def _only(summary: LoadSummary) -> SessionLoad:
    """Take the single session of the summary.

    Args:
        summary: The load.

    Returns:
        Its session.
    """
    assert len(summary.sessions) == 1
    return summary.sessions[0]


def _is_estimated(session: SessionLoad, band: Intensity) -> None:
    """Check a session counts with the middle and range of a band, estimated from heart rate.

    Args:
        session: The session.
        band: The band expected.
    """
    anchor = LoadRules.load(RULES_DIR).anchors.for_intensity(band)
    assert session.effort_source is EffortSource.HEART_RATE
    assert session.effort == anchor.rpe
    assert (session.lowest_effort, session.highest_effort) == (
        anchor.lowest_rpe,
        anchor.highest_rpe,
    )


@given(parsers.parse("the athlete's lactate threshold heart rate is {threshold}"))
def lactate_threshold(load_dir: Path, tmp_path: Path, threshold: str) -> None:
    """Write the threshold into the invented profile, or leave it out.

    Args:
        load_dir: Data directory, set up first so this profile replaces its own.
        tmp_path: Temporary directory of the test, holding the profile.
        threshold: Heart rate in beats per minute, or `unknown`.
    """
    if threshold == UNKNOWN_THRESHOLD:
        return
    profile = TEST_PROFILE.model_copy(update={"lactate_threshold_bpm": int(threshold)})
    (tmp_path / "heart_rate.json").write_text(profile.model_dump_json(), encoding="utf-8")


@given("a run with heart rate was imported for Wednesday")
def run_with_heart_rate(
    load_dir: Path, load_run: LoadRun, freeze_day: Callable[[date], None]
) -> None:
    """Store the recorded run with heart rate, the load read the day after.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
        freeze_day: Freezes the clock.
    """
    freeze_day(DAY_AFTER_RUN_WITH_HEART_RATE)
    _import(load_dir, load_run, RUN_WITH_HEART_RATE)


@given("a run without heart rate was imported for Thursday")
def run_without_heart_rate(
    load_dir: Path, load_run: LoadRun, freeze_day: Callable[[date], None]
) -> None:
    """Store the recorded run without heart rate, the load read the day after.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
        freeze_day: Freezes the clock.
    """
    freeze_day(DAY_AFTER_RUN_WITHOUT_HEART_RATE)
    _import(load_dir, load_run, RUN_WITHOUT_HEART_RATE)


@then("the ride counts with a moderate effort estimated from its heart rate, with its range")
def ride_estimated(load_run: LoadRun) -> None:
    """The ride's effort is the middle of the moderate band, with the band's range.

    Args:
        load_run: Run of the scenario.
    """
    summary = load_run.result()
    session = _only(summary)
    _is_estimated(session, Intensity.MODERATE)
    assert summary.short.heart_rate_load == session.systemic_load
    assert summary.short.sessions_without_load == 0


@then(parsers.parse("the run counts with {effort}"))
def run_counts(load_run: LoadRun, effort: str) -> None:
    """The run's effort is the band the scenario names, or unknown.

    Args:
        load_run: Run of the scenario.
        effort: The effort the scenario names.
    """
    session = _only(load_run.result())
    if effort == UNKNOWN_EFFORT:
        assert session.effort_source is EffortSource.UNKNOWN
        assert session.effort is None
        return
    _is_estimated(session, ESTIMATED_EFFORTS[effort])
