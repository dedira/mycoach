"""Mistral adapter for the language model boundary, through the official Python SDK.

Calls go to the EU endpoint and to the stateless chat completions API only, the scope
covered by Mistral's zero data retention. The SDK does not retry by default, so a call
is billed at most once.
"""

from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from http import HTTPStatus
from types import MappingProxyType

import httpx2
from mistralai.client import Mistral
from mistralai.client.errors import MistralError, NoResponseError, ResponseValidationError
from mistralai.client.models import ChatCompletionResponse, ReasoningEffort, TextChunk
from mistralai.client.types import UNSET
from mistralai.extra.utils.response_format import response_format_from_pydantic_model
from pydantic import BaseModel

from mycoach.errors import (
    LanguageModelAuthError,
    LanguageModelError,
    LanguageModelRateLimitError,
    LanguageModelUnavailableError,
)
from mycoach.language_model import ChatMessage, ModelAnswer, ModelRole, TokenUsage

SERVER = "eu"
"""SDK name of the endpoint hosted in the European Economic Area."""

SMALL_MODEL = "mistral-small-2603"
"""Mistral Small 4, pinned version of March 2026."""

LARGE_MODEL = "mistral-large-4-0"
"""Mistral Large 4, pinned version 4.0."""

MODEL_IDS: Mapping[ModelRole, str] = MappingProxyType(
    {
        ModelRole.EXTRACTION: SMALL_MODEL,
        ModelRole.WRITING: SMALL_MODEL,
        ModelRole.REASONING: LARGE_MODEL,
        ModelRole.CONVERSATION: SMALL_MODEL,
    }
)
"""Pinned model version for each logical model name."""

MAX_OUTPUT_TOKENS: Mapping[ModelRole, int] = MappingProxyType(
    {
        ModelRole.EXTRACTION: 1_000,
        ModelRole.WRITING: 2_000,
        ModelRole.REASONING: 32_000,
        ModelRole.CONVERSATION: 2_000,
    }
)
"""Output cap per call, so one runaway answer cannot spend far past the monthly budget.

Several times the expected size of each answer: a short record, a short text, a
structured weekly plan, a chat turn. The reasoning model's thinking counts in its cap."""

REASONING_EFFORT: Mapping[ModelRole, ReasoningEffort] = MappingProxyType(
    {ModelRole.REASONING: "medium"}
)
"""How much the model thinks before answering, for the tasks that think. Medium keeps a
weekly plan within its token cap; the other tasks send no setting."""

REPEATABLE_ROLES = frozenset({ModelRole.EXTRACTION})
"""Tasks whose answer must not vary from one call to the next: they run at temperature 0.
Other tasks keep the provider's default temperature."""

REPEATABLE_TEMPERATURE = 0.0
"""Temperature of the repeatable tasks: always the most likely answer."""

CUT_AT_CAP = "length"
"""Finish reason of an answer stopped by the output token cap."""

REQUEST_TIMEOUT_MS: Mapping[ModelRole, int] = MappingProxyType(
    {
        ModelRole.EXTRACTION: 60_000,
        ModelRole.WRITING: 60_000,
        ModelRole.REASONING: 300_000,
        ModelRole.CONVERSATION: 60_000,
    }
)
"""Upper bound for one call, per task. A structured weekly plan from the large model
takes more than a minute; short answers take seconds."""


def _now() -> datetime:
    """Return the current time in UTC.

    Returns:
        The current time.
    """
    return datetime.now(UTC)


