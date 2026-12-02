"""Record the real answer of the reasoning model to the invented replanning scenarios.

Usage, from the repository root, one line, with `after-import` or `after-skip` at its end
for the others:
set -a && . ./.env && set +a && PYTHONPATH=. pdm run python scripts/record_replanning_responses.py

The first records the replanning the athlete asks for, after a run reported on Monday and
Saturday said unavailable. The second records the one the coach asks for by itself once
a ride the plan does not hold is imported for Tuesday. The third records the one it asks
for once the athlete skips Wednesday's session from the brief.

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
from mycoach.quality import quality_issues
from mycoach.sources.garmin_personal_api import SOURCE_NAME, parse_activity
from mycoach.store import LocalActivityStore
from mycoach.write_lock import WriteLock
from tests.fixtures.extraction import canonical_request
from tests.fixtures.mistral_recording import FIXED_CREATED, FIXED_RESPONSE_ID, without_thinking
from tests.fixtures.planning_scenario import ATHLETE_TIME_ZONE, prepare
from tests.fixtures.replanning_scenario import (
    AFTER_IMPORT_RECORDINGS_FILE,
    AFTER_SKIP_RECORDINGS_FILE,
    REPLAN_NOON,
    REPLANNING_RECORDINGS_FILE,
    SATURDAY,
    record_facts,
    skip_wednesday_session,
    store_proposed_plan,
    unplanned_ride,
)

AFTER_IMPORT = "after-import"
"""Argument that records the replanning after the unplanned ride is imported."""

AFTER_SKIP = "after-skip"
"""Argument that records the replanning after Wednesday's session is skipped."""


def import_unplanned_ride(data_dir: Path) -> None:
    """Store the ride of Tuesday as a fetch stores it.

    Args:
        data_dir: Data folder of the invented athlete, already prepared.
    """
    payload = unplanned_ride()
    activity = parse_activity(payload)
    store = LocalActivityStore(data_dir, SOURCE_NAME, WriteLock(data_dir))
    store.save_payload(activity.source_id, payload, quality_issues(activity))


def main_record() -> None:
    """Replan the invented week on its Wednesday and write every request and response."""
    arguments = sys.argv[1:]
    if arguments not in ([], [AFTER_IMPORT], [AFTER_SKIP]):
        print(
            f"unknown arguments {arguments}: give none, {AFTER_IMPORT} or {AFTER_SKIP}",
            file=sys.stderr,
        )
        sys.exit(2)
    is_after_import = arguments == [AFTER_IMPORT]
    is_after_skip = arguments == [AFTER_SKIP]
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
        if is_after_import:
            import_unplanned_ride(Path(folder) / "data")
        elif is_after_skip:
            skip_wednesday_session(Path(folder) / "data")
        else:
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
    target = REPLANNING_RECORDINGS_FILE
    if is_after_import:
        target = AFTER_IMPORT_RECORDINGS_FILE
    if is_after_skip:
        target = AFTER_SKIP_RECORDINGS_FILE
    target.write_text(json.dumps(captured, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main_record()
