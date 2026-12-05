"""Steps of `acceptance/activity-source.feature`.

The product is driven through its API, as the web app drives it. Garmin is replaced at
its real address by the recorded and anonymised payloads of `tests/fixtures`, and any
request it does not expect fails the scenario.
"""

import builtins
import getpass
import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from http import HTTPStatus
from pathlib import Path
from typing import Any, NamedTuple

import httpx
import pytest
import respx
import time_machine
from pytest_bdd import given, parsers, then, when

from mycoach.api.app import API_PREFIX
from mycoach.api.errors import ErrorKind, ProblemCode
from mycoach.application.fetching import API_KEY_ENV
from mycoach.application.settings import DATA_DIR_ENV
from mycoach.errors import SourceStep
from mycoach.job_store import JobStatus
from mycoach.quality import QualityIssue
from mycoach.sources.garmin_personal_api import (
    ACTIVITY_SEARCH_PATH,
    BASE_URL,
    SOURCE_NAME,
    TOKEN_PATH,
)
from mycoach.store import ACTIVITIES_DIR, QUARANTINE_DIR
from tests.fixtures import load_garmin_payload
from tests.functional.product import FETCHES, Product

BUILT_SCENARIOS = frozenset({"AC-700", "AC-701", "AC-702", "AC-703", "AC-705", "AC-709"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

FETCH_HOUR = time(12)
"""Hour of the last day a scenario fetches on, in UTC: on the server's clock that day or
the next one, never the day before, in every time zone."""

API_KEY = "functional-test-key"  # pragma: allowlist secret
"""Personal key configured for every scenario."""

BEARER_TOKEN = "functional-test-token"  # noqa: S105  # nosec B105
"""Token answered by the simulated token exchange."""

API_KEY_SCHEME = "ApiKey"  # pragma: allowlist secret
"""Authorization scheme of the personal key in the token exchange."""

WINDOW_START = "2030-01-01"
"""First day of a window holding every recorded activity, whose dates were shifted."""

WINDOW_END = "2030-01-31"
"""Last day of a window holding every recorded activity."""

HEART_RATE_FIELD = "average_hr_bpm"
"""Name of the average heart rate among the missing measurements."""

SECONDS_PER_MINUTE = 60
"""Seconds in a minute, to read a duration given in seconds."""

MINUTES_PER_HOUR = 60
"""Minutes in an hour, to write a duration as the athlete reads it."""

METRES_PER_KILOMETRE = 1000
"""Metres in a kilometre."""

WITHOUT_HEART_RATE = "900000002"
"""Recorded run without heart rate."""

ELEVATION_SPIKE = "900000005"
"""Recorded run with about 12,600 m of elevation gain over 9 km."""


class ExpectedSummary(NamedTuple):
    """What the athlete must read for one activity, worked out by hand from its payload.

    The API gives the values; the scenario writes them as the athlete reads them, so the
    hand-made expectation checks both the values and their units.

    Attributes:
        start: Local start date and time.
        sport: Sport as named by the source.
        duration: Duration in hours and minutes.
        distance: Distance, or a dash when missing.
        elevation_gain: Elevation gain, or a dash when missing.
        average_heart_rate: Average heart rate, or a dash when missing.
    """

    start: str
    sport: str
    duration: str
    distance: str
    elevation_gain: str
    average_heart_rate: str

    def as_line(self) -> str:
        """Join the values the way a summary line reads, spacing aside.

        Returns:
            The values separated by single spaces.
        """
        return " ".join(self)


EXPECTED_SUMMARY = {
    "900000001": ExpectedSummary(
        "2030-01-02 12:05", "running", "1h18", "12.6 km", "425 m D+", "137 bpm"
    ),
    "900000002": ExpectedSummary("2030-01-03 12:32", "running", "0h40", "7.7 km", "26 m D+", "-"),
    "900000003": ExpectedSummary(
        "2030-01-04 12:01", "virtual_ride", "0h45", "23.7 km", "220 m D+", "126 bpm"
    ),
    "900000004": ExpectedSummary(
        "2030-01-05 20:49", "lap_swimming", "0h18", "1.0 km", "-", "118 bpm"
    ),
}
"""Expected summary of each plausible recorded activity, by activity identifier."""

PLAUSIBLE_ACTIVITIES = (
    "run_with_heart_rate",
    "run_without_heart_rate",
    "virtual_ride",
    "pool_swim",
)
"""Recorded activities with believable measurements."""


@dataclass
class FetchRun:
    """One fetch through the API and what the simulated source served.

    Attributes:
        served: Payloads Garmin holds, by activity identifier.
        job: The fetch job once it ended.
        since: First day fetched.
        until: Last day fetched.
        refusal_status: HTTP status of a fetch the API refused.
        refusal: Body of that answer.
    """

    served: dict[str, dict[str, Any]] = field(default_factory=dict)
    job: dict[str, Any] | None = None
    refusal_status: int | None = None
    refusal: dict[str, Any] | None = None
    since: date | None = None
    until: date | None = None

    def ended(self) -> dict[str, Any]:
        """Return the fetch job, once it ended.

        Returns:
            The job.
        """
        assert self.job is not None
        return self.job

    def result(self) -> dict[str, Any]:
        """Return what a successful fetch brought.

        Returns:
            The result of the job.
        """
        job = self.ended()
        assert job["status"] == JobStatus.SUCCEEDED, job["failure"]
        result: dict[str, Any] = job["result"]
        return result

    def activity(self, activity_id: str) -> dict[str, Any]:
        """Find one activity among what the fetch brought.

        Args:
            activity_id: Activity identifier.

        Returns:
            The activity, as the API gives it.
        """
        activities: list[dict[str, Any]] = self.result()["activities"]
        (found,) = [activity for activity in activities if activity["source_id"] == activity_id]
        return found

    def in_window(self) -> dict[str, dict[str, Any]]:
        """Select the served payloads that started in the fetched window.

        Returns:
            Those payloads, by activity identifier.
        """
        assert self.since is not None
        assert self.until is not None
        return {
            activity_id: payload
            for activity_id, payload in self.served.items()
            if self.since <= _start_day(payload) <= self.until
        }


def _refuse_input(*_: object) -> str:
    """Fail the scenario when the product asks the athlete for anything.

    Raises:
        AssertionError: Always.
    """
    raise AssertionError("the product asked for input")


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the product at an empty data directory, with the personal key configured.

    Any prompt, typed input or password, fails the scenario.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.

    Returns:
        The data directory.
    """
    monkeypatch.setenv(DATA_DIR_ENV, str(tmp_path))
    monkeypatch.setenv(API_KEY_ENV, API_KEY)
    monkeypatch.setattr(builtins, "input", _refuse_input)
    monkeypatch.setattr(getpass, "getpass", _refuse_input)
    return tmp_path


@pytest.fixture
def garmin() -> Iterator[respx.MockRouter]:
    """Replace Garmin with a router answering on its real address.

    Yields:
        The router. A request it has no route for fails the scenario.
    """
    with respx.mock(base_url=BASE_URL, assert_all_called=False) as router:
        yield router


@pytest.fixture
def fetch_run() -> FetchRun:
    """Share one fetch between the steps of a scenario.

    Returns:
        An empty run.
    """
    return FetchRun()


def _start_day(payload: dict[str, Any]) -> date:
    """Read the local start day of a recorded payload.

    Args:
        payload: Recorded Garmin payload.

    Returns:
        Its start day.
    """
    return datetime.fromisoformat(payload["startTimeLocal"]).date()


def _serve(garmin: respx.MockRouter, fetch_run: FetchRun, names: tuple[str, ...]) -> None:
    """Make the simulated Garmin accept the key and hold some recorded activities.

    Args:
        garmin: Router replacing Garmin.
        fetch_run: Run that records what is served.
        names: Fixture names of the activities Garmin holds.
    """
    for name in names:
        payload = load_garmin_payload(name)
        fetch_run.served[str(payload["activityId"])] = payload
    garmin.post(TOKEN_PATH).respond(200, text=BEARER_TOKEN)

    def search(request: httpx.Request) -> httpx.Response:
        """Answer an activity search by start date window, both days included, then by page.

        The inclusive window is the documented behaviour the adapter relies on, not a
        recorded one: the recorded fixtures are activity payloads, not search calls.

        Args:
            request: Search request.

        Returns:
            The page of activities that started in the window.
        """
        start = date.fromisoformat(request.url.params["startDate"])
        end = date.fromisoformat(request.url.params["endDate"])
        found = [
            payload for payload in fetch_run.served.values() if start <= _start_day(payload) <= end
        ]
        offset = int(request.url.params["start"])
        limit = int(request.url.params["limit"])
        return httpx.Response(200, json=found[offset : offset + limit])

    garmin.get(ACTIVITY_SEARCH_PATH).mock(side_effect=search)


def _fetch(fetch_run: FetchRun, product: Product, since: str, until: str) -> None:
    """Fetch a window through the API on its last day, and keep the ended job.

    The recorded activities are dated in the future, which the API refuses, so the clock
    is set to the last day, as on the day the athlete would fetch it.

    Args:
        fetch_run: Run to fill.
        product: The product's API.
        since: First day.
        until: Last day.
    """
    fetch_run.since, fetch_run.until = date.fromisoformat(since), date.fromisoformat(until)
    on_last_day = datetime.combine(fetch_run.until, FETCH_HOUR, tzinfo=UTC)
    with time_machine.travel(on_last_day, tick=True):
        fetch_run.job = product.run_job(FETCHES, {"since": since, "until": until})


def _summary(activity: dict[str, Any]) -> str:
    """Write an activity's six values as the athlete reads them, units included.

    Args:
        activity: Activity as the API gives it.

    Returns:
        Its start, sport, duration, distance, elevation gain and heart rate, a dash for
        a missing one.
    """
    start = datetime.fromisoformat(activity["start_local"])
    minutes = round(activity["duration_s"] / SECONDS_PER_MINUTE)
    distance, gain, heart_rate = (
        activity["distance_m"],
        activity["elevation_gain_m"],
        activity["average_hr_bpm"],
    )
    return " ".join(
        (
            f"{start:%Y-%m-%d %H:%M}",
            activity["sport"],
            f"{minutes // MINUTES_PER_HOUR}h{minutes % MINUTES_PER_HOUR:02d}",
            "-" if distance is None else f"{distance / METRES_PER_KILOMETRE:.1f} km",
            "-" if gain is None else f"{gain:.0f} m D+",
            "-" if heart_rate is None else f"{heart_rate:.0f} bpm",
        )
    )


def _stored_path(data_dir: Path, folder: str, activity_id: str) -> Path:
    """Locate the stored document of one activity.

    Args:
        data_dir: Data directory.
        folder: Folder of the store, such as `ACTIVITIES_DIR`.
        activity_id: Activity identifier.

    Returns:
        Its path, whether it exists or not.
    """
    return data_dir / SOURCE_NAME / folder / f"{activity_id}.json"


def _stored(data_dir: Path, folder: str, activity_id: str) -> dict[str, Any]:
    """Read the stored document of one activity.

    Args:
        data_dir: Data directory.
        folder: Folder of the store, such as `ACTIVITIES_DIR`.
        activity_id: Activity identifier.

    Returns:
        The stored JSON document.
    """
    path = _stored_path(data_dir, folder, activity_id)
    document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return document


@given("the athlete is connected to the activity source")
@given("the athlete configured a valid personal key for the activity source")
def connected(data_dir: Path, garmin: respx.MockRouter, fetch_run: FetchRun) -> None:
    """Garmin accepts the key and holds the plausible recorded activities.

    Args:
        data_dir: Data directory of the product.
        garmin: Router replacing Garmin.
        fetch_run: Run of the scenario.
    """
    _serve(garmin, fetch_run, PLAUSIBLE_ACTIVITIES)


@given("an activity recorded without heart rate")
def without_heart_rate(data_dir: Path, garmin: respx.MockRouter, fetch_run: FetchRun) -> None:
    """Garmin holds a run recorded without heart rate.

    Args:
        data_dir: Data directory of the product.
        garmin: Router replacing Garmin.
        fetch_run: Run of the scenario.
    """
    _serve(garmin, fetch_run, ("run_without_heart_rate",))


@given("an activity whose elevation data cannot be true, such as 12,600 m of gain over 9 km")
def elevation_spike(data_dir: Path, garmin: respx.MockRouter, fetch_run: FetchRun) -> None:
    """Garmin holds a plausible run and a run with an impossible elevation gain.

    Args:
        data_dir: Data directory of the product.
        garmin: Router replacing Garmin.
        fetch_run: Run of the scenario.
    """
    _serve(garmin, fetch_run, ("run_with_heart_rate", "run_elevation_spike"))


@given("the activity source rejects the personal key")
def key_rejected(data_dir: Path, garmin: respx.MockRouter) -> None:
    """Garmin answers the token exchange with 401.

    Args:
        data_dir: Data directory of the product.
        garmin: Router replacing Garmin.
    """
    garmin.post(TOKEN_PATH).respond(401)


@when(parsers.parse('the athlete fetches activities from "{since}" to "{until}"'))
def fetch_window(
    data_dir: Path,
    garmin: respx.MockRouter,
    fetch_run: FetchRun,
    product: Product,
    since: str,
    until: str,
) -> None:
    """Fetch the given window, never against the real Garmin or data directory.

    Args:
        data_dir: Data directory of the product.
        garmin: Router replacing Garmin.
        fetch_run: Run of the scenario.
        product: The product's API.
        since: First day.
        until: Last day.
    """
    _fetch(fetch_run, product, since, until)


@when("the athlete fetches activities")
@when("the activity is fetched")
def fetch_all(
    data_dir: Path,
    garmin: respx.MockRouter,
    fetch_run: FetchRun,
    product: Product,
) -> None:
    """Fetch a window holding every recorded activity.

    Args:
        data_dir: Data directory of the product.
        garmin: Router replacing Garmin.
        fetch_run: Run of the scenario.
        product: The product's API.
    """
    _fetch(fetch_run, product, WINDOW_START, WINDOW_END)


@then("every activity that started in that window is stored locally, with its raw payload")
def stored_raw(fetch_run: FetchRun, data_dir: Path) -> None:
    """Activities of the window are stored as Garmin sent them, and no other.

    Args:
        fetch_run: Run of the scenario.
        data_dir: Data directory of the product.
    """
    fetched = {activity["source_id"] for activity in fetch_run.result()["activities"]}
    in_window = fetch_run.in_window()
    assert fetched == in_window.keys()
    assert in_window
    assert len(in_window) < len(fetch_run.served)
    for activity_id, payload in in_window.items():
        assert _stored(data_dir, ACTIVITIES_DIR, activity_id) == payload
    for activity_id in fetch_run.served.keys() - in_window.keys():
        assert not _stored_path(data_dir, ACTIVITIES_DIR, activity_id).exists()


@then(
    "each activity shows its date, sport, duration, distance, elevation gain and average heart rate"
)
def shows_summary(fetch_run: FetchRun) -> None:
    """Each activity of the window comes with exactly its six values.

    Args:
        fetch_run: Run of the scenario.
    """
    for activity_id in fetch_run.in_window():
        expected = EXPECTED_SUMMARY[activity_id].as_line()
        assert _summary(fetch_run.activity(activity_id)) == expected


@then("its average heart rate is empty")
def heart_rate_empty(fetch_run: FetchRun) -> None:
    """The heart rate is empty, not a number, and the other values are the recorded ones.

    Args:
        fetch_run: Run of the scenario.
    """
    activity = fetch_run.activity(WITHOUT_HEART_RATE)
    assert activity[HEART_RATE_FIELD] is None
    assert _summary(activity) == EXPECTED_SUMMARY[WITHOUT_HEART_RATE].as_line()


@then("the missing heart rate is counted in the missing measurements summary")
def counted_as_missing(fetch_run: FetchRun) -> None:
    """The missing measurements count one heart rate gap.

    Args:
        fetch_run: Run of the scenario.
    """
    assert fetch_run.result()["missing"][HEART_RATE_FIELD] == 1


@then("no password or one-time code is asked")
def nothing_asked(fetch_run: FetchRun, garmin: respx.MockRouter) -> None:
    """The fetch succeeds without any prompt, and only the personal key is sent.

    Args:
        fetch_run: Run of the scenario.
        garmin: Router replacing Garmin.
    """
    assert fetch_run.ended()["status"] == JobStatus.SUCCEEDED
    token_requests = [call.request for call in garmin.calls if call.request.url.path == TOKEN_PATH]
    assert [request.headers["Authorization"] for request in token_requests] == [
        f"{API_KEY_SCHEME} {API_KEY}"
    ]


@then("the fetch stops with an error naming the activity source and the failed step")
def stops_with_error(fetch_run: FetchRun) -> None:
    """The fetch fails with the code of a refused key, naming Garmin and the key exchange.

    Args:
        fetch_run: Run of the scenario.
    """
    job = fetch_run.ended()
    assert job["status"] == JobStatus.FAILED
    assert job["failure"]["code"] == ProblemCode.SOURCE_KEY_REFUSED
    assert job["failure"]["values"]["source"] == "Garmin"
    assert job["failure"]["values"]["step"] == SourceStep.KEY_EXCHANGE


@then("no partial result is presented as complete")
def no_partial_result(fetch_run: FetchRun, data_dir: Path) -> None:
    """The failed fetch brings no result, and nothing is stored.

    Args:
        fetch_run: Run of the scenario.
        data_dir: Data directory of the product.
    """
    assert fetch_run.ended()["result"] is None
    assert not (data_dir / SOURCE_NAME).exists()


@then("it is stored apart from the other activities, with the reason")
def stored_apart(data_dir: Path) -> None:
    """The spike is in quarantine with its reason, and not among the activities.

    Args:
        data_dir: Data directory of the product.
    """
    document = _stored(data_dir, QUARANTINE_DIR, ELEVATION_SPIKE)
    assert QualityIssue.ELEVATION_GAIN_TOO_STEEP in document["issues"]
    assert not _stored_path(data_dir, ACTIVITIES_DIR, ELEVATION_SPIKE).exists()


@then("it is listed among the activities set aside")
def listed_set_aside(fetch_run: FetchRun) -> None:
    """The fetch names the activity with its reason, and no other with a reason.

    Args:
        fetch_run: Run of the scenario.
    """
    issues = fetch_run.result()["issues"]
    set_aside = {activity_id for activity_id, reasons in issues.items() if reasons}
    assert set_aside == {ELEVATION_SPIKE}
    assert QualityIssue.ELEVATION_GAIN_TOO_STEEP in issues[ELEVATION_SPIKE]


@then("its values are not corrected or guessed")
def values_untouched(fetch_run: FetchRun, data_dir: Path) -> None:
    """The stored payload is the one Garmin sent, unchanged.

    Args:
        fetch_run: Run of the scenario.
        data_dir: Data directory of the product.
    """
    document = _stored(data_dir, QUARANTINE_DIR, ELEVATION_SPIKE)
    assert document["payload"] == fetch_run.served[ELEVATION_SPIKE]


@when(parsers.parse('on "{today}" the athlete asks for activities from "{since}" to "{until}"'))
def ask_window(fetch_run: FetchRun, product: Product, today: str, since: str, until: str) -> None:
    """Ask the API for a window on a given day, keeping its answer.

    Args:
        fetch_run: Run to fill.
        product: The product's API.
        today: Day the athlete asks on.
        since: First day.
        until: Last day.
    """
    on_day = datetime.combine(date.fromisoformat(today), FETCH_HOUR, tzinfo=UTC)
    with time_machine.travel(on_day, tick=True):
        answer = product.client.post(
            f"{API_PREFIX}{FETCHES}", json={"since": since, "until": until}
        )
    fetch_run.refusal_status = answer.status_code
    fetch_run.refusal = answer.json()


@then("the fetch is refused as a window the product cannot read, and no fetch runs")
def window_refused(fetch_run: FetchRun, product: Product) -> None:
    """The API answers an invalid window, and no fetch was started.

    Args:
        fetch_run: Run of the scenario.
        product: The product's API.
    """
    assert fetch_run.refusal_status == HTTPStatus.UNPROCESSABLE_CONTENT
    assert fetch_run.refusal is not None
    assert fetch_run.refusal["kind"] == ErrorKind.INVALID
    latest = product.client.get(f"{API_PREFIX}{FETCHES}/latest")
    assert latest.status_code == HTTPStatus.NOT_FOUND
