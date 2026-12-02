"""Unit tests for removing a recorded activity and undoing it, cut or not by a crash.

They write files, which functional tests usually cover, because only here can a crash
be simulated between two steps of one operation.
"""

import datetime as dt
from pathlib import Path

import pytest

from mycoach.application.activity_removal import remove_activity, restore_activity
from mycoach.application.settings import DATA_DIR_ENV
from mycoach.errors import ActivityNotFoundError, ConfigurationError
from mycoach.facts import Fact, SessionFact, SessionStatus, Sport
from mycoach.journal import LocalJournal
from mycoach.sources.garmin_personal_api import SOURCE_NAME, parse_activity
from mycoach.store import LocalActivityStore
from mycoach.write_lock import WriteLock
from tests.fixtures import load_garmin_payload
from tests.fixtures.recorded_week import VIRTUAL_RIDE, VIRTUAL_RIDE_DAY

RIDE_EFFORT = 5
"""Effort the athlete gave the ride."""


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Store the recorded indoor ride with an effort given to it.

    Args:
        tmp_path: Temporary folder.
        monkeypatch: Pytest helper to change the environment.

    Returns:
        The data directory.
    """
    data = tmp_path / "data"
    monkeypatch.setenv(DATA_DIR_ENV, str(data))
    payload = load_garmin_payload(VIRTUAL_RIDE)
    LocalActivityStore(data, SOURCE_NAME, WriteLock(data)).save_payload(
        parse_activity(payload).source_id, payload, []
    )
    LocalJournal(data, WriteLock(data)).record_facts([_effort()])
    return data


def _effort() -> Fact:
    """Build the effort the athlete tapped on the ride.

    Returns:
        The reported session.
    """
    return SessionFact(
        message_id="tap",
        status=SessionStatus.REPORTED,
        day=VIRTUAL_RIDE_DAY,
        sport=Sport.INDOOR_CYCLING,
        label=None,
        duration_minutes=None,
        intensity=None,
        effort=RIDE_EFFORT,
        in_group=None,
    )


def _ride_id() -> str:
    """Name the ride as the activities list does.

    Returns:
        Its identifier.
    """
    return parse_activity(load_garmin_payload(VIRTUAL_RIDE)).source_id


def _facts(data_dir: Path) -> list[Fact]:
    """Read the journal.

    Args:
        data_dir: The data directory.

    Returns:
        Its facts.
    """
    return LocalJournal(data_dir, WriteLock(data_dir)).facts()


def test_a_removal_takes_the_effort_and_its_undoing_brings_it_back(data_dir: Path) -> None:
    """The ride leaves with its effort; Undo puts both back, once."""
    removed = remove_activity(_ride_id())

    assert removed.removed_facts == [_effort()]
    assert _facts(data_dir) == []
    assert remove_activity(_ride_id()).removed_now is False

    assert restore_activity(_ride_id()).restored_facts == [_effort()]
    assert _facts(data_dir) == [_effort()]
    assert restore_activity(_ride_id()).restored_facts == []
    assert _facts(data_dir) == [_effort()]


def test_a_removal_cut_before_the_journal_is_finished_by_the_next(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The effort is never left behind nor kept twice when a removal is cut."""
    original = LocalJournal.remove_facts

    def crash(journal: LocalJournal, expected: object, removed_at: dt.datetime) -> list[Fact]:
        """Fail like a full disk.

        Raises:
            ConfigurationError: Always.
        """
        raise ConfigurationError("disk full")

    monkeypatch.setattr(LocalJournal, "remove_facts", crash)
    with pytest.raises(ConfigurationError):
        remove_activity(_ride_id())
    monkeypatch.setattr(LocalJournal, "remove_facts", original)

    assert remove_activity(_ride_id()).removed_facts == [_effort()]
    assert _facts(data_dir) == []
    restore_activity(_ride_id())
    assert _facts(data_dir) == [_effort()]


def test_a_restore_cut_before_forgetting_records_the_effort_once(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A restore that stopped after recording the effort does not record it again."""
    remove_activity(_ride_id())

    def crash(store: LocalActivityStore, source_id: str) -> None:
        """Fail before the kept copy is deleted.

        Raises:
            ConfigurationError: Always.
        """
        raise ConfigurationError("disk full")

    monkeypatch.setattr(LocalActivityStore, "forget_removed", crash)
    with pytest.raises(ConfigurationError):
        restore_activity(_ride_id())
    monkeypatch.undo()
    monkeypatch.setenv(DATA_DIR_ENV, str(data_dir))

    restore_activity(_ride_id())
    assert _facts(data_dir) == [_effort()]


def test_an_unknown_activity_is_not_found(data_dir: Path) -> None:
    """Neither listed nor removed, the activity cannot be removed or brought back."""
    with pytest.raises(ActivityNotFoundError):
        remove_activity("unknown")
    with pytest.raises(ActivityNotFoundError):
        restore_activity("unknown")


def test_a_removal_cut_before_dropping_the_activity_is_finished_by_the_next(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The effort already left the journal: the next request drops the activity, once."""

    def crash(store: LocalActivityStore, source_id: str) -> None:
        """Fail before the activity leaves the listed ones.

        Raises:
            ConfigurationError: Always.
        """
        raise ConfigurationError("disk full")

    original = LocalActivityStore.drop_listed
    monkeypatch.setattr(LocalActivityStore, "drop_listed", crash)
    with pytest.raises(ConfigurationError):
        remove_activity(_ride_id())
    monkeypatch.setattr(LocalActivityStore, "drop_listed", original)

    assert remove_activity(_ride_id()).removed_facts == [_effort()]
    assert _facts(data_dir) == []
    restore_activity(_ride_id())
    assert _facts(data_dir) == [_effort()]


def test_a_restore_cut_before_the_journal_records_the_effort_on_the_next(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The activity is back but not its effort: the next restore records it, once."""
    remove_activity(_ride_id())
    original = LocalJournal.record_facts

    def crash(journal: LocalJournal, facts: object) -> None:
        """Fail like a full disk.

        Raises:
            ConfigurationError: Always.
        """
        raise ConfigurationError("disk full")

    monkeypatch.setattr(LocalJournal, "record_facts", crash)
    with pytest.raises(ConfigurationError):
        restore_activity(_ride_id())
    monkeypatch.setattr(LocalJournal, "record_facts", original)

    assert restore_activity(_ride_id()).restored_facts == [_effort()]
    assert _facts(data_dir) == [_effort()]


def test_a_kept_copy_that_is_not_valid_stops_the_operations(data_dir: Path) -> None:
    """A torn or edited kept copy is refused as a configuration error, not guessed."""
    remove_activity(_ride_id())
    kept = data_dir / SOURCE_NAME / "removed" / f"{_ride_id()}.json"
    kept.write_text("{", encoding="utf-8")

    with pytest.raises(ConfigurationError):
        restore_activity(_ride_id())
    with pytest.raises(ConfigurationError):
        remove_activity(_ride_id())
