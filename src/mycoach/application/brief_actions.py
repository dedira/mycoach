"""Actions of the brief of the day: a session done, with its effort, or skipped.

Each is recorded by code, without a model, as a fact of today named by the tap that sent
it, so the same tap sent twice records it once. Each names the version of the week the
brief came from: a brief read before the week was planned again is refused, so the
athlete never marks a session that is no longer the plan. Whether the week is planned
again after it is the auto replanning's call (ADR 0022).
"""

import datetime as dt
import uuid
from collections.abc import Callable

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt

from mycoach.application.settings import data_directory, write_lock
from mycoach.brief import todays_sessions
from mycoach.errors import BriefSessionNotFoundError, TapReusedError, VersionChangedError
from mycoach.facts import (
    MAX_EFFORT,
    MIN_EFFORT,
    Fact,
    FactKind,
    SessionFact,
    SessionStatus,
    SkippedSessionFact,
)
from mycoach.journal import LocalJournal
from mycoach.plan_store import LocalPlanStore
from mycoach.week_plan import PlannedSession, week_start_of


class BriefTap(BaseModel):
    """A tap on a session of the brief.

    Attributes:
        tap_id: Identifier the client draws for the tap, the same when sent again.
        version: Version of the week the brief came from.
        index: Place of the session among today's sessions of that version.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    tap_id: uuid.UUID
    version: PositiveInt
    index: NonNegativeInt


class DoneTap(BriefTap):
    """A session marked done from the brief, with the effort the athlete gave.

    Attributes:
        effort: The effort, from 1 to 10.
    """

    effort: int = Field(ge=MIN_EFFORT, le=MAX_EFFORT)


class BriefAnswer(BaseModel):
    """What a tap on the brief recorded.

    Attributes:
        fact: The fact recorded.
        recorded: False when the same tap had already recorded it.
    """

    model_config = ConfigDict(frozen=True)

    fact: Fact
    recorded: bool


def mark_done(tap: DoneTap) -> BriefAnswer:
    """Record a session of today as done, with the effort the athlete gave.

    Args:
        tap: The tap.

    Returns:
        The reported session, or the one the same tap recorded before.

    Raises:
        VersionChangedError: The week was planned again since the brief was read.
        BriefSessionNotFoundError: No session of today has that place.
        TapReusedError: The tap's identifier already recorded something else.
        MyCoachError: A stored file cannot be read or written.
    """

    def done(session: PlannedSession, today: dt.date) -> Fact:
        """Build the reported session.

        Args:
            session: The session marked done.
            today: Today.

        Returns:
            The fact.
        """
        return SessionFact(
            message_id=str(tap.tap_id),
            status=SessionStatus.REPORTED,
            day=today,
            sport=session.sport,
            label=None,
            duration_minutes=session.duration_minutes,
            intensity=None,
            effort=tap.effort,
            in_group=None,
        )

    return _record(tap, done, FactKind.SESSION)


def mark_skipped(tap: BriefTap) -> BriefAnswer:
    """Record a session of today as skipped: only that session falls.

    Args:
        tap: The tap.

    Returns:
        The skipped session, or the one the same tap recorded before.

    Raises:
        VersionChangedError: The week was planned again since the brief was read.
        BriefSessionNotFoundError: No session of today has that place.
        TapReusedError: The tap's identifier already recorded something else.
        MyCoachError: A stored file cannot be read or written.
    """

    def skipped(session: PlannedSession, today: dt.date) -> Fact:
        """Build the skipped session.

        Args:
            session: The session skipped.
            today: Today.

        Returns:
            The fact.
        """
        return SkippedSessionFact(
            message_id=str(tap.tap_id), day=today, sport=session.sport, slot=session.slot
        )

    return _record(tap, skipped, FactKind.SKIPPED_SESSION)


def _record(
    tap: BriefTap, build: Callable[[PlannedSession, dt.date], Fact], kind: FactKind
) -> BriefAnswer:
    """Record the fact a tap stands for, once, against the version it names.

    The write lock is held from reading the journal to recording the fact. A tap sent
    again is answered with what it recorded before it is checked against the plan, so a
    replanning it caused, or midnight, never makes its second sending fail.

    Args:
        tap: The tap.
        build: Builds the fact from the session tapped and today.
        kind: The kind of fact the tap records.

    Returns:
        The fact recorded, or the one the same tap recorded before.

    Raises:
        VersionChangedError: The week was planned again since the brief was read.
        BriefSessionNotFoundError: No session of today has that place.
        TapReusedError: The tap's identifier already recorded something else, or what
            it recorded was removed since.
    """
    lock = write_lock()
    journal = LocalJournal(data_directory(), lock)
    source = str(tap.tap_id)
    today = dt.datetime.now().astimezone().date()
    with lock.held():
        earlier = [f for f in journal.facts() if f.message_id == source]
        removed = [r.fact for r in journal.removed_facts() if r.fact.message_id == source]
        if removed and not earlier:
            raise TapReusedError(f"what the tap {source} recorded was removed: tap again")
        if earlier:
            [first, *others] = earlier
            is_same_effort = not isinstance(tap, DoneTap) or (
                isinstance(first, SessionFact) and first.effort == tap.effort
            )
            if others or first.kind is not kind or not is_same_effort:
                raise TapReusedError(f"the tap {source} already recorded something else")
            return BriefAnswer(fact=first, recorded=False)
        stored = LocalPlanStore(data_directory(), lock).latest(week_start_of(today))
        if stored is None or stored.version != tap.version:
            raise VersionChangedError(
                f"version {tap.version} is no longer the plan of this week: read today again"
            )
        places = todays_sessions(stored, today)
        if not 0 <= tap.index < len(places):
            raise BriefSessionNotFoundError(f"no session of today has the place {tap.index}")
        fact = build(stored.plan.sessions[places[tap.index]], today)
        journal.record_facts([fact])
    return BriefAnswer(fact=fact, recorded=True)
