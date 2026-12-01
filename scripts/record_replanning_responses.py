"""Record the real answer of the reasoning model to the invented replanning scenario.

Usage, from the repository root, one line:
set -a && . ./.env && set +a && PYTHONPATH=. pdm run python scripts/record_replanning_responses.py

Needs `MISTRAL_API_KEY`. Only invented data and the anonymised recorded activities are
sent. The clock is set to the scenario's Wednesday. Response identifiers and timestamps
are replaced by fixed values, and the model's thinking by a placeholder. Prints the days
changed and whether the new version was stored and passes, to check it before committing.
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

from mycoach.application.replanning import replan_this_week
from mycoach.errors import MyCoachError
from tests.fixtures.extraction import canonical_request
from tests.fixtures.mistral_recording import FIXED_CREATED, FIXED_RESPONSE_ID, without_thinking
from tests.fixtures.planning_scenario import ATHLETE_TIME_ZONE, prepare
from tests.fixtures.replanning_scenario import (
    REPLAN_NOON,
    REPLANNING_RECORDINGS_FILE,
    SATURDAY,
    record_facts,
    store_proposed_plan,
)


def main_record() -> None:
    """Replan the invented week on its Wednesday and write every request and response."""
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
        body = without_thinking(json.loads(response.read()))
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
        store_proposed_plan(Path(folder) / "data")
        record_facts(Path(folder) / "data")
        with time_machine.travel(REPLAN_NOON, tick=False):
            try:
                outcome = replan_this_week()
            except MyCoachError as error:
                print(f"the replanning failed: {error}; nothing written", file=sys.stderr)
                sys.exit(1)
    if outcome.checked is None or not outcome.checked.report.passes:
        print("the new version was not stored or does not pass; nothing written", file=sys.stderr)
        sys.exit(1)
    plan = outcome.checked.stored.plan
    on_saturday = [s.title for s in plan.sessions if s.day == SATURDAY]
    print(f"stored and passing, {len(captured)} calls recorded")
    print(f"changed days: {[f'{day:%A}' for day in outcome.changed_days]}")
    print(f"sessions: {[(f'{s.day:%A}', s.sport.value, s.title) for s in plan.sessions]}")
    print(f"on Saturday: {on_saturday}")
    print(f"rationale: {plan.rationale}")
    REPLANNING_RECORDINGS_FILE.write_text(
        json.dumps(captured, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main_record()
