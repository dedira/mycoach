"""Unit tests for asking a replanning only when a change brings a new deviation."""

import datetime as dt
from collections.abc import Iterator
from pathlib import Path

import pytest
import time_machine

from mycoach.application import auto_replan
from mycoach.application.auto_replan import (
    NO_PLAN,
    Watched,
    WeekDeviations,
    current_deviations,
    replan_after,
)
from mycoach.errors import ConfigurationError, MyCoachError, VersionNotFoundError
from mycoach.facts import UnavailabilityFact
from mycoach.journal import LocalJournal
from mycoach.plan_deviations import Deviation, Trigger
from mycoach.plan_store import PlanAuthor
from mycoach.write_lock import WriteLock
from tests.fixtures.planning_scenario import prepare
from tests.fixtures.replanning_scenario import (
    MESSAGE_ID,
    REPLAN_NOON,
    SATURDAY,
    store_saturday_moved_out,
)

DAY = dt.date(2030, 1, 10)
"""Day of the invented deviations."""

KNOWN = Deviation(trigger=Trigger.UNPLANNED_SESSION, day=DAY, detail="cycling on Thursday")
"""A deviation already there before the change."""

NEW = Deviation(trigger=Trigger.UNAVAILABLE_DAY, day=DAY, detail="Thursday said unavailable")
"""A deviation the change brings."""

RESULT = "changed"
"""What the invented change returns."""

MONDAY = dt.date(2030, 1, 7)
"""Monday of the week of the invented deviations."""

VERSION = 2
"""Version of the plan the invented deviations are read against."""

BROKEN = Deviation(trigger=Trigger.RULE_BROKEN, day=DAY, detail="Thursday breaks a rest rule")
"""A rule the restored version breaks only once the memory change is accepted."""

WITH_SATURDAY = 1
"""Version of the stored week that holds Saturday's sessions."""

MISSING_VERSION = 9
"""A version number the stored week does not have."""


def _at(
    version: int,
    *found: Deviation,
    author: PlanAuthor = PlanAuthor.COACH,
    restored: frozenset[Deviation] | MyCoachError = frozenset(),
    monday: dt.date = MONDAY,
) -> WeekDeviations:
    """Read these deviations against a version.

    Args:
        version: The version of the plan.
        *found: The deviations.
        author: Who made the version.
        restored: What another version reads on the same inputs, or the error it raises.
        monday: Monday of the week read.

    Returns:
        The read.
    """

    def of_version(other: int) -> frozenset[Deviation]:
        """Read another version on the inputs of this read.

        Args:
            other: The version, unused here.

        Returns:
            Its deviations.

        Raises:
            MyCoachError: When the read is invented to fail.
        """
        if isinstance(restored, MyCoachError):
            raise restored
        return restored

    return WeekDeviations(
        week_start=monday,
        version=version,
        author=author,
        deviations=frozenset(found),
        of_version=of_version,
    )


def _reads(monkeypatch: pytest.MonkeyPatch, *reads: WeekDeviations | MyCoachError) -> list[Watched]:
    """Make the week read give these deviations, or raise, one read after the other.

    Args:
        monkeypatch: Pytest helper to replace the read.
        *reads: What each read gives, before then after the change.

    Returns:
        Which deviations each read was asked to watch, filled as the reads happen.
    """
    answers: Iterator[WeekDeviations | MyCoachError] = iter(reads)
    asked: list[Watched] = []

    def read(watched: Watched) -> WeekDeviations:
        """Give the next answer.

        Args:
            watched: Which deviations count, kept in the list returned.

        Returns:
            The deviations.

        Raises:
            MyCoachError: When the next answer is an error.
        """
        asked.append(watched)
        answer = next(answers)
        if isinstance(answer, MyCoachError):
            raise answer
        return answer

    monkeypatch.setattr(auto_replan, "current_deviations", read)
    return asked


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
    _reads(monkeypatch, _at(VERSION, KNOWN), _at(VERSION, KNOWN, NEW))
    starts = Starts()

    assert replan_after(lambda: RESULT, starts, Watched.DEPARTURES) == RESULT
    assert starts.count == 1


def test_a_change_bringing_nothing_new_asks_for_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """A deviation already accounted for, or one that went away, costs no call."""
    _reads(monkeypatch, _at(VERSION, KNOWN, NEW), _at(VERSION, KNOWN))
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
    _reads(monkeypatch, _at(VERSION), _at(VERSION, NEW))

    def refuse() -> None:
        """Refuse like a job store that cannot be written.

        Raises:
            ConfigurationError: Always.
        """
        raise ConfigurationError("jobs cannot be written")

    assert replan_after(lambda: RESULT, refuse, Watched.DEPARTURES) == RESULT


