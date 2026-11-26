"""Record the real answers of the extraction model to the acceptance scenario messages.

Usage, from the repository root, one line:
set -a && . ./.env && set +a && PYTHONPATH=. pdm run python scripts/record_extraction_responses.py

Needs `MISTRAL_API_KEY`. Only the invented messages quoted in `acceptance/*.feature` are
sent, with invented identifiers, never athlete data. Response identifiers and
timestamps are replaced by fixed values. Prints the facts built from each answer, to
check them before committing.
"""

import json
import os
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx2

from mycoach.facts import AthleteMessage
from mycoach.model_gateway import ModelGateway
from mycoach.privacy import PersonalIdentifiers
from mycoach.providers.mistral import MistralLanguageModel
from mycoach.understanding import understand
from mycoach.usage_log import LocalUsageLog
from mycoach.write_lock import WriteLock
from tests.fixtures.extraction import (
    RECORDINGS_FILE,
    SYNTHETIC_IDENTIFIERS,
    canonical_request,
    scenario_messages,
)

FIXED_RESPONSE_ID = "fixture-response"
"""Replaces the response identifier."""

FIXED_CREATED = 1_900_000_000
"""Replaces the response timestamp (2030-03-17)."""

TODAY = date(2026, 11, 26)
"""Day of the scenarios. It only affects the printed facts, never the request."""


def main() -> None:
    """Send each scenario message and write every request and response pair."""
    captured: list[httpx2.Response] = []
    http_client = httpx2.Client(event_hooks={"response": [captured.append]})
    identifiers = PersonalIdentifiers(identifiers=SYNTHETIC_IDENTIFIERS)
    recordings: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as usage_dir:
        gateway = ModelGateway(
            MistralLanguageModel(os.environ["MISTRAL_API_KEY"], http_client=http_client),
            identifiers,
            LocalUsageLog(Path(usage_dir) / "usage.jsonl", WriteLock(Path(usage_dir))),
        )
        for number, text in enumerate(scenario_messages()):
            message = AthleteMessage(
                message_id=f"message-{number}", received_at=datetime.now(UTC), text=text
            )
            understanding = understand(message, TODAY, gateway)
            print(f"{text}\n  {[fact.model_dump(mode='json') for fact in understanding.facts]}")
    for response in captured:
        body = json.loads(response.read())
        body["id"] = FIXED_RESPONSE_ID
        body["created"] = FIXED_CREATED
        recordings.append(
            {
                "request": canonical_request(response.request.content),
                "status": response.status_code,
                "response": body,
            }
        )
    RECORDINGS_FILE.write_text(
        json.dumps(recordings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
