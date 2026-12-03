"""Steps of the replanning scenarios, driven through the API as the week view drives it.

The invented athlete is the one of the proposal scenario, on the Wednesday of the week
the model proposed; the model's answer to the replanning was recorded once.
"""

import datetime as dt
import re
from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from playwright.sync_api import Page, expect
from pytest_bdd import given, then, when

from mycoach.api.app import API_PREFIX
from mycoach.application.fetching import API_KEY_ENV as GARMIN_KEY_ENV
from mycoach.application.model import API_KEY_ENV
from mycoach.application.settings import DEFAULT_WEB_DIR, WEB_DIR_ENV
from mycoach.constraints import AthleteConstraints
from mycoach.facts import Sport
from mycoach.job_store import JobStatus
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from mycoach.sources.garmin_personal_api import ACTIVITY_SEARCH_PATH, TOKEN_PATH
from mycoach.week_plan import WeekPlan, commitments_on, week_days, week_start_of
from mycoach.write_lock import WriteLock
from tests.fixtures.planning import constraints_document, session
from tests.fixtures.planning_scenario import PLACEHOLDER_KEY, prepare
from tests.fixtures.replanning_scenario import (
    REPLAN_NOON,
    SATURDAY,
    SATURDAY_OFF_MESSAGE,
    TUESDAY,
    UNPLANNED_RIDE_ID,
    WEEK_START,
    proposed_plan,
    record_facts,
    store_proposed_plan,
    store_saturday_moved_out,
    unplanned_ride,
)
from tests.fixtures.say_run import SayRun
from tests.fixtures.simulated_mistral import SimulatedMistral
from tests.functional.daily_view import served_daily_view
from tests.functional.product import CURRENT_WEEK, FETCHES, WEEK_REPLANS, Product

BUILT_SCENARIOS = frozenset({"AC-116", "AC-117", "AC-121", "AC-122", "AC-123", "AC-124"})
"""Scenarios fully built and verified here."""

PAST_DAYS = (WEEK_START, WEEK_START + dt.timedelta(days=1))
"""Monday and Tuesday, past on the Wednesday the week is planned again."""


@dataclass
class ReplanRun:
    """What the API answered while the week was planned again.

    Attributes:
        job: The replanning job, once it ended.
        fetch: The fetch job, once it ended.
    """

    job: dict[str, Any] | None = None
    fetch: dict[str, Any] | None = None

    def result(self) -> dict[str, Any]:
        """Return the outcome of a replanning that ran to its end.

        Returns:
            The result of the job.
        """
        assert self.job is not None
        assert self.job["status"] == JobStatus.SUCCEEDED, self.job["failure"]
        result: dict[str, Any] = self.job["result"]
        return result


@pytest.fixture
def replan_run() -> ReplanRun:
    """Share what the API answered between the steps of a scenario.

    Returns:
        An empty run.
    """
    return ReplanRun()


def _store(tmp_path: Path) -> LocalPlanStore:
    """Open the plans of the invented athlete.

    Args:
        tmp_path: Temporary directory of the test.

    Returns:
        The store.
    """
    return LocalPlanStore(tmp_path / "data", WriteLock(tmp_path / "data"))


def _on_days(plan: WeekPlan, days: tuple[dt.date, ...]) -> list[str]:
    """Describe what a plan holds on some days, to compare two versions.

    Args:
        plan: A version of the week.
        days: The days.

    Returns:
        One canonical text per session and commitment on those days.
    """
    sessions = [s.model_dump_json() for s in plan.sessions if s.day in days]
    commitments = [c.model_dump_json() for c in plan.commitments if c.day in days]
    return sorted([*sessions, *commitments])


