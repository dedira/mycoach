"""Unit tests for the changes the coach may propose to its memory, and their storage."""

import datetime as dt
import json
from pathlib import Path

import pytest

from mycoach.cli import memory as memory_command
from mycoach.cli.settings import DATA_DIR_ENV, EXIT_ERROR, EXIT_OK
from mycoach.cli.training import CONSTRAINTS_ENV
from mycoach.constraints import AthleteConstraints, CommitmentKind, Slot
from mycoach.days import Weekday
from mycoach.errors import MemoryConflictError, MemoryReferenceError
from mycoach.facts import Sport
from mycoach.memory import (
    AvailabilityUpdate,
    DatedCommitmentUpdate,
    PreferenceUpdate,
    WeeklyCommitmentUpdate,
    apply_update,
    describe_update,
)
from mycoach.memory_store import LocalMemoryStore
from tests.fixtures.planning import constraints_document

CONSTRAINTS = AthleteConstraints.model_validate(constraints_document())
"""Invented constraints: a Tuesday practice at 19:00 and a match."""

NOW = dt.datetime(2030, 1, 6, 18, tzinfo=dt.UTC)
"""When the invented changes are proposed."""


def _practice(
    weekdays: list[Weekday], kind: CommitmentKind | None = None
) -> WeeklyCommitmentUpdate:
    """Build a change of the water-polo practice.

    Args:
        weekdays: Its new days.
        kind: Its kind, None when not said.

    Returns:
        The change.
    """
    return WeeklyCommitmentUpdate(
        sport=Sport.WATER_POLO,
        commitment_kind=kind,
        weekdays=weekdays,
        start=None,
        duration_minutes=None,
        intensity=None,
    )


def test_a_weekly_commitment_moves_and_keeps_what_was_not_said() -> None:
    """New days replace the old ones; time and duration stay as declared."""
    changed = apply_update(CONSTRAINTS, _practice([Weekday.WEDNESDAY, Weekday.FRIDAY]))

    (practice,) = changed.weekly_commitments
    assert practice.weekdays == [Weekday.WEDNESDAY, Weekday.FRIDAY]
    assert (practice.kind, f"{practice.start:%H:%M}", practice.duration_minutes) == (
        CommitmentKind.PRACTICE,
        "19:00",
        75,
    )


def test_skipped_dates_that_still_fit_are_kept() -> None:
    """A skipped Tuesday stays when Tuesday stays; a skipped day that no longer fits goes."""
    document = constraints_document()
    document["weekly_commitments"][0]["skipped_dates"] = ["2030-01-08"]
    constraints = AthleteConstraints.model_validate(document)

    kept = apply_update(constraints, _practice([Weekday.TUESDAY, Weekday.FRIDAY]))
    dropped = apply_update(constraints, _practice([Weekday.FRIDAY]))

    assert kept.weekly_commitments[0].skipped_dates == [dt.date(2030, 1, 8)]
    assert dropped.weekly_commitments[0].skipped_dates == []


def test_a_new_weekly_commitment_needs_its_kind() -> None:
    """Without a weekly session of that sport, the kind must be said; then it is added."""
    swim = WeeklyCommitmentUpdate(
        sport=Sport.SWIMMING,
        commitment_kind=None,
        weekdays=[Weekday.FRIDAY],
        start=None,
        duration_minutes=None,
        intensity=None,
    )

    with pytest.raises(MemoryConflictError, match="practice, a match or other"):
        apply_update(CONSTRAINTS, swim)
    added = apply_update(
        CONSTRAINTS, swim.model_copy(update={"commitment_kind": CommitmentKind.PRACTICE})
    )
    assert [c.sport for c in added.weekly_commitments] == [Sport.WATER_POLO, Sport.SWIMMING]


def test_a_preference_that_contradicts_the_rest_is_refused() -> None:
    """A long-run day that is already a rest day is refused with the reason."""
    document = constraints_document()
    document["preferences"]["rest_weekdays"] = ["saturday"]
    constraints = AthleteConstraints.model_validate(document)
    update = PreferenceUpdate(long_run_weekdays=[Weekday.SATURDAY], rest_weekdays=None)

    with pytest.raises(MemoryConflictError, match="long-run day and a rest day"):
        apply_update(constraints, update)


