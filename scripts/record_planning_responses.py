"""Record the real answers of the reasoning model to the invented proposal scenario.

Usage, from the repository root, one line:
set -a && . ./.env && set +a && PYTHONPATH=. pdm run python scripts/record_planning_responses.py

Needs `MISTRAL_API_KEY`. Only invented data and the anonymised recorded activities are
sent. The clock is set to the scenario's day. Response identifiers and timestamps are
replaced by fixed values, and the model's thinking by a placeholder. Prints whether the
week was stored and passes, to check it before committing.
"""

import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import httpx2
import time_machine

from mycoach.application.plans import propose_next_week
from mycoach.errors import MyCoachError
from tests.fixtures.extraction import canonical_request
from tests.fixtures.planning_scenario import (
    ATHLETE_TIME_ZONE,
    PLANNING_RECORDINGS_FILE,
    SCENARIO_NOON,
    prepare,
)

FIXED_RESPONSE_ID = "fixture-response"
"""Replaces the response identifier."""

FIXED_CREATED = 1_900_000_000
"""Replaces the response timestamp."""

THINKING_PLACEHOLDER = "Thinking left out of the recording."
"""Replaces the model's thinking: the product never reads it, and it is not ours to keep."""


def _without_thinking(body: dict[str, Any]) -> dict[str, Any]:
    """Replace the text of every thinking chunk, keeping the chunks and their shape.

    Args:
        body: Response body.

    Returns:
        The same body, thinking text replaced.
    """
    for choice in body.get("choices", []):
        content = choice["message"].get("content")
        if not isinstance(content, list):
            continue
        for chunk in content:
            if chunk.get("type") == "thinking":
                chunk["thinking"] = [{"type": "text", "text": THINKING_PLACEHOLDER}]
    return body


def main_record() -> None:
    """Run the proposal on the invented athlete and write every request and response."""
    captured: list[dict[str, Any]] = []
    original = httpx2.HTTPTransport.handle_request

    def handle_request(transport: httpx2.HTTPTransport, request: httpx2.Request) -> httpx2.Response:
        """Send the request for real and keep it with its response.

        Args:
            transport: The transport.
            request: The request.

        Returns:
            The real response, read.
        """
        response = original(transport, request)
        body = _without_thinking(json.loads(response.read()))
        body["id"] = FIXED_RESPONSE_ID
        body["created"] = FIXED_CREATED
        captured.append(
            {
                "request": canonical_request(request.content),
                "status": response.status_code,
                "response": body,
            }
        )
        return httpx2.Response(response.status_code, json=body, request=request)

    setattr(httpx2.HTTPTransport, "handle_request", handle_request)  # noqa: B010
    os.environ["TZ"] = ATHLETE_TIME_ZONE
    time.tzset()
    with tempfile.TemporaryDirectory() as folder:
        os.environ.update(prepare(Path(folder)))
        with time_machine.travel(SCENARIO_NOON, tick=False):
            try:
                outcome = propose_next_week()
            except MyCoachError as error:
                print(f"the proposal failed: {error}; nothing written", file=sys.stderr)
                sys.exit(1)
    passes = outcome.checked is not None and outcome.checked.report.passes
    if not passes:
        print("the week was not stored or does not pass; nothing written", file=sys.stderr)
        sys.exit(1)
    print(f"stored and passing, {len(captured)} calls recorded")
    PLANNING_RECORDINGS_FILE.write_text(
        json.dumps(captured, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main_record()
