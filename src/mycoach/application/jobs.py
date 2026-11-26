"""Jobs: the slow operations, run in the background while a client polls them.

A job starts at once and runs in a thread of the server; its state is stored under the
data directory after every change, so a client finds it again after closing the screen.
One job of each kind runs at a time: starting one while another of its kind runs returns
the running one, so a double tap starts nothing twice. A job left running by a server
that stopped is failed when it is next read or when a job of its kind starts.
"""

import datetime as dt
import logging
import threading
import uuid
from collections.abc import Callable
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from mycoach.application.plans import WeekProposal, propose_next_week
from mycoach.application.settings import data_directory, write_lock
from mycoach.errors import JobInterruptedError, JobNotFoundError, MyCoachError
from mycoach.job_store import JobStatus as JobStatus
from mycoach.job_store import LocalJobStore, StoredJob

LOGGER = logging.getLogger(__name__)
"""Logs the jobs that fail."""

INTERRUPTED = "the server stopped while this ran: start it again"
"""What a job left running by a server that stopped is failed with."""

UNEXPECTED_ERROR = "Exception"
"""Error type recorded for a failure that is not a domain error, a bug."""


class JobKind(StrEnum):
    """Which operation a job runs."""

    WEEK_PROPOSAL = "week_proposal"


class JobFailure(BaseModel):
    """Why a job failed.

    Attributes:
        error_type: The name of the domain error, or `Exception` for a bug.
        detail: The error, in words.
    """

    model_config = ConfigDict(frozen=True)

    error_type: str
    detail: str


class WeekProposalJob(BaseModel):
    """A job proposing next week.

    Attributes:
        job_id: Its identifier, to poll it.
        status: Where it is.
        started_at: When it started, with the time zone.
        finished_at: When it ended, None while it runs.
        result: The proposal and the week stored, once it succeeded.
        failure: Why it failed, once it failed.
    """

    model_config = ConfigDict(frozen=True)

    job_id: str
    status: JobStatus
    started_at: dt.datetime
    finished_at: dt.datetime | None
    result: WeekProposal | None
    failure: JobFailure | None


class JobRunner:
    """Starts jobs in threads of this process and records what came of them."""

    def __init__(self) -> None:
        """Start with no job running."""
        self._guard = threading.Lock()
        self._threads: dict[str, threading.Thread] = {}

    def start(self, kind: JobKind, operation: Callable[[], BaseModel]) -> StoredJob:
        """Start a job, or return the one of its kind already running.

        Args:
            kind: Which operation.
            operation: The operation, run in a thread; it returns a typed record.

        Returns:
            The job, running.

        Raises:
            ConfigurationError: A job file cannot be read or written.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._guard:
            store = _store()
            running = [
                self._settled(store, job)
                for job in store.all()
                if job.kind == kind and job.status is JobStatus.RUNNING
            ]
            still_running = [job for job in running if job.status is JobStatus.RUNNING]
            if still_running:
                return still_running[0]
            job = StoredJob(
                job_id=str(uuid.uuid4()),
                kind=kind,
                status=JobStatus.RUNNING,
                started_at=dt.datetime.now().astimezone(),
                finished_at=None,
                result=None,
                error_type=None,
                error=None,
            )
            store.save(job)
            thread = threading.Thread(
                target=self._run, args=(job, operation), name=f"job-{kind}", daemon=True
            )
            self._threads[job.job_id] = thread
            thread.start()
        return job

    def get(self, job_id: str) -> StoredJob:
        """Read a job, failing it if it was left running by a server that stopped.

        Args:
            job_id: Its identifier.

        Returns:
            The job.

        Raises:
            JobNotFoundError: No job has this identifier.
            ConfigurationError: A job file cannot be read or written.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._guard:
            store = _store()
            return self._settled(store, store.get(job_id))

    def wait(self, job_id: str, timeout_seconds: float) -> None:
        """Wait until a job of this process ends, or the timeout passes.

        Args:
            job_id: Its identifier.
            timeout_seconds: How long to wait at most.
        """
        with self._guard:
            thread = self._threads.get(job_id)
        if thread is not None:
            thread.join(timeout_seconds)

    def _settled(self, store: LocalJobStore, job: StoredJob) -> StoredJob:
        """Fail a job marked running that no thread of this process runs.

        The caller holds the guard.

        Args:
            store: The job store.
            job: The job.

        Returns:
            The job, failed if it was left running.
        """
        is_orphan = job.status is JobStatus.RUNNING and job.job_id not in self._threads
        if not is_orphan:
            return job
        failed = _failed(job, JobInterruptedError.__name__, INTERRUPTED)
        store.save(failed)
        return failed

    def _run(self, job: StoredJob, operation: Callable[[], BaseModel]) -> None:
        """Run a job's operation and store what came of it.

        Args:
            job: The job, running.
            operation: The operation.
        """
        try:
            result = operation()
        except MyCoachError as error:
            LOGGER.warning("Job %s failed: %s", job.job_id, error)
            finished = _failed(job, type(error).__name__, str(error))
        except Exception as error:
            LOGGER.exception("Job %s failed with a bug", job.job_id)
            finished = _failed(job, UNEXPECTED_ERROR, str(error))
        else:
            finished = job.model_copy(
                update={
                    "status": JobStatus.SUCCEEDED,
                    "finished_at": dt.datetime.now().astimezone(),
                    "result": result.model_dump(mode="json"),
                }
            )
        try:
            _store().save(finished)
        except MyCoachError:
            LOGGER.exception("Job %s ended but could not be stored", job.job_id)
        finally:
            with self._guard:
                self._threads.pop(job.job_id, None)


RUNNER = JobRunner()
"""The jobs of this process. The server is one process, so one runner."""


def start_week_proposal() -> WeekProposalJob:
    """Start proposing next week, or return the proposal already running.

    Returns:
        The job, running.

    Raises:
        ConfigurationError: A job file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    return _week_proposal_job(RUNNER.start(JobKind.WEEK_PROPOSAL, propose_next_week))


def week_proposal_job(job_id: str) -> WeekProposalJob:
    """Read a job proposing next week.

    Args:
        job_id: Its identifier.

    Returns:
        The job.

    Raises:
        JobNotFoundError: No week proposal has this identifier.
        ConfigurationError: A job file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    job = RUNNER.get(job_id)
    if job.kind != JobKind.WEEK_PROPOSAL:
        raise JobNotFoundError(f"no week proposal has the identifier {job_id!r}")
    return _week_proposal_job(job)


def _week_proposal_job(job: StoredJob) -> WeekProposalJob:
    """Give a stored week proposal job its typed result.

    Args:
        job: The stored job.

    Returns:
        The typed job.
    """
    failure = (
        None
        if job.error_type is None or job.error is None
        else JobFailure(error_type=job.error_type, detail=job.error)
    )
    return WeekProposalJob(
        job_id=job.job_id,
        status=job.status,
        started_at=job.started_at,
        finished_at=job.finished_at,
        result=None if job.result is None else WeekProposal.model_validate(job.result),
        failure=failure,
    )


def _failed(job: StoredJob, error_type: str, error: str) -> StoredJob:
    """Mark a job failed now.

    Args:
        job: The job.
        error_type: The name of the error it failed with.
        error: That error, in words.

    Returns:
        The job, failed.
    """
    return job.model_copy(
        update={
            "status": JobStatus.FAILED,
            "finished_at": dt.datetime.now().astimezone(),
            "error_type": error_type,
            "error": error,
        }
    )


def _store() -> LocalJobStore:
    """Open the job store of the data directory.

    Returns:
        The store.
    """
    return LocalJobStore(data_directory(), write_lock())
