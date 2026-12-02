"""Routes that change what the coach remembers or recorded, at the athlete's request.

Each is quick: no model call, one write under the write lock. Each is safe to send
twice, as a double tap or a retry after a lost answer does: deciding a proposal again
the same way changes nothing, removing facts checks they are still where they were
listed, an effort tapped twice under one identifier is recorded once, a restore names
the version it replaces, so a second one finds it is no longer the plan, and an activity
removed or brought back twice changes nothing the second time. The slow
operations, which call a model or the activity platform, are jobs and live elsewhere:
an effort or a memory change that departs from the current week's plan only asks for
its replanning job.
"""

import datetime as dt
import uuid
from functools import partial
from http import HTTPStatus
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt

from mycoach.api.errors import Problem
from mycoach.api.jobs import runner_of
from mycoach.application.activity_removal import (
    RemovedActivity,
    RestoredActivity,
    remove_activity,
    restore_activity,
)
from mycoach.application.auto_replan import Watched, replan_after
from mycoach.application.efforts import RatedEffort, rate_effort
from mycoach.application.facts import remove_listed_facts
from mycoach.application.jobs import start_follow_up_replan
from mycoach.application.memory import (
    MemoryProposal,
    accept_proposal_by_id,
    reject_proposal_by_id,
)
from mycoach.application.restore import RestoredWeek, restore_previous_version
from mycoach.application.week_inputs import Week
from mycoach.facts import MAX_EFFORT, MIN_EFFORT, Fact


def _problems(*answers: tuple[HTTPStatus, str]) -> dict[int | str, dict[str, Any]]:
    """Describe error answers for the OpenAPI document.

    Args:
        answers: Each status and what it means.

    Returns:
        The answers, each with a `Problem` body.
    """
    return {status.value: {"model": Problem, "description": text} for status, text in answers}


NOT_A_PROPOSAL = (HTTPStatus.NOT_FOUND, "No proposal has this identifier")
"""Answer of a decision on an identifier no proposal has."""

NOT_AN_IDENTIFIER = (HTTPStatus.UNPROCESSABLE_ENTITY, "The path does not hold a whole identifier")
"""Answer of a decision whose path holds anything but a whole proposal identifier."""

BUSY = (HTTPStatus.SERVICE_UNAVAILABLE, "Another write held the lock too long: try again")
"""Answer of any write when the write lock stays taken."""

FAILED = (HTTPStatus.INTERNAL_SERVER_ERROR, "The server cannot read or write its files, or failed")
"""Answer of any write when the server cannot do it."""

ACCEPT_ERRORS = _problems(
    NOT_A_PROPOSAL,
    (
        HTTPStatus.CONFLICT,
        "The proposal was already rejected, no longer fits the memory, or the memory "
        "changed while it was written",
    ),
    NOT_AN_IDENTIFIER,
    BUSY,
    FAILED,
)
"""Error answers of accepting a proposal."""

REJECT_ERRORS = _problems(
    NOT_A_PROPOSAL,
    (HTTPStatus.CONFLICT, "The proposal was already accepted"),
    NOT_AN_IDENTIFIER,
    BUSY,
    FAILED,
)
"""Error answers of rejecting a proposal."""

REMOVAL_ERRORS = _problems(
    (
        HTTPStatus.CONFLICT,
        "A fact is no longer where it was listed, already removed for instance: list them again",
    ),
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The body names no fact, or not as listed"),
    BUSY,
    FAILED,
)
"""Error answers of removing facts."""


EFFORT_ERRORS = _problems(
    (
        HTTPStatus.NOT_FOUND,
        "No recorded activity that a rating can reach has this identifier",
    ),
    (HTTPStatus.CONFLICT, "The tap identifier already recorded another effort"),
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The body holds no tap identifier, activity or effort"),
    BUSY,
    FAILED,
)
"""Error answers of rating an effort."""


class EffortTap(BaseModel):
    """An effort the athlete tapped on a recorded activity.

    Attributes:
        tap_id: Identifier the client draws for the tap, the same when it sends it again.
        activity_id: The activity, as the app lists it.
        effort: The effort tapped.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    tap_id: uuid.UUID
    activity_id: str = Field(min_length=1)
    effort: int = Field(ge=MIN_EFFORT, le=MAX_EFFORT)


class ListedFact(BaseModel):
    """A fact as the list of recorded facts gave it.

    Attributes:
        index: Its place in the journal, as listed.
        fact: The fact, as listed.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    index: NonNegativeInt
    fact: Fact


