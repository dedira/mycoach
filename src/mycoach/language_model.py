"""The language model boundary: what the application asks of any model provider.

Nothing here depends on a provider. Adapters in `mycoach.providers` implement
`LanguageModel`, and the rest of the application only sees these types.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, ConfigDict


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
    input_tokens: int
    output_tokens: int
    called_at: datetime

    @property
    def total_tokens(self) -> int:
        """Input and output tokens together."""
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True)
class StructuredReply[T: BaseModel]:
    """A model answer validated into a typed record, with what it cost.

    Attributes:
        value: The validated answer.
        usages: One entry per model call made to get it, repair attempts included.
    """

    value: T
    usages: tuple[TokenUsage, ...]


class LanguageModel(Protocol):
    """A language model that answers with a record of a given type."""

    def complete_structured[T: BaseModel](
        self, role: ModelRole, messages: Sequence[ChatMessage], output_type: type[T]
    ) -> StructuredReply[T]:
        """Ask the model for an answer matching `output_type`.

        Args:
            role: Logical model name of the task.
            messages: Conversation to send, system message first.
            output_type: Pydantic model the answer must validate into.

        Returns:
            The validated answer and the tokens it cost.

        Raises:
            LanguageModelError: The call failed or the answer never matched the type.
        """
        ...
