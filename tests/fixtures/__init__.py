"""Recorded and anonymised external data used by tests."""

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel

FIXTURES_DIR = Path(__file__).parent
"""Directory holding the fixture files."""


def load_garmin_payload(name: str) -> dict[str, Any]:
    """Load one anonymised Garmin Personal API activity payload.

    Args:
        name: File name without extension, in `garmin_personal_api/`.

    Returns:
        The payload.
    """
    path = FIXTURES_DIR / "garmin_personal_api" / f"{name}.json"
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return payload


class SyntheticAnnouncement(BaseModel):
    """Small schema used to record and replay Mistral structured answers in tests."""

    sport: str
    days_from_today: int
    duration_minutes: int | None
    with_friends: bool


SYNTHETIC_MESSAGE = "Sortie VTT demain avec les copains, environ trois heures."
"""Invented athlete message sent when the Mistral fixtures were recorded."""


def load_mistral_response(name: str) -> dict[str, Any]:
    """Load one recorded Mistral chat completion response.

    Args:
        name: File name without extension, in `mistral/`.

    Returns:
        The response body.
    """
    path = FIXTURES_DIR / "mistral" / f"{name}.json"
    body: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return body
