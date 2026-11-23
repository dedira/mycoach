"""Unit tests for the model gateway: privacy, budget and usage logging."""

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import BaseModel

from mycoach.errors import LanguageModelBudgetError, PersonalDataLeakError
from mycoach.language_model import (
    ChatMessage,
    MessageRole,
    ModelRole,
    StructuredReply,
    TokenUsage,
)
from mycoach.model_gateway import ModelGateway
from mycoach.privacy import REDACTION_MARK, PersonalIdentifiers
from mycoach.usage_log import LocalUsageLog
from tests.fixtures import SyntheticAnnouncement

NOW = datetime(2030, 2, 10, 8, tzinfo=UTC)
"""Fixed current time."""

IDENTIFIERS = PersonalIdentifiers(identifiers=("Camille",))
"""Invented identifier."""

ANSWER = SyntheticAnnouncement(
    sport="mtb", days_from_today=1, duration_minutes=180, with_friends=True
)
"""Answer returned by the fake model."""


class FakeModel:
    """Records what it receives and returns a fixed answer."""

    def __init__(self) -> None:
        """Start with no call."""
        self.received: list[ChatMessage] = []

    def complete_structured[T: BaseModel](
        self, role: ModelRole, messages: Sequence[ChatMessage], output_type: type[T]
    ) -> StructuredReply[T]:
        """Record the messages and answer.

        Args:
            role: Logical model name.
            messages: Messages sent.
            output_type: Expected answer type.

        Returns:
            The fixed answer.
        """
        self.received.extend(messages)
        usage = TokenUsage(
            model_role=role, model_id="fake", input_tokens=40, output_tokens=10, called_at=NOW
        )
        return StructuredReply(
            value=output_type.model_validate(ANSWER.model_dump()), usages=(usage,)
        )


def _gateway(tmp_path: Path, model: FakeModel, budget: int = 1_000) -> ModelGateway:
    """Build a gateway around a fake model.

    Args:
        tmp_path: Temporary directory for the usage log.
        model: Fake model.
        budget: Monthly token budget.

    Returns:
        The gateway.
    """
    log = LocalUsageLog(tmp_path / "model_usage.jsonl")
    return ModelGateway(model, IDENTIFIERS, log, monthly_token_budget=budget, clock=lambda: NOW)


def test_athlete_messages_are_redacted_before_sending(tmp_path: Path) -> None:
    """The athlete's own words lose their identifiers."""
    model = FakeModel()
    messages = [
        ChatMessage(role=MessageRole.SYSTEM, content="Extract the session."),
        ChatMessage(role=MessageRole.USER, content="Camille part en VTT demain."),
    ]

    reply = _gateway(tmp_path, model).complete_structured(
        ModelRole.EXTRACTION, messages, SyntheticAnnouncement
    )

    assert reply.value == ANSWER
    assert model.received[1].content == f"{REDACTION_MARK} part en VTT demain."


def test_a_system_message_with_an_identifier_is_never_sent(tmp_path: Path) -> None:
    """Code-built messages are not rewritten silently: a leak there is a bug."""
    model = FakeModel()
    messages = [ChatMessage(role=MessageRole.SYSTEM, content="The athlete is Camille.")]

    with pytest.raises(PersonalDataLeakError):
        _gateway(tmp_path, model).complete_structured(
            ModelRole.EXTRACTION, messages, SyntheticAnnouncement
        )
    assert model.received == []


def test_usage_is_logged(tmp_path: Path) -> None:
    """Every call adds its tokens to the month."""
    gateway = _gateway(tmp_path, FakeModel())
    messages = [ChatMessage(role=MessageRole.USER, content="VTT demain.")]

    gateway.complete_structured(ModelRole.EXTRACTION, messages, SyntheticAnnouncement)

    assert LocalUsageLog(tmp_path / "model_usage.jsonl").tokens_in_month(NOW) == 50


def test_no_call_once_the_budget_is_spent(tmp_path: Path) -> None:
    """The budget is checked before calling, from the logged usage."""
    model = FakeModel()
    gateway = _gateway(tmp_path, model, budget=50)
    messages = [ChatMessage(role=MessageRole.USER, content="VTT demain.")]
    gateway.complete_structured(ModelRole.EXTRACTION, messages, SyntheticAnnouncement)
    model.received.clear()

    with pytest.raises(LanguageModelBudgetError):
        gateway.complete_structured(ModelRole.EXTRACTION, messages, SyntheticAnnouncement)
    assert model.received == []