@given("the week's plan is stored and today is its Wednesday")
def stored_and_wednesday(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    freeze_day: Callable[[dt.date], None],
    mistral: SimulatedMistral,
) -> None:
    """Write the invented athlete, store the week the model proposed, and go to Wednesday.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
        mistral: The simulated Mistral, replaying the recorded answers.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(API_KEY_ENV, PLACEHOLDER_KEY)
    store_proposed_plan(tmp_path / "data")
    freeze_day(REPLAN_NOON.date())


@given("a run is reported on Monday and the athlete said they cannot train on Saturday")
def monday_run_and_saturday_off(tmp_path: Path) -> None:
    """Record the facts as processed messages store them once understood.

    Args:
        tmp_path: Temporary directory of the test.
    """
    record_facts(tmp_path / "data")


@when("the athlete asks the coach to replan this week")
def ask_to_replan(replan_run: ReplanRun, product: Product) -> None:
    """Ask for the rest of the week and follow the job until it ends, as the week view does.

    Args:
        replan_run: Run of the scenario.
        product: The product's API.
    """
    replan_run.job = product.run_job(WEEK_REPLANS)


@then("the new version is the plan at once, with the coach as author")
def new_version_is_the_plan(tmp_path: Path, replan_run: ReplanRun, product: Product) -> None:
    """A second version is stored by the coach, and the week shown is that version.

    Args:
        tmp_path: Temporary directory of the test.
        replan_run: Run of the scenario.
        product: The product's API.
    """
    stored = replan_run.result()["checked"]["stored"]
    versions = _store(tmp_path).versions(WEEK_START)
    assert [(v.version, v.author) for v in versions] == [
        (1, PlanAuthor.COACH),
        (2, PlanAuthor.COACH),
    ]
    assert product.get(CURRENT_WEEK)["checked"]["stored"] == stored


@then("in it, Monday and Tuesday are unchanged")
def past_days_unchanged(tmp_path: Path) -> None:
    """Sessions and commitments of the days past are those of the first version.

    Args:
        tmp_path: Temporary directory of the test.
    """
    first, latest = _store(tmp_path).versions(WEEK_START)
    assert _on_days(latest.plan, PAST_DAYS) == _on_days(first.plan, PAST_DAYS)


@then("no coached session is planned on Saturday")
def nothing_on_saturday(tmp_path: Path) -> None:
    """The day the athlete cannot train holds no coached session in the new version.

    Args:
        tmp_path: Temporary directory of the test.
    """
    latest = _store(tmp_path).latest(WEEK_START)
    assert latest is not None
    assert [s for s in latest.plan.sessions if s.day == SATURDAY] == []


@then("the days whose sessions changed are listed, with the coach's reason")
def changed_days_listed(replan_run: ReplanRun) -> None:
    """Saturday, whose session left, is among the days changed, and a reason is given.

    Args:
        replan_run: Run of the scenario.
    """
    result = replan_run.result()
    assert f"{SATURDAY:%Y-%m-%d}" in result["changed_days"]
    assert all(day >= f"{REPLAN_NOON.date():%Y-%m-%d}" for day in result["changed_days"])
    assert result["checked"]["stored"]["plan"]["rationale"]


RESTORE = "/weeks/current/restore"
"""Route that brings the previous version of the current week back."""

RIDE_EFFORT = 5
"""Effort the athlete gives the ride: moderate, the band of zone 3."""


@given("the week's plan holds a zone 3 ride yesterday")
def plan_with_a_ride_yesterday(
    coach_dir: Path, freeze_day: Callable[[dt.date], None], mistral: SimulatedMistral
) -> None:
    """Store a plan of the current week holding a zone 3 ride on Tuesday, and go to Wednesday.

    Args:
        coach_dir: Data directory of the product, with the invented constraints.
        freeze_day: Freezes the clock.
        mistral: The simulated Mistral, replaying the recorded extraction.
    """
    freeze_day(REPLAN_NOON.date())
    constraints = AthleteConstraints.model_validate(constraints_document())
    monday = week_start_of(REPLAN_NOON.date())
    ride = session(1, sport=Sport.ROAD_CYCLING, zone=3, km=None, title="Ride")
    plan = WeekPlan(
        week_start=monday,
        commitments=commitments_on(constraints, week_days(monday)),
        sessions=[ride.model_copy(update={"day": TUESDAY})],
        rationale="Intent of the week",
    )
    LocalPlanStore(coach_dir, WriteLock(coach_dir)).add(plan, PlanAuthor.COACH, REPLAN_NOON)


@then("the effort is recorded")
def effort_recorded(say_run: SayRun) -> None:
    """The ride of Tuesday is reported with the effort the athlete gave.

    Args:
        say_run: Run of the scenario.
    """
    efforts = [
        (fact["day"], fact["effort"])
        for fact in say_run.reply()["facts"]
        if fact["kind"] == "session"
    ]
    assert efforts == [(f"{TUESDAY:%Y-%m-%d}", RIDE_EFFORT)]


@then("the week is not planned again")
def not_planned_again(coach_dir: Path, product: Product) -> None:
    """No replanning was asked for, and the plan keeps its only version.

    Args:
        coach_dir: Data directory of the product.
        product: The product's API.
    """
    latest = product.client.get(f"{API_PREFIX}{WEEK_REPLANS}/latest")
    assert latest.status_code == HTTPStatus.NOT_FOUND, latest.text
    versions = LocalPlanStore(coach_dir, WriteLock(coach_dir)).versions(WEEK_START)
    assert [v.version for v in versions] == [1]


@given("the coach planned the rest of the week again by itself")
def replanned_by_itself(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    freeze_day: Callable[[dt.date], None],
) -> None:
    """Store the proposed week, then a second version by the coach, on the Wednesday.

    The second version changed Monday, as a session done longer does, and moved
    Saturday's sessions to Sunday.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    store_proposed_plan(tmp_path / "data")
    freeze_day(REPLAN_NOON.date())
    first = proposed_plan()
    sunday = SATURDAY + dt.timedelta(days=1)
    sessions = [
        s.model_copy(update={"title": f"{s.title} (done)"})
        if s.day == WEEK_START
        else s.model_copy(update={"day": sunday})
        if s.day == SATURDAY
        else s
        for s in first.sessions
    ]
    second = first.model_copy(update={"sessions": sessions, "rationale": "Moved to Sunday"})
    _store(tmp_path).add(second, PlanAuthor.COACH, REPLAN_NOON)


