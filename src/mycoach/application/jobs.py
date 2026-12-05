"""Jobs: the slow operations, run in the background while a client polls them.

A job is stored when it is asked for, when it starts and when it ends, so a client polls
it by its identifier, or finds the latest one of its kind again after closing the screen.

Jobs of one kind run one at a time, in the order they were asked for, in a worker thread
of the server; jobs of different kinds run side by side, so a message never waits behind
a week proposal. Asking for a week proposal or a fetch while one of its kind is queued or
running returns that one, so a double tap starts nothing twice. Messages queue instead,
each named by the identifier the client gives it, so sending the same message again
returns its job.

One server process owns the jobs of a data directory. A job stored as queued or running
that this process does not hold was left by a server that stopped. On the runner's first
use, every such message not yet processed is queued again, in the order it was sent,
before anything new, since it is saved in the journal; any other such job is failed, and
the client asks for it again.

Locks are always taken in one order: the runner's guard, then the write lock.
"""

import datetime as dt
import logging
import threading
import time
import uuid
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import Any

from pydantic import AwareDatetime, BaseModel, ConfigDict, JsonValue, ValidationError

from mycoach.application.auto_replan import Watched, replan_after
from mycoach.application.fetching import FetchedActivities, FetchWindow, fetch_activities
from mycoach.application.messages import (
    MessageResult,
    is_processed,
    process_message,
    receive_message,
    saved_message,
)
from mycoach.application.plans import WeekProposal, propose_next_week
from mycoach.application.replanning import WeekReplan, replan_this_week
from mycoach.application.settings import data_directory, write_lock
from mycoach.errors import (
    NO_VALUES,
    ConfigurationError,
    ErrorValues,
    JobIdentifierTakenError,
    JobInterruptedError,
    JobNotFoundError,
    JobPendingError,
    MessageProcessedError,
    MyCoachError,
)
from mycoach.facts import AthleteMessage
from mycoach.job_store import JobKind as JobKind
from mycoach.job_store import JobStatus as JobStatus
from mycoach.job_store import LocalJobStore, StoredJob

LOGGER = logging.getLogger(__name__)
"""Logs the jobs that fail."""

INTERRUPTED = "the server stopped before this ended: ask for it again"
"""What a job left queued or running by a server that stopped is failed with."""

UNEXPECTED_ERROR = "Exception"
"""Error type recorded for a failure that is not a domain error, a bug."""

PENDING = frozenset({JobStatus.QUEUED, JobStatus.RUNNING})
"""Statuses of a job that has not ended."""

Operation = Callable[[], BaseModel]
"""An operation a job runs: it returns a typed record."""


class JobFailure(BaseModel):
    """Why a job failed.

    Attributes:
        error_type: The name of the domain error, or `Exception` for a bug.
        detail: The error, in words.
        values: What the error names, typed.
    """

    model_config = ConfigDict(frozen=True)

    error_type: str
    detail: str
    values: ErrorValues


class TypedJob[ResultT: BaseModel](BaseModel):
    """A job with the typed result of its operation.

    Attributes:
        job_id: Its identifier, to poll it.
        status: Where it is.
        asked_at: When it was asked for, with the server's time zone.
        finished_at: When it ended, None until then.
        result: What the operation returned, once it succeeded.
        failure: Why it failed, once it failed.
    """

    model_config = ConfigDict(frozen=True)

    job_id: str
    status: JobStatus
    asked_at: AwareDatetime
    finished_at: AwareDatetime | None
    result: ResultT | None
    failure: JobFailure | None


@dataclass(frozen=True)
class _Pending:
    """A job waiting for its worker.

    Attributes:
        job: The job, queued.
        store: The store it was asked for in, where its end is written.
        operation: What it runs.
    """

    job: StoredJob
    store: LocalJobStore
    operation: Operation


