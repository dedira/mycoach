"""Local file store for raw activity data. Its content is personal and never committed."""

import json
from pathlib import Path
from typing import Any

from mycoach.errors import ConfigurationError
from mycoach.quality import QualityIssue
from mycoach.write_lock import WriteLock

ACTIVITIES_DIR = "activities"
"""Folder of the plausible activities, under the source folder."""

QUARANTINE_DIR = "quarantine"
"""Folder of the activities set aside for quality issues, under the source folder."""

FILES_DIR = "files"
"""Folder of the original activity files, under the source folder."""


class LocalActivityStore:
    """Writes raw payloads and activity files under one data directory, one file per activity.

    Plausible activities go to `activities/`. Activities with quality issues go to
    `quarantine/`, with their issues, so that no computation reads them by mistake.
    Writing the same activity again overwrites it and removes it from the other folder,
    so repeated fetches stay idempotent.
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
        return target

    def plausible_payloads(self) -> list[dict[str, Any]]:
        """Read back the raw payloads of the plausible activities, quarantine excluded.

        Returns:
            The payloads, in file name order.

        Raises:
            ConfigurationError: A stored file cannot be read or is not valid JSON.
        """
        if not self._payload_dir.is_dir():
            return []
        payloads: list[dict[str, Any]] = []
        for path in sorted(self._payload_dir.glob("*.json")):
            try:
                payloads.append(json.loads(path.read_text(encoding="utf-8")))
            except OSError, json.JSONDecodeError:
                raise ConfigurationError(f"Invalid stored activity {path}") from None
        return payloads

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
