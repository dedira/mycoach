"""A simulated Mistral that answers every request with a recorded answer.

Shared by the functional steps and the API tests, so no test calls the live model.
"""

from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus

import httpx2
import pytest

from mycoach.providers.mistral import SERVER
from tests.fixtures import load_mistral_response
from tests.fixtures.extraction import canonical_request, load_recordings
from tests.fixtures.planning_scenario import load_planning_recordings
from tests.fixtures.replanning_scenario import load_replanning_recordings

MISTRAL_HOST = f"api.{SERVER}.mistral.ai"
"""Host every request of the Mistral client goes to."""


@dataclass
class SimulatedMistral:
    """What the simulated Mistral answers.

    Attributes:
        is_unavailable: True to answer every request with the recorded rate limit error.
        requests: How many requests it answered.
        while_answering: What the athlete does while the next request is answered, then
            None; it runs once, before the answer is sent.
    """

    is_unavailable: bool = False
    requests: int = 0
    while_answering: Callable[[], None] | None = None


def simulate_mistral(monkeypatch: pytest.MonkeyPatch) -> SimulatedMistral:
    """Replace every HTTP call of the Mistral client with a recorded answer.

    Args:
        monkeypatch: Pytest helper to replace the transport.

    Returns:
        The switch that makes the simulated Mistral unavailable, and its counters.
    """
    simulated = SimulatedMistral()
    recordings = load_recordings() + load_planning_recordings() + load_replanning_recordings()

    def handle_request(_: httpx2.HTTPTransport, request: httpx2.Request) -> httpx2.Response:
        """Answer one request from the recordings.

        Args:
            _: The transport, unused.
            request: Request sent by the Mistral client.

        Returns:
            The recorded response.
        """
        assert request.url.host == MISTRAL_HOST
        simulated.requests += 1
        if simulated.while_answering is not None:
            simulated.while_answering()
            simulated.while_answering = None
        if simulated.is_unavailable:
            return httpx2.Response(
                HTTPStatus.TOO_MANY_REQUESTS,
                json=load_mistral_response("rate_limited"),
                request=request,
            )
        sent = canonical_request(request.content)
        matching = [recording for recording in recordings if recording["request"] == sent]
        assert matching, (
            "no recorded answer for this request: run scripts/record_extraction_responses.py, "
            "scripts/record_planning_responses.py or scripts/record_replanning_responses.py, "
            "with after-import for the replanning after an import"
        )
        recording = matching[0]
        return httpx2.Response(recording["status"], json=recording["response"], request=request)

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", handle_request)
    return simulated
