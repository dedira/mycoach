"""Jobs: the slow operations, run in the background while a client polls them.

A job starts at once and runs in a thread of the server. It is stored when it starts and
when it ends, so a client polls it by its identifier, or finds the latest one of its kind
again after closing the screen. One job of each kind runs at a time: starting one while
another of its kind runs returns the running one, so a double tap starts nothing twice.

One server process owns the jobs of a data directory. A job stored as running that no
thread of the process runs was left by a server that stopped: it is failed when it is
next read, or when a job of its kind starts.

Locks are always taken in one order: the runner's guard, then the write lock. A job's
thread takes the guard only once its final write is done.
"""

import datetime as dt
import logging
import threading
import uuid
from collections.abc import Callable

from pydantic import AwareDatetime, BaseModel, ConfigDict, ValidationError

from mycoach.application.plans import WeekProposal, propose_next_week
from mycoach.application.settings import data_directory, write_lock
from mycoach.errors import ConfigurationError, JobInterruptedError, JobNotFoundError, MyCoachError
from mycoach.job_store import JobKind as JobKind
from mycoach.job_store import JobStatus as JobStatus
from mycoach.job_store import LocalJobStore, StoredJob

LOGGER = logging.getLogger(__name__)
"""Logs the jobs that fail."""

INTERRUPTED = "the server stopped while this ran: start it again"
"""What a job left running by a server that stopped is failed with."""

UNEXPECTED_ERROR = "Exception"
"""Error type recorded for a failure that is not a domain error, a bug."""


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
        started_at: When it started, with the server's time zone.
        finished_at: When it ended, None while it runs.
        result: The proposal and the week stored, once it succeeded.
        failure: Why it failed, once it failed.
    """

    model_config = ConfigDict(frozen=True)

    job_id: str
    status: JobStatus
    started_at: AwareDatetime
    finished_at: AwareDatetime | None
    result: WeekProposal | None
    failure: JobFailure | None


class JobRunner:
    """Starts jobs in threads of this process and records what came of them.

    The end of a job that could not be stored is kept in memory, and written when the
    job is next seen; a handful at most, for one athlete.
    """

    def __init__(self) -> None:
        """Start with no job running."""
        self._guard = threading.Lock()
        self._threads: dict[str, threading.Thread] = {}
        self._unsaved: dict[str, StoredJob] = {}

    def start(self, kind: JobKind, operation: Callable[[], BaseModel]) -> StoredJob:
        """Start a job, or return the one of its kind already running.

        The job is stored in the data directory of the moment it starts, and its end is
        stored there too.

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
                if job.kind is kind and job.status is JobStatus.RUNNING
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
                target=self._run, args=(store, job, operation), name=f"job-{kind}", daemon=True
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
            if job_id in self._unsaved:
                return self._unsaved[job_id]
            store = _store()
            return self._settled(store, store.get(job_id))

    def latest(self, kind: JobKind) -> StoredJob:
        """Read the job of a kind that started last.

        Args:
            kind: Which operation.

        Returns:
            The job.

        Raises:
            JobNotFoundError: No job of this kind was ever started.
            ConfigurationError: A job file cannot be read or written.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._guard:
            store = _store()
            jobs = [job for job in store.all() if job.kind is kind]
            if not jobs:
                raise JobNotFoundError(f"no {kind} job was started yet")
            latest = jobs[-1]
            return self._settled(store, latest)

    def join_all(self, timeout_seconds: float) -> bool:
        """Wait until every job of this process ends, or the timeout passes.

        Args:
            timeout_seconds: How long to wait at most, for all of them.

        Returns:
            True when none is still running.
        """
        with self._guard:
            threads = list(self._threads.values())
        for thread in threads:
            thread.join(timeout_seconds)
        return not any(thread.is_alive() for thread in threads)

    def _settled(self, store: LocalJobStore, job: StoredJob) -> StoredJob:
        """Fail a job stored as running that no thread of this process runs.

        The caller holds the guard.

        Args:
            store: The job store.
            job: The job.

        Returns:
            The job, failed if it was left running, or its end kept in memory when that
            could not be stored before, written now if it can be.
        """
        unsaved = self._unsaved.get(job.job_id)
        if unsaved is not None:
            store.save(unsaved)
            del self._unsaved[job.job_id]
            return unsaved
        is_orphan = job.status is JobStatus.RUNNING and job.job_id not in self._threads
        if not is_orphan:
            return job
        failed = _failed(job, JobInterruptedError.__name__, INTERRUPTED)
        store.save(failed)
        return failed

    def _run(
        self, store: LocalJobStore, job: StoredJob, operation: Callable[[], BaseModel]
    ) -> None:
        """Run a job's operation and store what came of it where the job started.

        If the end cannot be stored, it is kept in memory and served from there, so the
        job is not mistaken for one left by a server that stopped.

        Args:
            store: The job store of the job.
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
            finished = StoredJob.model_validate(
                {
                    **job.model_dump(),
                    "status": JobStatus.SUCCEEDED,
                    "finished_at": dt.datetime.now().astimezone(),
                    "result": result.model_dump(mode="json"),
                }
            )
        try:
            store.save(finished)
        except Exception:
            LOGGER.exception("Job %s ended but could not be stored", job.job_id)
            with self._guard:
                self._unsaved[job.job_id] = finished
        finally:
            with self._guard:
                self._threads.pop(job.job_id, None)


