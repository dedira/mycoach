"""Tests of the job runner: one job of each kind at a time, its outcome, a server restart."""

import datetime as dt
import json
import threading
import time
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import BaseModel, ConfigDict, JsonValue

from mycoach.application.jobs import JobKind, JobRunner
from mycoach.application.settings import DATA_DIR_ENV
from mycoach.errors import (
    JobIdentifierTakenError,
    JobInterruptedError,
    JobNotFoundError,
    JobPendingError,
    LanguageModelUnavailableError,
)
from mycoach.facts import AthleteMessage
from mycoach.job_store import JOBS_DIR, JobStatus, LocalJobStore, StoredJob
from mycoach.write_lock import WriteLock

WAIT_SECONDS = 10.0
"""How long a test waits for a job thread, far more than it needs."""

ORPHAN_ID = "00000000-0000-4000-8000-000000000001"
"""Identifier of a job left running by a server that stopped."""

FIRST_ID = "00000000-0000-4000-8000-000000000002"
"""Identifier of the first named job."""

SECOND_ID = "00000000-0000-4000-8000-000000000003"
"""Identifier of the second named job."""

POLL_SECONDS = 0.01
"""How often a test looks at a job while it waits for it."""


class Answer(BaseModel):
    """What the invented operation returns.

    Attributes:
        value: A value.
    """

    model_config = ConfigDict(frozen=True)

    value: int


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the product at an empty data directory.

    Args:
        tmp_path: Temporary folder.
        monkeypatch: Pytest helper to change the environment.

    Returns:
        The data directory.
    """
    data = tmp_path / "data"
    monkeypatch.setenv(DATA_DIR_ENV, str(data))
    return data


def test_a_job_runs_in_the_background_and_keeps_its_result(data_dir: Path) -> None:
    """Starting answers at once with a running job; it ends with the operation's result."""
    runner = JobRunner()
    release = threading.Event()

    def operation() -> Answer:
        """Wait until released, then answer.

        Returns:
            The answer.
        """
        release.wait(WAIT_SECONDS)
        return Answer(value=7)

    job = runner.start_once(JobKind.WEEK_PROPOSAL, operation)
    assert job.status is JobStatus.QUEUED
    release.set()
    assert runner.join_all(WAIT_SECONDS)

    ended = runner.get(job.job_id)
    assert ended.status is JobStatus.SUCCEEDED
    assert ended.result == {"value": 7}
    assert ended.finished_at is not None


def test_a_second_start_returns_the_running_job(data_dir: Path) -> None:
    """A double tap starts nothing twice: the job of that kind already running comes back."""
    runner = JobRunner()
    release = threading.Event()
    calls: list[int] = []

    def operation() -> Answer:
        """Count the call, wait until released, then answer.

        Returns:
            The answer.
        """
        calls.append(1)
        release.wait(WAIT_SECONDS)
        return Answer(value=1)

    first = runner.start_once(JobKind.WEEK_PROPOSAL, operation)
    second = runner.start_once(JobKind.WEEK_PROPOSAL, operation)
    release.set()
    assert runner.join_all(WAIT_SECONDS)

    assert second.job_id == first.job_id
    assert calls == [1]


def test_a_start_with_other_inputs_is_refused_while_one_is_pending(data_dir: Path) -> None:
    """A pending job comes back only for the same inputs; other inputs wait for it to end."""
    runner = JobRunner()
    release = threading.Event()

    def operation() -> Answer:
        """Wait until released, then answer.

        Returns:
            The answer.
        """
        release.wait(WAIT_SECONDS)
        return Answer(value=1)

    season: JsonValue = {"since": "2025-09-01", "until": "2026-03-15"}
    first = runner.start_once(JobKind.FETCH, operation, season)
    assert (
        runner.start_once(
            JobKind.FETCH, operation, {"since": "2025-09-01", "until": "2026-03-15"}
        ).job_id
        == first.job_id
    )
    with pytest.raises(JobPendingError, match="other inputs"):
        runner.start_once(JobKind.FETCH, operation, {"since": "2026-02-15", "until": "2026-03-15"})
    release.set()
    assert runner.join_all(WAIT_SECONDS)

    assert runner.get(first.job_id).inputs == season


