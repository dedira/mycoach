"""Steps of the weekly load chart, through the API and in a headless browser.

The invented athlete is the one of the replanning scenarios, on the Wednesday of the week
the model proposed. The proposed week is stored for that week and, moved back by whole
weeks, for the three weeks before; the recorded activities of the scenario fall in two of
them.
"""

import datetime as dt
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, then, when

from mycoach.activities import ON_FOOT
from mycoach.application.model import API_KEY_ENV
from mycoach.days import DAYS_IN_WEEK
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from mycoach.planning_rules import PlanningRules
from mycoach.report_matching import FACT_SPORT_FAMILIES
from mycoach.rules import RpeCategoryAnchors
from mycoach.week_plan import WeekPlan
from mycoach.write_lock import WriteLock
from tests.fixtures.planning_scenario import PLACEHOLDER_KEY, prepare
from tests.fixtures.replanning_scenario import REPLAN_NOON, WEEK_START, proposed_plan
from tests.functional.product import Product

BUILT_SCENARIOS = frozenset({"AC-218", "AC-319"})
"""Scenarios fully built and verified here."""

RULES_DIR = Path(__file__).parents[3] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

WEEKLY_LOAD = "/load/weeks"
"""Route of the weekly load history."""

PLANNED_WEEKS = 4
"""Weeks with a plan: the current one and the three before."""

WEEKS_SHOWN = 13
"""Weeks the history holds: twelve before the current one, and the current one."""


def _moved(plan: WeekPlan, weeks: int) -> WeekPlan:
    """Move a plan back by whole weeks, its sessions and commitments with it.

    Args:
        plan: The plan.
        weeks: Weeks to move it back.

    Returns:
        The same plan, weeks earlier.
    """
    shift = dt.timedelta(days=DAYS_IN_WEEK * weeks)
    return plan.model_copy(
        update={
            "week_start": plan.week_start - shift,
            "sessions": [s.model_copy(update={"day": s.day - shift}) for s in plan.sessions],
            "commitments": [c.model_copy(update={"day": c.day - shift}) for c in plan.commitments],
        }
    )


