"""Steps of `acceptance/activity-source.feature`: AC-700, AC-701, AC-702, AC-703, AC-705.

The product is driven through its command line entry point. Garmin is replaced at the
HTTP level by the recorded and anonymised payloads of `tests/fixtures`.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from pytest_bdd import given, parsers, then, when

from mycoach.cli import API_KEY_ENV, DATA_DIR_ENV, main
from mycoach.sources.garmin_personal_api import ACTIVITY_SEARCH_PATH, BASE_URL, TOKEN_PATH
from tests.fixtures import load_garmin_payload

SOURCE_DIR = "garmin_connect"
"""Folder of the activity source under the data directory."""

API_KEY = "functional-test-key"  # pragma: allowlist secret
"""Personal key configured for every scenario."""

BEARER_TOKEN = "functional-test-token"  # noqa: S105  # nosec B105
"""Token answered by the simulated token exchange."""

FULL_WINDOW = ("2030-01-01", "2030-01-31")
"""Date window that holds every recorded activity, whose dates were shifted to 2030."""

PLAUSIBLE_ACTIVITIES = (
    "run_with_heart_rate",
    "run_without_heart_rate",
    "virtual_ride",
    "pool_swim",
)
"""Recorded activities with believable measurements."""

EXPECTED_SUMMARY = {
    "900000001": ("2030-01-02 12:05", "running", "1h18", "12.6 km", "425 m D+", "137 bpm"),
    "900000002": ("2030-01-03 12:32", "running", "0h40", "7.7 km", "26 m D+", "-"),
    "900000003": ("2030-01-04 12:01", "virtual_ride", "0h45", "23.7 km", "220 m D+", "126 bpm"),
    "900000004": ("2030-01-05 20:49", "lap_swimming", "0h18", "1.0 km", "-", "118 bpm"),
}
"""What the athlete must read for each plausible activity, worked out by hand from its
payload: date, sport, duration, distance, elevation gain, average heart rate."""

WITHOUT_HEART_RATE = "900000002"
"""Recorded run without heart rate."""

ELEVATION_SPIKE = "900000005"
"""Recorded run with about 12,600 m of elevation gain over 9 km."""

ELEVATION_SPIKE_REASON = "elevation_gain_too_steep"
"""Reason shown and stored for the elevation spike, among any other reason found."""

HEART_RATE_FIELD = "average_hr_bpm"
"""Name of the average heart rate in the list of missing measurements."""

EXIT_OK = 0
"""Exit code of a successful fetch."""

EXIT_ERROR = 1
"""Exit code of a failed fetch."""


@dataclass
class FetchRun:
    """One run of the fetch command and what the simulated source served.

    Attributes:
        served: Payloads the source holds, by activity identifier.
        exit_code: Exit code of the command, once run.
        output: Standard output of the command.
        errors: Standard error of the command.
    """

    served: dict[str, dict[str, Any]] = field(default_factory=dict)
    exit_code: int | None = None
    output: str = ""
    errors: str = ""


class NoInput:
    """Standard input that fails the scenario if the command asks for anything."""

    def read(self, *_: object) -> str:
        """Fail on any read.

        Raises:
            AssertionError: Always.
        """
        raise AssertionError("the command asked for input")

    readline = read


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the product at an empty data directory, with the personal key configured.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.

    Returns:
        The data directory.
    """
    monkeypatch.setenv(DATA_DIR_ENV, str(tmp_path))
    monkeypatch.setenv(API_KEY_ENV, API_KEY)
    monkeypatch.setattr("sys.stdin", NoInput())
    return tmp_path


