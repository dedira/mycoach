"""What a report, a removal or an Undo of a water-polo row does to the journal, decided by code.

Each decision reads the facts as they were read under the write lock and says what to
record or remove, or refuses with a domain error; the operation then writes it. A row of
the activities table is named by its day and the session identifier the web app drew,
none for a session told in the chat.
"""

import datetime as dt
import uuid
from collections.abc import Callable, Iterable, Sequence

from pydantic import BaseModel, ConfigDict

from mycoach.activities import Activity
from mycoach.errors import (
    ErrorValues,
    FutureDayError,
    JournalChangedError,
    RemovalNotFoundError,
    ReportedSessionNotFoundError,
    TapReusedError,
)
from mycoach.facts import Fact, RemovedFact, SessionFact, SessionStatus, Sport
from mycoach.report_matching import reports_of_session

type ActivitySource = Callable[[], Sequence[Activity]]
"""Reads the recorded activities, called only by a decision that needs them."""

type RemovedSource = Callable[[], Sequence[RemovedFact]]
"""Reads the removed facts, called only by a decision that needs them."""


class SessionReference(BaseModel):
    """A water-polo row of the activities table, as listed.

    Attributes:
        session_id: The session added from the table, None for one told in the chat.
        day: Its day.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    session_id: uuid.UUID | None
    day: dt.date


class RemovalPlan(BaseModel):
    """What a removal of a water-polo row takes out, and what it answers.

    Attributes:
        removal_id: The removal to answer: the one asked for, or the one that already
            took the row.
        leaving: The facts to remove now, by place in the journal; none when nothing is
            left to remove.
        facts: The reports to answer: those removed under that identifier, now or the
            first time; none when another removal had taken them.
    """

    model_config = ConfigDict(frozen=True)

    removal_id: uuid.UUID
    leaving: dict[int, Fact]
    facts: list[SessionFact]


def is_new_report(
    fact: SessionFact,
    facts: Sequence[Fact],
    removed: RemovedSource,
    today: dt.date,
    joins: SessionReference | None,
    activities: ActivitySource,
) -> bool:
    """Tell whether a report from the table is to be recorded, or was recorded already.

    Args:
        fact: The report, its message identifier drawn by the client.
        facts: The facts recorded, oldest first.
        removed: Reads the facts removed, oldest removal first, only when the report is
            new.
        today: Today in the athlete's calendar.
        joins: The listed row it must join, None for a new session.
        activities: Reads the recorded activities, only when the report joins a row.

    Returns:
        True to record it, False when the same request recorded it before.

    Raises:
        FutureDayError: The day is after today.
        ReportedSessionNotFoundError: The row it joins is not listed.
        TapReusedError: The identifier already recorded another report, or it was
            removed since.
    """
    earlier = [f for f in facts if f.message_id == fact.message_id]
    if earlier:
        is_same_report = earlier == [fact]
        if not is_same_report:
            raise TapReusedError(f"the request {fact.message_id} recorded another report")
        return False
    if any(k.fact.message_id == fact.message_id for k in removed()):
        raise TapReusedError(f"the report of the request {fact.message_id} was removed")
    is_future_day = fact.day is not None and fact.day > today
    if is_future_day:
        raise FutureDayError(
            f"a session reported done cannot be after today: {fact.day}",
            values=ErrorValues(first=fact.day),
        )
    is_unlisted_target = joins is not None and not places_of(activities(), facts, joins)
    if is_unlisted_target:
        raise ReportedSessionNotFoundError(f"no water-polo session is listed for {joins}")
    return True


def removal_plan(
    removal_id: uuid.UUID,
    session: SessionReference,
    facts: Sequence[Fact],
    removed: Sequence[RemovedFact],
    activities: ActivitySource,
) -> RemovalPlan:
    """Decide what a removal of a water-polo row takes out.

    Every report the load gives the row leaves, those without sport included. Sent again
    under its identifier, even once undone, it takes nothing and answers what it took the
    first time; a row another removal still keeps out answers that removal, with nothing
    to undo.

    Args:
        removal_id: The identifier the client drew for the removal.
        session: The row.
        facts: The facts recorded, oldest first.
        removed: The facts removed, oldest removal first.
        activities: Reads the recorded activities, only when the identifier is new.

    Returns:
        The facts to remove and the answer.

    Raises:
        ReportedSessionNotFoundError: No water-polo session has that row, listed or
            removed from the table.
        TapReusedError: The identifier already removed another row.
    """
    taken = _taken_by(removal_id, removed)
    if taken:
        if not reports_of(taken, session):
            raise TapReusedError(f"the removal {removal_id} removed another row")
        return RemovalPlan(removal_id=removal_id, leaving={}, facts=session_facts(taken))
    leaving = {i: facts[i] for i in places_of(activities(), facts, session)}
    if leaving:
        return RemovalPlan(
            removal_id=removal_id, leaving=leaving, facts=session_facts(leaving.values())
        )
    earlier = [
        k.removal_id
        for k in removed
        if k.removal_id
        and _is_report_of(k.fact, session)
        and _is_in_force(k.removal_id, facts, removed)
    ]
    if earlier:
        return RemovalPlan(removal_id=earlier[-1], leaving={}, facts=[])
    raise ReportedSessionNotFoundError(f"no water-polo session is listed for {session}")


def restore_plan(
    removal_id: uuid.UUID,
    recorded: Sequence[Fact],
    removed: Sequence[RemovedFact],
    activities: ActivitySource,
) -> list[Fact]:
    """Decide which reports an Undo of a water-polo removal records again.

    Only a removal of a water-polo row can be undone, and only whole: sent again, it
    records nothing, even once a report of it was removed again since. It is refused
    once the session would no longer be the one removed: the reports recorded since would
    join it, or take some of its reports away.

    Args:
        removal_id: The removal.
        recorded: The facts recorded, oldest first.
        removed: The facts removed, oldest removal first.
        activities: Reads the recorded activities, only when the reports come back.

    Returns:
        The reports to record again, in journal order; none when they are back already.

    Raises:
        RemovalNotFoundError: No removal of a water-polo row has that identifier.
        JournalChangedError: The session would no longer be the one removed.
    """
    taken = _taken_by(removal_id, removed)
    if not taken:
        raise RemovalNotFoundError(f"no water-polo removal is {removal_id}")
    back = [f for f in taken if f not in recorded]
    if not back or _is_removed_again(removal_id, taken, removed):
        return []
    is_partly_back = len(back) != len(taken)
    if is_partly_back or not _comes_back_whole(activities(), recorded, back):
        raise JournalChangedError("the session changed since it was removed: list it again")
    return back


def session_facts(facts: Iterable[Fact]) -> list[SessionFact]:
    """Keep the reported sessions among facts.

    Args:
        facts: Facts.

    Returns:
        The sessions, in the order given.
    """
    return [f for f in facts if isinstance(f, SessionFact)]


def places_of(
    activities: Sequence[Activity], facts: Sequence[Fact], session: SessionReference
) -> list[int]:
    """Find where the reports the load gives a water-polo row are in the journal.

    Args:
        activities: The recorded activities.
        facts: The facts, oldest first.
        session: The row.

    Returns:
        Their places, oldest first; none when the row is not listed.
    """
    return reports_of_session(activities, facts, session.day, Sport.WATER_POLO, session.session_id)


def reports_of(facts: Iterable[Fact], session: SessionReference) -> list[SessionFact]:
    """Keep the reports of a listed water-polo session.

    Args:
        facts: Recorded facts.
        session: The row.

    Returns:
        Its reports, in the order given.
    """
    return [f for f in facts if isinstance(f, SessionFact) and _is_report_of(f, session)]


def _is_in_force(
    removal_id: uuid.UUID, recorded: Sequence[Fact], removed: Sequence[RemovedFact]
) -> bool:
    """Tell whether a removal still keeps out every report it took.

    Args:
        removal_id: The removal.
        recorded: The facts recorded now.
        removed: The facts removed, oldest removal first.

    Returns:
        True when none of its reports is recorded and none was removed since by another.
    """
    taken = _taken_by(removal_id, removed)
    is_back = any(f in recorded for f in taken)
    return bool(taken) and not is_back and not _is_removed_again(removal_id, taken, removed)


def _taken_by(removal_id: uuid.UUID, removed: Sequence[RemovedFact]) -> list[Fact]:
    """Find the facts a removal took out.

    Args:
        removal_id: The removal.
        removed: The facts removed, oldest removal first.

    Returns:
        Its facts, in the order it removed them; none for an unknown removal.
    """
    return [k.fact for k in removed if k.removal_id == removal_id]


def _is_removed_again(
    removal_id: uuid.UUID, taken: Sequence[Fact], removed: Sequence[RemovedFact]
) -> bool:
    """Tell whether a fact a removal took was removed again since by another removal.

    Args:
        removal_id: The removal.
        taken: The facts it took.
        removed: The facts removed, oldest removal first.

    Returns:
        True when the latest removal of one of them is another one.
    """
    latest = {k.fact: k.removal_id for k in removed}
    return any(latest[f] != removal_id for f in taken)


def _comes_back_whole(
    activities: Sequence[Activity], recorded: Sequence[Fact], back: Sequence[Fact]
) -> bool:
    """Tell whether the reports brought back would make the same session, and only it.

    Args:
        activities: The recorded activities.
        recorded: The facts recorded now.
        back: The reports a removal took out.

    Returns:
        True when the load would give the water-polo row they name exactly these reports.
    """
    rows = {
        SessionReference(session_id=f.session_id, day=f.day)
        for f in back
        if isinstance(f, SessionFact) and f.day is not None and _is_water_polo_report(f)
    }
    is_one_row = len(rows) == 1
    if not is_one_row:
        return False
    (row,) = rows
    after = [*recorded, *back]
    expected = list(range(len(recorded), len(after)))
    return places_of(activities, after, row) == expected


def _is_water_polo_report(fact: Fact) -> bool:
    """Tell whether a fact is a water-polo session reported done.

    Args:
        fact: A fact.

    Returns:
        True for a water-polo session done, with a day.
    """
    return (
        isinstance(fact, SessionFact)
        and fact.status is SessionStatus.REPORTED
        and fact.sport is Sport.WATER_POLO
        and fact.day is not None
    )


def _is_report_of(fact: Fact, session: SessionReference) -> bool:
    """Tell whether a fact is a report of a listed water-polo session.

    Args:
        fact: A recorded fact.
        session: The row.

    Returns:
        True for a water-polo session done that day, under the row's session identifier.
    """
    return (
        _is_water_polo_report(fact)
        and isinstance(fact, SessionFact)
        and fact.day == session.day
        and fact.session_id == session.session_id
    )
