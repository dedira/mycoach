"""The single way the application calls a language model.

Whatever the provider, every call goes through the same checks: personal identifiers
are removed and verified absent, the monthly token budget is enforced, and the tokens
spent are logged.
"""

from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from pydantic import BaseModel

from mycoach.errors import LanguageModelBudgetError
from mycoach.language_model import (
    ChatMessage,
    LanguageModel,
    MessageRole,
    ModelRole,
    StructuredReply,
)
from mycoach.privacy import PersonalIdentifiers
from mycoach.usage_log import LocalUsageLog

MONTHLY_TOKEN_BUDGET = 3_000_000
"""Tokens allowed per calendar month, input and output together.

About twice the three-times volume scenario of the model decision record. At the
small model's list price it stays well under the 10 EUR monthly budget.
"""


def _now() -> datetime:
    """Return the current time in UTC.

    Returns:
        The current time.
    """
    return datetime.now(UTC)


class ModelGateway:
    """Wraps a language model with privacy, budget and usage logging."""

    def __init__(
        self,
        model: LanguageModel,
        identifiers: PersonalIdentifiers,
        usage_log: LocalUsageLog,
        monthly_token_budget: int = MONTHLY_TOKEN_BUDGET,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        """Wire the gateway.

        Args:
            model: Provider adapter that performs the calls.
            identifiers: Personal identifiers to keep out of every payload.
            usage_log: Where token usage is recorded.
            monthly_token_budget: Tokens allowed per calendar month.
            clock: Source of the current time.
        """
        self._model = model
        self._identifiers = identifiers
        self._usage_log = usage_log
        self._monthly_token_budget = monthly_token_budget
        self._clock = clock

    def complete_structured[T: BaseModel](
        self, role: ModelRole, messages: Sequence[ChatMessage], output_type: type[T]
    ) -> StructuredReply[T]:
        """Ask the model for a typed answer, within the privacy and budget rules.

        The athlete's messages are redacted. Every message is then checked, so that a
        system prompt carrying an identifier fails instead of leaking it.

        Args:
            role: Logical model name of the task.
            messages: Conversation to send, system message first.
            output_type: Pydantic model the answer must validate into.

        Returns:
            The validated answer and the tokens it cost.

        Raises:
            LanguageModelBudgetError: The monthly token budget is already spent.
            PersonalDataLeakError: A message still contains an identifier after redaction.
        """
        spent = self._usage_log.tokens_in_month(self._clock())
        if spent >= self._monthly_token_budget:
            raise LanguageModelBudgetError(
                f"Monthly token budget spent: {spent} of {self._monthly_token_budget} tokens"
            )
        outgoing = [self._protect(message) for message in messages]
        reply = self._model.complete_structured(role, outgoing, output_type)
        self._usage_log.record(reply.usages)
        return reply

    def _protect(self, message: ChatMessage) -> ChatMessage:
        """Redact an athlete message, then check that no identifier is left.

        Args:
            message: Message about to be sent.

        Returns:
            The message to send.
        """
        is_from_athlete = message.role is MessageRole.USER
        content = self._identifiers.redact(message.content) if is_from_athlete else message.content
        self._identifiers.ensure_absent(content)
        return ChatMessage(role=message.role, content=content)
