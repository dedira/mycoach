"""Water-polo sessions operation: added, corrected and removed from the activities table.

Water-polo is played without a watch, so no activity reaches the coach for it. The
athlete adds a practice or a match with its day, duration and effort, and each one is
recorded by code, without a model, as a reported session. The web app draws
the session's identifier, kept on every report of it, so the load counts them as one
session and the same form sent twice is recorded once. A session told in the chat has
none: its row is named by its day, and its reports are the water-polo sessions reported
that day without one.

A correction is a new report of the session, the latest winning in the load; a removal
moves every report the load gives the session to the removed facts, those without sport
included, and undoing it records them again, unless the session was reported again
meanwhile.
Neither asks for a replanning: the coach reads the new load at its next one.
"""

import datetime as dt
import uuid
from collections.abc import Iterable, Sequence

from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from mycoach.application.settings import data_directory, write_lock
from mycoach.application.training import recorded_activities
from mycoach.errors import (
    FutureDayError,
    JournalChangedError,
    ReportedSessionNotFoundError,
    TapReusedError,
)
from mycoach.facts import (
    MAX_EFFORT,
    MIN_EFFORT,
    Fact,
    SessionFact,
    SessionStatus,
    Sport,
    WaterPoloKind,
)
from mycoach.journal import LocalJournal
from mycoach.load import EffortSource, LoadOrigin, SessionLoad
from mycoach.report_matching import reports_of_session


class SessionReference(BaseModel):
    """A water-polo row of the activities table, as listed.

    Attributes:
        session_id: The session added from the table, None for one told in the chat.
        day: Its day.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    session_id: uuid.UUID | None
    day: dt.date


class AddedSession(BaseModel):
    """A water-polo session the athlete adds from the activities table.

    Attributes:
        session_id: Identifier the client draws for the session, the same when it sends
            it again.
        day: The day it was played, today or before.
        water_polo_kind: A practice or a match.
        duration_minutes: How long it lasted.
        effort: The effort the athlete gives it, from 1 to 10.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    session_id: uuid.UUID
    day: dt.date
    water_polo_kind: WaterPoloKind
    duration_minutes: PositiveInt
    effort: int = Field(ge=MIN_EFFORT, le=MAX_EFFORT)


class SessionCorrection(BaseModel):
    """A new duration and effort the athlete gives a listed water-polo session.

    Attributes:
        correction_id: Identifier the client draws for the correction, the same when it
            sends it again.
        session: The row corrected.
        duration_minutes: How long it lasted.
        effort: The effort the athlete gives it, from 1 to 10.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    correction_id: uuid.UUID
    session: SessionReference
    duration_minutes: PositiveInt
    effort: int = Field(ge=MIN_EFFORT, le=MAX_EFFORT)


class RecordedReport(BaseModel):
    """A report recorded from the activities table.

    Attributes:
        fact: The reported session recorded.
        recorded: False when the same request had already recorded it.
    """

    model_config = ConfigDict(frozen=True)

    fact: SessionFact
    recorded: bool


class RemovedSession(BaseModel):
    """The reports of a water-polo session removed from the activities table.

    Attributes:
        facts: The reports removed, in journal order; empty when they had already left.
    """

    model_config = ConfigDict(frozen=True)

    facts: list[SessionFact]


class SessionRestore(BaseModel):
    """The reports a removal took out, to record again.

    Attributes:
        facts: The reports, as the removal gave them.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    facts: list[SessionFact] = Field(min_length=1)


class RestoredSession(BaseModel):
    """The reports of a water-polo session brought back.

    Attributes:
        facts: The reports recorded again; empty when they were back already.
    """

    model_config = ConfigDict(frozen=True)

    facts: list[SessionFact]


class ListedWaterPolo(BaseModel):
    """A reported water-polo session, as the activities table lists it.

    Attributes:
        session_id: The session added from the table, None for one told in the chat.
        day: Its day.
        water_polo_kind: Practice or match, None when no report said which.
        duration_minutes: Its duration, None when no report gave it.
        effort: The effort the load counts, None when unknown.
        effort_source: Rated by the athlete, taken from a verbal level, or unknown.
        lowest_effort: Lowest effort a verbal level may mean, None otherwise.
        highest_effort: Highest effort a verbal level may mean, None otherwise.
        systemic_load: Duration x effort, None when either is unknown.
    """

    model_config = ConfigDict(frozen=True)

    session_id: uuid.UUID | None
    day: dt.date
    water_polo_kind: WaterPoloKind | None
    duration_minutes: float | None
    effort: int | None
    effort_source: EffortSource
    lowest_effort: int | None
    highest_effort: int | None
    systemic_load: float | None


