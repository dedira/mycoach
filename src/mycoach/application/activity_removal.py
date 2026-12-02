"""Remove a recorded activity from the activities table, and undo it at once.

The activity is moved aside with the efforts the athlete gave it, so it no longer counts
anywhere: not in the load, the debrief or the week. Undoing brings both back as they
were. A fetch that reads its day again imports it again, without those efforts, since
the athlete chose that a removal does not outlive the activity platform (ADR 0023).
Neither a removal nor its undoing asks for a replanning: the coach is never paid to
plan around an activity the athlete is taking out or putting back.
"""

import datetime as dt

from pydantic import BaseModel, ConfigDict, TypeAdapter

from mycoach.application.settings import data_directory, write_lock
from mycoach.application.training import recorded_activities
from mycoach.facts import Fact
from mycoach.journal import LocalJournal
from mycoach.load import reports_reaching
from mycoach.sources.garmin_personal_api import SOURCE_NAME
from mycoach.store import LocalActivityStore

FACTS_ADAPTER: TypeAdapter[list[Fact]] = TypeAdapter(list[Fact])
"""Reads and writes the facts kept with a removed activity."""


class RemovedActivity(BaseModel):
    """An activity removed from the activities table.

    Attributes:
        activity_id: The activity.
        removed_facts: The efforts and reports removed with it, empty when it had none
            or was already removed.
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

    The write lock is held from reading the journal to moving the activity, so the
    reports removed are the ones that reached it when it left.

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
        activities = recorded_activities()
        is_listed = any(a.source_id == activity_id for a in activities)
        if not is_listed:
            store.remove(activity_id, [])
            return RemovedActivity(activity_id=activity_id, removed_facts=[], removed_now=False)
        facts = journal.facts()
        places = reports_reaching(activities, facts, activity_id)
        reaching = {index: facts[index] for index in places}
        kept = FACTS_ADAPTER.dump_python(list(reaching.values()), mode="json")
        store.remove(activity_id, kept)
        removed = journal.remove_facts(reaching, dt.datetime.now().astimezone())
    return RemovedActivity(activity_id=activity_id, removed_facts=removed, removed_now=True)


def restore_activity(activity_id: str) -> RestoredActivity:
    """Bring a removed activity back, with the reports removed with it.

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
        kept = store.bring_back(activity_id)
        if kept is None:
            return RestoredActivity(activity_id=activity_id, restored_facts=[])
        facts = FACTS_ADAPTER.validate_python(kept)
        journal.record_facts(facts)
    return RestoredActivity(activity_id=activity_id, restored_facts=facts)
