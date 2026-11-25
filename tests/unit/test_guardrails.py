"""Unit tests for checking a planned week against constraints and rules."""

import datetime as dt
from pathlib import Path

import pytest

from mycoach.constraints import AthleteConstraints, Slot
from mycoach.facts import Sport
from mycoach.guardrails import Check, GuardrailReport, History, check_week
from mycoach.planning_rules import PlanningRules
from mycoach.rules import RunningSessionSpike
from mycoach.run_spikes import DatedRun
from mycoach.week_plan import PlannedSession
from tests.fixtures.planning import constraints_document, day_of_week, session, week

RULES_DIR = Path(__file__).parents[2] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

RULES = PlanningRules.load(RULES_DIR)
"""Planning rules."""

SPIKE = RunningSessionSpike.load(RULES_DIR)
"""Run spike rule."""

EARLIER_LONG_RUN = DatedRun(day=day_of_week(-6), distance_km=20, label="earlier")
"""The longest run of the days before the week."""

QUIET_HISTORY = History(
    hard_days=[], unrated_sessions=0, runs=[EARLIER_LONG_RUN], unavailable_days=[]
)
"""Days before the week without hard session, with one long run."""


def _constraints(match_offset: int = 3, match_start: str | None = "20:00") -> AthleteConstraints:
    """Build the invented constraints.

    Args:
        match_offset: Day of the match, 0 for Monday.
        match_start: Start of the match, None when unknown.

    Returns:
        The constraints.
    """
    return AthleteConstraints.model_validate(constraints_document(match_offset, match_start))


def _report(
    sessions: list[PlannedSession],
    constraints: AthleteConstraints | None = None,
    history: History = QUIET_HISTORY,
) -> GuardrailReport:
    """Check the invented week made of the declared commitments and the given sessions.

    Args:
        sessions: Coached sessions.
        constraints: Constraints, the invented ones by default.
        history: The days before the week.

    Returns:
        The report.
    """
    constraints = constraints or _constraints()
    return check_week(week(constraints, sessions), constraints, RULES, SPIKE, history)


def _violations(report: GuardrailReport) -> list[Check]:
    """List what each violation breaks.

    Args:
        report: The report.

    Returns:
        The checks.
    """
    return [f.check for f in report.violations]


def test_a_sound_week_passes() -> None:
    """Practice and match (2 hard), one hard run, easy rest, time and slots respected."""
    sessions = [session(0, zone=4), session(2), session(6, km=21, minutes=90)]

    report = _report(sessions)

    assert report.passes
    assert report.notices == []


def test_commitments_changed_by_a_proposal_are_refused() -> None:
    """A plan whose commitments differ from the declared ones is refused."""
    constraints = _constraints()
    plan = week(constraints, [])
    softened = plan.model_copy(update={"commitments": plan.commitments[:1]})

    report = check_week(softened, constraints, RULES, SPIKE, QUIET_HISTORY)

    assert _violations(report) == [Check.COMMITMENTS]


def test_more_time_than_available_is_refused() -> None:
    """Coached sessions over the day's minutes break the availability."""
    report = _report([session(0, minutes=60), session(0, minutes=45, km=8)])

    assert _violations(report) == [Check.AVAILABILITY]


def test_a_slot_the_athlete_does_not_have_is_refused() -> None:
    """A session in the midday slot, not available that day, is refused."""
    assert _violations(_report([session(0, slot=Slot.MIDDAY)])) == [Check.AVAILABILITY]


def test_unknown_available_time_is_refused() -> None:
    """A coached session on a day whose minutes are unknown is refused."""
    document = constraints_document()
    document["availability"]["monday"] = {"minutes": None, "slots": []}
    constraints = AthleteConstraints.model_validate(document)

    report = _report([session(0)], constraints)

    assert _violations(report) == [Check.AVAILABILITY]


def test_coached_hard_sessions_over_the_cap_are_refused() -> None:
    """Practice, match and two hard runs make four hard sessions in seven days."""
    report = _report([session(0, zone=4), session(6, zone=3)])

    assert set(_violations(report)) == {Check.HARD_SESSIONS}


def test_hard_sessions_of_the_days_before_count() -> None:
    """Two hard sessions done at the end of last week reach the cap with the commitments."""
    history = QUIET_HISTORY.model_copy(update={"hard_days": [day_of_week(-2), day_of_week(-1)]})

    report = _report([session(0, zone=4)], history=history)

    assert Check.HARD_SESSIONS in _violations(report)


def test_commitments_alone_over_the_cap_are_a_notice() -> None:
    """When the athlete's own commitments exceed the cap, it is shown, not refused."""
    history = QUIET_HISTORY.model_copy(
        update={"hard_days": [day_of_week(-3), day_of_week(-2), day_of_week(-1)]}
    )

    report = _report([session(5)], history=history)

    assert report.passes
    assert {f.check for f in report.notices} == {Check.HARD_SESSIONS}


def test_sessions_without_effort_before_the_week_are_a_notice() -> None:
    """Recent sessions without effort are not counted, and that is said."""
    history = QUIET_HISTORY.model_copy(update={"unrated_sessions": 2})

    assert [f.check for f in _report([], history=history).notices] == [Check.HARD_SESSIONS]