@given("a plan was stored for the last three weeks and the current one")
def four_plans(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, freeze_day: Any) -> None:
    """Write the invented athlete, store the four plans and go to the Wednesday.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(API_KEY_ENV, PLACEHOLDER_KEY)
    data = tmp_path / "data"
    store = LocalPlanStore(data, WriteLock(data))
    for weeks in range(PLANNED_WEEKS):
        store.add(_moved(proposed_plan(), weeks), PlanAuthor.COACH, REPLAN_NOON)
    freeze_day(REPLAN_NOON.date())


@given("activities were imported in those weeks")
def activities_in_weeks(product: Product) -> None:
    """The recorded activities of the scenario are listed, some in the planned weeks.

    Args:
        product: The product's API.
    """
    first_planned = WEEK_START - dt.timedelta(days=DAYS_IN_WEEK * (PLANNED_WEEKS - 1))
    days = [a["start_local"][:10] for a in product.get("/activities")["activities"]]
    assert any(day >= f"{first_planned:%Y-%m-%d}" for day in days)


@pytest.fixture
def weekly_history() -> dict[str, Any]:
    """Share the history the API answered between the steps of a scenario.

    Returns:
        An empty holder.
    """
    return {}


@when("the weekly load history is computed")
def computed(product: Product, weekly_history: dict[str, Any]) -> None:
    """Read the weekly load history through the API.

    Args:
        product: The product's API.
        weekly_history: Holder of the answer.
    """
    weekly_history.update(product.get(WEEKLY_LOAD))


@then("each week, the current one included, has its systemic load and its on-foot load")
def loads_of_each_week(weekly_history: dict[str, Any]) -> None:
    """Thirteen weeks, the last one current, and some load done in the planned weeks.

    Args:
        weekly_history: The history.
    """
    weeks = weekly_history["weeks"]
    assert len(weeks) == WEEKS_SHOWN
    assert [w["is_current"] for w in weeks] == [False] * (WEEKS_SHOWN - 1) + [True]
    assert weeks[-1]["week_start"] == f"{WEEK_START:%Y-%m-%d}"
    planned = weeks[-PLANNED_WEEKS:]
    assert sum(w["systemic_load"] for w in planned) + sum(w["on_foot_km"] for w in planned) > 0
    current = weeks[-1]
    assert (current["systemic_load"], current["on_foot_km"], current["unknown_sessions"]) == (
        0,
        0,
        0,
    )


@then(
    "each planned week has a target systemic load from its sessions and commitments, and a"
    " target on-foot distance from its runs"
)
def targets_of_planned_weeks(weekly_history: dict[str, Any]) -> None:
    """Each planned week targets what the plan's zones, commitments and runs give.

    The expected target is read from the recorded plan and the rule files: each session
    its duration times the effort of its zone's band, each commitment with a duration
    and an intensity its duration times that intensity's effort, the runs their distance.

    Args:
        weekly_history: The history.
    """
    plan = proposed_plan()
    rules = PlanningRules.load(RULES_DIR)
    anchors = RpeCategoryAnchors.load(RULES_DIR)
    sessions = sum(
        s.duration_minutes * anchors.for_intensity(rules.zone_bands.band(s.zone)).rpe
        for s in plan.sessions
    )
    commitments = [
        c.duration_minutes * anchors.for_intensity(c.intensity).rpe
        for c in plan.commitments
        if c.duration_minutes is not None and c.intensity is not None
    ]
    on_foot = sum(
        s.distance_km
        for s in plan.sessions
        if s.distance_km is not None and FACT_SPORT_FAMILIES[s.sport] in ON_FOOT
    )
    expected = {
        "systemic_load": sessions + sum(commitments),
        "on_foot_km": on_foot,
        "untargeted_commitments": len(plan.commitments) - len(commitments),
    }
    for week in weekly_history["weeks"][-PLANNED_WEEKS:]:
        target = week["target"]
        assert target is not None
        assert {key: target[key] for key in expected} == pytest.approx(expected)


@then("a week without a stored plan has no target")
def no_target_without_plan(weekly_history: dict[str, Any]) -> None:
    """The weeks before the planned ones have no target.

    Args:
        weekly_history: The history.
    """
    assert all(w["target"] is None for w in weekly_history["weeks"][:-PLANNED_WEEKS])


@then("each week says how much of its load is unknown")
def unknown_load(weekly_history: dict[str, Any]) -> None:
    """Each week counts its sessions of unknown load; without heart rate profile, some are.

    Args:
        weekly_history: The history.
    """
    weeks = weekly_history["weeks"]
    assert all(w["unknown_sessions"] >= 0 for w in weeks)
    assert sum(w["unknown_sessions"] for w in weeks) > 0


@then("each week says how many of its sessions on foot have no distance, done and planned")
def on_foot_without_distance(weekly_history: dict[str, Any]) -> None:
    """Each week counts its sessions on foot done without a distance; each target, planned.

    Args:
        weekly_history: The history.
    """
    weeks = weekly_history["weeks"]
    assert all(w["on_foot_without_distance"] >= 0 for w in weeks)
    targets = [w["target"] for w in weeks if w["target"] is not None]
    assert targets
    assert all(t["on_foot_without_distance"] >= 0 for t in targets)


CHART_CAPTION = "Systemic load and distance on foot, each against its target"
"""Name of the weekly load chart."""


@then("the top of the page shows one chart with two axes")
def chart_on_top(page: Page) -> None:
    """The weekly load card comes first and holds one chart, with a table of its values.

    Args:
        page: The athlete's browser tab.
    """
    first = page.get_by_role("main").get_by_role("region").first
    expect(first).to_have_accessible_name("Weekly load")
    expect(first.get_by_role("figure")).to_have_count(1)
    expect(first.get_by_role("figure", name=CHART_CAPTION)).to_be_visible()
    table = page.get_by_role("table", name="Weekly load, done and targeted")
    expect(table.get_by_role("row")).to_have_count(WEEKS_SHOWN + 1)


@then("the systemic load done and its target are read on the main axis")
def load_on_main_axis(page: Page) -> None:
    """The legend puts the systemic load on the left axis; the table gives its target.

    Args:
        page: The athlete's browser tab.
    """
    expect(page.get_by_text("Systemic load (duration x effort) done, left axis")).to_be_visible()
    table = page.get_by_role("table", name="Weekly load, done and targeted")
    expect(table.get_by_role("row").last).to_contain_text("target")


@then("the distance on foot done and its target are read on the second axis")
def distance_on_second_axis(page: Page) -> None:
    """The legend puts the distance on foot on the right axis; the table gives its target.

    Args:
        page: The athlete's browser tab.
    """
    expect(page.get_by_text("Distance on foot done, right axis")).to_be_visible()
    table = page.get_by_role("table", name="Weekly load, done and targeted")
    expect(table.get_by_role("row").last).to_contain_text("km done, target")


@then("each series and its target share one colour, distinct from the other series")
def series_colours(page: Page) -> None:
    """The solid line and the dashed target lines of a series have one stroke colour.

    The two series' target lines also have two distinct dash patterns.

    Args:
        page: The athlete's browser tab.
    """
    figure = page.get_by_role("figure", name=CHART_CAPTION)
    lines = figure.locator("path").evaluate_all(
        "paths => paths.map(p => ({dash: p.getAttribute('stroke-dasharray'),"
        " stroke: getComputedStyle(p).stroke}))"
    )
    solid = [line["stroke"] for line in lines if line["dash"] is None]
    dashed = {line["stroke"] for line in lines if line["dash"] is not None}
    patterns = {line["dash"] for line in lines if line["dash"] is not None}
    assert len(solid) == len(set(solid)) == 2
    assert dashed == set(solid)
    assert len(patterns) == 2


@then("the current week is marked as in progress")
def current_in_progress(page: Page) -> None:
    """The last week is said to be in progress, its points drawn hollow as the legend says.

    Args:
        page: The athlete's browser tab.
    """
    table = page.get_by_role("table", name="Weekly load, done and targeted")
    expect(table.get_by_role("row").last).to_contain_text("in progress")
    expect(page.get_by_text("This week, in progress")).to_be_visible()
    sample = page.get_by_text("This week, in progress").locator("circle")
    hollow_fill = sample.evaluate("c => getComputedStyle(c).fill")
    points = page.get_by_role("figure", name=CHART_CAPTION).locator("circle, rect")
    fills = points.evaluate_all("points => points.map(p => getComputedStyle(p).fill)")
    assert fills.count(hollow_fill) == 2
