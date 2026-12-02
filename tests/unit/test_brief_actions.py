"""Unit tests for marking a session of today done or skipped from the brief.

They write files, which functional tests usually cover, because the version and tap
checks are easier to read here, one case each.
"""

import datetime as dt
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
import time_machine

from mycoach.application.brief_actions import BriefTap, DoneTap, mark_done, mark_skipped
from mycoach.application.settings import DATA_DIR_ENV
from mycoach.constraints import AthleteConstraints
from mycoach.days import Slot
from mycoach.errors import BriefSessionNotFoundError, TapReusedError, VersionChangedError
from mycoach.facts import SessionFact, SkippedSessionFact, Sport
from mycoach.journal import LocalJournal
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from mycoach.write_lock import WriteLock
from tests.fixtures.planning import constraints_document, day_of_week, session, week

WEDNESDAY_NOON = dt.datetime.combine(day_of_week(2), dt.time(12), tzinfo=dt.UTC)
"""Now in every test: the Wednesday of the invented week."""

EFFORT = 4
"""Effort the athlete gives the session marked done."""


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Store the invented week, an easy run on Wednesday, as version 1, on its Wednesday.

    Args:
        tmp_path: Temporary folder.
        monkeypatch: Pytest helper to change the environment.

    Yields:
        The data directory.
    """
    data = tmp_path / "data"
    monkeypatch.setenv(DATA_DIR_ENV, str(data))
    constraints = AthleteConstraints.model_validate(constraints_document())
    plan = week(constraints, [session(2, zone=2, minutes=50, title="Easy run")])
    LocalPlanStore(data, WriteLock(data)).add(plan, PlanAuthor.COACH, WEDNESDAY_NOON)
    with time_machine.travel(WEDNESDAY_NOON, tick=False):
        yield data


def test_a_session_done_is_reported_with_its_effort_once(data_dir: Path) -> None:
    """The run is reported on Wednesday with its planned duration; sent again, once."""
    tap = DoneTap(tap_id=uuid.uuid4(), version=1, index=0, effort=EFFORT)

    first = mark_done(tap)
    again = mark_done(tap)

    assert isinstance(first.fact, SessionFact)
    assert (first.fact.day, first.fact.sport, first.fact.effort) == (
        day_of_week(2),
        Sport.RUNNING,
        EFFORT,
    )
    assert first.fact.duration_minutes == 50
    assert (first.recorded, again.recorded) == (True, False)
    assert LocalJournal(data_dir, WriteLock(data_dir)).facts() == [first.fact]


def test_a_session_skipped_is_recorded_as_skipped(data_dir: Path) -> None:
    """Only that session falls: a skipped running session of Wednesday."""
    answer = mark_skipped(BriefTap(tap_id=uuid.uuid4(), version=1, index=0))

    assert answer.fact == SkippedSessionFact(
        message_id=answer.fact.message_id,
        day=day_of_week(2),
        sport=Sport.RUNNING,
        slot=Slot.MORNING,
    )


def test_a_brief_of_an_older_version_is_refused(data_dir: Path) -> None:
    """The week was planned again since: the brief is read again first."""
    with pytest.raises(VersionChangedError):
        mark_skipped(BriefTap(tap_id=uuid.uuid4(), version=2, index=0))


def test_a_place_without_session_today_is_refused(data_dir: Path) -> None:
    """Wednesday holds one session: the second place names none."""
    with pytest.raises(BriefSessionNotFoundError):
        mark_skipped(BriefTap(tap_id=uuid.uuid4(), version=1, index=1))


def test_a_tap_sent_again_for_another_action_is_refused(data_dir: Path) -> None:
    """A tap that marked the run done cannot then skip it."""
    tap_id = uuid.uuid4()
    mark_done(DoneTap(tap_id=tap_id, version=1, index=0, effort=EFFORT))

    with pytest.raises(TapReusedError):
        mark_skipped(BriefTap(tap_id=tap_id, version=1, index=0))


def test_a_tap_whose_fact_was_removed_is_refused(data_dir: Path) -> None:
    """The run marked done, its fact removed: the same tap again must be drawn anew."""
    tap = DoneTap(tap_id=uuid.uuid4(), version=1, index=0, effort=EFFORT)
    recorded = mark_done(tap).fact
    journal = LocalJournal(data_dir, WriteLock(data_dir))
    journal.remove_facts({0: recorded}, WEDNESDAY_NOON)

    with pytest.raises(TapReusedError, match="removed"):
        mark_done(tap)


def test_a_tap_sent_again_after_the_week_was_replanned_gets_its_answer(data_dir: Path) -> None:
    """The skip replanned the week to version 2: the same tap again is answered, not refused."""
    tap = BriefTap(tap_id=uuid.uuid4(), version=1, index=0)
    first = mark_skipped(tap)
    store = LocalPlanStore(data_dir, WriteLock(data_dir))
    latest = store.latest(day_of_week(0))
    assert latest is not None
    store.add(latest.plan, PlanAuthor.COACH, WEDNESDAY_NOON)

    again = mark_skipped(tap)

    assert (again.fact, again.recorded) == (first.fact, False)


def test_a_done_tap_sent_again_with_another_effort_is_refused(data_dir: Path) -> None:
    """The same tap cannot record two efforts."""
    tap_id = uuid.uuid4()
    mark_done(DoneTap(tap_id=tap_id, version=1, index=0, effort=EFFORT))

    with pytest.raises(TapReusedError):
        mark_done(DoneTap(tap_id=tap_id, version=1, index=0, effort=EFFORT + 1))