@pytest.mark.parametrize(
    ("match_offset", "match_start", "run_offset", "flagged"),
    [
        (3, "20:00", 4, True),
        (3, "08:00", 4, True),
        (3, "08:00", 5, False),
        (3, None, 4, True),
        (3, "20:00", 3, True),
        (3, "23:30", 5, True),
        (-1, "20:00", 0, True),
    ],
)
def test_a_hard_run_too_soon_after_a_match_is_refused(
    match_offset: int, match_start: str | None, run_offset: int, flagged: bool
) -> None:
    """A hard run on the match day, or before 24 h after its end, is refused.

    A match without time ends at the end of its day; a late match running past midnight
    reaches two days later; a Sunday match of the week before counts.
    """
    constraints = _constraints(match_offset, match_start)

    report = _report([session(run_offset, zone=4)], constraints)

    assert (Check.MATCH_RECOVERY in _violations(report)) is flagged


def test_an_easy_run_or_a_hard_ride_after_a_match_passes() -> None:
    """The delay only concerns hard runs."""
    sessions = [session(4, zone=2), session(5, sport=Sport.ROAD_CYCLING, zone=5, km=None)]

    assert _report(sessions).passes


def test_a_run_much_longer_than_recent_ones_is_refused() -> None:
    """A run over 1.10 times the longest run of the 30 days before is refused."""
    assert _violations(_report([session(6, km=23, minutes=90)])) == [Check.RUN_SPIKE]


def test_runs_planned_earlier_in_the_week_count_as_reference() -> None:
    """A Saturday run sets the reference of the Sunday run."""
    sessions = [session(5, km=22, minutes=90), session(6, km=25, minutes=90)]

    assert _violations(_report(sessions)) == [Check.RUN_SPIKE]


def test_a_run_without_reference_is_a_notice() -> None:
    """With no run in the look-back window, the run is shown as unchecked."""
    history = QUIET_HISTORY.model_copy(update={"runs": []})

    report = _report([session(6, km=30, minutes=90)], history=history)

    assert report.passes
    assert [f.check for f in report.notices] == [Check.RUN_SPIKE]


def test_hiking_is_never_compared() -> None:
    """A long hike is neither checked nor a reference."""
    sessions = [session(5, sport=Sport.HIKING, km=40, minutes=90)]

    assert _report(sessions).passes


def test_skipped_practice_is_not_placed() -> None:
    """A skipped date removes the practice from the week."""
    document = constraints_document()
    document["weekly_commitments"][0]["skipped_dates"] = [day_of_week(1).isoformat()]
    constraints = AthleteConstraints.model_validate(document)

    plan = week(constraints, [])

    assert [c.name for c in plan.commitments] == ["Match"]
    assert check_week(plan, constraints, RULES, SPIKE, QUIET_HISTORY).passes


def test_findings_name_the_session_and_numbers() -> None:
    """A violation says what is wrong with the numbers involved."""
    (finding,) = _report([session(6, km=23, minutes=90, title="Long run")]).violations

    assert finding.day == dt.date(2030, 1, 13)
    assert finding.reason.startswith("Long run: 23.0 km")


def test_a_match_declared_easy_still_counts_as_hard() -> None:
    """A match is assumed hard for planning, whatever intensity is declared."""
    document = constraints_document()
    document["dated_commitments"][0]["intensity"] = "easy"
    constraints = AthleteConstraints.model_validate(document)

    report = _report([session(0, zone=4), session(6, zone=3)], constraints)

    assert Check.HARD_SESSIONS in _violations(report)


def test_the_hard_session_to_move_is_named_once() -> None:
    """Each coached hard session in a window over the cap is reported once, by title."""
    sessions = [session(0, zone=4, title="Intervals"), session(6, zone=3, title="Tempo")]

    findings = [f for f in _report(sessions).violations if f.check is Check.HARD_SESSIONS]

    assert sorted(f.reason.split(":")[0] for f in findings) == ["Intervals", "Tempo"]


def test_a_stale_plan_names_the_commitments_that_changed() -> None:
    """After the constraints change, the commitments missing or extra are named."""
    old = _constraints()
    plan = week(old, [])
    document = constraints_document()
    document["dated_commitments"][0]["date"] = day_of_week(5).isoformat()

    report = check_week(
        plan, AthleteConstraints.model_validate(document), RULES, SPIKE, QUIET_HISTORY
    )

    assert {(f.day, f.check) for f in report.violations} == {
        (day_of_week(3), Check.COMMITMENTS),
        (day_of_week(5), Check.COMMITMENTS),
    }


def test_a_session_on_a_day_said_unavailable_is_refused() -> None:
    """A day the athlete said they cannot train stays free of coached sessions."""
    history = QUIET_HISTORY.model_copy(update={"unavailable_days": [day_of_week(2)]})

    report = _report([session(2), session(4)], history=history)

    assert [(f.check, f.day) for f in report.violations] == [(Check.AVAILABILITY, day_of_week(2))]
