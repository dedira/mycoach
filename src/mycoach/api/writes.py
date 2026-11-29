"""Routes that change what the coach remembers or recorded, at the athlete's request.

Each is quick: no model call, one write under the write lock. Each is safe to send
twice, as a double tap or a retry after a lost answer does: deciding a proposal again
the same way changes nothing, removing facts checks they are still where they were
listed, and an effort tapped twice under one identifier is recorded once. The slow
operations, which call a model or the activity platform, are jobs and live elsewhere.
"""

import datetime as dt
import uuid
from http import HTTPStatus
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt

from mycoach.api.errors import Problem
from mycoach.application.efforts import RatedEffort, rate_effort
from mycoach.application.facts import remove_listed_facts
from mycoach.application.memory import (
    MemoryProposal,
    accept_proposal_by_id,
    reject_proposal_by_id,
)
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
        "No activity waiting for an effort that a rating can reach has this identifier",
    ),
    (HTTPStatus.CONFLICT, "The tap identifier already recorded another effort"),
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The body holds no tap identifier, activity or effort"),
    BUSY,
    FAILED,
)
"""Error answers of rating an effort."""


class EffortTap(BaseModel):
    """An effort the athlete tapped on an activity of the debrief.

    Attributes:
        tap_id: Identifier the client draws for the tap, the same when it sends it again.
        activity_id: The activity, as the debrief lists it.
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


def accept_memory_proposal(proposal_id: uuid.UUID) -> MemoryProposal:
    """Remember a proposed change: it is applied to the memory as it is now.

    Args:
        proposal_id: The proposal's identifier, as listed by the memory.

    Returns:
        The proposal accepted, now or by an earlier request.
    """
    return accept_proposal_by_id(str(proposal_id), dt.datetime.now().astimezone())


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


def rate_tapped_effort(tap: EffortTap) -> RatedEffort:
    """Record the effort the athlete tapped on an activity of the debrief, without a model.

    Args:
        tap: The tap.

    Returns:
        The reported session recorded, or the one the same tap recorded before.
    """
    return rate_effort(tap.tap_id, tap.activity_id, tap.effort)
