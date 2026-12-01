"""A reasoning model that answers scripted texts, for unit tests of planning."""

import datetime as dt
from collections.abc import Sequence

from pydantic import BaseModel

from mycoach.language_model import ChatMessage, ModelAnswer, ModelRole, TokenUsage

TOKENS = 10
"""Tokens billed by the scripted model per call."""


class ScriptedModel:
    """Answers the given texts in order and keeps every conversation it received."""

    def __init__(self, contents: Sequence[str]) -> None:
        """Set the answers.

        Args:
            contents: Text of each answer, in order.
        """
        self._contents = list(contents)
        self.received: list[list[ChatMessage]] = []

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
        """
        assert role is ModelRole.REASONING
        self.received.append(list(messages))
        return ModelAnswer(
            content=self._contents.pop(0),
            usage=TokenUsage(
                model_role=role,
                model_id="scripted",
                input_tokens=TOKENS,
                output_tokens=TOKENS,
                called_at=dt.datetime(2030, 1, 6, 18, tzinfo=dt.UTC),
            ),
            is_truncated=False,
        )