@when("the athlete restores the previous version")
def restore_previous(
    page: Page,
    monkeypatch: pytest.MonkeyPatch,
    replan_run: ReplanRun,
) -> None:
    """Restore the previous version from the week strip.

    Args:
        page: The athlete's browser tab.
        monkeypatch: Pytest helper to change the environment.
        replan_run: Run of the scenario, holding the answer.
    """
    monkeypatch.setenv(WEB_DIR_ENV, str(DEFAULT_WEB_DIR.resolve()))
    with served_daily_view() as address:
        page.goto(address)
        strip = page.get_by_role("region", name=re.compile("^This week"))
        expect(strip.get_by_text("Version 2, by the coach")).to_be_visible()
        with page.expect_response(lambda answer: answer.url.endswith(RESTORE)) as answered:
            strip.get_by_role("button", name="Restore previous version").click()
        expect(strip.get_by_text("Version 3, by you")).to_be_visible()
    result = answered.value.json()
    replan_run.job = {"status": JobStatus.SUCCEEDED, "result": result}


@then("it is the plan again for the days to come, with the athlete as author")
def restored_for_days_to_come(tmp_path: Path, replan_run: ReplanRun, product: Product) -> None:
    """A third version by the athlete holds the first version's sessions from Wednesday.

    Args:
        tmp_path: Temporary directory of the test.
        replan_run: Run of the scenario.
        product: The product's API.
    """
    result = replan_run.result()
    assert result["refused"] is None
    assert result["restored_version"] == 1
    first, _, restored = _store(tmp_path).versions(WEEK_START)
    assert (restored.version, restored.author) == (3, PlanAuthor.ATHLETE)
    to_come = tuple(d for d in week_days(WEEK_START) if d >= REPLAN_NOON.date())
    assert _on_days(restored.plan, to_come) == _on_days(first.plan, to_come)
    assert product.get(CURRENT_WEEK)["checked"]["stored"]["version"] == restored.version


@then("the same restore sent again is answered with it, nothing more stored")
def restore_sent_again(tmp_path: Path, replan_run: ReplanRun, product: Product) -> None:
    """The request sent again, as after a lost answer, gets the restore already made.

    Args:
        tmp_path: Temporary directory of the test.
        replan_run: Run of the scenario, holding the first answer.
        product: The product's API.
    """
    again = product.client.post(f"{API_PREFIX}{RESTORE}", json={"replaces": 2})

    assert again.status_code == HTTPStatus.OK, again.text
    first = replan_run.result()
    answer = again.json()
    assert answer["restored_version"] == first["restored_version"]
    assert answer["checked"]["stored"]["version"] == first["checked"]["stored"]["version"]
    assert answer["changed_days"] == first["changed_days"]
    assert [v.version for v in _store(tmp_path).versions(WEEK_START)] == [1, 2, 3]


@then("a restore naming an older version than the one replaced is refused")
def restore_of_an_older_version_refused(tmp_path: Path, product: Product) -> None:
    """A request naming version 1, no longer the plan nor the one restored over, conflicts.

    Args:
        tmp_path: Temporary directory of the test.
        product: The product's API.
    """
    stale = product.client.post(f"{API_PREFIX}{RESTORE}", json={"replaces": 1})

    assert stale.status_code == HTTPStatus.CONFLICT, stale.text
    assert [v.version for v in _store(tmp_path).versions(WEEK_START)] == [1, 2, 3]


