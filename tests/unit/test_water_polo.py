"""Unit tests for the water-polo sessions added, corrected and removed from the table."""

import datetime as dt
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
import time_machine
from pydantic import ValidationError

from mycoach.application.history import activity_page
from mycoach.application.training import every_session
from mycoach.application.water_polo import (
    MINUTES_PER_DAY,
    AddedSession,
    RemovedSession,
    SessionCorrection,
    SessionReference,
    SessionRemoval,
    SessionRestore,
    add_session,
    correct_session,
    remove_session,
    restore_session,
)
from mycoach.errors import (
    FutureDayError,
    JournalChangedError,
    ReportedSessionNotFoundError,
    TapReusedError,
)
from mycoach.facts import Intensity, SessionFact, SessionStatus, Sport, WaterPoloKind
from mycoach.journal import LocalJournal
from mycoach.load import SessionLoad
from mycoach.write_lock import WriteLock
from tests.fixtures.planning_scenario import prepare

TODAY = dt.date(2030, 1, 11)
"""Today in every test: the Friday of the invented athlete's recorded week."""

TUESDAY = dt.date(2030, 1, 8)
"""The day of the sessions."""

SESSION = uuid.UUID("00000000-0000-4000-8000-0000000000a1")
"""The session added in the tests."""

CORRECTION = uuid.UUID("00000000-0000-4000-8000-0000000000b1")
"""A correction of it."""

REMOVAL = uuid.UUID("00000000-0000-4000-8000-0000000000c1")
"""A removal of a row."""

PRACTICE = AddedSession(
    session_id=SESSION,
    day=TUESDAY,
    water_polo_kind=WaterPoloKind.PRACTICE,
    duration_minutes=90,
    effort=6,
)
"""A 90-minute practice with an effort of 6, added for Tuesday."""

TOLD = SessionReference(session_id=None, day=TUESDAY)
"""The row of the water-polo session told in the chat on Tuesday."""


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point the product at the invented athlete, on the Friday of their recorded week.

    Args:
        tmp_path: Temporary folder.
        monkeypatch: Pytest helper to change the environment.

    Yields:
        The data directory.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    with time_machine.travel(dt.datetime.combine(TODAY, dt.time(12)).astimezone(), tick=False):
        yield Path(str(tmp_path / "data"))


def _water_polo() -> list[SessionLoad]:
    """Read the water-polo sessions the load counts.

    Returns:
        Their loads, oldest first.
    """
    return [s for s in every_session() if s.sport == Sport.WATER_POLO]


def _removal(row: SessionReference, removal_id: uuid.UUID = REMOVAL) -> SessionRemoval:
    """Write the removal of a row, as the table sends it.

    Args:
        row: The row.
        removal_id: The identifier the table drew for it.

    Returns:
        The removal.
    """
    return SessionRemoval(removal_id=removal_id, session=row)


def _tell_match(data_dir: Path, message_id: str = "message") -> None:
    """Record a 60-minute water-polo match at high intensity told on Tuesday.

    Args:
        data_dir: The data directory.
        message_id: The message it is told in.
    """
    told = SessionFact(
        message_id=message_id,
        status=SessionStatus.REPORTED,
        day=TUESDAY,
        sport=Sport.WATER_POLO,
        label=None,
        duration_minutes=60,
        intensity=Intensity.HIGH,
        effort=None,
        in_group=None,
        water_polo_kind=WaterPoloKind.MATCH,
    )
    LocalJournal(data_dir, WriteLock(data_dir)).record_facts([told])


def test_a_session_added_counts_once_however_often_it_is_sent(data_dir: Path) -> None:
    """The same form sent twice records one report, the second answer says so."""
    first = add_session(PRACTICE)
    again = add_session(PRACTICE)

    assert (first.recorded, again.recorded) == (True, False)
    assert [(s.session_id, s.systemic_load) for s in _water_polo()] == [(SESSION, 540)]