class MistralLanguageModel:
    """Sends schema-constrained requests to Mistral models."""

    def __init__(
        self,
        api_key: str,
        model_ids: Mapping[ModelRole, str] = MODEL_IDS,
        http_client: httpx2.Client | None = None,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        """Create the SDK client.

        Args:
            api_key: Mistral API key created in the console in pay-as-you-go mode.
            model_ids: Pinned model version for each logical model name.
            http_client: HTTP client to use, for tests. The SDK builds one when omitted.
            clock: Source of the current time.
        """
        self._sdk = Mistral(api_key=api_key, server=SERVER, client=http_client)
        self._model_ids = model_ids
        self._clock = clock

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
            LanguageModelAuthError: The key was rejected.
            LanguageModelRateLimitError: Too many requests.
            LanguageModelUnavailableError: Mistral could not be reached or failed on its side.
            LanguageModelError: Any other failure, or a response without token usage.
        """
        model_id = self._model_ids[role]
        response = self._call(model_id, role, messages, output_type)
        is_truncated = bool(response.choices) and response.choices[0].finish_reason == CUT_AT_CAP
        return ModelAnswer(
            content=self._content(response),
            usage=self._usage(role, model_id, response),
            is_truncated=is_truncated,
        )

    def _call(
        self,
        model_id: str,
        role: ModelRole,
        messages: Sequence[ChatMessage],
        output_type: type[BaseModel],
    ) -> ChatCompletionResponse:
        """Send one chat completion request with a strict JSON schema.

        Args:
            model_id: Pinned model version.
            role: Logical model name, which sets the output cap.
            messages: Conversation to send.
            output_type: Pydantic model whose schema constrains the answer.

        Returns:
            The raw response.

        Raises:
            LanguageModelAuthError: The key was rejected.
            LanguageModelRateLimitError: Too many requests.
            LanguageModelUnavailableError: Mistral could not be reached or failed on its side.
            LanguageModelError: Any other failure.
        """
        try:
            return self._sdk.chat.complete(
                model=model_id,
                messages=[message.model_dump(mode="json") for message in messages],  # type: ignore[arg-type]
                response_format=response_format_from_pydantic_model(output_type),
                max_tokens=MAX_OUTPUT_TOKENS[role],
                temperature=REPEATABLE_TEMPERATURE if role in REPEATABLE_ROLES else UNSET,
                reasoning_effort=REASONING_EFFORT.get(role, UNSET),
                timeout_ms=REQUEST_TIMEOUT_MS[role],
            )
        except ResponseValidationError as error:
            raise LanguageModelError(
                "Mistral answered with a body the SDK could not read; it may still be billed"
            ) from error
        except MistralError as error:
            if error.status_code == HTTPStatus.UNAUTHORIZED:
                raise LanguageModelAuthError("Mistral rejected the API key") from error
            if error.status_code == HTTPStatus.TOO_MANY_REQUESTS:
                raise LanguageModelRateLimitError("Mistral rate limit reached") from error
            if error.status_code >= HTTPStatus.INTERNAL_SERVER_ERROR:
                raise LanguageModelUnavailableError(
                    f"Mistral failed on its side with status {error.status_code}"
                ) from error
            raise LanguageModelError(
                f"Mistral call failed with status {error.status_code}"
            ) from error
        except (httpx2.HTTPError, NoResponseError) as error:
            raise LanguageModelUnavailableError("Mistral could not be reached") from error

    @staticmethod
    def _content(response: ChatCompletionResponse) -> str | None:
        """Extract the text of the first choice, leaving out the model's thinking.

        Args:
            response: Raw response.

        Returns:
            The answer text, the text chunks joined when the answer comes in chunks, or
            None when the response carries no text.
        """
        message = response.choices[0].message if response.choices else None
        content = message.content if message else None
        if isinstance(content, str) or content is None:
            return content
        texts = [chunk.text for chunk in content if isinstance(chunk, TextChunk)]
        return "".join(texts) if texts else None

    def _usage(
        self, role: ModelRole, model_id: str, response: ChatCompletionResponse
    ) -> TokenUsage:
        """Read the billed tokens of a response.

        Args:
            role: Logical model name of the task.
            model_id: Pinned model version called.
            response: Raw response.

        Returns:
            The usage entry.

        Raises:
            LanguageModelError: The response does not report its tokens. The SDK would
                otherwise read the missing counts as zero.
        """
        is_reported = {"prompt_tokens", "completion_tokens"} <= response.usage.model_fields_set
        input_tokens = response.usage.prompt_tokens
        output_tokens = response.usage.completion_tokens
        if not is_reported or input_tokens is None or output_tokens is None:
            raise LanguageModelError(f"{model_id} returned no token usage")
        return TokenUsage(
            model_role=role,
            model_id=model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            called_at=self._clock(),
        )
