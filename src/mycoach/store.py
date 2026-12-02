"""Local file store for raw activity data. Its content is personal and never committed."""

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError

from mycoach.errors import ConfigurationError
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


class RemovedDocument(BaseModel):
    """What is kept of an activity the athlete removed, so the removal can be undone.

    Attributes:
        payload: Its payload, as fetched.
        facts: The facts removed with it, as stored in the journal.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    payload: dict[str, JsonValue]
    facts: list[JsonValue]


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

    def listed_payload(self, source_id: str) -> dict[str, Any] | None:
        """Read the payload of a plausible activity.

        Args:
            source_id: Activity identifier on the source.

        Returns:
            The payload, None when the activity is not among the plausible ones.

        Raises:
            ConfigurationError: The stored file cannot be read.
        """
        path = self._payload_dir / f"{source_id}.json"
        if not path.is_file():
            return None
        payload: dict[str, Any] = _read_json(path)
        return payload

    def removed(self, source_id: str) -> RemovedDocument | None:
        """Read what was kept of an activity the athlete removed.

        Args:
            source_id: Activity identifier on the source.

        Returns:
            Its payload and the facts removed with it, None when it is not removed.

        Raises:
            ConfigurationError: The stored document cannot be read or is not valid.
        """
        path = self._removed_dir / f"{source_id}.json"
        if not path.is_file():
            return None
        try:
            return RemovedDocument.model_validate(_read_json(path))
        except ValidationError as error:
            raise ConfigurationError(f"Invalid removed activity {path}: {error}") from error

    def keep_removed(self, source_id: str, document: RemovedDocument) -> None:
        """Write what is kept of an activity being removed, before anything else moves.

        Args:
            source_id: Activity identifier on the source.
            document: Its payload and the facts removed with it.

        Raises:
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        path = self._removed_dir / f"{source_id}.json"
        with self._lock.held():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(document.model_dump_json(indent=2), encoding="utf-8")

    def drop_listed(self, source_id: str) -> None:
        """Take an activity out of the plausible ones, once what is kept of it is written.

        Args:
            source_id: Activity identifier on the source.

        Raises:
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._lock.held():
            (self._payload_dir / f"{source_id}.json").unlink(missing_ok=True)

    def put_back(self, source_id: str, payload: dict[str, Any]) -> None:
        """Put a removed activity back among the plausible ones, unless it is there already.

        Args:
            source_id: Activity identifier on the source.
            payload: Its payload, as kept.

        Raises:
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        path = self._payload_dir / f"{source_id}.json"
        with self._lock.held():
            if path.is_file():
                return
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def forget_removed(self, source_id: str) -> None:
        """Delete what was kept of a removed activity, once it is back in full.

        Args:
            source_id: Activity identifier on the source.

        Raises:
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._lock.held():
            (self._removed_dir / f"{source_id}.json").unlink(missing_ok=True)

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
