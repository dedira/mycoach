"""Local store of the jobs: the slow operations the server runs in the background.

One JSON file per job under the data directory, rewritten all at once when the job ends,
so a client can poll it and find it again after a restart. Its content is personal and
never committed.
"""

import os
import tempfile
import uuid
from enum import StrEnum
from pathlib import Path
from typing import Self

from pydantic import (
    AliasChoices,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    ValidationError,
    model_validator,
)

from mycoach.errors import ConfigurationError, ErrorValues, JobNotFoundError
from mycoach.write_lock import WriteLock

JOBS_DIR = "jobs"
"""Folder of the jobs under the data directory."""

JOB_SUFFIX = ".json"
"""Suffix of a job file, after its identifier."""

REWRITE_SUFFIX = ".rewrite"
"""Suffix of the copy a job is written to before it replaces the job file."""


class JobKind(StrEnum):
    """Which operation a job runs."""

    WEEK_PROPOSAL = "week_proposal"
    WEEK_REPLAN = "week_replan"
    MESSAGE = "message"
    FETCH = "fetch"


class JobStatus(StrEnum):
    """Where a job is."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class StoredJob(BaseModel):
    """A job as stored.

    Attributes:
        job_id: Its identifier, a UUID.
        kind: Which operation it runs.
        status: Where it is.
        asked_at: When it was asked for, with the time zone; read from `started_at` in
            the files of the first version.
        finished_at: When it ended, None while it runs.
        result: What the operation returned, as JSON, once it succeeded.
        error_type: The name of the domain error it failed with, once it failed.
        error: That error, in words.
        error_values: What that error names, typed; None in the files of earlier versions.
        inputs: What it was asked for with, as JSON, such as the days of a fetch; None
            for an operation that takes nothing, and in the files of earlier versions.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", validate_by_name=True)

    job_id: str
    kind: JobKind
    status: JobStatus
    asked_at: AwareDatetime = Field(validation_alias=AliasChoices("asked_at", "started_at"))
    finished_at: AwareDatetime | None
    result: JsonValue | None
    error_type: str | None
    error: str | None
    error_values: ErrorValues | None = None
    inputs: JsonValue | None = None

    @model_validator(mode="after")
    def _fits_its_status(self) -> Self:
        """Check that a job holds exactly what its status says it has.

        Returns:
            The job.

        Raises:
            ValueError: A queued or running job has an end, a result or an error; an
                ended one has no end; a succeeded one has no result; a failed one has no
                error.
        """
        has_error = self.error_type is not None and self.error is not None
        is_pending = (
            self.finished_at is None
            and self.result is None
            and self.error_type is None
            and self.error is None
        )
        expected = {
            JobStatus.QUEUED: is_pending,
            JobStatus.RUNNING: is_pending,
            JobStatus.SUCCEEDED: self.finished_at is not None
            and self.result is not None
            and self.error_type is None,
            JobStatus.FAILED: self.finished_at is not None and has_error and self.result is None,
        }
        if not expected[self.status]:
            raise ValueError(f"a {self.status} job does not hold what its status says")
        return self


class LocalJobStore:
    """Writes and reads the jobs, one file each."""

    def __init__(self, data_dir: Path, lock: WriteLock) -> None:
        """Set the jobs folder and the lock its writes take.

        Args:
            data_dir: Data directory, such as `data/`.
            lock: The write lock of the data directory.
        """
        self._dir = data_dir / JOBS_DIR
        self._lock = lock

    def save(self, job: StoredJob) -> None:
        """Write a job, replacing what was stored for it, all at once.

        Args:
            job: The job.

        Raises:
            ConfigurationError: The file cannot be written.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        target = self._path(job.job_id)
        with self._lock.held():
            try:
                self._dir.mkdir(parents=True, exist_ok=True)
                descriptor, name = tempfile.mkstemp(
                    dir=self._dir, prefix=target.name, suffix=REWRITE_SUFFIX
                )
            except OSError as error:
                raise ConfigurationError(f"Cannot write the job {job.job_id}: {error}") from error
            copy = Path(name)
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8") as rewritten:
                    rewritten.write(job.model_dump_json())
                    rewritten.flush()
                    os.fsync(rewritten.fileno())
                copy.replace(target)
            except OSError as error:
                copy.unlink(missing_ok=True)
                raise ConfigurationError(f"Cannot write the job {job.job_id}: {error}") from error

    def get(self, job_id: str) -> StoredJob:
        """Read one job.

        Args:
            job_id: Its identifier.

        Returns:
            The job.

        Raises:
            JobNotFoundError: No job has this identifier.
            ConfigurationError: The job file is not valid.
        """
        path = self._path(job_id)
        if not path.is_file():
            raise JobNotFoundError(f"no job has the identifier {job_id!r}")
        return self._read(path)

    def all(self) -> list[StoredJob]:
        """Read every job.

        A job file that cannot be read stops this, with its name in the error: remove it
        to go on.

        Returns:
            The jobs, oldest start first.

        Raises:
            ConfigurationError: A job file is not valid.
        """
        if not self._dir.is_dir():
            return []
        jobs = [self._read(path) for path in self._dir.glob(f"*{JOB_SUFFIX}")]
        return sorted(jobs, key=lambda job: job.asked_at)

    def _path(self, job_id: str) -> Path:
        """Find the file of a job, refusing anything but a UUID as its name.

        Args:
            job_id: Its identifier.

        Returns:
            Its path.

        Raises:
            JobNotFoundError: The identifier is not a UUID, so no job has it.
        """
        try:
            canonical = str(uuid.UUID(job_id))
        except ValueError:
            raise JobNotFoundError(f"no job has the identifier {job_id!r}") from None
        return self._dir / f"{canonical}{JOB_SUFFIX}"

    def _read(self, path: Path) -> StoredJob:
        """Read and validate one job file.

        Args:
            path: The file.

        Returns:
            The job.

        Raises:
            ConfigurationError: The file cannot be read or is not a valid job.
        """
        try:
            return StoredJob.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValidationError) as error:
            raise ConfigurationError(f"Invalid job file {path}: {error}") from error
