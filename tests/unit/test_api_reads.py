"""Tests of the read routes and of how domain errors are answered."""

import datetime as dt
import inspect
import json
from http import HTTPStatus
from pathlib import Path

import pytest
import time_machine
from fastapi.testclient import TestClient

from mycoach import errors
from mycoach.api.app import API_PREFIX, create_app
from mycoach.api.errors import (
    ANSWERS,
    HIDDEN_DETAIL,
    ErrorKind,
    Problem,
    ProblemCode,
    answer_for,
    problem_response,
)
from mycoach.application.memory import propose_changes
from mycoach.application.settings import CONSTRAINTS_ENV
from mycoach.constraints import AthleteConstraints
from mycoach.days import Weekday
from mycoach.errors import MyCoachError
from mycoach.facts import AthleteMessage, UnavailabilityFact
from mycoach.journal import LocalJournal
from mycoach.memory import PreferenceUpdate
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from mycoach.write_lock import WriteLock
from tests.fixtures.planning import MONDAY, session, week

NOON = dt.time(12)
"""Time of day the clock is frozen at, far from midnight in any time zone of the athlete."""

STORED_AT = dt.datetime(2030, 1, 6, 18, tzinfo=dt.UTC)
"""When the invented plan was stored: the Sunday before its week."""


def test_today_gives_the_load_the_brief_and_the_debrief(client: TestClient) -> None:
    """What is due today comes with the load it is computed from; no plan, no brief."""
    response = client.get(f"{API_PREFIX}/today")

    assert response.status_code == HTTPStatus.OK
    assert set(response.json()) == {"summary", "brief", "debrief", "effort_bands", "pain_check_ins"}
    assert response.json()["brief"] is None
    assert [r["band"] for r in response.json()["effort_bands"]] == [
        "easy",
        "moderate",
        "high",
        "maximal",
    ]
    debrief = set(response.json()["debrief"])
    assert debrief == {"to_ask", "estimated", "cannot_reach", "ask", "answer_words"}


def test_load_gives_the_summary_up_to_today(client: TestClient) -> None:
    """The load ends today, on the server's clock."""
    with time_machine.travel(dt.datetime.combine(MONDAY, NOON, tzinfo=dt.UTC), tick=False):
        response = client.get(f"{API_PREFIX}/load")

    assert response.status_code == HTTPStatus.OK
    assert response.json()["day"] == MONDAY.isoformat()


def test_a_stored_week_comes_with_its_checks(client: TestClient, tmp_path: Path) -> None:
    """The plan stored for the current week comes back with the report of the rules."""
    data_dir = tmp_path / "data"
    constraints = AthleteConstraints.load(tmp_path / "constraints.json")
    LocalPlanStore(data_dir, WriteLock(data_dir)).add(
        week(constraints, [session(1)]), PlanAuthor.COACH, STORED_AT
    )

    with time_machine.travel(dt.datetime.combine(MONDAY, NOON, tzinfo=dt.UTC), tick=False):
        response = client.get(f"{API_PREFIX}/weeks/current")

    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert body["week_start"] == MONDAY.isoformat()
    assert body["checked"]["stored"]["version"] == 1
    assert "violations" in body["checked"]["report"]


def test_a_week_without_a_plan_says_so(client: TestClient) -> None:
    """No plan is stored for next week: the week comes back without one."""
    response = client.get(f"{API_PREFIX}/weeks/next")

    assert response.status_code == HTTPStatus.OK
    assert response.json()["checked"] is None
    assert [b["zone"] for b in response.json()["zone_bands"]] == [1, 2, 3, 4, 5, 6, 7]


def test_an_unknown_week_is_refused(client: TestClient) -> None:
    """Only the current and the next week can be read; the answer has the shape of any error."""
    response = client.get(f"{API_PREFIX}/weeks/last")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert response.json()["kind"] == ErrorKind.INVALID
    assert response.json()["detail"] == "path.week: Input should be 'current' or 'next'"


def test_memory_gives_the_constraints_and_the_pending_proposals(
    client: TestClient, tmp_path: Path
) -> None:
    """A proposal waiting for the athlete is listed with the constraints."""
    update = PreferenceUpdate(long_run_weekdays=None, rest_weekdays=[Weekday.FRIDAY])
    now = dt.datetime.now().astimezone()
    (outcome,) = propose_changes([update], "message-1", now)
    assert outcome.proposal is not None

    response = client.get(f"{API_PREFIX}/memory")

    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert [p["proposal_id"] for p in body["pending"]] == [outcome.proposal.proposal_id]
    assert "weekly_commitments" in body["constraints"]


