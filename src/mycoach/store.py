"""Local file store for raw activity data. Its content is personal and never committed."""

import json
from pathlib import Path
from typing import Any

from pydantic import JsonValue

from mycoach.errors import ActivityNotFoundError, ConfigurationError
from mycoach.quality import QualityIssue
from mycoach.write_lock import WriteLock

ACTIVITIES_DIR = "activities"
"""Folder of the plausible activities, under the source folder."""

QUARANTINE_DIR = "quarantine"
"""Folder of the activities set aside for quality issues, under the source folder."""

FILES_DIR = "files"
"""Folder of the original activity files, under the source folder."""

REMOVED_DIR = "removed"
"""Folder of the activities the athlete removed, kept so a removal can be undone."""

REMOVED_PAYLOAD = "payload"
"""Key of the payload in the document of a removed activity."""

REMOVED_FACTS = "facts"
"""Key of the facts removed with it, as stored, in the document of a removed activity."""


class LocalActivityStore:
    """Writes raw payloads and activity files under one data directory, one file per activity.

    Plausible activities go to `activities/`. Activities with quality issues go to
    `quarantine/`, with their issues, so that no computation reads them by mistake.
    Writing the same activity again overwrites it and removes it from the other folder,
    so repeated fetches stay idempotent. An activity the athlete removes is moved to
    `removed/`, with the facts removed with it, until it is brought back; fetching it
    again brings it back without those facts.
    """

    def __init__(self, root: Path, source: str, lock: WriteLock) -> None:
        """Set the directory layout for one source and the lock its writes take.

        Args:
            root: Data directory, such as `data/`.
            source: Source name, used as a sub-directory.
            lock: The write lock of the data directory.
        """
        self._lock = lock
        self._payload_dir = root / source / ACTIVITIES_DIR
        self._quarantine_dir = root / source / QUARANTINE_DIR
        self._file_dir = root / source / FILES_DIR
        self._removed_dir = root / source / REMOVED_DIR

    def save_payload(
        self, source_id: str, payload: dict[str, Any], issues: list[QualityIssue]
    ) -> Path:
        """Save the raw payload of one activity as JSON, apart when it has issues.

        Args:
            source_id: Activity identifier on the source.
            payload: Payload exactly as received.
            issues: Quality issues found; empty for a plausible activity.

        Returns:
            Path of the written file.

        Raises:
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        name = f"{source_id}.json"
        if issues:
            target, other = self._quarantine_dir / name, self._payload_dir / name
            document: dict[str, Any] = {
                "issues": [str(issue) for issue in issues],
                "payload": payload,
            }
        else:
            target, other = self._payload_dir / name, self._quarantine_dir / name
            document = payload
        with self._lock.held():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8")
            other.unlink(missing_ok=True)
            (self._removed_dir / name).unlink(missing_ok=True)
        return target

    def remove(self, source_id: str, facts: list[JsonValue]) -> bool:
        """Move a plausible activity aside, with the facts removed with it.

        Args:
            source_id: Activity identifier on the source.
            facts: The facts removed with it, as stored, to record again if it comes back.

        Returns:
            True when it was moved now, False when it was already removed.

        Raises:
            ActivityNotFoundError: No plausible or removed activity has this identifier.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        name = f"{source_id}.json"
        listed, removed = self._payload_dir / name, self._removed_dir / name
        with self._lock.held():
            if not listed.is_file():
                if removed.is_file():
                    return False
                raise ActivityNotFoundError(f"no recorded activity has the identifier {source_id}")
            payload = _read_json(listed)
            document = {REMOVED_PAYLOAD: payload, REMOVED_FACTS: facts}
            removed.parent.mkdir(parents=True, exist_ok=True)
            removed.write_text(json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8")
            listed.unlink()
        return True

    def bring_back(self, source_id: str) -> list[JsonValue] | None:
        """Put a removed activity back among the plausible ones.

        Args:
            source_id: Activity identifier on the source.

        Returns:
            The facts removed with it, to record again; None when it is listed already,
            brought back before or fetched again, so nothing is left to do.

        Raises:
            ActivityNotFoundError: The activity is neither listed nor removed.
            ConfigurationError: The removed document cannot be read.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        name = f"{source_id}.json"
        listed, removed = self._payload_dir / name, self._removed_dir / name
        with self._lock.held():
            if not removed.is_file():
                if listed.is_file():
                    return None
                raise ActivityNotFoundError(f"no removed activity has the identifier {source_id}")
            document = _read_json(removed)
            facts: list[JsonValue] = document[REMOVED_FACTS]
            if not listed.is_file():
                listed.parent.mkdir(parents=True, exist_ok=True)
                listed.write_text(
                    json.dumps(document[REMOVED_PAYLOAD], indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
            removed.unlink()
        return facts

    def plausible_payloads(self) -> list[dict[str, Any]]:
        """Read back the raw payloads of the plausible activities, quarantine excluded.

        Returns:
            The payloads, in file name order.

        Raises:
            ConfigurationError: A stored file cannot be read or is not valid JSON.
        """
        if not self._payload_dir.is_dir():
            return []
        return [_read_json(path) for path in sorted(self._payload_dir.glob("*.json"))]

    def save_file(self, source_id: str, extension: str, content: bytes) -> Path:
        """Save a downloaded activity file.

        Args:
            source_id: Activity identifier on the source.
            extension: File extension without the dot, such as "zip".
            content: File content.

        Returns:
            Path of the written file.

        Raises:
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        path = self._file_dir / f"{source_id}.{extension}"
        with self._lock.held():
            self._file_dir.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        return path


def _read_json(path: Path) -> Any:
    """Read a stored JSON document.

    Args:
        path: Its file.

    Returns:
        The document.

    Raises:
        ConfigurationError: The file cannot be read or is not valid JSON.
    """
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        raise ConfigurationError(f"Invalid stored activity {path}") from None
