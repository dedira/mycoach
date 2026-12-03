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
included, under an identifier of its own. Undoing it names that removal and records all
its reports again, unless the session would no longer be the one removed.
Neither asks for a replanning: the coach reads the new load at its next one.
"""

import datetime as dt
import uuid
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from mycoach.application.settings import data_directory, write_lock
from mycoach.application.training import recorded_activities
from mycoach.facts import (
    MAX_EFFORT,
    MIN_EFFORT,
    SessionFact,
    SessionStatus,
    Sport,
    WaterPoloKind,
)
from mycoach.journal import LocalJournal
from mycoach.load import EffortSource, LoadOrigin, SessionLoad
from mycoach.water_polo_reports import (
    SessionReference,
    is_new_report,
    removal_plan,
    restore_plan,
    session_facts,
)

MINUTES_PER_DAY = 24 * 60
"""Longest duration a session can have: no session lasts more than a day, so a longer
one is a typo."""


class AddedSession(BaseModel):
    """A water-polo session the athlete adds from the activities table.

    Attributes:
        session_id: Identifier the client draws for the session, the same when it sends
            it again.
        day: The day it was played, today or before.
        water_polo_kind: A practice or a match.
        duration_minutes: How long it lasted, a day at most.
        effort: The effort the athlete gives it, from 1 to 10.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    session_id: uuid.UUID
    day: dt.date
    water_polo_kind: WaterPoloKind
    duration_minutes: int = Field(gt=0, le=MINUTES_PER_DAY)
    effort: int = Field(ge=MIN_EFFORT, le=MAX_EFFORT)

    def fact(self) -> SessionFact:
        """Write the report of the session, under the identifier the client drew.

        Returns:
            The reported session, its message and session identifiers both the one the
            client drew.
        """
        return SessionFact(
            message_id=str(self.session_id),
            status=SessionStatus.REPORTED,
            day=self.day,
            sport=Sport.WATER_POLO,
            label=None,
            duration_minutes=self.duration_minutes,
            intensity=None,
            effort=self.effort,
            in_group=None,
            water_polo_kind=self.water_polo_kind,
            session_id=self.session_id,
        )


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
    duration_minutes: int = Field(gt=0, le=MINUTES_PER_DAY)
    effort: int = Field(ge=MIN_EFFORT, le=MAX_EFFORT)

    def fact(self) -> SessionFact:
        """Write the report of the correction, joining the row it corrects.

        It names no kind, so the load keeps the one the session's reports gave it.

        Returns:
            The reported session, under the correction's identifier, joining the
            corrected session.
        """
        return SessionFact(
            message_id=str(self.correction_id),
            status=SessionStatus.REPORTED,
            day=self.session.day,
            sport=Sport.WATER_POLO,
            label=None,
            duration_minutes=self.duration_minutes,
            intensity=None,
            effort=self.effort,
            in_group=None,
            session_id=self.session.session_id,
        )


class RecordedReport(BaseModel):
    """A report recorded from the activities table.

    Attributes:
        fact: The reported session recorded.
        recorded: False when the same request had already recorded it.
    """

    model_config = ConfigDict(frozen=True)

    fact: SessionFact
    recorded: bool


class SessionRemoval(BaseModel):
    """The removal of a listed water-polo session.

    Attributes:
        removal_id: Identifier the client draws for the removal, the same when it sends
            it again; its Undo names it.
        session: The row removed.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    removal_id: uuid.UUID
    session: SessionReference


class RemovedSession(BaseModel):
    """The reports of a water-polo session removed from the activities table.

    Attributes:
        removal_id: The removal, named to undo it; the one that still keeps the reports
            out when another removal had already taken them.
        facts: The reports it removed, in journal order; empty when another removal had
            already taken them.
    """

    model_config = ConfigDict(frozen=True)

    removal_id: uuid.UUID
    facts: list[SessionFact]


class SessionRestore(BaseModel):
    """The removal of a water-polo session to undo.

    Attributes:
        removal_id: The removal, as its answer named it.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    removal_id: uuid.UUID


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
    return _record_once(added.fact())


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
    return _record_once(correction.fact(), correction.session)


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
        today = dt.datetime.now().astimezone().date()
        facts = journal.facts()
        is_new = is_new_report(
            fact, facts, journal.removed_facts, today, joins, recorded_activities
        )
        if is_new:
            journal.record_facts([fact])
    return RecordedReport(fact=fact, recorded=is_new)


def remove_session(removal: SessionRemoval) -> RemovedSession:
    """Move every report the load gives a listed water-polo session to the removed facts.

    The reports without sport the load gives it leave with it, so nothing of it still
    counts. Sent again under its identifier, even once undone, it removes nothing and
    answers what it removed the first time; a row another removal still keeps out answers
    that removal, with nothing to undo.

    Args:
        removal: The removal and its row.

    Returns:
        The reports removed.

    Raises:
        ReportedSessionNotFoundError: No water-polo session has that row, listed or
            removed from the table.
        TapReusedError: The identifier already removed another row.
        MyCoachError: The journal cannot be read or written.
    """
    journal = LocalJournal(data_directory(), write_lock())
    with write_lock().held():
        plan = removal_plan(
            removal.removal_id,
            removal.session,
            journal.facts(),
            journal.removed_facts(),
            recorded_activities,
        )
        if plan.leaving:
            journal.remove_facts(plan.leaving, dt.datetime.now().astimezone(), plan.removal_id)
    return RemovedSession(removal_id=plan.removal_id, facts=plan.facts)


def restore_session(restore: SessionRestore) -> RestoredSession:
    """Record again every report a removal of a water-polo session took out.

    Only a removal of a water-polo row can be undone, and only whole: sent again, it
    records nothing. It is refused once the session would no longer be the one removed.

    Args:
        restore: The removal.

    Returns:
        The reports recorded again, in journal order.

    Raises:
        RemovalNotFoundError: No removal of a water-polo row has that identifier.
        JournalChangedError: The session would no longer be the one removed.
        MyCoachError: The journal cannot be read or written.
    """
    journal = LocalJournal(data_directory(), write_lock())
    with write_lock().held():
        back = restore_plan(
            restore.removal_id, journal.facts(), journal.removed_facts(), recorded_activities
        )
        journal.record_facts(back)
    return RestoredSession(facts=session_facts(back))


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