class JobRunner:
    """Queues jobs per kind, runs each kind in its own worker thread, records what came of them.

    The end of a job that could not be stored is kept in memory, and written when the
    job is next seen; a handful at most, for one athlete.
    """

    def __init__(self) -> None:
        """Start with no job."""
        self._guard = threading.Lock()
        self._queues: dict[JobKind, deque[_Pending]] = {kind: deque() for kind in JobKind}
        self._workers: dict[JobKind, threading.Thread] = {}
        self._held: set[str] = set()
        self._unsaved: dict[str, StoredJob] = {}
        self._recovered = False

    def start_once(
        self, kind: JobKind, operation: Operation, inputs: JsonValue | None = None
    ) -> StoredJob:
        """Ask for a job, or return the one of its kind already queued or running.

        One job of a kind runs at a time. A pending one is returned only when it was asked
        for with the same inputs, so a client never waits for work it did not ask for.

        Args:
            kind: Which operation.
            operation: The operation.
            inputs: What it is asked for with, kept on the job; None when it takes nothing.

        Returns:
            The job, queued or running.

        Raises:
            JobPendingError: A job of its kind is pending with other inputs.
            ConfigurationError: A job file cannot be read or written.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._guard:
            store = self._open()
            pending = [
                job
                for job in (self._settled(store, job) for job in store.all() if job.kind is kind)
                if job.status in PENDING
            ]
            if pending and pending[0].inputs != inputs:
                raise JobPendingError(
                    f"A {kind.value} asked for other inputs is queued or running:"
                    " ask again once it ends"
                )
            if pending:
                return pending[0]
            return self._queue(store, kind, str(uuid.uuid4()), operation, inputs)

    def start_follow_up(self, kind: JobKind, operation: Operation) -> StoredJob:
        """Ask for a job after the one running, or join the one already waiting.

        A job that runs reads its inputs when it starts, so one waiting job covers every
        change made before it starts; one running may have read them too early.

        Args:
            kind: Which operation.
            operation: The operation.

        Returns:
            The job waiting, new or already there.

        Raises:
            ConfigurationError: A job file cannot be read or written.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._guard:
            store = self._open()
            waiting = [
                job
                for job in (self._settled(store, job) for job in store.all() if job.kind is kind)
                if job.status is JobStatus.QUEUED
            ]
            if waiting:
                return waiting[0]
            return self._queue(store, kind, str(uuid.uuid4()), operation)

    def enqueue(self, kind: JobKind, job_id: str, prepare: Callable[[], Operation]) -> StoredJob:
        """Queue a job named by its identifier, or return the job that already has it.

        Args:
            kind: Which operation.
            job_id: The identifier the client gave, a UUID.
            prepare: Run once, only when the job is new, before it is queued; it saves
                what must never be lost and returns the operation.

        Returns:
            The job.

        Raises:
            JobNotFoundError: The identifier is not a UUID.
            JobIdentifierTakenError: A job of another kind has the identifier.
            ConfigurationError: A job file cannot be read or written.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._guard:
            store = self._open()
            try:
                existing = store.get(job_id)
            except JobNotFoundError:
                operation = prepare()
                return self._queue(store, kind, job_id, operation)
            if existing.kind is not kind:
                raise JobIdentifierTakenError(f"a {existing.kind} job has the identifier {job_id}")
            return self._settled(store, existing)

    def get(self, job_id: str) -> StoredJob:
        """Read a job, failing it if it was left pending by a server that stopped.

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
            store = self._open()
            return self._settled(store, store.get(job_id))

    def latest(self, kind: JobKind) -> StoredJob:
        """Read the job of a kind asked for last.

        Args:
            kind: Which operation.

        Returns:
            The job.

        Raises:
            JobNotFoundError: No job of this kind was ever asked for.
            ConfigurationError: A job file cannot be read or written.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._guard:
            store = self._open()
            jobs = [job for job in store.all() if job.kind is kind]
            if not jobs:
                raise JobNotFoundError(f"no {kind} job was asked for yet")
            return self._settled(store, jobs[-1])

    def _open(self) -> LocalJobStore:
        """Open the job store, taking back on first use what a stopped server left.

        The caller holds the guard.

        Returns:
            The store.
        """
        store = _store()
        if not self._recovered:
            for job in store.all():
                if job.status in PENDING:
                    self._settled(store, job)
            self._recovered = True
        return store

    def join_all(self, timeout_seconds: float) -> bool:
        """Wait until every job of this process has ended, or the timeout passes.

        Args:
            timeout_seconds: How long to wait at most, for all of them.

        Returns:
            True when no job is left queued or running.
        """
        deadline = time.monotonic() + timeout_seconds
        while True:
            with self._guard:
                workers = list(self._workers.values())
            if not workers:
                return True
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            for worker in workers:
                worker.join(remaining)

    def _queue(
        self,
        store: LocalJobStore,
        kind: JobKind,
        job_id: str,
        operation: Operation,
        inputs: JsonValue | None = None,
    ) -> StoredJob:
        """Store a new job as queued and make sure a worker runs its kind.

        The caller holds the guard.

        Args:
            store: The job store.
            kind: Which operation.
            job_id: Its identifier.
            operation: What it runs.
            inputs: What it was asked for with, kept on the job.

        Returns:
            The job, queued.
        """
        job = StoredJob(
            job_id=job_id,
            kind=kind,
            status=JobStatus.QUEUED,
            asked_at=dt.datetime.now().astimezone(),
            finished_at=None,
            result=None,
            error_type=None,
            error=None,
            inputs=inputs,
        )
        store.save(job)
        self._hold(store, job, operation)
        return job

    def _hold(self, store: LocalJobStore, job: StoredJob, operation: Operation) -> None:
        """Put a stored queued job in its kind's queue and make sure a worker runs it.

        The caller holds the guard.

        Args:
            store: The job store.
            job: The job, queued.
            operation: What it runs.
        """
        kind = job.kind
        self._held.add(job.job_id)
        self._queues[kind].append(_Pending(job=job, store=store, operation=operation))
        if kind not in self._workers:
            worker = threading.Thread(
                target=self._work, args=(kind,), name=f"jobs-{kind}", daemon=True
            )
            self._workers[kind] = worker
            worker.start()

    def _work(self, kind: JobKind) -> None:
        """Run the queued jobs of a kind one after the other, until none is left.

        A job that breaks the worker itself is failed, and the next one runs.

        Args:
            kind: Which operation.
        """
        while True:
            with self._guard:
                queue = self._queues[kind]
                if not queue:
                    del self._workers[kind]
                    return
                pending = queue.popleft()
            try:
                running = StoredJob.model_validate(
                    {**pending.job.model_dump(), "status": JobStatus.RUNNING}
                )
                self._save(pending.store, running)
                self._save(pending.store, _outcome(running, pending.operation))
            except Exception as error:
                LOGGER.exception("Job %s broke its worker", pending.job.job_id)
                self._save(
                    pending.store, _failed(pending.job, UNEXPECTED_ERROR, str(error), NO_VALUES)
                )
            finally:
                with self._guard:
                    self._held.discard(pending.job.job_id)

    def _save(self, store: LocalJobStore, job: StoredJob) -> None:
        """Store a job's new state, keeping it in memory while it cannot be stored.

        The guard is held across the write, so a reader never writes an older state
        over it.

        Args:
            store: The job store.
            job: The job.
        """
        with self._guard:
            try:
                store.save(job)
            except Exception:
                LOGGER.exception("Job %s could not be stored as %s", job.job_id, job.status)
                self._unsaved[job.job_id] = job
            else:
                self._unsaved.pop(job.job_id, None)

    def _settled(self, store: LocalJobStore, job: StoredJob) -> StoredJob:
        """Give a job's latest state, failing it if a server that stopped left it pending.

        The caller holds the guard.

        Args:
            store: The job store.
            job: The job as stored.

        Returns:
            The job: its state kept in memory, written now if it can be; queued again
            if it is a message left unprocessed; failed if it was left pending
            otherwise; or as stored.
        """
        unsaved = self._unsaved.get(job.job_id)
        if unsaved is not None:
            store.save(unsaved)
            del self._unsaved[job.job_id]
            return unsaved
        is_orphan = job.status in PENDING and job.job_id not in self._held
        if not is_orphan:
            return job
        message = saved_message(job.job_id) if job.kind is JobKind.MESSAGE else None
        if message is not None and not is_processed(message.message_id):
            queued = StoredJob.model_validate({**job.model_dump(), "status": JobStatus.QUEUED})
            store.save(queued)
            self._hold(store, queued, _watched_message(self, message))
            return queued
        failed = _failed(job, JobInterruptedError.__name__, INTERRUPTED, NO_VALUES)
        store.save(failed)
        return failed


def start_week_proposal(runner: JobRunner) -> TypedJob[WeekProposal]:
    """Ask for next week, or return the proposal already queued or running.

    Args:
        runner: The jobs of the server.

    Returns:
        The job.

    Raises:
        ConfigurationError: A job file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    return _typed(runner.start_once(JobKind.WEEK_PROPOSAL, propose_next_week), WeekProposal)


