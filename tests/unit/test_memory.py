"""Unit tests for the changes the coach may propose to its memory, and their storage."""

import datetime as dt
import json
from pathlib import Path

import pytest

from mycoach.application.memory import PAST_DATE, ProposalOutcome, propose_changes
from mycoach.application.settings import CONSTRAINTS_ENV, DATA_DIR_ENV
from mycoach.cli import memory as memory_command
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK
from mycoach.constraints import AthleteConstraints, CommitmentKind, Slot
from mycoach.days import Weekday
from mycoach.errors import ConstraintsChangedError, MemoryConflictError, MemoryReferenceError
from mycoach.facts import Sport
from mycoach.memory import (
    AvailabilityUpdate,
    DatedCommitmentUpdate,
    MemoryUpdate,
    PreferenceUpdate,
    WeeklyCommitmentUpdate,
    apply_update,
    describe_update,
)
from mycoach.memory_store import LocalMemoryStore, MemoryProposal
from mycoach.write_lock import WriteLock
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


def test_a_new_weekly_commitment_is_a_practice_unless_said() -> None:
    """Without a weekly session of that sport, it is added as a practice, and shown so."""
    swim = WeeklyCommitmentUpdate(
        sport=Sport.SWIMMING,
        commitment_kind=None,
        weekdays=[Weekday.FRIDAY],
        start=None,
        duration_minutes=None,
        intensity=None,
    )

    added = apply_update(CONSTRAINTS, swim)

    assert [(c.sport, c.kind) for c in added.weekly_commitments] == [
        (Sport.WATER_POLO, CommitmentKind.PRACTICE),
        (Sport.SWIMMING, CommitmentKind.PRACTICE),
    ]
    assert describe_update(swim, CONSTRAINTS) == "Swimming practice every friday"


def test_two_weekly_commitments_of_the_sport_are_a_conflict() -> None:
    """When the sport has two weekly entries, the change cannot choose."""
    document = constraints_document()
    second = {**document["weekly_commitments"][0], "name": "Second", "weekdays": ["friday"]}
    document["weekly_commitments"].append(second)

    with pytest.raises(MemoryConflictError, match="several"):
        apply_update(AthleteConstraints.model_validate(document), _practice([Weekday.MONDAY]))


def test_an_empty_preference_is_refused() -> None:
    """A preference that changes nothing is not a change."""
    with pytest.raises(ValueError):
        PreferenceUpdate(long_run_weekdays=None, rest_weekdays=None)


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
            "Water polo practice every tuesday and thursday",
        ),
        (
            AvailabilityUpdate(weekday=Weekday.MONDAY, minutes=None, slots=[]),
            "available on monday: unknown time, no slot",
        ),
    ],
)
def test_changes_are_described_in_one_line(update: MemoryUpdate, expected: str) -> None:
    """The athlete reads what would be remembered."""
    assert describe_update(update, CONSTRAINTS) == expected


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

    (outcome,) = propose_changes([_practice([Weekday.FRIDAY])], "message-1", NOW)
    reference = _reference(outcome)

    assert path.read_text(encoding="utf-8") == before
    assert memory_command.main(["accept", reference]) == EXIT_OK
    assert AthleteConstraints.load(path).weekly_commitments[0].weekdays == [Weekday.FRIDAY]
    assert LocalMemoryStore(tmp_path / "data", WriteLock(tmp_path / "data")).pending() == []
    changes = (tmp_path / "data" / "coach" / "memory_changes.jsonl").read_text(encoding="utf-8")
    assert '"tuesday"' in changes and '"friday"' in changes


def test_a_rejected_proposal_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Rejecting leaves the file and closes the proposal; a wrong reference is an error."""
    path = _environment(tmp_path, monkeypatch)
    before = path.read_text(encoding="utf-8")
    (outcome,) = propose_changes([_practice([Weekday.FRIDAY])], "message-1", NOW)
    reference = _reference(outcome)

    assert memory_command.main(["reject", reference]) == EXIT_OK
    assert path.read_text(encoding="utf-8") == before
    assert memory_command.main(["accept", reference]) == EXIT_ERROR


def test_a_change_that_does_not_fit_is_not_proposed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A contradiction is said at once, and nothing waits."""
    _environment(tmp_path, monkeypatch)
    update = AvailabilityUpdate(weekday=Weekday.SUNDAY, minutes=60, slots=[])

    (outcome,) = propose_changes([update], "message-1", NOW)

    assert outcome.proposal is None
    assert LocalMemoryStore(tmp_path / "data", WriteLock(tmp_path / "data")).pending() == []


def test_an_unknown_reference_is_refused(tmp_path: Path) -> None:
    """No pending proposal starts with the reference."""
    with pytest.raises(MemoryReferenceError):
        LocalMemoryStore(tmp_path, WriteLock(tmp_path)).find("nothing")