def test_a_version_stored_during_the_change_asks_for_the_replanning_that_follows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reads of two versions say nothing of the change, so it is planned with anyway."""
    _reads(monkeypatch, _at(VERSION, KNOWN, NEW), _at(VERSION + 1))
    starts = Starts()

    replan_after(lambda: RESULT, starts, Watched.DEPARTURES)

    assert starts.count == 1


def test_a_first_plan_without_deviation_asks_for_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """A week first planned during the change is not planned again for that alone."""
    _reads(monkeypatch, NO_PLAN, _at(1))
    starts = Starts()

    replan_after(lambda: RESULT, starts, Watched.DEPARTURES)

    assert starts.count == 0


def test_a_restore_during_the_change_asks_for_nothing_of_its_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What the restored version departs from without the change is the athlete's decision."""
    _reads(
        monkeypatch,
        _at(VERSION, KNOWN, restored=frozenset({NEW})),
        _at(VERSION + 1, NEW, author=PlanAuthor.ATHLETE),
    )
    starts = Starts()

    replan_after(lambda: RESULT, starts, Watched.DEPARTURES)

    assert starts.count == 0


def test_a_departure_the_change_brought_to_a_restore_asks_for_a_replanning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A deviation the restored version has only on the inputs after the change asks once."""
    _reads(
        monkeypatch,
        _at(VERSION, KNOWN, restored=frozenset({KNOWN})),
        _at(VERSION + 1, KNOWN, NEW, author=PlanAuthor.ATHLETE),
    )
    starts = Starts()

    assert replan_after(lambda: RESULT, starts, Watched.DEPARTURES) == RESULT
    assert starts.count == 1


def test_a_restore_that_cannot_be_read_again_never_blocks_the_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The change stands and nothing is asked when the restored version cannot be read."""
    _reads(
        monkeypatch,
        _at(VERSION, restored=ConfigurationError("no such version")),
        _at(VERSION + 1, NEW, author=PlanAuthor.ATHLETE),
    )
    starts = Starts()

    assert replan_after(lambda: RESULT, starts, Watched.DEPARTURES) == RESULT
    assert starts.count == 0


def test_a_restore_read_in_a_week_begun_during_the_change_asks_for_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Versions of two weeks cannot be compared: a restore read in the next one asks nothing."""
    _reads(
        monkeypatch,
        _at(VERSION, KNOWN, restored=frozenset({KNOWN})),
        _at(VERSION + 1, NEW, author=PlanAuthor.ATHLETE, monday=MONDAY + dt.timedelta(days=7)),
    )
    starts = Starts()

    replan_after(lambda: RESULT, starts, Watched.DEPARTURES)

    assert starts.count == 0


def test_a_memory_change_breaking_a_rule_of_a_restore_asks_for_a_replanning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A rule the restored version breaks only after the memory change asks once."""
    asked = _reads(
        monkeypatch,
        _at(VERSION, KNOWN, restored=frozenset({KNOWN})),
        _at(VERSION + 1, KNOWN, BROKEN, author=PlanAuthor.ATHLETE),
    )
    starts = Starts()

    assert replan_after(lambda: RESULT, starts, Watched.DEPARTURES_AND_RULES) == RESULT
    assert starts.count == 1
    assert asked == [Watched.DEPARTURES_AND_RULES, Watched.DEPARTURES_AND_RULES]


@pytest.fixture
def stored_week(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Store the week twice, the second version without Saturday, on its Wednesday.

    Args:
        tmp_path: Temporary folder.
        monkeypatch: Pytest helper to change the environment.

    Yields:
        The data directory.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    data = tmp_path / "data"
    store_saturday_moved_out(data)
    with time_machine.travel(REPLAN_NOON, tick=False):
        yield data


def _saturday_unavailable(found: frozenset[Deviation]) -> bool:
    """Tell whether Saturday is read as an unavailable day holding a session.

    Args:
        found: The deviations read.

    Returns:
        True when one of them says so.
    """
    return any(d.trigger is Trigger.UNAVAILABLE_DAY and d.day == SATURDAY for d in found)


def test_reading_a_version_the_week_does_not_have_is_refused(stored_week: Path) -> None:
    """Another version of the week is looked up among its stored versions."""
    read = current_deviations(Watched.DEPARTURES)
    assert read.version == VERSION

    with pytest.raises(VersionNotFoundError):
        read.of_version(MISSING_VERSION)


def test_a_version_is_read_on_the_inputs_of_the_read_before_a_later_fact(
    stored_week: Path,
) -> None:
    """Saturday said unavailable after the read departs only from a version read after it."""
    before = current_deviations(Watched.DEPARTURES)
    fact = UnavailabilityFact(message_id=MESSAGE_ID, day=SATURDAY)
    LocalJournal(stored_week, WriteLock(stored_week)).record_facts([fact])
    after = current_deviations(Watched.DEPARTURES)

    assert not _saturday_unavailable(before.of_version(WITH_SATURDAY))
    assert _saturday_unavailable(after.of_version(WITH_SATURDAY))
