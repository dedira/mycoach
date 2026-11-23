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
)
from mycoach.language_model import ChatMessage, MessageRole, ModelRole
from mycoach.providers.mistral import MODEL_IDS, MistralLanguageModel
from tests.fixtures import SYNTHETIC_MESSAGE, SyntheticAnnouncement, load_mistral_response

NOW = datetime(2030, 2, 10, 8, tzinfo=UTC)
"""Fixed current time."""

API_KEY = "test-key"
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


def _invalid_answer() -> dict[str, Any]:
    """Return the recorded answer with content that does not match the schema.

    Returns:
        The altered response body.
    """
    body = copy.deepcopy(load_mistral_response("structured_answer"))
    body["choices"][0]["message"]["content"] = '{"sport": "mtb"}'
    return body


def test_answer_is_validated_and_usage_reported() -> None:
    """A recorded answer becomes a typed record with its billed tokens."""
    recorded = load_mistral_response("structured_answer")
    sent: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        assert request.url.host == EU_HOST
        assert request.url.path == "/v1/chat/completions"
        return httpx2.Response(200, json=recorded)

    reply = _model(handler).complete_structured(
        ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement
    )

    assert reply.value == SyntheticAnnouncement.model_validate_json(
        recorded["choices"][0]["message"]["content"]
    )
    assert sent[0]["model"] == MODEL_IDS[ModelRole.EXTRACTION]
    assert sent[0]["response_format"]["type"] == "json_schema"
    assert len(reply.usages) == 1
    assert reply.usages[0].input_tokens == recorded["usage"]["prompt_tokens"]
    assert reply.usages[0].output_tokens == recorded["usage"]["completion_tokens"]
    assert reply.usages[0].called_at == NOW


def test_one_repair_attempt_after_an_invalid_answer() -> None:
    """The validation error is sent back once, and both calls are billed."""
    answers = [_invalid_answer(), load_mistral_response("structured_answer")]
    sent: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        return httpx2.Response(200, json=answers.pop(0))

    reply = _model(handler).complete_structured(
        ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement
    )

    assert len(reply.usages) == 2
    assert len(sent[1]["messages"]) == len(MESSAGES) + 2
    assert "did not match" in sent[1]["messages"][-1]["content"]


def test_two_invalid_answers_fail() -> None:
    """No third call: the error names the expected type."""

    def handler(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=_invalid_answer())

    with pytest.raises(LanguageModelError, match="SyntheticAnnouncement"):
        _model(handler).complete_structured(ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement)


@pytest.mark.parametrize(
    ("status", "body", "error"),
    [
        (401, load_mistral_response("invalid_key"), LanguageModelAuthError),
        (429, load_mistral_response("rate_limited"), LanguageModelRateLimitError),
        (500, None, LanguageModelError),
    ],
)
def test_http_errors_become_domain_errors(
    status: int, body: dict[str, Any] | None, error: type[LanguageModelError]
) -> None:
    """Provider errors never leak out of the adapter."""

    def handler(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status, json=body)

    with pytest.raises(error):
        _model(handler).complete_structured(ModelRole.EXTRACTION, MESSAGES, SyntheticAnnouncement)
