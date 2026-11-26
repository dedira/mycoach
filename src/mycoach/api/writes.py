"""Routes that change what the coach remembers or recorded, at the athlete's request.

Each is quick: no model call, one write under the write lock. The slow operations,
which call a model or the activity platform, are jobs and live elsewhere.
"""

import datetime as dt
from http import HTTPStatus
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from mycoach.api.errors import Problem
from mycoach.application.facts import remove_facts
from mycoach.application.memory import MemoryProposal, accept_proposal, reject_proposal
from mycoach.facts import Fact


def _problems(*answers: tuple[HTTPStatus, str]) -> dict[int | str, dict[str, Any]]:
    """Describe error answers for the OpenAPI document.

    Args:
        answers: Each status and what it means.

    Returns:
        The answers, each with a `Problem` body.
    """
    return {status.value: {"model": Problem, "description": text} for status, text in answers}


BUSY = (HTTPStatus.SERVICE_UNAVAILABLE, "Another write held the lock too long: try again")
"""Answer of any write when the write lock stays taken."""

FAILED = (HTTPStatus.INTERNAL_SERVER_ERROR, "The server cannot read or write its files, or failed")
"""Answer of any write when the server cannot do it."""

DECISION_ERRORS = _problems(
    (HTTPStatus.NOT_FOUND, "No pending proposal has this identifier"),
    (HTTPStatus.CONFLICT, "The proposal no longer fits the memory, or the memory changed"),
    BUSY,
    FAILED,
)
"""Error answers of accepting or rejecting a proposal."""

REMOVAL_ERRORS = _problems(
    (HTTPStatus.NOT_FOUND, "A reference names no single recorded fact or message"),
    (HTTPStatus.CONFLICT, "The recorded facts changed since they were listed: list them again"),
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The body names no reference"),
    BUSY,
    FAILED,
)
"""Error answers of removing facts."""


class FactRemoval(BaseModel):
    """The facts the athlete removes, all or none.

    Attributes:
        references: References as listed, such as `812bd20b/2` for one fact or
            `812bd20b` for every fact of a message.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    references: list[str] = Field(min_length=1)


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
        responses=DECISION_ERRORS,
    )
    router.add_api_route(
        "/memory/proposals/{proposal_id}/reject",
        reject_memory_proposal,
        methods=["POST"],
        response_model=MemoryProposal,
        responses=DECISION_ERRORS,
    )
    router.add_api_route(
        "/facts/removals",
        remove_recorded_facts,
        methods=["POST"],
        response_model=RemovedFactsAnswer,
        responses=REMOVAL_ERRORS,
    )
    return router


def accept_memory_proposal(proposal_id: str) -> MemoryProposal:
    """Remember a proposed change: it is applied to the memory as it is now.

    Args:
        proposal_id: The proposal's identifier, as listed by the memory.

    Returns:
        The proposal accepted.
    """
    return accept_proposal(proposal_id, dt.datetime.now().astimezone())


def reject_memory_proposal(proposal_id: str) -> MemoryProposal:
    """Decline a proposed change: the memory stays as it is.

    Args:
        proposal_id: The proposal's identifier, as listed by the memory.

    Returns:
        The proposal rejected.
    """
    return reject_proposal(proposal_id, dt.datetime.now().astimezone())


def remove_recorded_facts(removal: FactRemoval) -> RemovedFactsAnswer:
    """Remove facts recorded by mistake, all or none.

    Args:
        removal: The references of the facts.

    Returns:
        The facts removed.
    """
    return RemovedFactsAnswer(facts=remove_facts(removal.references).facts)
