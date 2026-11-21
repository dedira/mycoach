"""Turn recorded Garmin Personal API activity payloads into anonymised test fixtures.

Usage, one line: pdm run python scripts/anonymise_garmin_payload.py SOURCE.json TARGET.json NUMBER

Identity, location and free-text fields are removed. The activity identifier and dates
are replaced by fake values derived from NUMBER, keeping the time of day and every
measurement, so the fixture keeps the real shape and values of the recorded payload.
"""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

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

DATE_FIELDS = ("startTimeLocal", "startTimeGMT", "endTimeGMT")
"""Text timestamps moved to the fake date."""

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"
"""Format of Garmin text timestamps."""

FAKE_ID_BASE = 900_000_000
"""Base of fake activity identifiers, far from real ones."""

FAKE_DATE_ORIGIN = datetime(2030, 1, 1)
"""First fake day. Fixture NUMBER n is moved to this day plus n days."""

MILLISECONDS_PER_SECOND = 1000
"""Milliseconds in one second, for `beginTimestamp`."""


def anonymise(payload: dict[str, Any], number: int) -> dict[str, Any]:
    """Remove identifying fields and replace identifiers and dates.

    Args:
        payload: One recorded activity summary.
        number: Fixture number, making identifiers and dates unique.

    Returns:
        The anonymised payload.
    """
    result = {key: value for key, value in payload.items() if key not in REMOVED_FIELDS}
    result["activityId"] = FAKE_ID_BASE + number
    result["activityName"] = f"{payload['activityType']['typeKey']} activity {number}"
    start = datetime.strptime(payload["startTimeLocal"], TIMESTAMP_FORMAT)
    shift = FAKE_DATE_ORIGIN + timedelta(days=number) - start.replace(hour=0, minute=0, second=0)
    for field in DATE_FIELDS:
        if field in payload:
            moved = datetime.strptime(payload[field], TIMESTAMP_FORMAT) + shift
            result[field] = moved.strftime(TIMESTAMP_FORMAT)
    if "beginTimestamp" in payload:
        result["beginTimestamp"] = payload["beginTimestamp"] + int(
            shift.total_seconds() * MILLISECONDS_PER_SECOND
        )
    return result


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
