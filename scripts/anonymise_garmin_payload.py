"""Turn recorded Garmin Personal API activity payloads into anonymised test fixtures.

Usage, from the repository root, one line:
PYTHONPATH=. pdm run python scripts/anonymise_garmin_payload.py SOURCE.json TARGET.json NUMBER

Identity, location and free-text fields are removed. The activity identifier and dates
are replaced by fake values derived from NUMBER, keeping the time of day and every
measurement, so the fixture keeps the real shape and values of the recorded payload.
"""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from tests.fixtures.garmin_payloads import moved, start_of

REMOVED_FIELDS = frozenset(
    {
        "activityUUID",
        "description",
        "deviceId",
        "endLatitude",
        "endLongitude",
        "locationName",
        "ownerDisplayName",
        "ownerFullName",
        "ownerId",
        "ownerProfileImageUrlLarge",
        "ownerProfileImageUrlMedium",
        "ownerProfileImageUrlSmall",
        "startLatitude",
        "startLongitude",
        "userProfileId",
    }
)
"""Fields that identify the athlete or a place, dropped from every fixture."""

FAKE_DATE_ORIGIN = datetime(2030, 1, 1)
"""First fake day. Fixture NUMBER n is moved to this day plus n days."""


def anonymise(payload: dict[str, Any], number: int) -> dict[str, Any]:
    """Remove identifying fields and replace identifiers and dates.

    Args:
        payload: One recorded activity summary.
        number: Fixture number, making identifiers and dates unique.

    Returns:
        The anonymised payload.
    """
    kept = {key: value for key, value in payload.items() if key not in REMOVED_FIELDS}
    start = start_of(payload)
    shift = FAKE_DATE_ORIGIN + timedelta(days=number) - start.replace(hour=0, minute=0, second=0)
    return moved(kept, shift, number)


def main() -> None:
    """Read SOURCE, write the anonymised TARGET."""
    source, target, number = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
    document = json.loads(source.read_text(encoding="utf-8"))
    payload = document.get("payload", document)
    target.write_text(
        json.dumps(anonymise(payload, number), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
