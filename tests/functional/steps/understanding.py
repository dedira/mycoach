"""Steps of `acceptance/understanding.feature`.

The product is driven through the `mycoach-say` command. Mistral is replaced at the
HTTP transport by the recorded answers of `tests/fixtures/mistral/extraction.json`, and
a request without a recording fails the scenario. The day is frozen with time-machine.
"""

import json
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from datetime import time as time_of_day
from http import HTTPStatus
from pathlib import Path

import httpx2
import pytest
import time_machine
from pytest_bdd import given, parsers, then, when

from mycoach.application.model import API_KEY_ENV
from mycoach.application.settings import CONSTRAINTS_ENV, DATA_DIR_ENV, IDENTIFIERS_ENV
from mycoach.cli.say import main
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK
from mycoach.facts import (
    CheckInFact,
    Fact,
    Intensity,
    ProcessingOutcome,
    SessionFact,
    SessionStatus,
    SleepQuality,
    Sport,
    UnavailabilityFact,
)
from mycoach.journal import LocalJournal
from mycoach.privacy import PersonalIdentifiers
from mycoach.providers.mistral import SERVER
from mycoach.write_lock import WriteLock
from tests.fixtures import load_mistral_response
from tests.fixtures.extraction import (
    SYNTHETIC_IDENTIFIERS,
    canonical_request,
    load_recordings,
    mention_message,
)
from tests.fixtures.planning import constraints_document
from tests.fixtures.planning_scenario import load_planning_recordings
from tests.fixtures.say_run import SayRun

