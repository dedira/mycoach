"""The single way the application calls a language model.

Whatever the provider, every call goes through the same steps: personal identifiers are
removed and verified absent, the monthly token budget is checked, the tokens billed are
logged at once, and the answer is validated into a typed record, with one repair attempt.
"""

from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from pydantic import BaseModel, ValidationError

from mycoach.errors import ErrorValues, LanguageModelAnswerError, LanguageModelBudgetError
from mycoach.language_model import (
    ChatMessage,
    LanguageModel,
    MessageRole,
    ModelRole,
    StructuredReply,
    TokenUsage,
    UsageLog,
)
from mycoach.privacy import PersonalIdentifiers

MONTHLY_TOKEN_BUDGET = 3_000_000
"""Tokens allowed per calendar month, input and output together.

About twice the three-times volume scenario of the model decision record. Even if every
token were billed at the large model's output price, it would stay under the 10 EUR
monthly budget."""

MAX_ATTEMPTS = 2
"""One call plus one repair attempt when the answer does not match the expected type."""


def _now() -> datetime:
    """Return the current time in UTC.

    Returns:
        The current time.
    """
    return datetime.now(UTC)


def _repair_request(error: ValidationError) -> str:
    """Ask the model to fix its answer, naming the failing fields and the rules broken.

    Args:
        error: Validation error of the previous answer.

    Returns:
        The repair message: field paths and rule messages. A rule message may repeat a
        value of the model's own answer, never anything the athlete wrote.
    """
    fields = sorted(
        {".".join(str(part) for part in detail["loc"]) or "(root)" for detail in error.errors()}
    )
    rules = sorted({str(detail["msg"]) for detail in error.errors()})
    return (
        f"Your answer did not match the expected JSON schema ({error.error_count()} errors, "
        f"fields: {', '.join(fields)}; rules: {'; '.join(rules)}). Answer again with JSON "
        "that matches it."
    )


class ModelGateway:
    """Wraps a language model with privacy, budget, usage logging and validation."""

    def __init__(
        self,
        model: LanguageModel,
        identifiers: PersonalIdentifiers,
        usage_log: UsageLog,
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
        message built by code that carries an identifier fails instead of leaking it.

        Args:
            role: Logical model name of the task.
            messages: Conversation to send, system message first.
            output_type: Pydantic model the answer must validate into.

        Returns:
            The validated answer and the tokens it cost.

        Raises:
            LanguageModelBudgetError: The monthly token budget is already spent.
            PersonalDataLeakError: A message still contains an identifier after redaction.
            LanguageModelAnswerError: The answer never matched the type. The message never
                quotes the answer.
            LanguageModelError: The call failed.
        """
        conversation = [self._protect(message) for message in messages]
        usages: list[TokenUsage] = []
        problem = "no attempt made"
        for _ in range(MAX_ATTEMPTS):
            self._check_budget()
            answer = self._model.complete_json(role, conversation, output_type)
            self._usage_log.record([answer.usage])
            usages.append(answer.usage)
            if answer.is_truncated:
                problem = "answer cut at the output token cap"
                break
            if answer.content is None:
                problem = "no text answer"
                continue
            try:
                value = output_type.model_validate_json(answer.content)
            except ValidationError as error:
                problem = f"{error.error_count()} validation errors"
                conversation += [
                    self._protect(ChatMessage(role=MessageRole.ASSISTANT, content=answer.content)),
                    self._protect(
                        ChatMessage(role=MessageRole.USER, content=_repair_request(error))
                    ),
                ]
                continue
            return StructuredReply(value=value, usages=tuple(usages))
        raise LanguageModelAnswerError(
            f"The {role} model did not return a valid {output_type.__name__}: {problem}"
        )

    def _check_budget(self) -> None:
        """Refuse to call once the month's tokens reach the budget.

        Raises:
            LanguageModelBudgetError: The monthly token budget is spent.
        """
        spent = self._usage_log.tokens_in_month(self._clock())
        if spent >= self._monthly_token_budget:
            raise LanguageModelBudgetError(
                f"Monthly token budget spent: {spent} of {self._monthly_token_budget} tokens",
                values=ErrorValues(count=spent, limit=self._monthly_token_budget),
            )

    def _protect(self, message: ChatMessage) -> ChatMessage:
        """Redact a conversation turn, then check that no identifier is left.

        Athlete and model turns are redacted: the model may write a word that is also an
        identifier, such as a town name. System messages are only checked, because code
        built them and an identifier there is a bug.

        Args:
            message: Message about to be sent.

        Returns:
            The message to send.
        """
        is_conversation_turn = message.role is not MessageRole.SYSTEM
        content = (
            self._identifiers.redact(message.content) if is_conversation_turn else message.content
        )
        self._identifiers.ensure_absent(content)
        return ChatMessage(role=message.role, content=content)