def test_named_jobs_queue_in_order_and_are_asked_for_once(data_dir: Path) -> None:
    """Jobs of one kind run one after the other; a known identifier returns its job."""
    runner = JobRunner()
    order: list[int] = []
    prepared: list[str] = []

    def prepare(value: int, job_id: str) -> Callable[[], Answer]:
        """Note what is saved first, and give what runs later.

        Args:
            value: What the operation answers.
            job_id: The job it belongs to.

        Returns:
            The operation.
        """
        prepared.append(job_id)

        def operation() -> Answer:
            """Note the run and answer.

            Returns:
                The answer.
            """
            order.append(value)
            return Answer(value=value)

        return operation

    first = runner.enqueue(JobKind.MESSAGE, FIRST_ID, lambda: prepare(1, FIRST_ID))
    runner.enqueue(JobKind.MESSAGE, SECOND_ID, lambda: prepare(2, SECOND_ID))
    again = runner.enqueue(JobKind.MESSAGE, FIRST_ID, lambda: prepare(3, FIRST_ID))
    assert runner.join_all(WAIT_SECONDS)

    assert again.job_id == first.job_id
    assert prepared == [FIRST_ID, SECOND_ID]
    assert order == [1, 2]
    assert runner.get(SECOND_ID).result == {"value": 2}


def test_kinds_run_side_by_side(data_dir: Path) -> None:
    """A message ends while a week proposal still runs: it never waits behind it."""
    runner = JobRunner()
    release = threading.Event()

    def slow() -> Answer:
        """Run until released.

        Returns:
            The answer.
        """
        release.wait(WAIT_SECONDS)
        return Answer(value=1)

    proposal = runner.start_once(JobKind.WEEK_PROPOSAL, slow)
    message = runner.enqueue(JobKind.MESSAGE, FIRST_ID, lambda: lambda: Answer(value=2))
    deadline = time.monotonic() + WAIT_SECONDS
    while runner.get(message.job_id).status is not JobStatus.SUCCEEDED:
        assert time.monotonic() < deadline, "the message waited behind the proposal"
        time.sleep(POLL_SECONDS)

    assert runner.get(proposal.job_id).status is JobStatus.RUNNING
    release.set()
    assert runner.join_all(WAIT_SECONDS)


def test_an_identifier_of_another_kind_is_refused(data_dir: Path) -> None:
    """A message cannot take the identifier of a job of another kind."""
    runner = JobRunner()
    runner.enqueue(JobKind.FETCH, FIRST_ID, lambda: lambda: Answer(value=1))
    assert runner.join_all(WAIT_SECONDS)

    with pytest.raises(JobIdentifierTakenError):
        runner.enqueue(JobKind.MESSAGE, FIRST_ID, lambda: lambda: Answer(value=2))


def test_a_failed_operation_is_recorded_with_its_error(data_dir: Path) -> None:
    """The job fails with the name and the words of the domain error."""
    runner = JobRunner()

    def operation() -> Answer:
        """Fail as a model that cannot be reached does.

        Raises:
            LanguageModelUnavailableError: Always.
        """
        raise LanguageModelUnavailableError("the model cannot be reached")

    job = runner.start_once(JobKind.WEEK_PROPOSAL, operation)
    assert runner.join_all(WAIT_SECONDS)

    ended = runner.get(job.job_id)
    assert ended.status is JobStatus.FAILED
    assert (ended.error_type, ended.error) == (
        LanguageModelUnavailableError.__name__,
        "the model cannot be reached",
    )


def test_a_job_left_running_by_a_stopped_server_fails_and_frees_its_kind(data_dir: Path) -> None:
    """After a restart, the job left running is failed, and a new one can start."""
    LocalJobStore(data_dir, WriteLock(data_dir)).save(
        StoredJob(
            job_id=ORPHAN_ID,
            kind=JobKind.WEEK_PROPOSAL,
            status=JobStatus.RUNNING,
            asked_at=dt.datetime(2030, 1, 13, 12, tzinfo=dt.UTC),
            finished_at=None,
            result=None,
            error_type=None,
            error=None,
        )
    )
    runner = JobRunner()

    orphan = runner.get(ORPHAN_ID)
    new = runner.start_once(JobKind.WEEK_PROPOSAL, lambda: Answer(value=2))
    assert runner.join_all(WAIT_SECONDS)

    assert (orphan.status, orphan.error_type) == (JobStatus.FAILED, JobInterruptedError.__name__)
    assert new.job_id != ORPHAN_ID
    assert runner.get(new.job_id).status is JobStatus.SUCCEEDED