def test_an_identifier_sent_again_with_other_values_is_refused(data_dir: Path) -> None:
    """A session identifier names one session only."""
    add_session(PRACTICE)

    with pytest.raises(TapReusedError):
        add_session(PRACTICE.model_copy(update={"effort": 7}))


def test_a_session_after_today_is_refused(data_dir: Path) -> None:
    """A session reported done cannot be on a day to come."""
    tomorrow = PRACTICE.model_copy(update={"day": TODAY + dt.timedelta(days=1)})

    with pytest.raises(FutureDayError):
        add_session(tomorrow)
    assert _water_polo() == []


def test_a_correction_wins_and_is_recorded_once(data_dir: Path) -> None:
    """The latest duration and effort count; the correction sent twice is one report."""
    add_session(PRACTICE)
    correction = SessionCorrection(
        correction_id=CORRECTION,
        session=SessionReference(session_id=SESSION, day=TUESDAY),
        duration_minutes=75,
        effort=7,
    )

    correct_session(correction)
    again = correct_session(correction)

    assert not again.recorded
    assert [(s.water_polo_kind, s.systemic_load) for s in _water_polo()] == [
        (WaterPoloKind.PRACTICE, 525)
    ]


def test_a_session_told_in_the_chat_is_corrected_by_its_day(data_dir: Path) -> None:
    """A correction of a row told in the chat joins that session and wins."""
    _tell_match(data_dir)

    correct_session(
        SessionCorrection(correction_id=CORRECTION, session=TOLD, duration_minutes=70, effort=9)
    )

    assert [(s.water_polo_kind, s.systemic_load) for s in _water_polo()] == [
        (WaterPoloKind.MATCH, 630)
    ]


def test_a_correction_of_a_row_not_listed_is_refused(data_dir: Path) -> None:
    """No session is made up by a correction."""
    with pytest.raises(ReportedSessionNotFoundError):
        correct_session(
            SessionCorrection(correction_id=CORRECTION, session=TOLD, duration_minutes=70, effort=9)
        )


def test_undoing_a_removal_brings_the_correction_back_as_the_latest(data_dir: Path) -> None:
    """Removed with its correction, the session comes back with the corrected values."""
    add_session(PRACTICE)
    row = SessionReference(session_id=SESSION, day=TUESDAY)
    correct_session(
        SessionCorrection(correction_id=CORRECTION, session=row, duration_minutes=75, effort=7)
    )

    removed = remove_session(_removal(row))
    assert _water_polo() == []
    assert remove_session(_removal(row)) == removed
    restore = SessionRestore(removal_id=removed.removal_id)
    restored = restore_session(restore)

    assert len(restored.facts) == 2
    assert restore_session(restore).facts == []
    assert remove_session(_removal(row)) == removed
    assert [s.systemic_load for s in _water_polo()] == [525]


def test_a_row_another_removal_took_is_answered_without_removing(data_dir: Path) -> None:
    """A second removal of the same row, as from another tab, names the one that took it."""
    add_session(PRACTICE)
    row = SessionReference(session_id=SESSION, day=TUESDAY)
    remove_session(_removal(row))

    again = remove_session(_removal(row, CORRECTION))

    assert again == RemovedSession(removal_id=REMOVAL, facts=[])


def test_removing_a_row_the_facts_page_removed_is_refused(data_dir: Path) -> None:
    """Only a removal of the table can be named for Undo."""
    report = add_session(PRACTICE).fact
    journal = LocalJournal(data_dir, WriteLock(data_dir))
    journal.remove_facts({journal.facts().index(report): report}, dt.datetime.now().astimezone())

    with pytest.raises(ReportedSessionNotFoundError):
        remove_session(_removal(SessionReference(session_id=SESSION, day=TUESDAY)))


def test_a_removal_identifier_names_one_row(data_dir: Path) -> None:
    """The identifier of a removal never removes a second row."""
    _tell_match(data_dir)
    add_session(PRACTICE)
    remove_session(_removal(TOLD))

    with pytest.raises(TapReusedError):
        remove_session(_removal(SessionReference(session_id=SESSION, day=TUESDAY)))


