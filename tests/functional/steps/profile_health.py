"""Steps of the scenarios saving the Health section of the profile.

The replanning scenario saves the section through the API, as the form sends it, over
the invented athlete of the replanning scenarios on its Wednesday; the replay of the
recorded replanning proves the planner read the area, as only an identical request is
answered. The refusal is driven in the browser over the invented athlete of the profile
scenarios. A painful area is written to the health file the product reads, as a save
leaves it, so the scenarios of conservative mode replan nothing.
"""

import datetime as dt
import json
import os
import re
from http import HTTPStatus
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, then, when

from mycoach.api.app import API_PREFIX
from mycoach.application.settings import HEALTH_ENV
from mycoach.constraints import AthleteConstraints
from mycoach.facts import Sport
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from mycoach.planning_rules import Zone
from mycoach.write_lock import WriteLock
from tests.fixtures.planning import constraints_document, session, week
from tests.fixtures.replanning_scenario import REPLAN_NOON, SAVED_HEALTH
from tests.functional.product import WEEK_REPLANS, Product
from tests.functional.replan_run import ReplanRun
from tests.functional.steps.planning import STORED_AT
from tests.functional.steps.profile import PROFILE_PAGE

BUILT_SCENARIOS = frozenset({"AC-1116", "AC-1117", "AC-1125", "AC-1135"})
"""Scenarios whose behaviour is fully built and verified here."""

HEALTH_PATH = "/profile/health"
"""Path of the Health section, saved with PUT."""

SECTION = "Health"
"""Name of the section on the page."""

AREA_LABEL = re.compile("^Area")
"""Name of the choice of a body area, which the area chosen follows."""

AREA_WITHOUT_HISTORY = "Each body area needs its history."
"""What the form says when an area has no history."""

EPISODE_MONDAY = REPLAN_NOON.date() - dt.timedelta(days=2)
"""The Monday of the week, the ankle's last episode, two days before the Wednesday."""

HARD_ZONE: Zone = 4
"""Zone of the run stored as hard, from the cap's band up."""


def _write_painful_ankle(path: Path, since: dt.date | None) -> None:
    """Write the health file with the ankle said painful.

    Args:
        path: The health file the product reads.
        since: The ankle's last episode, None when not said.
    """
    health = {
        "schema_version": 1,
        "areas": [
            {
                "area": "ankle",
                "history": "invented sprains",
                "status": "painful",
                "last_episode": None if since is None else since.isoformat(),
            }
        ],
    }
    path.write_text(json.dumps(health), encoding="utf-8")


@given("the athlete said their ankle is painful in the Health section")
def painful_ankle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Write the ankle as painful, without its last episode, and point the product at it.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    health = tmp_path / "health.json"
    _write_painful_ankle(health, None)
    monkeypatch.setenv(HEALTH_ENV, str(health))


@given("the week's plan holds a hard run")
def plan_with_a_hard_run(plan_dir: Path) -> None:
    """Store a week with the commitments and a hard run on Tuesday.

    Args:
        plan_dir: Data directory.
    """
    constraints = AthleteConstraints.model_validate(constraints_document())
    run = session(1, zone=HARD_ZONE, km=6, title="Hill repeats")
    plan = week(constraints, [run])
    LocalPlanStore(plan_dir, WriteLock(plan_dir)).add(plan, PlanAuthor.COACH, STORED_AT)


@given("the athlete said their ankle is painful since Monday in the Health section")
def painful_ankle_since_monday() -> None:
    """Write the ankle as painful since the Monday of the week, in the athlete's file."""
    _write_painful_ankle(Path(os.environ[HEALTH_ENV]), EPISODE_MONDAY)


@then(
    "today asks how the ankle feels, its last episode on Monday, and points to the Health section"
)
def asks_about_the_ankle(page: Page) -> None:
    """The daily view holds the check-in on the ankle, with a link to the profile.

    Args:
        page: The athlete's browser tab.
    """
    line = page.get_by_role("region", name="Pain check-ins").get_by_role("status")
    episode = rf"{EPISODE_MONDAY:%A},? {EPISODE_MONDAY.day} {EPISODE_MONDAY:%B}"
    expect(line).to_contain_text(
        re.compile(f"Check-in on your Ankle, said painful, last episode {episode}")
    )
    expect(line).to_contain_text("how does it feel today?")
    expect(line.get_by_role("link", name="Health section")).to_have_attribute("href", "/profile")


@when(
    "the athlete adds the ankle with recurrent sprains, currently fine, and saves the Health "
    "section"
)
def saves_health(product: Product) -> None:
    """Save the section as recorded for the replanning; none was asked for before.

    Args:
        product: The product's API.
    """
    before = product.client.get(f"{API_PREFIX}{WEEK_REPLANS}/latest")
    assert before.status_code == HTTPStatus.NOT_FOUND, before.text
    saved = product.client.put(f"{API_PREFIX}{HEALTH_PATH}", json=SAVED_HEALTH)
    assert saved.status_code == HTTPStatus.OK, saved.text


@when("the athlete adds the knee without its history and saves the Health section")
def area_without_history(page: Page, profile_view: str) -> None:
    """Add the knee in the form, leave its history empty, and try to save.

    The click goes through even when Save is disabled, as an athlete's click would, and
    then sends nothing.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    page.get_by_role("button", name=f"Edit {SECTION}").click()
    form = page.get_by_role("form", name=SECTION)
    form.get_by_role("button", name="Add a body area").click()
    form.get_by_role("group", name="Body area 1").get_by_label(AREA_LABEL).select_option("knee")
    form.get_by_role("button", name="Save").click(force=True)


@then("the profile holds that area with its history and status")
def holds_area(product: Product) -> None:
    """The profile read again lists the area saved, with its history and status.

    Args:
        product: The product's API.
    """
    assert product.get("/profile")["health"]["areas"] == SAVED_HEALTH["areas"]


@then("the new version passes every rule and keeps a strength or mobility session")
def keeps_prevention(replan_run: ReplanRun) -> None:
    """The version stored passes, with a strength session from today on.

    Args:
        replan_run: Run of the scenario.
    """
    checked = replan_run.result()["checked"]
    assert checked["report"]["violations"] == []
    today = f"{REPLAN_NOON.date():%Y-%m-%d}"
    assert any(
        s["sport"] == Sport.STRENGTH and s["day"] >= today
        for s in checked["stored"]["plan"]["sessions"]
    )


@then("the Health section is refused for its history, and nothing is saved")
def refused_history(page: Page, profile_view: str) -> None:
    """The form says the area needs its history; the page read again lists no area.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    form = page.get_by_role("form", name=SECTION)
    expect(form.get_by_text(AREA_WITHOUT_HISTORY)).to_be_visible()
    expect(form.get_by_role("button", name="Save")).to_be_disabled()
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    section = page.get_by_role("region", name=SECTION)
    expect(section.get_by_role("listitem")).to_have_count(0)
