"""Effort operation: an effort the athlete taps on an activity of the debrief.

The rating is recorded by code, as a reported session of the activity's day and sport
family, so it reaches that activity as an answer to the debrief would, without a model.
It comes from no message: the tap's identifier, drawn by the client, names its source,
so sending the same tap twice records it once.
"""

import uuid

from pydantic import BaseModel, ConfigDict

from mycoach.application.settings import data_directory, write_lock
from mycoach.application.training import current_summary
from mycoach.debrief import pending_debriefs, tapped_sport
from mycoach.errors import DebriefActivityError, TapReusedError
from mycoach.facts import Fact, SessionFact, SessionStatus
from mycoach.journal import LocalJournal


class RatedEffort(BaseModel):
    """An effort recorded from a tap.

    Attributes:
        fact: The reported session recorded for the activity.
        recorded: False when the same tap had already recorded it.
    """

    model_config = ConfigDict(frozen=True)

    fact: SessionFact
    recorded: bool


def rate_effort(tap_id: uuid.UUID, activity_id: str, effort: int) -> RatedEffort:
    """Record the effort the athlete tapped on an activity of the debrief.

    The write lock is held from reading the journal to recording the fact, so a tap sent
    twice is recorded once, and the activity still waits for an effort when it is rated.

    Args:
        tap_id: Identifier of the tap, the same when it is sent again.
        activity_id: The activity, as the debrief lists it.
        effort: The effort tapped, from 1 to 10.

    Returns:
        The fact recorded, or the one the same tap recorded before.

    Raises:
        TapReusedError: The tap identifier already recorded another fact or effort.
        DebriefActivityError: No activity waiting for an effort that a rating can reach
            has this identifier.
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    source = str(tap_id)
    journal = LocalJournal(data_directory(), write_lock())
    with write_lock().held():
        earlier = [fact for fact in journal.facts() if fact.message_id == source]
        if earlier:
            return _sent_again(earlier, effort)
        waiting = [
            session
            for session in pending_debriefs(current_summary()).to_ask
            if session.activity_id == activity_id
        ]
        if not waiting:
            raise DebriefActivityError(
                f"no activity waiting for an effort has the identifier {activity_id}"
            )
        session = waiting[0]
        fact = SessionFact(
            message_id=source,
            status=SessionStatus.REPORTED,
            day=session.day,
            sport=tapped_sport(session),
            label=None,
            duration_minutes=None,
            intensity=None,
            effort=effort,
            in_group=None,
        )
        journal.record_facts([fact])
    return RatedEffort(fact=fact, recorded=True)


def _sent_again(earlier: list[Fact], effort: int) -> RatedEffort:
    """Answer a tap sent again with the fact it recorded the first time.

    Args:
        earlier: The facts the tap's identifier already names.
        effort: The effort sent again.

    Returns:
        The fact recorded before.

    Raises:
        TapReusedError: The identifier names another fact, or another effort.
    """
    first = earlier[0]
    is_same_tap = len(earlier) == 1 and isinstance(first, SessionFact) and first.effort == effort
    if not is_same_tap or not isinstance(first, SessionFact):
        raise TapReusedError(f"the tap {first.message_id} already recorded another fact")
    return RatedEffort(fact=first, recorded=False)
