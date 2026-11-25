"""Unit tests for the planned week and its storage."""

import datetime as dt
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from mycoach.constraints import AthleteConstraints
from mycoach.errors import ConfigurationError
from mycoach.facts import Intensity, Sport
from mycoach.plan_store import PLANS_DIR, LocalPlanStore, PlanAuthor
from mycoach.rules import RpeCategoryAnchors
from mycoach.week_plan import WeekPlan, week_start_of
from tests.fixtures.planning import MONDAY, constraints_document, session, week

STORED_AT = dt.datetime(2030, 1, 6, 18, tzinfo=dt.UTC)
"""When the invented plans are stored."""

CONSTRAINTS = AthleteConstraints.model_validate(constraints_document())
"""Invented constraints."""


def test_a_run_needs_a_distance() -> None:
    """A run without distance cannot be checked, so it is refused."""
    with pytest.raises(ValidationError):
        session(0, Sport.TRAIL_RUNNING, km=None)


@pytest.mark.parametrize("start", [MONDAY + dt.timedelta(days=1), MONDAY])
def test_a_week_starts_on_monday_and_holds_its_sessions(start: dt.date) -> None:
    """A week not starting on Monday, or a session outside it, is refused."""
    with pytest.raises(ValidationError):
        WeekPlan(week_start=start, commitments=[], sessions=[session(7)], rationale="Intent")


def test_week_start_is_the_monday_on_or_before() -> None:
    """Any day of the week gives its Monday."""
    assert {week_start_of(MONDAY + dt.timedelta(days=n)) for n in range(7)} == {MONDAY}


def test_commitments_are_placed_with_their_declared_time() -> None:
    """The weekly practice and the dated match are placed on their days, as declared."""
    practice, match = week(CONSTRAINTS, []).commitments

    assert (practice.day, f"{practice.start:%H:%M}") == (dt.date(2030, 1, 8), "19:00")
    assert (match.day, match.intensity) == (dt.date(2030, 1, 10), None)


def test_versions_are_appended_never_overwritten(tmp_path: Path) -> None:
    """Each new plan of a week is one more version, the latest read back."""
    store = LocalPlanStore(tmp_path)
    first = week(CONSTRAINTS, [session(0)])
    second = week(CONSTRAINTS, [])

    store.add(first, PlanAuthor.COACH, STORED_AT)
    store.add(second, PlanAuthor.ATHLETE, STORED_AT)

    assert [v.version for v in store.versions(MONDAY)] == [1, 2]
    latest = store.latest(MONDAY)
    assert latest is not None
    assert (latest.plan, latest.author) == (second, PlanAuthor.ATHLETE)
    assert store.latest(MONDAY + dt.timedelta(days=7)) is None


def test_a_naive_storage_time_is_refused(tmp_path: Path) -> None:
    """A plan is stored with the time zone."""
    with pytest.raises(ValidationError):
        LocalPlanStore(tmp_path).add(
            week(CONSTRAINTS, []), PlanAuthor.COACH, dt.datetime(2030, 1, 6)
        )


def test_a_broken_or_misplaced_line_is_a_configuration_error(tmp_path: Path) -> None:
    """A stored line that does not match, or of another week, stops with its line."""
    store = LocalPlanStore(tmp_path)
    store.add(week(CONSTRAINTS, []), PlanAuthor.COACH, STORED_AT)
    path = tmp_path / PLANS_DIR / f"{MONDAY.isoformat()}.jsonl"
    line = json.loads(path.read_text(encoding="utf-8"))
    line["version"] = 2
    path.write_text(json.dumps(line) + "\n", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="line 1"):
        store.versions(MONDAY)
    path.write_text("{}\n", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="line 1"):
        store.versions(MONDAY)


@pytest.mark.parametrize(
    ("effort", "band"),
    [
        (1, Intensity.EASY),
        (4, Intensity.MODERATE),
        (8, Intensity.HIGH),
        (10, Intensity.MAXIMAL),
        (0, None),
    ],
)
def test_an_effort_reads_as_its_band(effort: int, band: Intensity | None) -> None:
    """An effort falls in the band whose range holds it, none for 0."""
    anchors = RpeCategoryAnchors.load(Path(__file__).parents[2] / "knowledge" / "rules")

    assert anchors.band_of(effort) is band