@then("the days already past stay as they are")
def past_days_kept(tmp_path: Path) -> None:
    """Monday and Tuesday are those of the version replaced, not of the one restored.

    Args:
        tmp_path: Temporary directory of the test.
    """
    _, replaced, restored = _store(tmp_path).versions(WEEK_START)
    assert _on_days(restored.plan, PAST_DAYS) == _on_days(replaced.plan, PAST_DAYS)


@given("the week's plan is stored twice and today is its Wednesday")
def stored_twice(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    freeze_day: Callable[[dt.date], None],
    mistral: SimulatedMistral,
) -> None:
    """Store a first version without Saturday, then the proposed week as version 2.

    The replanning starts from version 2, as recorded; version 1 leaves Saturday free, so
    restoring it passes the rules once Saturday is said unavailable.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
        mistral: The simulated Mistral, replaying the recorded answers.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(API_KEY_ENV, PLACEHOLDER_KEY)
    proposed = proposed_plan()
    without_saturday = [s for s in proposed.sessions if s.day != SATURDAY]
    store = _store(tmp_path)
    store.add(
        proposed.model_copy(update={"sessions": without_saturday}), PlanAuthor.COACH, REPLAN_NOON
    )
    store.add(proposed, PlanAuthor.COACH, REPLAN_NOON)
    freeze_day(REPLAN_NOON.date())


@given("while the coach replans, the athlete restores the previous version")
def restores_while_replanning(mistral: SimulatedMistral, product: Product) -> None:
    """Restore version 1 over version 2 while the model answers.

    Args:
        mistral: The simulated Mistral.
        product: The product's API.
    """

    def restore() -> None:
        """Restore through its route, as the week strip does."""
        product.post(RESTORE, {"replaces": 2})

    mistral.while_answering = restore


@then("the coach's new version is not stored, and the athlete is told why")
def not_stored_after_restore(replan_run: ReplanRun) -> None:
    """The replanning fails with a conflict naming the restore.

    Args:
        replan_run: Run of the scenario.
    """
    assert replan_run.job is not None
    assert replan_run.job["status"] == JobStatus.FAILED
    assert "restored" in replan_run.job["failure"]["detail"]


@then("the version the athlete restored stays the plan")
def restore_stays(tmp_path: Path) -> None:
    """The latest version is the athlete's restore.

    Args:
        tmp_path: Temporary directory of the test.
    """
    latest = _store(tmp_path).latest(WEEK_START)
    assert latest is not None
    assert (latest.version, latest.author) == (3, PlanAuthor.ATHLETE)


GARMIN_KEY = "replanning-garmin-key"  # pragma: allowlist secret
"""Personal key of the activity platform set for the scenario."""

GARMIN_TOKEN = "replanning-garmin-token"  # noqa: S105  # nosec B105
"""Token answered by the simulated token exchange."""


@given("a mountain bike ride the plan does not hold is on the activity platform for Tuesday")
def ride_on_platform(garmin: respx.MockRouter, monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the simulated platform hold the recorded ride, shifted to Tuesday.

    Args:
        garmin: Router replacing the activity platform.
        monkeypatch: Pytest helper to change the environment.
    """
    monkeypatch.setenv(GARMIN_KEY_ENV, GARMIN_KEY)
    payload = unplanned_ride()
    garmin.post(TOKEN_PATH).respond(HTTPStatus.OK, text=GARMIN_TOKEN)

    def search(request: httpx.Request) -> httpx.Response:
        """Answer the search with the ride on its first page only.

        Args:
            request: Search request.

        Returns:
            The page.
        """
        is_first_page = int(request.url.params["start"]) == 0
        return httpx.Response(HTTPStatus.OK, json=[payload] if is_first_page else [])

    garmin.get(ACTIVITY_SEARCH_PATH).mock(side_effect=search)


@when("the athlete fetches their activities")
def fetches(replan_run: ReplanRun, product: Product) -> None:
    """Fetch Tuesday's activities and wait until the fetch ends, as the fetch button does.

    No replanning was asked for before, so the one found after comes from the server.

    Args:
        replan_run: Run of the scenario.
        product: The product's API.
    """
    before = product.client.get(f"{API_PREFIX}{WEEK_REPLANS}/latest")
    assert before.status_code == HTTPStatus.NOT_FOUND, before.text
    day = f"{TUESDAY:%Y-%m-%d}"
    replan_run.fetch = product.run_job(FETCHES, {"since": day, "until": day})
    assert replan_run.fetch["status"] == JobStatus.SUCCEEDED, replan_run.fetch["failure"]