@pytest.fixture
def garmin() -> Iterator[respx.MockRouter]:
    """Replace Garmin with a router that answers on its real address.

    Yields:
        The router, which fails the scenario on any request it does not expect.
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
        """Answer an activity search like Garmin, by start date window and page.

        Args:
            request: Search request.

        Returns:
            The page of activities that started in the window.
        """
        start = date.fromisoformat(request.url.params["startDate"])
        end = date.fromisoformat(request.url.params["endDate"])
        in_window = [
            payload for payload in fetch_run.served.values() if start <= _start_day(payload) <= end
        ]
        offset = int(request.url.params["start"])
        limit = int(request.url.params["limit"])
        return httpx.Response(200, json=in_window[offset : offset + limit])

    garmin.get(ACTIVITY_SEARCH_PATH).mock(side_effect=search)


def _start_day(payload: dict[str, Any]) -> date:
    """Read the local start day of a recorded payload.

    Args:
        payload: Recorded Garmin payload.

    Returns:
        Its start day.
    """
    return datetime.fromisoformat(payload["startTimeLocal"]).date()


def _fetch(fetch_run: FetchRun, capsys: pytest.CaptureFixture[str], since: str, until: str) -> None:
    """Run the fetch command and keep what it printed.

    Args:
        fetch_run: Run to fill.
        capsys: Pytest helper capturing the output.
        since: First day.
        until: Last day.
    """
    fetch_run.exit_code = main(["--since", since, "--until", until])
    captured = capsys.readouterr()
    fetch_run.output, fetch_run.errors = captured.out, captured.err


def _summary_line(fetch_run: FetchRun, activity_id: str) -> str:
    """Find the summary line of one activity.

    Args:
        fetch_run: Finished run.
        activity_id: Activity identifier.

    Returns:
        The line that starts with the activity's date and time.
    """
    start = EXPECTED_SUMMARY[activity_id][0]
    lines = [line for line in fetch_run.output.splitlines() if line.startswith(start)]
    assert len(lines) == 1, f"expected one summary line starting with {start}"
    return lines[0]


def _stored(data_dir: Path, folder: str, activity_id: str) -> dict[str, Any]:
    """Read a stored document.

    Args:
        data_dir: Data directory.
        folder: `activities` or `quarantine`.
        activity_id: Activity identifier.

    Returns:
        The stored JSON document.
    """
    path = data_dir / SOURCE_DIR / folder / f"{activity_id}.json"
    document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return document


@given("the athlete is connected to the activity source")
@given("the athlete configured a valid personal key for the activity source")
def connected(data_dir: Path, garmin: respx.MockRouter, fetch_run: FetchRun) -> None:
    """Garmin accepts the key and holds the plausible recorded activities."""
    _serve(garmin, fetch_run, PLAUSIBLE_ACTIVITIES)


@given("an activity recorded without heart rate")
def without_heart_rate(data_dir: Path, garmin: respx.MockRouter, fetch_run: FetchRun) -> None:
    """Garmin holds a run recorded without heart rate."""
    _serve(garmin, fetch_run, ("run_without_heart_rate",))


@given("an activity whose elevation data cannot be true, such as 12,600 m of gain over 9 km")
def elevation_spike(data_dir: Path, garmin: respx.MockRouter, fetch_run: FetchRun) -> None:
    """Garmin holds a plausible run and a run with an impossible elevation gain."""
    _serve(garmin, fetch_run, ("run_with_heart_rate", "run_elevation_spike"))


@given("the activity source rejects the personal key")
def key_rejected(data_dir: Path, garmin: respx.MockRouter) -> None:
    """Garmin answers the token exchange with 401."""
    garmin.post(TOKEN_PATH).respond(401)


@when(parsers.parse('the athlete fetches activities from "{since}" to "{until}"'))
def fetch_window(
    fetch_run: FetchRun, capsys: pytest.CaptureFixture[str], since: str, until: str
) -> None:
    """Fetch the given window."""
    _fetch(fetch_run, capsys, since, until)


@when("the athlete fetches activities")
@when("the activity is fetched")
def fetch_all(fetch_run: FetchRun, capsys: pytest.CaptureFixture[str]) -> None:
    """Fetch a window holding every recorded activity."""
    _fetch(fetch_run, capsys, *FULL_WINDOW)


@then("every activity that started in that window is stored locally, with its raw payload")
def stored_raw(fetch_run: FetchRun, data_dir: Path) -> None:
    """Each served activity is stored exactly as Garmin sent it."""
    assert fetch_run.exit_code == EXIT_OK
    for activity_id, payload in fetch_run.served.items():
        assert _stored(data_dir, "activities", activity_id) == payload


@then(
    "each activity shows its date, sport, duration, distance, elevation gain and average heart rate"
)
def shows_summary(fetch_run: FetchRun) -> None:
    """Each activity has one line with its six values."""
    for activity_id in fetch_run.served:
        line = _summary_line(fetch_run, activity_id)
        for value in EXPECTED_SUMMARY[activity_id]:
            assert value in line


@then("its average heart rate is empty")
def heart_rate_empty(fetch_run: FetchRun) -> None:
    """The heart rate column shows a dash, not a number."""
    assert _summary_line(fetch_run, WITHOUT_HEART_RATE).split()[-1] == "-"


@then("the activity is listed among the activities with missing measurements")
def listed_as_missing(fetch_run: FetchRun) -> None:
    """The missing measurements section counts the heart rate gap."""
    _, _, gaps = fetch_run.output.partition("Missing measurements")
    assert f"{HEART_RATE_FIELD}: 1" in gaps


@then("no password or one-time code is asked")
def nothing_asked(fetch_run: FetchRun) -> None:
    """The fetch succeeds without reading any input; the standard input fails if read."""
    assert fetch_run.exit_code == EXIT_OK


@then("the fetch stops with an error naming the activity source and the failed step")
def stops_with_error(fetch_run: FetchRun) -> None:
    """The command fails and names Garmin and the token exchange."""
    assert fetch_run.exit_code == EXIT_ERROR
    assert "Garmin" in fetch_run.errors
    assert "token exchange" in fetch_run.errors


@then("no partial result is presented as complete")
def no_partial_result(fetch_run: FetchRun, data_dir: Path) -> None:
    """No summary is printed and nothing is stored."""
    assert fetch_run.output == ""
    assert not (data_dir / SOURCE_DIR).exists()


@then("it is stored apart from the other activities, with the reason")
def stored_apart(fetch_run: FetchRun, data_dir: Path) -> None:
    """The spike is in quarantine with its reason, and not among the activities."""
    document = _stored(data_dir, "quarantine", ELEVATION_SPIKE)
    assert ELEVATION_SPIKE_REASON in document["issues"]
    assert not (data_dir / SOURCE_DIR / "activities" / f"{ELEVATION_SPIKE}.json").exists()


@then("it is listed among the activities set aside")
def listed_set_aside(fetch_run: FetchRun) -> None:
    """The set-aside section names the activity and its reason."""
    _, _, set_aside = fetch_run.output.partition("set aside")
    assert ELEVATION_SPIKE in set_aside
    assert ELEVATION_SPIKE_REASON in set_aside


@then("its values are not corrected or guessed")
def values_untouched(fetch_run: FetchRun, data_dir: Path) -> None:
    """The stored payload is the one Garmin sent, unchanged."""
    document = _stored(data_dir, "quarantine", ELEVATION_SPIKE)
    assert document["payload"] == fetch_run.served[ELEVATION_SPIKE]
