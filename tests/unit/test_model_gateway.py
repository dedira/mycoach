"""Unit tests for the model gateway: privacy, budget, usage logging and validation."""

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import BaseModel

from mycoach.errors import (
    LanguageModelBudgetError,
    LanguageModelError,
    LanguageModelRateLimitError,
    PersonalDataLeakError,
)
from mycoach.language_model import ChatMessage, MessageRole, ModelAnswer, ModelRole, TokenUsage
from mycoach.model_gateway import ModelGateway
from mycoach.privacy import REDACTION_MARK, PersonalIdentifiers
from mycoach.usage_log import LocalUsageLog
from mycoach.write_lock import WriteLock
from tests.fixtures import SyntheticAnnouncement, load_mistral_response

NOW = datetime(2030, 2, 10, 8, tzinfo=UTC)
"""Fixed current time."""

IDENTIFIERS = PersonalIdentifiers(identifiers=("Camille",))
"""Invented identifier."""

RECORDED_CONTENT: str = load_mistral_response("structured_answer")["choices"][0]["message"][
    "content"
]
"""Valid answer recorded from a real call."""

INVALID_CONTENT = '{"sport": "mtb"}'
"""Answer missing required fields."""

INPUT_TOKENS = 40
OUTPUT_TOKENS = 10
"""Tokens billed by the fake model for each call."""

MESSAGES = (
    ChatMessage(role=MessageRole.SYSTEM, content="Extract the session."),
    ChatMessage(role=MessageRole.USER, content="Camille part en VTT demain."),
)
"""Conversation sent in most tests."""


class Cut:
    """A scripted answer stopped by the output token cap."""

    def __init__(self, content: str) -> None:
        """Keep the truncated text.

        Args:
            content: Text returned before the cap.
        """
        self.content = content


class FakeModel:
    """Returns scripted answers in order and records what it receives."""

    def __init__(self, *answers: str | None | Cut | Exception) -> None:
        """Script the answers.

        Args:
            answers: Content to return, or an exception to raise, call after call.
        """
        self._answers = list(answers)
        self.calls: list[list[ChatMessage]] = []

    def complete_json(
        self, role: ModelRole, messages: Sequence[ChatMessage], output_type: type[BaseModel]
    ) -> ModelAnswer:
        """Return the next scripted answer.

        Args:
            role: Logical model name.
            messages: Messages sent.
            output_type: Expected answer type.

        Returns:
            The answer, billed with fixed tokens.

        Raises:
            Exception: The scripted exception.
        """
        self.calls.append(list(messages))
        answer = self._answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        usage = TokenUsage(
            model_role=role,
            model_id="fake",
            input_tokens=INPUT_TOKENS,
            output_tokens=OUTPUT_TOKENS,
            called_at=NOW,
        )
        if isinstance(answer, Cut):
            return ModelAnswer(content=answer.content, usage=usage, is_truncated=True)
        return ModelAnswer(content=answer, usage=usage, is_truncated=False)


def _log(tmp_path: Path) -> LocalUsageLog:
    """Return the usage log of a test.

    Args:
        tmp_path: Temporary directory.

    Returns:
        The log.
    """
    return LocalUsageLog(tmp_path / "model_usage.jsonl", WriteLock(tmp_path))


def _gateway(tmp_path: Path, model: FakeModel, budget: int = 1_000) -> ModelGateway:
    """Build a gateway around a fake model.

    Args:
        tmp_path: Temporary directory for the usage log.
        model: Fake model.
        budget: Monthly token budget.

    Returns:
        The gateway.
    """
    return ModelGateway(
        model, IDENTIFIERS, _log(tmp_path), monthly_token_budget=budget, clock=lambda: NOW
    )


def _ask(
    gateway: ModelGateway, messages: Sequence[ChatMessage] = MESSAGES
) -> SyntheticAnnouncement:
    """Ask the gateway for a synthetic announcement.

    Args:
        gateway: Gateway under test.
        messages: Conversation.

    Returns:
        The validated answer.
    """
    return gateway.complete_structured(ModelRole.EXTRACTION, messages, SyntheticAnnouncement).value


def test_athlete_messages_are_redacted_before_sending(tmp_path: Path) -> None:
    """The athlete's own words lose their identifiers, and the answer is validated."""
    model = FakeModel(RECORDED_CONTENT)

    answer = _ask(_gateway(tmp_path, model))

    assert answer == SyntheticAnnouncement.model_validate_json(RECORDED_CONTENT)
    assert model.calls[0][1].content == f"{REDACTION_MARK} part en VTT demain."