@then("the coach plans the rest of the week again by itself")
def planned_again_by_itself(
    tmp_path: Path, replan_run: ReplanRun, product: Product, mistral: SimulatedMistral
) -> None:
    """A replanning was asked for without the athlete, and stored a second version.

    Args:
        tmp_path: Temporary directory of the test.
        replan_run: Run of the scenario.
        product: The product's API.
        mistral: The simulated model, asked once, by that replanning.
    """
    latest = product.get(f"{WEEK_REPLANS}/latest")
    replan_run.job = product.follow(WEEK_REPLANS, latest["job_id"])
    stored = replan_run.result()["checked"]["stored"]
    assert (stored["version"], stored["author"]) == (2, PlanAuthor.COACH)
    assert [v.version for v in _store(tmp_path).versions(WEEK_START)] == [1, 2]
    assert mistral.requests == 1


@then("the new version passes every rule, the ride counted among the days past")
def passes_with_the_ride(replan_run: ReplanRun, product: Product) -> None:
    """The week read now has no violation, and the ride is among the activities recorded.

    That the ride counted is proved by the replay itself: the recorded request holds it
    among the sessions done this week, and only an identical request is answered.

    Args:
        replan_run: Run of the scenario.
        product: The product's API.
    """
    assert replan_run.result()["checked"]["report"]["violations"] == []
    assert product.get(CURRENT_WEEK)["checked"]["report"]["violations"] == []
    listed = product.get("/activities")["activities"]
    assert str(UNPLANNED_RIDE_ID) in {a["activity_id"] for a in listed}


@given(
    "the week's plan is stored twice, the second without Saturday's sessions, "
    "and today is its Wednesday"
)
def stored_with_saturday_moved_out(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    freeze_day: Callable[[dt.date], None],
    mistral: SimulatedMistral,
) -> None:
    """Store the proposed week, then the coach's version without Saturday, on the Wednesday.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
        mistral: The simulated Mistral, replaying the recorded answers.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(API_KEY_ENV, PLACEHOLDER_KEY)
    store_saturday_moved_out(tmp_path / "data")
    freeze_day(REPLAN_NOON.date())


@given(
    "while the athlete's message saying they cannot train on Saturday is processed, "
    "the athlete restores the previous version, which holds Saturday's sessions"
)
def restores_while_message_processed(
    tmp_path: Path, mistral: SimulatedMistral, product: Product
) -> None:
    """Restore version 1 over version 2 while the model reads the message.

    Args:
        tmp_path: Temporary directory of the test.
        mistral: The simulated Mistral.
        product: The product's API.
    """
    held = [s.day for s in _store(tmp_path).versions(WEEK_START)[0].plan.sessions]
    assert SATURDAY in held

    def restore() -> None:
        """Restore through its route, as the week strip does."""
        product.post(RESTORE, {"replaces": 2})

    mistral.while_answering = restore


@when("the message is processed")
def message_processed(say_run: SayRun, product: Product) -> None:
    """Send the message and wait until it is processed, as the chat does.

    Args:
        say_run: Run of the scenario.
        product: The product's API.
    """
    say_run.send(product, SATURDAY_OFF_MESSAGE)
    say_run.understood()


@then("the coach plans the rest of the week again by itself, over the restored version")
def planned_over_the_restore(
    tmp_path: Path, replan_run: ReplanRun, product: Product, mistral: SimulatedMistral
) -> None:
    """A replanning was asked for without the athlete and stored over the athlete's restore.

    Args:
        tmp_path: Temporary directory of the test.
        replan_run: Run of the scenario.
        product: The product's API.
        mistral: The simulated model, asked for the message, then by that replanning.
    """
    latest = product.get(f"{WEEK_REPLANS}/latest")
    replan_run.job = product.follow(WEEK_REPLANS, latest["job_id"])
    stored = replan_run.result()["checked"]["stored"]
    assert (stored["version"], stored["author"]) == (4, PlanAuthor.COACH)
    authors = [(v.version, v.author) for v in _store(tmp_path).versions(WEEK_START)]
    assert authors[2] == (3, PlanAuthor.ATHLETE)
    assert mistral.requests == 2


@then(
    "the coach's version is planned with Saturday unavailable, so it holds no session on Saturday"
)
def planned_with_saturday_off(tmp_path: Path) -> None:
    """The version stored over the restore read the message: nothing coached on Saturday.

    That it was asked on the restored version and the message's facts is proved by the
    replay itself: only the recorded request is answered.

    Args:
        tmp_path: Temporary directory of the test.
    """
    latest = _store(tmp_path).latest(WEEK_START)
    assert latest is not None
    assert [s.title for s in latest.plan.sessions if s.day == SATURDAY] == []
