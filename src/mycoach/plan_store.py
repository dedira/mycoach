"""Stored versions of each planned week, under the data directory.

One JSON Lines file per week. A new version is appended, never overwriting the ones
before, so every change of the plan and its author stay visible.
"""

import datetime as dt
from enum import StrEnum
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, ConfigDict, PositiveInt, ValidationError

from mycoach.errors import ConfigurationError
from mycoach.week_plan import WeekPlan
from mycoach.write_lock import WriteLock

PLANS_DIR = "plans"
"""Folder of the stored plans under the data directory."""


class PlanAuthor(StrEnum):
    """Who made a version of the plan."""

    COACH = "coach"
    ATHLETE = "athlete"


class StoredPlan(BaseModel):
    """One version of a week's plan.

    Attributes:
        version: 1 for the first version of the week, then one more each time.
        created_at: When it was stored, with the time zone.
        author: Who made it.
        plan: The plan.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: PositiveInt
    created_at: AwareDatetime
    author: PlanAuthor
    plan: WeekPlan


class LocalPlanStore:
    """Appends and reads the versions of each week's plan."""

    def __init__(self, data_dir: Path, lock: WriteLock) -> None:
        """Set the plans folder and the lock its writes take.

        Args:
            data_dir: Data directory, such as `data/`.
            lock: The write lock of the data directory.
        """
        self._dir = data_dir / PLANS_DIR
        self._lock = lock

    def versions(self, week_start: dt.date) -> list[StoredPlan]:
        """Read every version of a week.

        Args:
            week_start: Monday of the week.

        Returns:
            The versions, oldest first, none when the week has no plan yet.

        Raises:
            ConfigurationError: A stored line is not a valid plan.
        """
        path = self._path(week_start)
        if not path.is_file():
            return []
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError as error:
            raise ConfigurationError(f"Cannot read the plans of {path}: {error}") from error
        stored: list[StoredPlan] = []
        for number, line in enumerate(lines, 1):
            try:
                plan = StoredPlan.model_validate_json(line)
            except ValidationError:
                raise ConfigurationError(
                    f"Invalid plan line {number} in {path}: fix or remove that line"
                ) from None
            if plan.plan.week_start != week_start or plan.version != number:
                raise ConfigurationError(
                    f"Plan line {number} in {path} is not version {number} of this week"
                )
            stored.append(plan)
        return stored

    def latest(self, week_start: dt.date) -> StoredPlan | None:
        """Read the latest version of a week.

        Args:
            week_start: Monday of the week.

        Returns:
            The latest version, None when the week has no plan yet.

        Raises:
            ConfigurationError: A stored line is not a valid plan.
        """
        versions = self.versions(week_start)
        return versions[-1] if versions else None

    def add(self, plan: WeekPlan, author: PlanAuthor, created_at: dt.datetime) -> StoredPlan:
        """Store a new version of a week's plan.

        Args:
            plan: The plan.
            author: Who made it.
            created_at: When, with the time zone.

        Returns:
            The stored version.

        Raises:
            ConfigurationError: A stored line of that week is not a valid plan, or the
                plan cannot be written.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._lock.held():
            stored = StoredPlan(
                version=len(self.versions(plan.week_start)) + 1,
                created_at=created_at,
                author=author,
                plan=plan,
            )
            try:
                self._dir.mkdir(parents=True, exist_ok=True)
                with self._path(plan.week_start).open("a", encoding="utf-8") as plans:
                    plans.write(stored.model_dump_json() + "\n")
            except OSError as error:
                raise ConfigurationError(f"Cannot store the plan: {error}") from error
        return stored

    def _path(self, week_start: dt.date) -> Path:
        """Find the file of a week.

        Args:
            week_start: Monday of the week.

        Returns:
            Its path.
        """
        return self._dir / f"{week_start.isoformat()}.jsonl"
