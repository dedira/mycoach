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
from mycoach.load import FACT_SPORT_FAMILIES, SessionLoad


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
        TapReusedError: The tap identifier already recorded another fact, effort or
            activity, or its effort was removed since.
        DebriefActivityError: No activity waiting for an effort that a rating can reach
            has this identifier.
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    source = str(tap_id)
    journal = LocalJournal(data_directory(), write_lock())
    with write_lock().held():
        earlier = [fact for fact in journal.facts() if fact.message_id == source]
        removed = [kept.fact for kept in journal.removed_facts() if kept.fact.message_id == source]
        if removed and not earlier:
            raise TapReusedError(f"the effort of the tap {source} was removed: tap again")
        summary = current_summary()
        if earlier:
            rated = [s for s in summary.sessions if s.activity_id == activity_id]
            return sent_again(earlier, effort, rated[0] if rated else None)
        debrief = pending_debriefs(summary)
        correctable = [*debrief.to_ask, *debrief.estimated]
        waiting = [s for s in correctable if s.activity_id == activity_id]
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


def sent_again(earlier: list[Fact], effort: int, activity: SessionLoad | None) -> RatedEffort:
    """Answer a tap sent again with the fact it recorded the first time.

    It is the same tap only when it recorded one session, of the same effort, on the
    day and sport family of the activity named again.

    Args:
        earlier: The facts the tap's identifier already names.
        effort: The effort sent again.
        activity: The activity named again, None when no recorded activity has its
            identifier.

    Returns:
        The fact recorded before.

    Raises:
        TapReusedError: The identifier names another fact, effort or activity.
    """
    first = earlier[0]
    if len(earlier) != 1 or not isinstance(first, SessionFact) or activity is None:
        raise TapReusedError(f"the tap {first.message_id} already recorded another fact")
    family = None if first.sport is None else FACT_SPORT_FAMILIES[first.sport]
    is_same_activity = first.day == activity.day and family is activity.sport_family
    if first.effort != effort or not is_same_activity:
        raise TapReusedError(f"the tap {first.message_id} already recorded another effort")
    return RatedEffort(fact=first, recorded=False)
