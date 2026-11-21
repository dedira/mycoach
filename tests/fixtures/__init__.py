"""Recorded and anonymised external data used by tests."""

import json
from pathlib import Path
from typing import Any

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