def start_week_proposal(runner: JobRunner) -> WeekProposalJob:
    """Start proposing next week, or return the proposal already running.

    Args:
        runner: The jobs of the server.

    Returns:
        The job, running.

    Raises:
        ConfigurationError: A job file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    return _week_proposal_job(runner.start(JobKind.WEEK_PROPOSAL, propose_next_week))


def week_proposal_job(runner: JobRunner, job_id: str) -> WeekProposalJob:
    """Read a job proposing next week.

    Args:
        runner: The jobs of the server.
        job_id: Its identifier.

    Returns:
        The job.

    Raises:
        JobNotFoundError: No week proposal has this identifier.
        ConfigurationError: A job file cannot be read or written, or its result is not
            a week proposal.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    job = runner.get(job_id)
    if job.kind is not JobKind.WEEK_PROPOSAL:
        raise JobNotFoundError(f"no week proposal has the identifier {job_id!r}")
    return _week_proposal_job(job)


def latest_week_proposal(runner: JobRunner) -> WeekProposalJob:
    """Read the week proposal that started last, running or ended.

    Args:
        runner: The jobs of the server.

    Returns:
        The job.

    Raises:
        JobNotFoundError: No week was ever proposed through a job.
        ConfigurationError: A job file cannot be read or written, or its result is not
            a week proposal.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    return _week_proposal_job(runner.latest(JobKind.WEEK_PROPOSAL))


def _week_proposal_job(job: StoredJob) -> WeekProposalJob:
    """Give a stored week proposal job its typed result.

    Args:
        job: The stored job.

    Returns:
        The typed job.

    Raises:
        ConfigurationError: Its result is not a week proposal, as an older version of
            the product may have stored it.
    """
    try:
        result = None if job.result is None else WeekProposal.model_validate(job.result)
    except ValidationError as error:
        raise ConfigurationError(f"The result of job {job.job_id} is not valid: {error}") from error
    failure = (
        JobFailure(error_type=job.error_type, detail=job.error)
        if job.status is JobStatus.FAILED and job.error_type is not None and job.error is not None
        else None
    )
    return WeekProposalJob(
        job_id=job.job_id,
        status=job.status,
        started_at=job.started_at,
        finished_at=job.finished_at,
        result=result,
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
    return StoredJob.model_validate(
        {
            **job.model_dump(),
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