def test_a_job_file_of_the_first_version_is_read(data_dir: Path) -> None:
    """A job written when the time it was asked for was named `started_at` still reads."""
    folder = data_dir / JOBS_DIR
    folder.mkdir(parents=True)
    (folder / f"{FIRST_ID}.json").write_text(
        json.dumps(
            {
                "job_id": FIRST_ID,
                "kind": JobKind.WEEK_PROPOSAL,
                "status": JobStatus.FAILED,
                "started_at": "2030-01-13T12:00:00+00:00",
                "finished_at": "2030-01-13T12:05:00+00:00",
                "result": None,
                "error_type": "LanguageModelUnavailableError",
                "error": "the model cannot be reached",
            }
        ),
        encoding="utf-8",
    )

    job = JobRunner().get(FIRST_ID)

    assert job.asked_at == dt.datetime(2030, 1, 13, 12, tzinfo=dt.UTC)


def test_messages_left_by_a_stopped_server_are_processed_in_order(data_dir: Path) -> None:
    """On first use, every message left queued runs again, in the order it was sent."""
    store = LocalJobStore(data_dir, WriteLock(data_dir))
    for minute, job_id in enumerate((FIRST_ID, SECOND_ID)):
        store.save(
            StoredJob(
                job_id=job_id,
                kind=JobKind.MESSAGE,
                status=JobStatus.QUEUED,
                asked_at=dt.datetime(2030, 1, 13, 12, minute, tzinfo=dt.UTC),
                finished_at=None,
                result=None,
                error_type=None,
                error=None,
            )
        )
    processed: list[str] = []

    def process(message: AthleteMessage) -> Answer:
        """Note which message is processed.

        Args:
            message: The message.

        Returns:
            The answer.
        """
        processed.append(message.message_id)
        return Answer(value=len(processed))

    runner = JobRunner()
    with (
        patch("mycoach.application.jobs.saved_message", lambda job_id: _message(job_id)),
        patch("mycoach.application.jobs.is_processed", lambda _: False),
        patch("mycoach.application.jobs.process_message", process),
    ):
        runner.latest(JobKind.MESSAGE)
        assert runner.join_all(WAIT_SECONDS)

    assert processed == [FIRST_ID, SECOND_ID]


def _message(message_id: str) -> AthleteMessage:
    """Build a saved message.

    Args:
        message_id: Its identifier.

    Returns:
        The message.
    """
    return AthleteMessage(
        message_id=message_id, received_at=dt.datetime(2030, 1, 13, tzinfo=dt.UTC), text="x"
    )


def test_an_identifier_that_is_not_a_job_is_not_found(data_dir: Path) -> None:
    """Neither an unknown identifier nor a path-like one reads a file."""
    runner = JobRunner()

    with pytest.raises(JobNotFoundError):
        runner.get(ORPHAN_ID)
    with pytest.raises(JobNotFoundError):
        runner.get("../constraints")


def test_a_follow_up_waits_after_the_running_job_and_is_asked_for_once(data_dir: Path) -> None:
    """Changes made while a job runs queue one more after it, never two."""
    runner = JobRunner()
    release = threading.Event()
    calls: list[int] = []

    def operation() -> Answer:
        """Count the call, wait until released, then answer.

        Returns:
            The answer.
        """
        calls.append(1)
        release.wait(WAIT_SECONDS)
        return Answer(value=1)

    running = runner.start_follow_up(JobKind.WEEK_REPLAN, operation)
    deadline = time.monotonic() + WAIT_SECONDS
    while runner.get(running.job_id).status is not JobStatus.RUNNING:
        assert time.monotonic() < deadline
        time.sleep(POLL_SECONDS)
    waiting = runner.start_follow_up(JobKind.WEEK_REPLAN, operation)
    again = runner.start_follow_up(JobKind.WEEK_REPLAN, operation)
    release.set()
    assert runner.join_all(WAIT_SECONDS)

    assert waiting.job_id != running.job_id
    assert again.job_id == waiting.job_id
    assert calls == [1, 1]


def test_a_start_returns_the_follow_up_waiting(data_dir: Path) -> None:
    """Asking for a replanning while one waits after a change answers that one."""
    runner = JobRunner()
    release = threading.Event()

    def operation() -> Answer:
        """Wait until released, then answer.

        Returns:
            The answer.
        """
        release.wait(WAIT_SECONDS)
        return Answer(value=1)

    waiting = runner.start_follow_up(JobKind.WEEK_REPLAN, operation)
    asked = runner.start_once(JobKind.WEEK_REPLAN, operation)
    release.set()
    assert runner.join_all(WAIT_SECONDS)

    assert asked.job_id == waiting.job_id
