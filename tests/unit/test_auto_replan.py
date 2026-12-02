"""Unit tests for asking a replanning only when a change brings a new deviation."""

import datetime as dt
from collections.abc import Iterator

import pytest

from mycoach.application import auto_replan
from mycoach.application.auto_replan import Watched, replan_after
from mycoach.errors import ConfigurationError, MyCoachError
from mycoach.plan_deviations import Deviation, Trigger

DAY = dt.date(2030, 1, 10)
"""Day of the invented deviations."""

KNOWN = Deviation(trigger=Trigger.UNPLANNED_SESSION, day=DAY, detail="cycling on Thursday")
"""A deviation already there before the change."""

NEW = Deviation(trigger=Trigger.UNAVAILABLE_DAY, day=DAY, detail="Thursday said unavailable")
"""A deviation the change brings."""

RESULT = "changed"
"""What the invented change returns."""


def _reads(monkeypatch: pytest.MonkeyPatch, *reads: frozenset[Deviation] | MyCoachError) -> None:
    """Make the week read give these deviations, or raise, one read after the other.

    Args:
        monkeypatch: Pytest helper to replace the read.
        *reads: What each read gives, before then after the change.
    """
    answers: Iterator[frozenset[Deviation] | MyCoachError] = iter(reads)

    def read(watched: Watched) -> frozenset[Deviation]:
        """Give the next answer.

        Args:
            watched: Which deviations count, unused here.

        Returns:
            The deviations.

        Raises:
            MyCoachError: When the next answer is an error.
        """
        answer = next(answers)
        if isinstance(answer, MyCoachError):
            raise answer
        return answer

    monkeypatch.setattr(auto_replan, "current_deviations", read)


class Starts:
    """Counts the replannings asked for.

    Attributes:
        count: How many were asked for.
    """

    def __init__(self) -> None:
        """Start with none."""
        self.count = 0

    def __call__(self) -> None:
        """Count one."""
        self.count += 1


def test_a_change_bringing_a_new_deviation_asks_for_a_replanning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A deviation that was not there before the change asks once."""
    _reads(monkeypatch, frozenset({KNOWN}), frozenset({KNOWN, NEW}))
    starts = Starts()

    assert replan_after(lambda: RESULT, starts, Watched.DEPARTURES) == RESULT
    assert starts.count == 1


def test_a_change_bringing_nothing_new_asks_for_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """A deviation already accounted for, or one that went away, costs no call."""
    _reads(monkeypatch, frozenset({KNOWN, NEW}), frozenset({KNOWN}))
    starts = Starts()

    replan_after(lambda: RESULT, starts, Watched.DEPARTURES)

    assert starts.count == 0


def test_a_week_that_cannot_be_read_never_blocks_the_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The change stands and nothing is asked when the week cannot be read."""
    _reads(monkeypatch, ConfigurationError("no constraints"))
    starts = Starts()

    assert replan_after(lambda: RESULT, starts, Watched.DEPARTURES) == RESULT
    assert starts.count == 0


def test_a_replanning_that_cannot_be_queued_never_blocks_the_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The change stands when the job store refuses the replanning."""
    _reads(monkeypatch, frozenset(), frozenset({NEW}))

    def refuse() -> None:
        """Refuse like a job store that cannot be written.

        Raises:
            ConfigurationError: Always.
        """
        raise ConfigurationError("jobs cannot be written")

    assert replan_after(lambda: RESULT, refuse, Watched.DEPARTURES) == RESULT