def test_a_past_date_is_not_proposed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A match on a date already gone is said, not proposed."""
    _environment(tmp_path, monkeypatch)
    update = DatedCommitmentUpdate(
        sport=Sport.WATER_POLO,
        commitment_kind=CommitmentKind.MATCH,
        date=dt.date(2020, 1, 1),
        start=None,
        duration_minutes=None,
        intensity=None,
    )

    (outcome,) = propose_changes([update], "message-1", NOW)

    assert outcome.not_proposed_because == PAST_DATE


def test_accept_keeps_permissions_and_follows_a_link(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The private file stays private, and a linked file is written where it lives."""
    real = _environment(tmp_path, monkeypatch)
    real.chmod(0o600)
    link = tmp_path / "link.json"
    link.symlink_to(real)
    monkeypatch.setenv(CONSTRAINTS_ENV, str(link))
    (outcome,) = propose_changes([_practice([Weekday.FRIDAY])], "message-1", NOW)

    assert memory_command.main(["accept", _reference(outcome)]) == EXIT_OK

    assert link.is_symlink()
    assert real.stat().st_mode & 0o777 == 0o600
    assert AthleteConstraints.load(real).weekly_commitments[0].weekdays == [Weekday.FRIDAY]
    assert not list(tmp_path.glob("*.rewrite"))


def test_a_file_changed_after_the_proposal_is_checked_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Accepting applies the change to the file as it is now, and refuses a conflict."""
    path = _environment(tmp_path, monkeypatch)
    (outcome,) = propose_changes([_practice([Weekday.FRIDAY])], "message-1", NOW)
    document = constraints_document()
    document["weekly_commitments"].append(
        {**document["weekly_commitments"][0], "name": "Second", "weekdays": ["monday"]}
    )
    path.write_text(json.dumps(document), encoding="utf-8")
    before = path.read_text(encoding="utf-8")

    assert memory_command.main(["accept", _reference(outcome)]) == EXIT_ERROR
    assert path.read_text(encoding="utf-8") == before


def test_a_file_changed_while_accepting_is_not_overwritten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A writer the lock did not exclude changed the file after it was read: nothing is written."""
    path = _environment(tmp_path, monkeypatch)
    (outcome,) = propose_changes([_practice([Weekday.FRIDAY])], "message-1", NOW)
    assert outcome.proposal is not None
    before = AthleteConstraints.load(path)
    after = apply_update(before, outcome.proposal.update)
    document = constraints_document()
    document["weekly_commitments"][0]["weekdays"] = ["monday"]
    path.write_text(json.dumps(document), encoding="utf-8")
    changed = path.read_text(encoding="utf-8")
    store = LocalMemoryStore(tmp_path / "data", WriteLock(tmp_path / "data"))

    with pytest.raises(ConstraintsChangedError):
        store.write_constraints(path, outcome.proposal, before, after, NOW)

    assert path.read_text(encoding="utf-8") == changed
    assert not (tmp_path / "data" / "coach" / "memory_changes.jsonl").exists()


def test_a_proposed_change_is_shown_with_how_to_accept_it() -> None:
    """The line gives the command and the reference that accept the proposal."""
    proposal = MemoryProposal(
        proposal_id="0123456789abcdef",
        message_id="message-1",
        proposed_at=NOW,
        update=_practice([Weekday.FRIDAY]),
        description="practice on Friday",
    )
    outcome = ProposalOutcome(
        description="practice on Friday", proposal=proposal, not_proposed_because=None
    )

    line = memory_command.proposal_line(outcome)

    assert line == (
        "To remember, once you accept: practice on Friday "
        f"({memory_command.ACCEPT_HINT} {proposal.reference})"
    )


def test_a_change_not_proposed_is_shown_with_why() -> None:
    """The line says the change and the reason it was not proposed."""
    outcome = ProposalOutcome(
        description="match on 2020-01-01", proposal=None, not_proposed_because=PAST_DATE
    )

    assert memory_command.proposal_line(outcome) == (
        f"Not proposed for memory, match on 2020-01-01: {PAST_DATE}"
    )


def test_an_outcome_is_either_proposed_or_explained() -> None:
    """An outcome with neither a proposal nor a reason is refused."""
    with pytest.raises(ValueError, match="either proposed or said why not"):
        ProposalOutcome(description="practice", proposal=None, not_proposed_because=None)


def _reference(outcome: ProposalOutcome) -> str:
    """Read the reference of a change that was proposed.

    Args:
        outcome: The outcome of the change.

    Returns:
        The proposal's reference.
    """
    assert outcome.proposal is not None
    return outcome.proposal.reference