BUILT_SCENARIOS = frozenset({"AC-900", "AC-902", "AC-903", "AC-905", "AC-910", "AC-911", "AC-912"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

API_KEY = "functional-test-key"  # pragma: allowlist secret
"""Mistral key configured for every scenario. Requests never leave the process."""

MISTRAL_HOST = f"api.{SERVER}.mistral.ai"
"""Host every model request must go to: the endpoint in the European Economic Area."""

DAY_FORMAT = "%A %d %B %Y"
"""How scenarios write a day, such as "Friday 27 November 2026"."""

NOON = time_of_day(12, 0)
"""Time of day the clock is frozen at, far from midnight in the athlete's time zone."""

ATHLETE_TIME_ZONE = "Europe/Paris"
"""Time zone the product runs in during the scenarios, so the day never depends on the
host running the tests."""

ANNOUNCED_DURATION_MINUTES = 180
"""Duration of the announced ride, "about three hours"."""

PROCESSING_FAILED = "could not process"
"""Words telling the athlete their message was not processed."""

SEND_AGAIN_LATER = "Send it again later"
"""Words telling the athlete they can send the message again later."""

UNKNOWN = "unknown"
"""How a scenario table writes a detail that must stay unknown."""


@dataclass
class SimulatedMistral:
    """What the simulated Mistral answers.

    Attributes:
        is_unavailable: True to answer every request with the recorded rate limit error.
    """

    is_unavailable: bool = False


def _parse_day(text: str) -> date:
    """Read a day written in a scenario, checking its weekday.

    Args:
        text: A day such as "Friday 27 November 2026".

    Returns:
        The date.
    """
    day = datetime.strptime(text, DAY_FORMAT).date()
    assert f"{day:%A}" == text.split()[0], f"{text} is not a {day:%A}"
    return day


@pytest.fixture
def coach_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the product at an empty data directory, with invented identifiers.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.

    Returns:
        The data directory.
    """
    identifiers = tmp_path / "identifiers.json"
    identifiers.write_text(
        PersonalIdentifiers(identifiers=SYNTHETIC_IDENTIFIERS).model_dump_json(),
        encoding="utf-8",
    )
    constraints = tmp_path / "constraints.json"
    constraints.write_text(json.dumps(constraints_document()), encoding="utf-8")
    data_dir = tmp_path / "data"
    monkeypatch.setenv(DATA_DIR_ENV, str(data_dir))
    monkeypatch.setenv(IDENTIFIERS_ENV, str(identifiers))
    monkeypatch.setenv(CONSTRAINTS_ENV, str(constraints))
    monkeypatch.setenv(API_KEY_ENV, API_KEY)
    return data_dir


@pytest.fixture
def mistral(monkeypatch: pytest.MonkeyPatch) -> SimulatedMistral:
    """Replace every HTTP call of the Mistral client with a recorded answer.

    Args:
        monkeypatch: Pytest helper to replace the transport.

    Returns:
        The switch that makes the simulated Mistral unavailable.
    """
    simulated = SimulatedMistral()
    recordings = load_recordings() + load_planning_recordings()

    def handle_request(_: httpx2.HTTPTransport, request: httpx2.Request) -> httpx2.Response:
        """Answer one request from the recordings.

        Args:
            _: The transport, unused.
            request: Request sent by the Mistral client.

        Returns:
            The recorded response.
        """
        assert request.url.host == MISTRAL_HOST
        if simulated.is_unavailable:
            return httpx2.Response(
                HTTPStatus.TOO_MANY_REQUESTS,
                json=load_mistral_response("rate_limited"),
                request=request,
            )
        sent = canonical_request(request.content)
        matching = [recording for recording in recordings if recording["request"] == sent]
        assert matching, (
            "no recorded answer for this request: run scripts/record_extraction_responses.py "
            "or scripts/record_planning_responses.py"
        )
        recording = matching[0]
        return httpx2.Response(recording["status"], json=recording["response"], request=request)

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", handle_request)
    return simulated


@pytest.fixture
def say_run() -> SayRun:
    """Share one message between the steps of a scenario.

    Returns:
        An empty run.
    """
    return SayRun()


@pytest.fixture
def freeze_day() -> Iterator[Callable[[date], None]]:
    """Freeze the clock on a day in the athlete's time zone, until the end of the scenario.

    The time zone is set in its own patch scope, so restoring it touches nothing else.

    Yields:
        A function that freezes the clock at noon UTC on the given day.
    """
    travellers: list[time_machine.travel] = []

    def freeze(day: date) -> None:
        """Freeze the clock.

        Args:
            day: The day.
        """
        traveller = time_machine.travel(datetime.combine(day, NOON, tzinfo=UTC), tick=False)
        traveller.start()
        travellers.append(traveller)

    with pytest.MonkeyPatch.context() as time_zone:
        time_zone.setenv("TZ", ATHLETE_TIME_ZONE)
        time.tzset()
        yield freeze
        for traveller in travellers:
            traveller.stop()
    time.tzset()


def _say(say_run: SayRun, capsys: pytest.CaptureFixture[str], text: str) -> None:
    """Send a message with the command and keep what it printed.

    Args:
        say_run: Run to fill.
        capsys: Pytest helper capturing the output.
        text: The message.
    """
    say_run.text = text
    say_run.exit_code = main([text])
    captured = capsys.readouterr()
    say_run.output, say_run.errors = captured.out, captured.err


def _facts(coach_dir: Path) -> list[Fact]:
    """Read the facts the product recorded.

    Args:
        coach_dir: Data directory of the product.

    Returns:
        The facts.
    """
    return LocalJournal(coach_dir, WriteLock(coach_dir)).facts()


def _only_session(coach_dir: Path) -> SessionFact:
    """Read the one session the product recorded.

    Args:
        coach_dir: Data directory of the product.

    Returns:
        The session.
    """
    sessions = [fact for fact in _facts(coach_dir) if isinstance(fact, SessionFact)]
    assert len(sessions) == 1
    return sessions[0]


@given(parsers.parse("today is {day}"))
def today_is(freeze_day: Callable[[date], None], day: str) -> None:
    """Freeze the clock on the scenario's day.

    Args:
        freeze_day: Freezes the clock.
        day: The day, as written in the scenario.
    """
    freeze_day(_parse_day(day))


@given("the language model is temporarily unavailable")
def model_unavailable(mistral: SimulatedMistral) -> None:
    """Make every model call fail with the recorded rate limit error.

    A rate limit stands for any temporary failure of the provider. An answer that is never
    valid (AC-909) cannot be recorded on demand from the real model: the gateway and
    command unit tests cover it, and its scenario stays not built.

    Args:
        mistral: The simulated Mistral.
    """
    mistral.is_unavailable = True


@when(parsers.parse('the athlete writes "{text}"'))
def athlete_writes(
    coach_dir: Path,
    mistral: SimulatedMistral,
    say_run: SayRun,
    capsys: pytest.CaptureFixture[str],
    text: str,
) -> None:
    """Send the athlete's message.

    Args:
        coach_dir: Data directory of the product.
        mistral: The simulated Mistral.
        say_run: Run of the scenario.
        capsys: Pytest helper capturing the output.
        text: The message.
    """
    _say(say_run, capsys, text)


@when(parsers.parse('the athlete mentions a session "{when}"'))
def athlete_mentions(
    coach_dir: Path,
    mistral: SimulatedMistral,
    say_run: SayRun,
    capsys: pytest.CaptureFixture[str],
    when: str,
) -> None:
    """Send a message that mentions a session on a relative day.

    Args:
        coach_dir: Data directory of the product.
        mistral: The simulated Mistral.
        say_run: Run of the scenario.
        capsys: Pytest helper capturing the output.
        when: The day as the athlete says it.
    """
    _say(say_run, capsys, mention_message(when))


@then(parsers.parse("an announced session is recorded for {day}"))
def announced_session(coach_dir: Path, say_run: SayRun, day: str) -> None:
    """One announced session is recorded, on the given day.

    Args:
        coach_dir: Data directory of the product.
        say_run: Run of the scenario.
        day: The day, as written in the scenario.
    """
    assert say_run.exit_code == EXIT_OK
    session = _only_session(coach_dir)
    assert session.status is SessionStatus.ANNOUNCED
    assert session.day == _parse_day(day)
    outcomes = [
        outcome.outcome for outcome in LocalJournal(coach_dir, WriteLock(coach_dir)).outcomes()
    ]
    assert outcomes == [ProcessingOutcome.UNDERSTOOD]


@then("it is a mountain-bike session of 180 minutes, high expected intensity, in a group")
def announced_details(coach_dir: Path) -> None:
    """The announced session carries every detail the athlete gave.

    Args:
        coach_dir: Data directory of the product.
    """
    session = _only_session(coach_dir)
    assert session.sport is Sport.MOUNTAIN_BIKING
    assert session.duration_minutes == ANNOUNCED_DURATION_MINUTES
    assert session.intensity is Intensity.HIGH
    assert session.in_group is True


@then(
    parsers.parse(
        "a reported water-polo session of {minutes:d} minutes is recorded with {level} intensity"
    )
)
def reported_session_level(coach_dir: Path, say_run: SayRun, minutes: int, level: str) -> None:
    """One water-polo session done is recorded with its duration and level.

    Args:
        coach_dir: Data directory of the product.
        say_run: Run of the scenario.
        minutes: Duration said.
        level: Level said.
    """
    assert say_run.exit_code == EXIT_OK
    session = _only_session(coach_dir)
    assert session.status is SessionStatus.REPORTED
    assert session.sport is Sport.WATER_POLO
    assert session.duration_minutes == minutes
    assert session.intensity is Intensity(level)


@then("its duration and expected intensity are recorded as unknown, not as default values")
def details_unknown(coach_dir: Path) -> None:
    """Details the athlete did not give stay empty.

    Args:
        coach_dir: Data directory of the product.
    """
    session = _only_session(coach_dir)
    assert session.duration_minutes is None
    assert session.intensity is None


@then(parsers.parse("the session is dated {day}"))
def session_dated(coach_dir: Path, say_run: SayRun, day: str) -> None:
    """The one recorded session is on the given day.

    Args:
        coach_dir: Data directory of the product.
        say_run: Run of the scenario.
        day: The day, as written in the scenario.
    """
    assert say_run.exit_code == EXIT_OK
    assert _only_session(coach_dir).day == _parse_day(day)


@then("a check-in is recorded with poor sleep")
def check_in_poor_sleep(coach_dir: Path, say_run: SayRun) -> None:
    """One check-in is recorded, with poor sleep.

    Args:
        coach_dir: Data directory of the product.
        say_run: Run of the scenario.
    """
    assert say_run.exit_code == EXIT_OK
    check_ins = [fact for fact in _facts(coach_dir) if isinstance(fact, CheckInFact)]
    assert [check_in.sleep_quality for check_in in check_ins] == [SleepQuality.POOR]


@then(parsers.parse("an effort of {effort:d} is recorded for {weekday}'s interval session"))
def effort_recorded(coach_dir: Path, effort: int, weekday: str) -> None:
    """The session done yesterday, that weekday, carries the effort the athlete rated.

    Args:
        coach_dir: Data directory of the product.
        effort: Rated effort.
        weekday: Weekday of the session, such as "Wednesday".
    """
    yesterday = date.today() - timedelta(days=1)
    assert f"{yesterday:%A}" == weekday
    session = _only_session(coach_dir)
    assert session.status is SessionStatus.REPORTED
    assert session.day == yesterday
    assert session.effort == effort


@then(parsers.parse("{day} is recorded as unavailable"))
def unavailable(coach_dir: Path, day: str) -> None:
    """The given day is recorded as unavailable, and no other.

    Args:
        coach_dir: Data directory of the product.
        day: The day, as written in the scenario.
    """
    days = [fact.day for fact in _facts(coach_dir) if isinstance(fact, UnavailabilityFact)]
    assert days == [_parse_day(day)]


@then("nothing is recorded from the message")
def nothing_recorded(coach_dir: Path) -> None:
    """No fact is recorded.

    Args:
        coach_dir: Data directory of the product.
    """
    assert _facts(coach_dir) == []


@then("the message is kept in the conversation")
def message_kept(coach_dir: Path, say_run: SayRun) -> None:
    """The message is saved as written.

    Args:
        coach_dir: Data directory of the product.
        say_run: Run of the scenario.
    """
    assert [
        message.text for message in LocalJournal(coach_dir, WriteLock(coach_dir)).messages()
    ] == [say_run.text]


@then("the athlete is told the message could not be processed and can be sent again later")
def told_to_send_again(coach_dir: Path, say_run: SayRun) -> None:
    """The command fails, says the message can be sent again, and records why.

    Args:
        coach_dir: Data directory of the product.
        say_run: Run of the scenario.
    """
    assert say_run.exit_code == EXIT_ERROR
    assert PROCESSING_FAILED in say_run.errors
    assert SEND_AGAIN_LATER in say_run.errors
    outcomes = [
        outcome.outcome for outcome in LocalJournal(coach_dir, WriteLock(coach_dir)).outcomes()
    ]
    assert outcomes == [ProcessingOutcome.RETRY_LATER]


def _cell(text: str) -> str | None:
    """Read a cell of a scenario table.

    Args:
        text: The cell.

    Returns:
        The value, None for a detail that must stay unknown.
    """
    return None if text == UNKNOWN else text


@then("these reported sessions are recorded:")
def reported_sessions(coach_dir: Path, say_run: SayRun, datatable: list[list[str]]) -> None:
    """Exactly the sessions of the table are recorded, as done, with their details.

    Args:
        coach_dir: Data directory of the product.
        say_run: Run of the scenario.
        datatable: Expected sessions, one per row after the header.
    """
    assert say_run.exit_code == EXIT_OK
    header, *rows = datatable
    expected = []
    for row in rows:
        cells = {name: _cell(value) for name, value in zip(header, row, strict=True)}
        expected.append(
            {
                "day": _parse_day(str(cells["day"])),
                "sport": Sport(str(cells["sport"])),
                "duration_minutes": _number(cells["duration"]),
                "intensity": None if cells["intensity"] is None else Intensity(cells["intensity"]),
                "effort": _number(cells["effort"]),
            }
        )
    sessions = [fact for fact in _facts(coach_dir) if isinstance(fact, SessionFact)]
    assert {session.status for session in sessions} == {SessionStatus.REPORTED}
    recorded = [session.model_dump(include=set(expected[0])) for session in sessions]
    assert sorted(recorded, key=str) == sorted(expected, key=str)


def _number(text: str | None) -> int | None:
    """Read a whole number cell.

    Args:
        text: The cell, None when unknown.

    Returns:
        The number, None when unknown.
    """
    return None if text is None else int(text)