class FactRemoval(BaseModel):
    """The facts the athlete removes, all or none, each as it was listed.

    Attributes:
        facts: The facts, with their place in the journal.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    facts: list[ListedFact] = Field(min_length=1)


class RemovedFactsAnswer(BaseModel):
    """The facts removed. They are kept apart on the server, never lost.

    Attributes:
        facts: The facts removed, in the order they were recorded.
    """

    model_config = ConfigDict(frozen=True)

    facts: list[Fact]


ACTIVITY_ERRORS = _problems(
    (HTTPStatus.NOT_FOUND, "No recorded activity, listed or removed, has this identifier"),
    BUSY,
    FAILED,
)
"""Error answers of removing an activity, or bringing it back."""

RESTORE_ERRORS = _problems(
    (
        HTTPStatus.CONFLICT,
        "The week has no earlier version, the version named is no longer the plan,"
        " or no day is left to plan",
    ),
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The body names no version to replace"),
    BUSY,
    FAILED,
)
"""Error answers of restoring the previous version of a week."""


def write_routes() -> APIRouter:
    """Build the quick write routes.

    Returns:
        A router holding them, without the version prefix.
    """
    router = APIRouter()
    router.add_api_route(
        "/memory/proposals/{proposal_id}/accept",
        accept_memory_proposal,
        methods=["POST"],
        response_model=MemoryProposal,
        responses=ACCEPT_ERRORS,
    )
    router.add_api_route(
        "/memory/proposals/{proposal_id}/reject",
        reject_memory_proposal,
        methods=["POST"],
        response_model=MemoryProposal,
        responses=REJECT_ERRORS,
    )
    router.add_api_route(
        "/activities/{activity_id}/removal",
        remove_recorded_activity,
        methods=["POST"],
        response_model=RemovedActivity,
        responses=ACTIVITY_ERRORS,
    )
    router.add_api_route(
        "/activities/{activity_id}/restore",
        restore_recorded_activity,
        methods=["POST"],
        response_model=RestoredActivity,
        responses=ACTIVITY_ERRORS,
    )
    router.add_api_route(
        "/weeks/{week}/restore",
        restore_week,
        methods=["POST"],
        response_model=RestoredWeek,
        responses=RESTORE_ERRORS,
    )
    router.add_api_route(
        "/efforts",
        rate_tapped_effort,
        methods=["POST"],
        response_model=RatedEffort,
        responses=EFFORT_ERRORS,
    )
    router.add_api_route(
        "/facts/removals",
        remove_recorded_facts,
        methods=["POST"],
        response_model=RemovedFactsAnswer,
        responses=REMOVAL_ERRORS,
    )
    return router


def accept_memory_proposal(proposal_id: uuid.UUID, request: Request) -> MemoryProposal:
    """Remember a proposed change: it is applied to the memory as it is now.

    When the current week's plan breaks a rule after it, the week is planned again.

    Args:
        proposal_id: The proposal's identifier, as listed by the memory.
        request: The request, for the application's jobs.

    Returns:
        The proposal accepted, now or by an earlier request.
    """
    return replan_after(
        partial(accept_proposal_by_id, str(proposal_id), dt.datetime.now().astimezone()),
        partial(start_follow_up_replan, runner_of(request)),
        Watched.DEPARTURES_AND_RULES,
    )


def reject_memory_proposal(proposal_id: uuid.UUID) -> MemoryProposal:
    """Decline a proposed change: the memory stays as it is.

    Args:
        proposal_id: The proposal's identifier, as listed by the memory.

    Returns:
        The proposal rejected, now or by an earlier request.
    """
    return reject_proposal_by_id(str(proposal_id), dt.datetime.now().astimezone())


def remove_recorded_facts(removal: FactRemoval) -> RemovedFactsAnswer:
    """Remove facts recorded by mistake, all or none, each as it was listed.

    Args:
        removal: The facts, with their place in the journal.

    Returns:
        The facts removed.
    """
    listed = {item.index: item.fact for item in removal.facts}
    return RemovedFactsAnswer(facts=remove_listed_facts(listed).facts)


def rate_tapped_effort(tap: EffortTap, request: Request) -> RatedEffort:
    """Record the effort the athlete tapped on a recorded activity, without a model.

    When the effort departs from the plan, the week is planned again.

    Args:
        tap: The tap.
        request: The request, for the application's jobs.

    Returns:
        The reported session recorded, or the one the same tap recorded before.
    """
    return replan_after(
        partial(rate_effort, tap.tap_id, tap.activity_id, tap.effort),
        partial(start_follow_up_replan, runner_of(request)),
        Watched.DEPARTURES,
    )


class Restore(BaseModel):
    """A restore of the previous version of a week.

    Attributes:
        replaces: The version the athlete sees as the plan, which the restore replaces.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    replaces: PositiveInt


def restore_week(week: Week, restore: Restore) -> RestoredWeek:
    """Bring the previous version of a week back, with the athlete as author.

    Args:
        week: Which week.
        restore: The version it replaces.

    Returns:
        The version stored, or the rules it breaks now, when nothing was stored.
    """
    return restore_previous_version(week, restore.replaces)


def remove_recorded_activity(activity_id: str) -> RemovedActivity:
    """Remove a recorded activity with the efforts given to it, until it is brought back.

    Args:
        activity_id: The activity, as the activities list gives it.

    Returns:
        The activity and what left with it; sent twice, the second removes nothing.
    """
    return remove_activity(activity_id)


def restore_recorded_activity(activity_id: str) -> RestoredActivity:
    """Bring a removed activity back, with the efforts removed with it.

    Args:
        activity_id: The activity.

    Returns:
        The activity and what came back; sent twice, the second brings nothing.
    """
    return restore_activity(activity_id)