def add_session(added: AddedSession) -> RecordedReport:
    """Record a water-polo session added from the activities table, without a model.

    The write lock is held from reading the journal to recording the fact, so a session
    sent twice is recorded once.

    Args:
        added: The session.

    Returns:
        The report recorded, or the one the same session recorded before.

    Raises:
        FutureDayError: The day is after today.
        TapReusedError: The identifier already recorded another session, or the session
            was removed since.
        MyCoachError: The journal cannot be read or written.
    """
    fact = SessionFact(
        message_id=str(added.session_id),
        status=SessionStatus.REPORTED,
        day=added.day,
        sport=Sport.WATER_POLO,
        label=None,
        duration_minutes=added.duration_minutes,
        intensity=None,
        effort=added.effort,
        in_group=None,
        water_polo_kind=added.water_polo_kind,
        session_id=added.session_id,
    )
    return _record_once(fact)


def correct_session(correction: SessionCorrection) -> RecordedReport:
    """Record a new duration and effort for a listed water-polo session, without a model.

    The correction joins the session's reports and wins in the load as the latest one.

    Args:
        correction: The correction.

    Returns:
        The report recorded, or the one the same correction recorded before.

    Raises:
        ReportedSessionNotFoundError: No water-polo session is listed for that row.
        TapReusedError: The identifier already recorded another report, or the
            correction was removed since.
        MyCoachError: The journal cannot be read or written.
    """
    session = correction.session
    fact = SessionFact(
        message_id=str(correction.correction_id),
        status=SessionStatus.REPORTED,
        day=session.day,
        sport=Sport.WATER_POLO,
        label=None,
        duration_minutes=correction.duration_minutes,
        intensity=None,
        effort=correction.effort,
        in_group=None,
        session_id=session.session_id,
    )
    return _record_once(fact, session)


def _record_once(fact: SessionFact, joins: SessionReference | None = None) -> RecordedReport:
    """Record a report from the table once, under the identifier it carries.

    Args:
        fact: The report, its message identifier drawn by the client.
        joins: The listed session it must join, None for a new session.

    Returns:
        The report recorded, or the one the same identifier recorded before.

    Raises:
        FutureDayError: The day is after today.
        ReportedSessionNotFoundError: The session it joins is not listed.
        TapReusedError: The identifier already recorded another report, or it was
            removed since.
        MyCoachError: The journal cannot be read or written.
    """
    journal = LocalJournal(data_directory(), write_lock())
    with write_lock().held():
        facts = journal.facts()
        earlier = [f for f in facts if f.message_id == fact.message_id]
        if earlier:
            if earlier != [fact]:
                raise TapReusedError(f"the request {fact.message_id} recorded another report")
            return RecordedReport(fact=fact, recorded=False)
        removed = [k.fact for k in journal.removed_facts() if k.fact.message_id == fact.message_id]
        if removed:
            raise TapReusedError(f"the report of the request {fact.message_id} was removed")
        if fact.day is not None and fact.day > dt.datetime.now().astimezone().date():
            raise FutureDayError(f"a session reported done cannot be after today: {fact.day}")
        if joins is not None and not _reports_of(facts, joins):
            raise ReportedSessionNotFoundError(f"no water-polo session is listed for {joins}")
        journal.record_facts([fact])
    return RecordedReport(fact=fact, recorded=True)