def test_a_code_built_message_with_an_identifier_is_never_sent(tmp_path: Path) -> None:
    """Code-built messages are not rewritten silently: a leak there is a bug."""
    model = FakeModel(RECORDED_CONTENT)
    messages = [ChatMessage(role=MessageRole.SYSTEM, content="The athlete is Camille.")]

    with pytest.raises(PersonalDataLeakError):
        _ask(_gateway(tmp_path, model), messages)
    assert model.calls == []


def test_one_repair_attempt_names_fields_without_quoting_the_answer(tmp_path: Path) -> None:
    """The repair turn lists failing fields, and both calls are billed and logged."""
    model = FakeModel(INVALID_CONTENT, RECORDED_CONTENT)

    reply = _gateway(tmp_path, model).complete_structured(
        ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement
    )

    repair = model.calls[1][-1]
    assert len(reply.usages) == 2
    assert repair.role is MessageRole.USER
    assert "days_from_today" in repair.content
    assert "rules:" in repair.content
    assert "mtb" not in repair.content
    assert _log(tmp_path).tokens_in_month(NOW) == 2 * (INPUT_TOKENS + OUTPUT_TOKENS)


@pytest.mark.parametrize("answers", [(INVALID_CONTENT, INVALID_CONTENT), (None, None)])
def test_two_unusable_answers_fail_but_stay_billed(
    tmp_path: Path, answers: tuple[str | None, str | None]
) -> None:
    """Tokens spent on failed attempts still count towards the budget."""
    with pytest.raises(LanguageModelError, match="SyntheticAnnouncement") as raised:
        _ask(_gateway(tmp_path, FakeModel(*answers)))

    assert "mtb" not in str(raised.value)
    assert _log(tmp_path).tokens_in_month(NOW) == 2 * (INPUT_TOKENS + OUTPUT_TOKENS)


def test_a_failed_repair_call_keeps_the_first_call_billed(tmp_path: Path) -> None:
    """A provider error on the repair call does not lose the tokens already spent."""
    model = FakeModel(INVALID_CONTENT, LanguageModelRateLimitError("too many calls"))

    with pytest.raises(LanguageModelRateLimitError):
        _ask(_gateway(tmp_path, model))

    assert _log(tmp_path).tokens_in_month(NOW) == INPUT_TOKENS + OUTPUT_TOKENS


def test_no_call_once_the_budget_is_spent(tmp_path: Path) -> None:
    """The budget is checked before each call, from the logged usage."""
    model = FakeModel(RECORDED_CONTENT, RECORDED_CONTENT)
    gateway = _gateway(tmp_path, model, budget=INPUT_TOKENS + OUTPUT_TOKENS)
    _ask(gateway)

    with pytest.raises(LanguageModelBudgetError):
        _ask(gateway)
    assert len(model.calls) == 1


def test_the_budget_stops_a_repair_attempt(tmp_path: Path) -> None:
    """A repair attempt is a call like any other."""
    model = FakeModel(INVALID_CONTENT, RECORDED_CONTENT)

    with pytest.raises(LanguageModelBudgetError):
        _ask(_gateway(tmp_path, model, budget=INPUT_TOKENS + OUTPUT_TOKENS))
    assert len(model.calls) == 1


def test_a_truncated_answer_fails_without_repair(tmp_path: Path) -> None:
    """Repairing an answer cut at the cap would most likely be cut again."""
    model = FakeModel(Cut('{"sport": "mt'), RECORDED_CONTENT)

    with pytest.raises(LanguageModelError, match="output token cap"):
        _ask(_gateway(tmp_path, model))
    assert len(model.calls) == 1
    assert _log(tmp_path).tokens_in_month(NOW) == INPUT_TOKENS + OUTPUT_TOKENS


def test_a_model_answer_replayed_for_repair_is_redacted(tmp_path: Path) -> None:
    """A model word that is also an identifier is redacted, not a false leak."""
    model = FakeModel('{"sport": "Camille"}', RECORDED_CONTENT)

    _ask(_gateway(tmp_path, model))

    assert model.calls[1][-2].content == f'{{"sport": "{REDACTION_MARK}"}}'