def start_week_replan(runner: JobRunner) -> TypedJob[WeekReplan]:
    """Ask for the rest of this week again, or return the one already queued or running.

    Args:
        runner: The jobs of the server.

    Returns:
        The job.

    Raises:
        ConfigurationError: A job file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    return _typed(runner.start_once(JobKind.WEEK_REPLAN, replan_this_week), WeekReplan)


def start_fetch(runner: JobRunner, window: FetchWindow) -> TypedJob[FetchedActivities]:
    """Ask for the activities of a window, without their original files.

    Two fetches never run at once. The fetch already queued or running is returned when
    it reads the same days, as a double tap asks.

    Args:
        runner: The jobs of the server.
        window: The days to fetch.

    Returns:
        The job.

    Raises:
        JobPendingError: Another fetch, of other days, is queued or running.
        ConfigurationError: A job file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    operation = partial(
        replan_after,
        partial(fetch_activities, window.since, window.until),
        partial(start_follow_up_replan, runner),
        Watched.DEPARTURES,
    )
    job = runner.start_once(JobKind.FETCH, operation, window.model_dump(mode="json"))
    return _typed(job, FetchedActivities)


def send_message_job(runner: JobRunner, message_id: str, text: str) -> TypedJob[MessageResult]:
    """Save a message at once and queue its processing, or return the job of that message.

    Args:
        runner: The jobs of the server.
        message_id: The identifier the client gave the message, a UUID.
        text: The athlete's words.

    Returns:
        The job of the message.

    Raises:
        JobNotFoundError: The identifier is not a UUID.
        ConfigurationError: The journal or a job file cannot be written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """

    def prepare() -> Operation:
        """Save the message, so it is never lost, and give what processes it.

        Returns:
            The operation; it refuses a message already processed, whose job is gone.
        """
        message = receive_message(message_id, text)
        if is_processed(message.message_id):
            return lambda: _already_processed(message.message_id)
        return _watched_message(runner, message)

    return _typed(runner.enqueue(JobKind.MESSAGE, message_id, prepare), MessageResult)