def test_removing_a_row_never_listed_is_refused(data_dir: Path) -> None:
    """A removal names a session that exists, or that it already removed."""
    with pytest.raises(ReportedSessionNotFoundError):
        remove_session(_removal(TOLD))


def test_undoing_a_removal_never_made_is_refused(data_dir: Path) -> None:
    """Only a removal of a water-polo row can be undone."""
    add_session(PRACTICE)

    with pytest.raises(ReportedSessionNotFoundError):
        restore_session(SessionRestore(removal_id=CORRECTION))


def test_the_activities_page_lists_the_sessions_and_the_duration_to_start_from(
    data_dir: Path,
) -> None:
    """Both water-polo rows show on page 1, newest first, the latest giving the duration."""
    _tell_match(data_dir)
    add_session(PRACTICE)

    page = activity_page(1)

    assert [(s.session_id, s.water_polo_kind) for s in page.water_polo] == [
        (SESSION, WaterPoloKind.PRACTICE),
        (None, WaterPoloKind.MATCH),
    ]
    assert page.water_polo_minutes == PRACTICE.duration_minutes


def test_removing_a_row_told_in_the_chat_takes_its_reports_without_sport(
    data_dir: Path,
) -> None:
    """An effort told without sport for the match leaves with it: nothing of it counts."""
    _tell_match(data_dir)
    rated = SessionFact(
        message_id="rating",
        status=SessionStatus.REPORTED,
        day=TUESDAY,
        sport=None,
        label=None,
        duration_minutes=None,
        intensity=None,
        effort=9,
        in_group=None,
    )
    LocalJournal(data_dir, WriteLock(data_dir)).record_facts([rated])

    removed = remove_session(_removal(TOLD))

    assert len(removed.facts) == 2
    assert [s for s in every_session() if s.day == TUESDAY and s.activity_id is None] == []


def test_undo_is_refused_once_the_session_was_told_again(data_dir: Path) -> None:
    """A report told after the removal is never overtaken by the older ones."""
    _tell_match(data_dir)
    removed = remove_session(_removal(TOLD))
    _tell_match(data_dir, "later message")

    with pytest.raises(JournalChangedError):
        restore_session(SessionRestore(removal_id=removed.removal_id))


def test_a_report_removed_again_elsewhere_never_comes_back(data_dir: Path) -> None:
    """Undo sent again after the report left through the facts page records nothing."""
    add_session(PRACTICE)
    removed = remove_session(_removal(SessionReference(session_id=SESSION, day=TUESDAY)))
    restore = SessionRestore(removal_id=removed.removal_id)
    restore_session(restore)
    journal = LocalJournal(data_dir, WriteLock(data_dir))
    (report,) = removed.facts
    journal.remove_facts({journal.facts().index(report): report}, dt.datetime.now().astimezone())

    assert restore_session(restore).facts == []
    assert _water_polo() == []


def test_undo_is_refused_once_a_report_without_sport_would_join_the_session(
    data_dir: Path,
) -> None:
    """A report told since the removal never changes the session brought back."""
    _tell_match(data_dir)
    removed = remove_session(_removal(TOLD))
    rated = SessionFact(
        message_id="rating",
        status=SessionStatus.REPORTED,
        day=TUESDAY,
        sport=None,
        label=None,
        duration_minutes=None,
        intensity=None,
        effort=9,
        in_group=None,
    )
    LocalJournal(data_dir, WriteLock(data_dir)).record_facts([rated])

    with pytest.raises(JournalChangedError):
        restore_session(SessionRestore(removal_id=removed.removal_id))


def test_a_session_longer_than_a_day_is_refused() -> None:
    """A duration no session can have is a typo, refused before anything is recorded."""
    with pytest.raises(ValidationError):
        AddedSession.model_validate(
            PRACTICE.model_dump() | {"duration_minutes": MINUTES_PER_DAY + 1}
        )
