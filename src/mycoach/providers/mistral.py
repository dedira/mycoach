"""Mistral adapter for the language model boundary, through the official Python SDK.

Calls go to the EU endpoint and to the stateless chat completions API only, the scope
covered by Mistral's zero data retention.
"""

from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from types import MappingProxyType

import httpx2
from mistralai.client import Mistral
from mistralai.client.errors import MistralError
from mistralai.client.models import ChatCompletionResponse
from mistralai.extra.utils.response_format import response_format_from_pydantic_model
from pydantic import BaseModel, ValidationError

from mycoach.errors import (
    LanguageModelAuthError,
    LanguageModelError,
    LanguageModelRateLimitError,
)
from mycoach.language_model import (
    ChatMessage,
    MessageRole,
    ModelRole,
    StructuredReply,
    TokenUsage,
)

SERVER = "eu"
"""SDK name of the endpoint hosted in the European Economic Area."""

SMALL_MODEL = "mistral-small-2603"
"""Mistral Small 4, pinned version of March 2026."""

LARGE_MODEL = "mistral-large-4"
"""Mistral Large 4, as named on its model card. Not yet served to the project's key."""

MODEL_IDS: Mapping[ModelRole, str] = MappingProxyType(
    {
        ModelRole.EXTRACTION: SMALL_MODEL,
        ModelRole.WRITING: SMALL_MODEL,
        ModelRole.REASONING: LARGE_MODEL,
        ModelRole.CONVERSATION: SMALL_MODEL,
    }
)
"""Pinned model version for each logical model name."""

MAX_ATTEMPTS = 2
"""One call plus one repair attempt when the answer does not match the expected type."""

REQUEST_TIMEOUT_MS = 60_000
"""Upper bound for one call. Long reasoning answers can take tens of seconds."""

HTTP_UNAUTHORIZED = 401
HTTP_TOO_MANY_REQUESTS = 429


def _now() -> datetime:
    """Return the current time in UTC.

    Returns:
        The current time.
    """
    return datetime.now(UTC)


class MistralLanguageModel:
    """Answers typed requests with Mistral models."""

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
        self._sdk = Mistral(
            api_key=api_key, server=SERVER, client=http_client, timeout_ms=REQUEST_TIMEOUT_MS
        )
        self._model_ids = model_ids
        self._clock = clock

    def complete_structured[T: BaseModel](
        self, role: ModelRole, messages: Sequence[ChatMessage], output_type: type[T]
    ) -> StructuredReply[T]:
        """Ask for an answer matching `output_type`, with one repair attempt.

        Args:
            role: Logical model name of the task.
            messages: Conversation to send, system message first.
            output_type: Pydantic model the answer must validate into.

        Returns:
            The validated answer and the tokens of every call made.

        Raises:
            LanguageModelError: The call failed or the answer never matched the type.
        """
        model_id = self._model_ids[role]
        conversation = [message.model_dump(mode="json") for message in messages]
        usages: list[TokenUsage] = []
        last_error = ""
        for _ in range(MAX_ATTEMPTS):
            response = self._call(model_id, conversation, output_type)
            usages.append(self._usage(role, model_id, response))
            content = self._content(response)
            try:
                value = output_type.model_validate_json(content)
            except ValidationError as error:
                last_error = str(error)
                conversation += [
                    {"role": MessageRole.ASSISTANT.value, "content": content},
                    {
                        "role": MessageRole.USER.value,
                        "content": "Your answer did not match the expected JSON schema: "
                        f"{last_error}. Answer again with JSON that matches it.",
                    },
                ]
                continue
            return StructuredReply(value=value, usages=tuple(usages))
        raise LanguageModelError(
            f"{model_id} did not return a valid {output_type.__name__}: {last_error}"
        )

    def _call(
        self, model_id: str, conversation: list[dict[str, str]], output_type: type[BaseModel]
    ) -> ChatCompletionResponse:
        """Send one chat completion request with a strict JSON schema.

        Args:
            model_id: Pinned model version.
            conversation: Messages as the API expects them.
            output_type: Pydantic model whose schema constrains the answer.

        Returns:
            The raw response.

        Raises:
            LanguageModelAuthError: The key was rejected.
            LanguageModelRateLimitError: Too many requests.
            LanguageModelError: Any other failure.
        """
        try:
            return self._sdk.chat.complete(
                model=model_id,
                messages=conversation,  # type: ignore[arg-type]
                response_format=response_format_from_pydantic_model(output_type),
            )
        except MistralError as error:
            if error.status_code == HTTP_UNAUTHORIZED:
                raise LanguageModelAuthError("Mistral rejected the API key") from error
            if error.status_code == HTTP_TOO_MANY_REQUESTS:
                raise LanguageModelRateLimitError("Mistral rate limit reached") from error
            raise LanguageModelError(
                f"Mistral call failed with status {error.status_code}"
            ) from error
        except httpx2.HTTPError as error:
            raise LanguageModelError(f"Mistral could not be reached: {error}") from error

    @staticmethod
    def _content(response: ChatCompletionResponse) -> str:
        """Extract the text of the first choice.

        Args:
            response: Raw response.

        Returns:
            The answer text.

        Raises:
            LanguageModelError: The response has no text answer.
        """
        message = response.choices[0].message if response.choices else None
        content = message.content if message else None
        if not isinstance(content, str):
            raise LanguageModelError("Mistral returned no text answer")
        return content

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
            LanguageModelError: The response does not report its tokens.
        """
        input_tokens = response.usage.prompt_tokens
        output_tokens = response.usage.completion_tokens
        if input_tokens is None or output_tokens is None:
            raise LanguageModelError(f"{model_id} returned no token usage")
        return TokenUsage(
            model_role=role,
            model_id=model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            called_at=self._clock(),
        )
