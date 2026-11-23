"""Unit tests for the Mistral adapter, replaying recorded responses on a mock transport."""

import copy
import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx2
import pytest

from mycoach.errors import (
    LanguageModelAuthError,
    LanguageModelError,
    LanguageModelRateLimitError,
    LanguageModelUnavailableError,
)
from mycoach.language_model import ChatMessage, MessageRole, ModelRole
from mycoach.providers.mistral import (
    MAX_OUTPUT_TOKENS,
    MODEL_IDS,
    REPEATABLE_TEMPERATURE,
    MistralLanguageModel,
)
from tests.fixtures import SYNTHETIC_MESSAGE, SyntheticAnnouncement, load_mistral_response

NOW = datetime(2030, 2, 10, 8, tzinfo=UTC)
"""Fixed current time."""

API_KEY = "test-key"  # pragma: allowlist secret
"""Fake API key."""

EU_HOST = "api.eu.mistral.ai"
"""Host of the EU endpoint."""

MESSAGES = (
    ChatMessage(role=MessageRole.SYSTEM, content="Extract the announced training session."),
    ChatMessage(role=MessageRole.USER, content=SYNTHETIC_MESSAGE),
)
"""Conversation sent in every test."""


def _model(handler: Callable[[httpx2.Request], httpx2.Response]) -> MistralLanguageModel:
    """Build the adapter on a mock transport.

    Args:
        handler: Function answering each request.

    Returns:
        The adapter.
    """
    client = httpx2.Client(transport=httpx2.MockTransport(handler))
    return MistralLanguageModel(API_KEY, http_client=client, clock=lambda: NOW)


def _replying(body: dict[str, Any] | None, status: int = 200) -> MistralLanguageModel:
    """Build the adapter answering every request with the same response.

    Args:
        body: Response body, or None for an empty body.
        status: HTTP status.

    Returns:
        The adapter.
    """
    return _model(lambda _: httpx2.Response(status, json=body))


def test_answer_and_usage_are_returned() -> None:
    """The recorded answer comes back as text with its billed tokens."""
    recorded = load_mistral_response("structured_answer")
    sent: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        assert request.url.host == EU_HOST
        assert request.url.path == "/v1/chat/completions"
        return httpx2.Response(200, json=recorded)

    answer = _model(handler).complete_json(ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement)

    assert answer.content == recorded["choices"][0]["message"]["content"]
    assert answer.usage.input_tokens == recorded["usage"]["prompt_tokens"]
    assert answer.usage.output_tokens == recorded["usage"]["completion_tokens"]
    assert answer.usage.model_id == MODEL_IDS[ModelRole.EXTRACTION]
    assert answer.usage.called_at == NOW
    assert sent[0]["model"] == MODEL_IDS[ModelRole.EXTRACTION]
    assert sent[0]["max_tokens"] == MAX_OUTPUT_TOKENS[ModelRole.EXTRACTION]
    assert sent[0]["temperature"] == REPEATABLE_TEMPERATURE
    assert sent[0]["response_format"]["type"] == "json_schema"
    assert [message["content"] for message in sent[0]["messages"]] == [
        message.content for message in MESSAGES
    ]


def test_an_answer_without_text_is_returned_with_its_usage() -> None:
    """Billed tokens are kept even when the answer has no text."""
    body = copy.deepcopy(load_mistral_response("structured_answer"))
    body["choices"][0]["message"]["content"] = None

    answer = _replying(body).complete_json(ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement)

    assert answer.content is None
    assert answer.usage.output_tokens == body["usage"]["completion_tokens"]


def test_an_answer_cut_at_the_cap_is_flagged() -> None:
    """The finish reason tells the gateway not to repair."""
    body = copy.deepcopy(load_mistral_response("structured_answer"))
    body["choices"][0]["finish_reason"] = "length"

    answer = _replying(body).complete_json(ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement)

    assert answer.is_truncated


def test_a_complete_answer_is_not_flagged() -> None:
    """The recorded answer stopped normally."""
    body = load_mistral_response("structured_answer")

    answer = _replying(body).complete_json(ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement)

    assert not answer.is_truncated


def test_an_unreadable_body_is_named_as_such() -> None:
    """A 200 response the SDK cannot read is not reported as a status failure."""
    body = copy.deepcopy(load_mistral_response("structured_answer"))
    del body["choices"]

    with pytest.raises(LanguageModelError, match="could not read"):
        _replying(body).complete_json(ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement)


def test_a_response_without_usage_is_an_error() -> None:
    """Missing token counts are never read as zero."""
    body = copy.deepcopy(load_mistral_response("structured_answer"))
    del body["usage"]["prompt_tokens"]
    del body["usage"]["completion_tokens"]

    with pytest.raises(LanguageModelError, match="no token usage"):
        _replying(body).complete_json(ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement)


@pytest.mark.parametrize(
    ("status", "body", "error"),
    [
        (401, load_mistral_response("invalid_key"), LanguageModelAuthError),
        (429, load_mistral_response("rate_limited"), LanguageModelRateLimitError),
        (500, None, LanguageModelUnavailableError),
        (400, None, LanguageModelError),
    ],
)
def test_http_errors_become_domain_errors(
    status: int, body: dict[str, Any] | None, error: type[LanguageModelError]
) -> None:
    """Provider errors never leak out of the adapter."""
    with pytest.raises(error):
        _replying(body, status).complete_json(ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement)


def test_a_transport_failure_becomes_a_domain_error() -> None:
    """A network failure is a language model error too."""

    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("unreachable", request=request)

    with pytest.raises(LanguageModelError, match="could not be reached"):
        _model(handler).complete_json(ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement)


def test_only_repeatable_tasks_set_the_temperature() -> None:
    """A writing call keeps the provider's default temperature."""
    recorded = load_mistral_response("structured_answer")
    sent: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        return httpx2.Response(200, json=recorded)

    _model(handler).complete_json(ModelRole.WRITING, MESSAGES, SyntheticAnnouncement)

    assert "temperature" not in sent[0]