def start_follow_up_replan(runner: JobRunner) -> TypedJob[WeekReplan]:
    """Ask for the rest of this week again after a change, or join the one waiting.

    Args:
        runner: The jobs of the server.

    Returns:
        The job waiting.

    Raises:
        ConfigurationError: A job file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    return _typed(runner.start_follow_up(JobKind.WEEK_REPLAN, replan_this_week), WeekReplan)


def _watched_message(runner: JobRunner, message: AthleteMessage) -> Operation:
    """Give what processes a message, then plans the week again if it departs from it.

    Args:
        runner: The jobs of the server.
        message: The message, saved.

    Returns:
        The operation.
    """
    return partial(
        replan_after,
        partial(process_message, message),
        partial(start_follow_up_replan, runner),
        Watched.DEPARTURES,
    )


def _already_processed(message_id: str) -> MessageResult:
    """Refuse to process a message again.

    Args:
        message_id: The message.

    Raises:
        MessageProcessedError: Always: its facts are already recorded.
    """
    raise MessageProcessedError(
        f"message {message_id} was already processed: its facts are in the list"
    )


def job_of[ResultT: BaseModel](
    runner: JobRunner, kind: JobKind, job_id: str, result_type: type[ResultT]
) -> TypedJob[ResultT]:
    """Read a job of a kind.

    Args:
        runner: The jobs of the server.
        kind: Which operation it must run.
        job_id: Its identifier.
        result_type: The record its operation returns.

    Returns:
        The job.

    Raises:
        JobNotFoundError: No job of this kind has this identifier.
        ConfigurationError: A job file cannot be read or written, or its result is not
            of the type given.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    job = runner.get(job_id)
    if job.kind is not kind:
        raise JobNotFoundError(f"no {kind} job has the identifier {job_id!r}")
    return _typed(job, result_type)


