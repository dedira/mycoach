"""The invented athlete of the proposal scenarios, recorded once against the real model.

The same files are written when recording and when replaying, so the model request is
the same. Activities are the anonymised recordings of 2 to 11 January 2030; every other value is
invented. The knowledge cards are a frozen copy under `tests/fixtures/knowledge`, so a
review of the real cards does not change the request. Changing a file here, the copy
or a rule changes the request: record again with `scripts/record_planning_responses.py`.
"""

import datetime as dt
import json
from pathlib import Path
from typing import Any

from mycoach.application.settings import (
    CONSTRAINTS_ENV,
    DATA_DIR_ENV,
    HEALTH_ENV,
    HEART_RATE_ENV,
    IDENTIFIERS_ENV,
    INTERACTION_ENV,
    KNOWLEDGE_DIR_ENV,
    RACES_ENV,
    REFERENCES_ENV,
    RULES_DIR_ENV,
    SPORTS_ENV,
)
from mycoach.privacy import PersonalIdentifiers
from mycoach.sources.garmin_personal_api import SOURCE_NAME, parse_activity
from mycoach.store import LocalActivityStore
from mycoach.write_lock import WriteLock
from tests.fixtures import FIXTURES_DIR, load_garmin_payload
from tests.fixtures.extraction import SYNTHETIC_IDENTIFIERS
from tests.fixtures.planning import constraints_document
from tests.fixtures.recorded_week import RECORDED_WEEK

MOUNTAIN_BIKE_RIDE = "mountain_bike_ride"
"""Recorded mountain bike ride of Friday 11 January 2030 (shifted date)."""

PLANNING_RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "planning.json"
"""Recorded request and response pairs of the proposal scenarios."""

REPOSITORY = Path(__file__).parents[2]
"""Repository root, for the real rules and knowledge."""

SCENARIO_NOON = dt.datetime(2030, 1, 13, 12, tzinfo=dt.UTC)
"""When the athlete asks for next week's plan: Sunday 13 January 2030, at noon."""

MATCH_OFFSET = 10
"""Day of the invented match from Monday 7 January: Thursday 17, in the planned week."""

FROZEN_KNOWLEDGE = FIXTURES_DIR / "knowledge"
"""Frozen copy of the planning cards, as recorded."""

ATHLETE_TIME_ZONE = "Europe/Paris"
"""Time zone of the invented athlete."""

PLACEHOLDER_KEY = "planning-scenario-key"  # pragma: allowlist secret
"""Mistral key set when replaying; requests never leave the process."""

RACES = {
    "schema_version": 1,
    "races": [
        {
            "name": "Invented spring trail",
            "sport": "trail_running",
            "date": "2030-04-07",
            "start": "08:00",
            "distance_km": 43,
            "climb_m": 1500,
            "priority": "A",
        }
    ],
}
"""The invented target race."""

REFERENCES = {
    "tested_on": "2029-12-01",
    "vma_kmh": 15.0,
    "heart_rate": {"max_bpm": 190, "resting_bpm": 50, "lthr_bpm": 170},
}
"""Invented training references."""


def prepare(root: Path) -> dict[str, str]:
    """Write the invented athlete's files and recorded activities under a folder.

    Args:
        root: An empty folder.

    Returns:
        The environment variables that point the product at them.
    """
    data_dir = root / "data"
    store = LocalActivityStore(data_dir, SOURCE_NAME, WriteLock(data_dir))
    for name in (*RECORDED_WEEK, MOUNTAIN_BIKE_RIDE):
        payload = load_garmin_payload(name)
        store.save_payload(parse_activity(payload).source_id, payload, [])
    files = {
        "constraints.json": constraints_document(match_offset=MATCH_OFFSET),
        "races.json": RACES,
        "training-references.json": REFERENCES,
        "identifiers.json": PersonalIdentifiers(identifiers=SYNTHETIC_IDENTIFIERS).model_dump(
            mode="json"
        ),
    }
    for name, content in files.items():
        (root / name).write_text(json.dumps(content), encoding="utf-8")
    return {
        DATA_DIR_ENV: str(data_dir),
        RULES_DIR_ENV: str(REPOSITORY / "knowledge" / "rules"),
        KNOWLEDGE_DIR_ENV: str(FROZEN_KNOWLEDGE),
        CONSTRAINTS_ENV: str(root / "constraints.json"),
        RACES_ENV: str(root / "races.json"),
        REFERENCES_ENV: str(root / "training-references.json"),
        IDENTIFIERS_ENV: str(root / "identifiers.json"),
        HEART_RATE_ENV: str(root / "no_heart_rate.json"),
        SPORTS_ENV: str(root / "sports.json"),
        HEALTH_ENV: str(root / "health.json"),
        INTERACTION_ENV: str(root / "interaction.json"),
    }


def load_planning_recordings() -> list[dict[str, Any]]:
    """Load the recorded pairs of the proposal scenarios.

    Returns:
        Each recording, with the request sent, the response status and body.
    """
    recordings: list[dict[str, Any]] = json.loads(
        PLANNING_RECORDINGS_FILE.read_text(encoding="utf-8")
    )
    return recordings
