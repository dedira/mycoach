"""Remove a recorded activity from the activities table, and undo it at once.

The activity is moved aside with the efforts the athlete gave it, so it no longer counts
anywhere: not in the load, the debrief or the week. Undoing brings both back. A fetch
that reads its day again imports it again, without those efforts, since the athlete
chose that a removal does not outlive the activity platform (ADR 0023). Neither a
removal nor its undoing asks for a replanning: the coach is never paid to plan around an
activity the athlete is taking out or putting back.

Both are made of steps a crash may cut, so both resume: what is kept of the activity is
written first and deleted last, a fact is removed only while the journal still holds it,
and recorded again only when it no longer does. Facts are told apart by value: two
equal facts share their day and sport, so they reach the same activity.
"""

import datetime as dt

from pydantic import BaseModel, ConfigDict, TypeAdapter

from mycoach.application.settings import data_directory, write_lock
from mycoach.application.training import recorded_activities
from mycoach.errors import ActivityNotFoundError
from mycoach.facts import Fact
from mycoach.journal import LocalJournal
from mycoach.report_matching import reports_reaching
from mycoach.sources.garmin_personal_api import SOURCE_NAME
from mycoach.store import LocalActivityStore, RemovedDocument

FACTS_ADAPTER: TypeAdapter[list[Fact]] = TypeAdapter(list[Fact])
"""Reads and writes the facts kept with a removed activity."""


class RemovedActivity(BaseModel):
    """An activity removed from the activities table.

    Attributes:
        activity_id: The activity.
        removed_facts: The efforts and reports removed with it, empty when it had none.
        removed_now: False when it had already been removed by an earlier request.
    """

    model_config = ConfigDict(frozen=True)

    activity_id: str
    removed_facts: list[Fact]
    removed_now: bool


class RestoredActivity(BaseModel):
    """An activity brought back after its removal.

    Attributes:
        activity_id: The activity.
        restored_facts: The efforts and reports recorded again with it, empty when it
            had none, or was back already.
    """

    model_config = ConfigDict(frozen=True)

    activity_id: str
    restored_facts: list[Fact]


def remove_activity(activity_id: str) -> RemovedActivity:
    """Move a recorded activity aside with the reports that reach it.

    The write lock is held throughout, so the reports removed are the ones that reached
    it when it left. A removal cut by a crash is finished by the next request.

    Args:
        activity_id: The activity, as the activities list gives it.

    Returns:
        The activity and what left with it.

    Raises:
        ActivityNotFoundError: No recorded activity, listed or removed, has it.
        MyCoachError: A stored file cannot be read or written.
    """
    lock = write_lock()
    journal = LocalJournal(data_directory(), lock)
    store = LocalActivityStore(data_directory(), SOURCE_NAME, lock)
    with lock.held():
        payload = store.listed_payload(activity_id)
        kept = store.removed(activity_id)
        if payload is None:
            if kept is None:
                missing = f"no recorded activity has the identifier {activity_id}"
                raise ActivityNotFoundError(missing)
            return RemovedActivity(
                activity_id=activity_id,
                removed_facts=FACTS_ADAPTER.validate_python(kept.facts),
                removed_now=False,
            )
        facts = journal.facts()
        places = reports_reaching(recorded_activities(), facts, activity_id)
        earlier = [] if kept is None else FACTS_ADAPTER.validate_python(kept.facts)
        leaving = [*earlier, *(facts[i] for i in places if facts[i] not in earlier)]
        store.keep_removed(
            activity_id,
            RemovedDocument(payload=payload, facts=FACTS_ADAPTER.dump_python(leaving, mode="json")),
        )
        still_there = {index: fact for index, fact in enumerate(facts) if fact in leaving}
        journal.remove_facts(still_there, dt.datetime.now().astimezone())
        store.drop_listed(activity_id)
    return RemovedActivity(activity_id=activity_id, removed_facts=leaving, removed_now=True)


def restore_activity(activity_id: str) -> RestoredActivity:
    """Bring a removed activity back, with the reports removed with it.

    A restore cut by a crash is finished by the next request, without recording a fact
    twice.

    Args:
        activity_id: The activity.

    Returns:
        The activity and the reports recorded again.

    Raises:
        ActivityNotFoundError: The activity is neither listed nor removed.
        MyCoachError: A stored file cannot be read or written.
    """
    lock = write_lock()
    journal = LocalJournal(data_directory(), lock)
    store = LocalActivityStore(data_directory(), SOURCE_NAME, lock)
    with lock.held():
        kept = store.removed(activity_id)
        if kept is None:
            if store.listed_payload(activity_id) is not None:
                return RestoredActivity(activity_id=activity_id, restored_facts=[])
            raise ActivityNotFoundError(f"no removed activity has the identifier {activity_id}")
        facts = FACTS_ADAPTER.validate_python(kept.facts)
        store.put_back(activity_id, kept.payload)
        recorded = journal.facts()
        journal.record_facts([fact for fact in facts if fact not in recorded])
        store.forget_removed(activity_id)
    return RestoredActivity(activity_id=activity_id, restored_facts=facts)