def latest_job_of[ResultT: BaseModel](
    runner: JobRunner, kind: JobKind, result_type: type[ResultT]
) -> TypedJob[ResultT]:
    """Read the job of a kind asked for last, pending or ended.

    Args:
        runner: The jobs of the server.
        kind: Which operation.
        result_type: The record its operation returns.

    Returns:
        The job.

    Raises:
        JobNotFoundError: No job of this kind was ever asked for.
        ConfigurationError: A job file cannot be read or written, or its result is not
            of the type given.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    return _typed(runner.latest(kind), result_type)


def _typed[ResultT: BaseModel](job: StoredJob, result_type: type[ResultT]) -> TypedJob[ResultT]:
    """Give a stored job its typed result.

    Args:
        job: The stored job.
        result_type: The record its operation returns.

    Returns:
        The typed job.

    Raises:
        ConfigurationError: Its result is not of the type given, as an older version of
            the product may have stored it.
    """
    try:
        result = None if job.result is None else result_type.model_validate(job.result)
    except ValidationError as error:
        raise ConfigurationError(f"The result of job {job.job_id} is not valid: {error}") from error
    failure = (
        JobFailure(
            error_type=job.error_type,
            detail=job.error,
            values=NO_VALUES if job.error_values is None else job.error_values,
        )
        if job.status is JobStatus.FAILED and job.error_type is not None and job.error is not None
        else None
    )
    fields: dict[str, Any] = {
        "job_id": job.job_id,
        "status": job.status,
        "asked_at": job.asked_at,
        "finished_at": job.finished_at,
        "result": result,
        "failure": failure,
    }
    return TypedJob[result_type].model_validate(fields)  # type: ignore[valid-type]


def _outcome(job: StoredJob, operation: Operation) -> StoredJob:
    """Run a job's operation and give the job as it ended.

    Args:
        job: The job, running.
        operation: The operation.

    Returns:
        The job, succeeded with the operation's result, or failed with its error.
    """
    try:
        result = operation().model_dump(mode="json")
    except MyCoachError as error:
        LOGGER.warning("Job %s failed: %s", job.job_id, error)
        return _failed(job, type(error).__name__, str(error), error.values)
    except Exception as error:
        LOGGER.exception("Job %s failed with a bug", job.job_id)
        return _failed(job, UNEXPECTED_ERROR, str(error), NO_VALUES)
    return StoredJob.model_validate(
        {
            **job.model_dump(),
            "status": JobStatus.SUCCEEDED,
            "finished_at": dt.datetime.now().astimezone(),
            "result": result,
        }
    )


def _failed(job: StoredJob, error_type: str, error: str, values: ErrorValues) -> StoredJob:
    """Mark a job failed now.

    Args:
        job: The job.
        error_type: The name of the error it failed with.
        error: That error, in words.
        values: What that error names, typed.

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
            "error_values": values,
        }
    )


def _store() -> LocalJobStore:
    """Open the job store of the data directory.

    Returns:
        The store.
    """
    return LocalJobStore(data_directory(), write_lock())