def remove_session(session: SessionReference) -> RemovedSession:
    """Move every report the load gives a listed water-polo session to the removed facts.

    The reports without sport the load gives it leave with it, so nothing of it still
    counts. Sent twice, the second removes nothing.

    Args:
        session: The row.

    Returns:
        The reports removed.

    Raises:
        ReportedSessionNotFoundError: No water-polo session, listed or removed, has
            that row.
        MyCoachError: The journal cannot be read or written.
    """
    journal = LocalJournal(data_directory(), write_lock())
    with write_lock().held():
        facts = journal.facts()
        places = reports_of_session(
            recorded_activities(), facts, session.day, Sport.WATER_POLO, session.session_id
        )
        leaving = {i: facts[i] for i in places}
        if not leaving:
            if _reports_of([k.fact for k in journal.removed_facts()], session):
                return RemovedSession(facts=[])
            raise ReportedSessionNotFoundError(f"no water-polo session is listed for {session}")
        journal.remove_facts(leaving, dt.datetime.now().astimezone())
    return RemovedSession(facts=[f for f in leaving.values() if isinstance(f, SessionFact)])


def restore_session(restore: SessionRestore) -> RestoredSession:
    """Record again the reports a removal took out.

    Only reports of a water-polo session that were removed come back, each once: sent
    twice, the second records nothing. They are refused once the session was reported
    again since, so an older report never wins over a newer one.

    Args:
        restore: The reports, as the removal gave them.

    Returns:
        The reports recorded again.

    Raises:
        ReportedSessionNotFoundError: A report is not of a water-polo session done, or
            was never recorded and removed.
        JournalChangedError: The session was reported again since its removal.
        MyCoachError: The journal cannot be read or written.
    """
    journal = LocalJournal(data_directory(), write_lock())
    with write_lock().held():
        recorded = journal.facts()
        removed = [k.fact for k in journal.removed_facts()]
        unknown = [
            f
            for f in restore.facts
            if not _is_restorable(f) or (f not in removed and f not in recorded)
        ]
        if unknown:
            raise ReportedSessionNotFoundError("a report to bring back was never removed")
        back = [f for f in dict.fromkeys(restore.facts) if f not in recorded]
        rows = {
            SessionReference(session_id=f.session_id, day=f.day)
            for f in back
            if f.sport is Sport.WATER_POLO and f.day is not None
        }
        is_reported_again = any(
            _is_report_of(f, row) for f in recorded if f not in restore.facts for row in rows
        )
        if back and is_reported_again:
            raise JournalChangedError("the session was reported again since it was removed")
        journal.record_facts(back)
    return RestoredSession(facts=back)


def _is_restorable(fact: Fact) -> bool:
    """Tell whether a fact may be a report of a water-polo session the load counted.

    Args:
        fact: A fact.

    Returns:
        True for a session done with a day, of water-polo or without sport.
    """
    return (
        isinstance(fact, SessionFact)
        and fact.status is SessionStatus.REPORTED
        and fact.sport in {Sport.WATER_POLO, None}
        and fact.day is not None
    )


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


def _reports_of(facts: Iterable[Fact], session: SessionReference) -> list[SessionFact]:
    """Keep the reports of a listed water-polo session.

    Args:
        facts: Recorded facts.
        session: The row.

    Returns:
        Its reports, in the order given.
    """
    return [f for f in facts if isinstance(f, SessionFact) and _is_report_of(f, session)]


def listed_water_polo(sessions: Sequence[SessionLoad]) -> list[ListedWaterPolo]:
    """List the reported water-polo sessions the load counts.

    Args:
        sessions: The load of every session, oldest first.

    Returns:
        The water-polo sessions reported without activity, oldest first.
    """
    return [
        ListedWaterPolo(
            session_id=s.session_id,
            day=s.day,
            water_polo_kind=s.water_polo_kind,
            duration_minutes=s.duration_minutes,
            effort=s.effort,
            effort_source=s.effort_source,
            lowest_effort=s.lowest_effort,
            highest_effort=s.highest_effort,
            systemic_load=s.systemic_load,
        )
        for s in sessions
        if s.origin is LoadOrigin.REPORTED and s.sport == Sport.WATER_POLO
    ]


def latest_duration(listed: Sequence[ListedWaterPolo]) -> float | None:
    """Find the duration a new water-polo session starts from.

    Args:
        listed: The reported water-polo sessions, oldest first.

    Returns:
        The duration of the latest one that has one, None when none has.
    """
    known = [s.duration_minutes for s in listed if s.duration_minutes is not None]
    return known[-1] if known else None