def test_a_dated_commitment_replaces_the_one_of_its_day() -> None:
    """A match on the same date and sport replaces the one there."""
    update = DatedCommitmentUpdate(
        sport=Sport.WATER_POLO,
        commitment_kind=CommitmentKind.MATCH,
        date=dt.date(2030, 1, 10),
        start=dt.time(21, 0),
        duration_minutes=None,
        intensity=None,
    )

    (match,) = apply_update(CONSTRAINTS, update).dated_commitments

    assert (match.date, f"{match.start:%H:%M}") == (dt.date(2030, 1, 10), "21:00")


def test_availability_replaces_its_day() -> None:
    """A weekday's time and slots are replaced; slots without time are refused."""
    update = AvailabilityUpdate(weekday=Weekday.SUNDAY, minutes=150, slots=[Slot.MORNING])

    assert apply_update(CONSTRAINTS, update).availability.sunday.minutes == 150
    with pytest.raises(MemoryConflictError):
        apply_update(CONSTRAINTS, update.model_copy(update={"slots": []}))


@pytest.mark.parametrize(
    ("update", "expected"),
    [
        (
            PreferenceUpdate(long_run_weekdays=[Weekday.SATURDAY], rest_weekdays=None),
            "preference: long run on saturday",
        ),
        (
            _practice([Weekday.TUESDAY, Weekday.THURSDAY]),
            "Water polo commitment every tuesday and thursday",
        ),
        (
            AvailabilityUpdate(weekday=Weekday.MONDAY, minutes=None, slots=[]),
            "available on monday: unknown time, no slot",
        ),
    ],
)
def test_changes_are_described_in_one_line(update: object, expected: str) -> None:
    """The athlete reads what would be remembered."""
    assert describe_update(update) == expected  # type: ignore[arg-type]


def _environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the commands at an invented constraints file and data folder.

    Args:
        tmp_path: Temporary folder.
        monkeypatch: Pytest helper to change the environment.

    Returns:
        The constraints file.
    """
    path = tmp_path / "constraints.json"
    path.write_text(json.dumps(constraints_document()), encoding="utf-8")
    monkeypatch.setenv(CONSTRAINTS_ENV, str(path))
    monkeypatch.setenv(DATA_DIR_ENV, str(tmp_path / "data"))
    return path


def test_a_proposal_is_written_only_once_accepted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Proposing leaves the file; accepting writes it and keeps the change before and after."""
    path = _environment(tmp_path, monkeypatch)
    before = path.read_text(encoding="utf-8")

    (line,) = memory_command.propose_changes([_practice([Weekday.FRIDAY])], "message-1", NOW)
    reference = line.rsplit(" ", 1)[1].rstrip(")")

    assert path.read_text(encoding="utf-8") == before
    assert memory_command.main(["accept", reference]) == EXIT_OK
    assert AthleteConstraints.load(path).weekly_commitments[0].weekdays == [Weekday.FRIDAY]
    assert LocalMemoryStore(tmp_path / "data").pending() == []
    changes = (tmp_path / "data" / "coach" / "memory_changes.jsonl").read_text(encoding="utf-8")
    assert '"tuesday"' in changes and '"friday"' in changes


def test_a_rejected_proposal_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Rejecting leaves the file and closes the proposal; a wrong reference is an error."""
    path = _environment(tmp_path, monkeypatch)
    before = path.read_text(encoding="utf-8")
    (line,) = memory_command.propose_changes([_practice([Weekday.FRIDAY])], "message-1", NOW)
    reference = line.rsplit(" ", 1)[1].rstrip(")")

    assert memory_command.main(["reject", reference]) == EXIT_OK
    assert path.read_text(encoding="utf-8") == before
    assert memory_command.main(["accept", reference]) == EXIT_ERROR


def test_a_change_that_does_not_fit_is_not_proposed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A contradiction is said at once, and nothing waits."""
    _environment(tmp_path, monkeypatch)
    update = AvailabilityUpdate(weekday=Weekday.SUNDAY, minutes=60, slots=[])

    (line,) = memory_command.propose_changes([update], "message-1", NOW)

    assert line.startswith("Not proposed for memory")
    assert LocalMemoryStore(tmp_path / "data").pending() == []


def test_an_unknown_reference_is_refused(tmp_path: Path) -> None:
    """No pending proposal starts with the reference."""
    with pytest.raises(MemoryReferenceError):
        LocalMemoryStore(tmp_path).find("nothing")