def test_facts_give_each_fact_with_its_reference(client: TestClient, tmp_path: Path) -> None:
    """A recorded fact comes back with the reference the athlete would use to remove it."""
    data_dir = tmp_path / "data"
    journal = LocalJournal(data_dir, WriteLock(data_dir))
    message = AthleteMessage(
        message_id="812bd20b-0000", received_at=dt.datetime(2030, 1, 2, tzinfo=dt.UTC), text="x"
    )
    journal.record_message(message)
    journal.record_facts(
        [UnavailabilityFact(message_id=message.message_id, day=dt.date(2030, 1, 3))]
    )

    response = client.get(f"{API_PREFIX}/facts")

    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert [fact["reference"] for fact in body["facts"]] == ["812bd20b/1"]
    assert list(body["messages"]) == [message.message_id]


def test_a_file_that_cannot_be_read_is_logged_not_sent(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A missing constraints file is a configuration problem; its path stays in the log."""
    monkeypatch.setenv(CONSTRAINTS_ENV, str(tmp_path / "missing.json"))

    response = client.get(f"{API_PREFIX}/memory")

    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert response.json() == Problem(
        kind=ErrorKind.CONFIGURATION,
        code=ProblemCode.CONFIGURATION,
        detail=HIDDEN_DETAIL[ErrorKind.CONFIGURATION],
    ).model_dump(mode="json")
    assert "missing.json" in caplog.text


def test_a_bug_answers_with_the_shape_of_any_error(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """An error that is not a domain error is answered as internal, its message logged."""

    def fail() -> None:
        """Fail as a bug would.

        Raises:
            RuntimeError: Always.
        """
        raise RuntimeError("secret detail")

    monkeypatch.setattr("mycoach.api.reads.due_today", fail)
    client = TestClient(create_app(), raise_server_exceptions=False)

    response = client.get(f"{API_PREFIX}/today")

    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert response.json() == Problem(
        kind=ErrorKind.INTERNAL, code=ProblemCode.INTERNAL, detail=HIDDEN_DETAIL[ErrorKind.INTERNAL]
    ).model_dump(mode="json")
    assert "secret detail" in caplog.text


def test_every_domain_error_is_answered_on_purpose() -> None:
    """Each class of the error hierarchy has its own answer, so none falls back by chance."""
    domain_errors = {
        member
        for _, member in inspect.getmembers(errors, inspect.isclass)
        if issubclass(member, MyCoachError)
    }

    assert domain_errors == set(ANSWERS)


def test_a_domain_error_answers_its_code_and_what_it_names() -> None:
    """The body gives the error's own code and its typed values, for the app to word."""
    values = errors.ErrorValues(names=("athlete.yaml",))
    error = errors.ProfileFileUnreadableError("unreadable", values=values)

    response = problem_response(answer_for(error), error)

    assert json.loads(bytes(response.body)) == Problem(
        kind=ErrorKind.CONFLICT,
        code=ProblemCode.PROFILE_FILE_UNREADABLE,
        detail="unreadable",
        values=values,
    ).model_dump(mode="json")


@pytest.mark.parametrize(
    ("error", "status", "kind"),
    [
        (errors.MemoryReferenceError("x"), HTTPStatus.NOT_FOUND, ErrorKind.NOT_FOUND),
        (errors.JournalChangedError("x"), HTTPStatus.CONFLICT, ErrorKind.CONFLICT),
        (errors.WriteLockTimeoutError("x"), HTTPStatus.SERVICE_UNAVAILABLE, ErrorKind.BUSY),
        (
            errors.LanguageModelBudgetError("x"),
            HTTPStatus.SERVICE_UNAVAILABLE,
            ErrorKind.BUDGET_SPENT,
        ),
        (errors.LanguageModelAnswerError("x"), HTTPStatus.BAD_GATEWAY, ErrorKind.UPSTREAM),
    ],
)
def test_domain_errors_map_to_what_the_athlete_can_do(
    error: MyCoachError, status: HTTPStatus, kind: ErrorKind
) -> None:
    """Not found, conflict, busy, budget spent and a failing provider each say what to do."""
    answer = answer_for(error)

    assert (answer.status, answer.kind) == (status, kind)
