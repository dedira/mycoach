"""Unit tests for the run spike rule shared by the load engine and the guardrails."""

import datetime as dt
from pathlib import Path

from mycoach.rules import RunningSessionSpike
from mycoach.run_spikes import DatedRun, check_runs

SPIKE = RunningSessionSpike.load(Path(__file__).parents[2] / "knowledge" / "rules")
"""The real spike rule: 1.10 times the longest run of 30 days."""

DAY = dt.date(2030, 1, 31)
"""An invented day."""


def _run(days_before: int, km: float, label: str = "run") -> DatedRun:
    """Build a run.

    Args:
        days_before: Days before `DAY`.
        km: Distance.
        label: Name.

    Returns:
        The run.
    """
    return DatedRun(day=DAY - dt.timedelta(days=days_before), distance_km=km, label=label)


def test_window_edges_and_same_day_runs() -> None:
    """The window holds the 30 days before, never the same day."""
    reference = [_run(30, 20), _run(31, 50), _run(0, 40)]

    (result,) = check_runs(reference, [_run(0, 22.5, "checked")], SPIKE)

    assert result.previous_longest_km == 20
    assert result.is_spike


def test_exactly_at_the_ratio_is_not_a_spike_and_no_reference_is_reported() -> None:
    """At exactly 1.10 times, the run passes; without earlier run, it has no reference."""
    first, second = check_runs([], [_run(5, 20, "a"), _run(0, 22, "b")], SPIKE)

    assert (first.previous_longest_km, first.is_spike) == (None, False)
    assert (second.previous_longest_km, second.is_spike) == (20, False)
