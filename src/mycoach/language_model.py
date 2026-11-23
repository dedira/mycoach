"""The language model boundary: what the application asks of any model provider.

Nothing here depends on a provider. Adapters in `mycoach.providers` implement
`LanguageModel` with one raw call. Validation, repair, privacy and budget live in
`mycoach.model_gateway`, so every provider gets them for free.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol

from pydantic import AwareDatetime, BaseModel, ConfigDict, NonNegativeInt


class ModelRole(StrEnum):
    """Logical model name of a task. Configuration maps each one to a pinned model version."""

    EXTRACTION = "extraction"
    WRITING = "writing"
    REASONING = "reasoning"
    CONVERSATION = "conversation"


class MessageRole(StrEnum):
    """Author of a message in a model conversation."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class ChatMessage(BaseModel):
    """One message sent to a language model."""

    model_config = ConfigDict(frozen=True)

    role: MessageRole
    content: str


class TokenUsage(BaseModel):
    """Tokens billed for one model call."""

    model_config = ConfigDict(frozen=True)

    model_role: ModelRole
    model_id: str
    input_tokens: NonNegativeInt
    output_tokens: NonNegativeInt
    called_at: AwareDatetime

    @property
    def total_tokens(self) -> int:
        """Input and output tokens together."""
        return self.input_tokens + self.output_tokens

    def is_in_month_of(self, moment: datetime) -> bool:
        """Tell whether the call happened in the same UTC calendar month as a moment.

        Args:
            moment: Any time-zone aware moment of the month.

        Returns:
            True when both fall in the same UTC month.
        """
        called = self.called_at.astimezone(UTC)
        reference = moment.astimezone(UTC)
        return (called.year, called.month) == (reference.year, reference.month)


@dataclass(frozen=True)
class ModelAnswer:
    """The raw result of one model call.

    Attributes:
        content: Text of the answer, None when the model returned none.
        usage: Tokens billed for the call, whatever the content.
        is_truncated: True when the answer was cut at the output token cap.
    """

    content: str | None
    usage: TokenUsage
    is_truncated: bool


@dataclass(frozen=True)
class StructuredReply[T: BaseModel]:
    """A model answer validated into a typed record, with what it cost.

    Attributes:
        value: The validated answer.
        usages: One entry per model call made to get it, repair attempts included. The
            gateway has already logged them: recording them again would count them twice.
    """

    value: T
    usages: tuple[TokenUsage, ...]


class LanguageModel(Protocol):
    """A provider that sends one request constrained by the JSON schema of a type."""

    def complete_json(
        self, role: ModelRole, messages: Sequence[ChatMessage], output_type: type[BaseModel]
    ) -> ModelAnswer:
        """Send one request whose answer must follow the JSON schema of `output_type`.

        Args:
            role: Logical model name of the task.
            messages: Conversation to send, system message first.
            output_type: Pydantic model whose schema constrains the answer.

        Returns:
            The raw answer and its billed tokens.

        Raises:
            LanguageModelError: The call failed, so nothing was billed.
        """
        ...


class UsageLog(Protocol):
    """Where the tokens spent on models are recorded and summed."""

    def record(self, usages: Iterable[TokenUsage]) -> None:
        """Append usage entries.

        Args:
            usages: Entries to append, in call order.
        """
        ...

    def tokens_in_month(self, moment: datetime) -> int:
        """Sum the tokens spent in the UTC calendar month of a moment.

        Args:
            moment: Any time-zone aware moment of the month to sum.

        Returns:
            Input and output tokens of that month.
        """
        ...
