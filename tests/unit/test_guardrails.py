"""Unit tests for checking a planned week against constraints and rules."""

import datetime as dt
from pathlib import Path

import pytest

from mycoach.athlete_sports import AthleteSports
from mycoach.constraints import AthleteConstraints, Slot
from mycoach.facts import Sport
from mycoach.guardrail_report import Check, GuardrailReport, History, WeekSoFar
from mycoach.guardrails import check_week
from mycoach.planning_rules import PlanningRules
from mycoach.rules import RunningSessionSpike
from mycoach.run_spikes import DatedRun
from mycoach.sport_guardrails import not_practised
from mycoach.week_plan import EnergySystem, PlannedSession, WeekGoal, WeekPlan
from tests.fixtures.planning import constraints_document, day_of_week, session, week

RULES_DIR = Path(__file__).parents[2] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

RULES = PlanningRules.load(RULES_DIR)
"""Planning rules."""

SPIKE = RunningSessionSpike.load(RULES_DIR)
"""Run spike rule."""

EARLIER_RUNS = [
    DatedRun(day=day_of_week(offset - 7 * week), distance_km=km, label="earlier")
    for week in range(4)
    for offset, km in ((-6, 20), (-4, 10), (-2, 10))
]
"""Four weeks of 40 km before the week, the longest run 20 km."""

QUIET_HISTORY = History(
    hard_days=[],
    unrated_sessions=0,
    runs=EARLIER_RUNS,
    data_since=day_of_week(-28),
    unavailable_days=[],
    week_so_far=None,
)
"""Days before the week without hard session, with 40 km of running a week."""

STRENGTH = session(4, sport=Sport.STRENGTH, zone=1, minutes=30, km=None, title="Calf and ankle")
"""The weekly strength session the rules require, on Friday."""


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
        sessions: Coached sessions, besides the weekly strength session.
        constraints: Constraints, the invented ones by default.
        history: The days before the week.

    Returns:
        The report.
    """
    constraints = constraints or _constraints()
    plan = week(constraints, [*sessions, STRENGTH])
    return check_week(plan, constraints, RULES, SPIKE, history, [], [])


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
    plan = week(constraints, [STRENGTH])
    softened = plan.model_copy(update={"commitments": plan.commitments[:1]})

    report = check_week(softened, constraints, RULES, SPIKE, QUIET_HISTORY, [], [])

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
    report = _report([session(0, zone=4, title="Hills"), session(6, zone=3, title="Tempo")])

    assert set(_violations(report)) == {Check.HARD_SESSIONS}
    assert {f.subject for f in report.violations} <= {"Hills", "Tempo"}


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
    history = QUIET_HISTORY.model_copy(
        update={"runs": [DatedRun(day=day_of_week(-40), distance_km=50, label="old")]}
    )

    report = _report([session(6, km=30, minutes=90)], history=history)

    assert Check.RUN_SPIKE in [f.check for f in report.notices]
    assert Check.RUN_SPIKE not in _violations(report)


def test_hiking_is_never_compared() -> None:
    """A long hike is neither checked nor a reference."""
    sessions = [session(5, sport=Sport.HIKING, km=40, minutes=90)]

    assert _report(sessions).passes


def test_skipped_practice_is_not_placed() -> None:
    """A skipped date removes the practice from the week."""
    document = constraints_document()
    document["weekly_commitments"][0]["skipped_dates"] = [day_of_week(1).isoformat()]
    constraints = AthleteConstraints.model_validate(document)

    plan = week(constraints, [STRENGTH])

    assert [c.name for c in plan.commitments] == ["Match"]
    assert check_week(plan, constraints, RULES, SPIKE, QUIET_HISTORY, [], []).passes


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
    plan = week(old, [STRENGTH])
    document = constraints_document()
    document["dated_commitments"][0]["date"] = day_of_week(5).isoformat()

    report = check_week(
        plan, AthleteConstraints.model_validate(document), RULES, SPIKE, QUIET_HISTORY, [], []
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


def test_running_over_the_weekly_cap_is_refused() -> None:
    """With 40 km a week before, 51 km of running breaks the 1.2 cap of 48 km."""
    sessions = [session(0, km=18), session(2, km=18), session(5, km=15, minutes=90)]

    assert _violations(_report(sessions)) == [Check.WEEKLY_VOLUME]


def test_running_without_a_week_of_history_is_refused() -> None:
    """When the history covers less than a week, no running passes until a person decides."""
    history = QUIET_HISTORY.model_copy(update={"runs": [], "data_since": day_of_week(-5)})

    report = _report([session(2, km=5)], history=history)

    assert Check.WEEKLY_VOLUME in _violations(report)


def test_the_weekly_mean_covers_only_the_days_of_history() -> None:
    """Two weeks of history at 40 km a week give a 48 km cap, not one diluted by empty weeks."""
    recent = [r for r in EARLIER_RUNS if r.day >= day_of_week(-14)]
    history = QUIET_HISTORY.model_copy(update={"runs": recent, "data_since": day_of_week(-14)})

    assert _report(
        [session(0, km=18), session(2, km=18), session(5, km=12, minutes=90)], history=history
    ).passes


@pytest.mark.parametrize(("km", "passes"), [(12.0, True), (12.1, False)])
def test_the_weekly_cap_is_inclusive(km: float, passes: bool) -> None:
    """48 km exactly passes; one hundred metres more does not."""
    sessions = [session(0, km=18), session(2, km=18), session(5, km=km, minutes=90)]

    assert _report(sessions).passes is passes


def test_week_findings_name_no_day() -> None:
    """Weekly volume, rest days and strength concern the whole week."""
    constraints = _constraints()
    plan = week(constraints, [session(n, km=5, minutes=30) for n in (0, 2, 4, 5, 6)])

    report = check_week(plan, constraints, RULES, SPIKE, QUIET_HISTORY, [], [])

    assert {f.check for f in report.violations if f.day is None} == {
        Check.REST_DAYS,
        Check.STRENGTH,
    }


def test_a_week_without_rest_day_is_refused() -> None:
    """Commitments on Tuesday and Thursday, strength on Friday, sessions every other day."""
    sessions = [session(n, km=5, minutes=30) for n in (0, 2, 5, 6)]

    assert _violations(_report(sessions)) == [Check.REST_DAYS]


def test_a_week_without_strength_is_refused() -> None:
    """The calf and ankle routine is required every week."""
    constraints = _constraints()
    plan = week(constraints, [session(2)])

    report = check_week(plan, constraints, RULES, SPIKE, QUIET_HISTORY, [], [])

    assert _violations(report) == [Check.STRENGTH]


def test_a_running_commitment_is_a_notice_for_the_weekly_volume() -> None:
    """A running commitment has no known distance: it is said, not counted."""
    document = constraints_document()
    document["weekly_commitments"][0]["sport"] = "running"
    constraints = AthleteConstraints.model_validate(document)

    report = _report([session(2)], constraints)

    assert Check.WEEKLY_VOLUME in [f.check for f in report.notices]


def test_no_run_in_the_weeks_before_is_refused_with_its_own_reason() -> None:
    """A history without any run gives no running, and says so."""
    history = QUIET_HISTORY.model_copy(update={"runs": []})

    (finding,) = [f for f in _report([session(2)], history=history).violations]

    assert finding.check is Check.WEEKLY_VOLUME
    assert "no run in the weeks before" in finding.reason


def _replanned_from_wednesday(**done: object) -> History:
    """Build the history of the invented week replanned on its Wednesday.

    Args:
        **done: What was done on Monday and Tuesday, among the fields of `WeekSoFar`.

    Returns:
        The quiet history, with the week so far.
    """
    so_far = WeekSoFar(
        plans_from=day_of_week(2),
        active_days=[],
        running_km=0,
        running_km_planned_today=0,
        runs_without_distance=0,
        running_commitments_today=[],
        strength_sessions=0,
    )
    return QUIET_HISTORY.model_copy(update={"week_so_far": so_far.model_copy(update=done)})


def test_the_days_already_past_are_not_checked() -> None:
    """A past Monday session on a day said unavailable, a past practice undeclared: passes."""
    constraints = _constraints()
    plan = week(constraints, [session(0), STRENGTH])
    without_tuesday = plan.model_copy(
        update={"commitments": [c for c in plan.commitments if c.day != day_of_week(1)]}
    )
    history = _replanned_from_wednesday().model_copy(update={"unavailable_days": [day_of_week(0)]})

    assert check_week(without_tuesday, constraints, RULES, SPIKE, history, [], []).passes


@pytest.mark.parametrize(("km_done", "passes"), [(38.0, True), (40.0, False)])
def test_running_done_earlier_in_the_week_counts_in_the_weekly_cap(
    km_done: float, passes: bool
) -> None:
    """With a 48 km cap, 10 km planned pass after 38 km done, not after 40 km."""
    history = _replanned_from_wednesday(running_km=km_done)

    assert _report([session(5, km=10, minutes=60)], history=history).passes is passes


def test_a_past_day_with_a_session_done_is_not_a_rest_day() -> None:
    """Sessions every day from Wednesday leave Monday and Tuesday as rest, unless trained."""
    sessions = [session(n, km=5, minutes=30) for n in (2, 5, 6)]
    trained = _replanned_from_wednesday(active_days=[day_of_week(0), day_of_week(1)])

    assert _report(sessions, history=_replanned_from_wednesday()).passes
    assert _violations(_report(sessions, history=trained)) == [Check.REST_DAYS]


def test_a_strength_session_done_earlier_in_the_week_counts() -> None:
    """The weekly strength session done on Monday leaves none to plan."""
    constraints = _constraints()
    plan = week(constraints, [session(2)])
    history = _replanned_from_wednesday(strength_sessions=1)

    assert check_week(plan, constraints, RULES, SPIKE, history, [], []).passes


def test_runs_done_without_distance_are_a_notice() -> None:
    """The weekly volume says how many runs of the week it could not count."""
    report = _report(
        [session(5, km=10, minutes=60)], history=_replanned_from_wednesday(runs_without_distance=1)
    )

    assert report.passes
    assert any("without a known distance" in n.reason for n in report.notices)


def _with_axis(plan: WeekPlan, system: EnergySystem) -> WeekPlan:
    """Give a week a general goal on an energy system.

    Args:
        plan: The week.
        system: Its axis.

    Returns:
        The same week with that goal.
    """
    goal = WeekGoal(energy_system=system, sport=None, summary="Axe de la semaine")
    return plan.model_copy(update={"goal": goal})


def _axis_report(sessions: list[PlannedSession], system: EnergySystem) -> GuardrailReport:
    """Check the invented week with the given sessions and axis.

    Args:
        sessions: Coached sessions, besides the weekly strength session.
        system: The week's axis.

    Returns:
        The report.
    """
    constraints = _constraints()
    plan = _with_axis(week(constraints, [*sessions, STRENGTH]), system)
    return check_week(plan, constraints, RULES, SPIKE, QUIET_HISTORY, [], [])


def test_a_lactic_week_without_a_zone_6_session_is_refused() -> None:
    """A week stated as anaerobic lactic, every session in zones 1 to 4, goes back."""
    sessions = [session(0, zone=4), session(2), session(6, km=21, minutes=90)]

    report = _axis_report(sessions, EnergySystem.ANAEROBIC_LACTIC)

    [finding] = report.violations
    assert finding.check is Check.WEEK_AXIS
    assert finding.day is None
    assert "anaerobic_lactic" in finding.reason
    assert "zone 6" in finding.reason


def test_a_lactic_week_with_a_zone_6_session_passes() -> None:
    """One zone 6 session supports a lactic axis."""
    sessions = [session(0, zone=6), session(2), session(6, km=21, minutes=90)]

    assert _axis_report(sessions, EnergySystem.ANAEROBIC_LACTIC).passes


def test_an_alactic_week_needs_a_zone_7_session() -> None:
    """A zone 6 session does not support an alactic axis; a zone 7 one does."""
    lactic = [session(0, zone=6), session(2), session(6, km=21, minutes=90)]
    alactic = [session(0, zone=7), session(2), session(6, km=21, minutes=90)]

    refused = _axis_report(lactic, EnergySystem.ANAEROBIC_ALACTIC)

    assert _violations(refused) == [Check.WEEK_AXIS]
    assert "zone 7" in refused.violations[0].reason
    assert _axis_report(alactic, EnergySystem.ANAEROBIC_ALACTIC).passes


def test_an_aerobic_week_refuses_a_session_above_zone_5() -> None:
    """An aerobic week keeps its hard sessions in zones 3 to 5: a zone 6 one is named."""
    sessions = [session(0, zone=6, title="Sprints"), session(2), session(6, km=21, minutes=90)]

    report = _axis_report(sessions, EnergySystem.AEROBIC)

    [finding] = report.violations
    assert finding.check is Check.WEEK_AXIS
    assert finding.day == day_of_week(0)
    assert finding.reason.startswith("Sprints: zone 6")


def test_an_aerobic_week_up_to_zone_5_passes() -> None:
    """Sessions up to zone 5 support an aerobic axis."""
    sessions = [session(0, zone=5), session(2), session(6, km=21, minutes=90)]

    assert _axis_report(sessions, EnergySystem.AEROBIC).passes


def test_a_zone_6_session_already_past_supports_a_lactic_week() -> None:
    """When the week is planned again, a zone 6 session of a day past still counts."""
    constraints = _constraints()
    sessions = [session(1, zone=6), session(4, km=10), session(6, km=12, minutes=70), STRENGTH]
    plan = _with_axis(week(constraints, sessions), EnergySystem.ANAEROBIC_LACTIC)
    history = _replanned_from_wednesday(active_days=[day_of_week(1)], running_km=8)

    assert check_week(plan, constraints, RULES, SPIKE, history, [], []).passes


def test_a_zone_6_session_already_past_is_not_refused_in_an_aerobic_week() -> None:
    """The days already past are out of reach: their sessions are not refused."""
    constraints = _constraints()
    sessions = [session(1, zone=6), session(4, km=10), session(6, km=12, minutes=70), STRENGTH]
    plan = _with_axis(week(constraints, sessions), EnergySystem.AEROBIC)
    history = _replanned_from_wednesday(active_days=[day_of_week(1)], running_km=8)

    assert check_week(plan, constraints, RULES, SPIKE, history, [], []).passes


def test_a_week_without_a_goal_is_not_checked_for_its_axis() -> None:
    """A week stored before weeks had a goal gets no axis finding, whatever its zones."""
    sessions = [session(0, zone=7), session(2), session(6, km=21, minutes=90)]

    assert _report(sessions).passes


def test_a_running_commitment_still_to_come_today_is_a_notice() -> None:
    """Replanned after a morning session, tonight's club run is said, not counted."""
    constraints = _constraints()
    plan = week(constraints, [session(4, km=10), STRENGTH])
    history = _replanned_from_wednesday(running_commitments_today=["Club run"])

    report = check_week(plan, constraints, RULES, SPIKE, history, [], [])

    [notice] = [n for n in report.notices if "Club run" in n.reason]
    assert notice.check is Check.WEEKLY_VOLUME
    assert notice.day == day_of_week(1)


def test_a_session_in_a_sport_not_practised_is_refused() -> None:
    """A coached ride is refused once the athlete said they do not ride; runs still pass."""
    constraints = _constraints()
    ride = session(2, sport=Sport.ROAD_CYCLING, km=None, title="Endurance ride")
    plan = week(constraints, [session(0), ride, STRENGTH])

    report = check_week(plan, constraints, RULES, SPIKE, QUIET_HISTORY, [Sport.ROAD_CYCLING], [])

    assert [(f.check, f.subject) for f in report.violations] == [(Check.SPORTS, "Endurance ride")]


def test_the_sports_not_practised_are_read_from_their_role() -> None:
    """Only the sports said not practised are refused; nothing said refuses none."""
    sports = AthleteSports.model_validate(
        {
            "schema_version": 1,
            "sports": [
                {"sport": "trail_running", "role": "goal", "level": "advanced"},
                {"sport": "road_cycling", "role": "not_practised", "level": None},
            ],
        }
    )

    assert not_practised(sports) == [Sport.ROAD_CYCLING]
    assert not_practised(None) == []


def test_a_commitment_in_a_sport_not_practised_stays_as_declared() -> None:
    """The water-polo commitments are never refused, even in a sport said not practised."""
    constraints = _constraints()
    plan = week(constraints, [session(0), STRENGTH])

    report = check_week(plan, constraints, RULES, SPIKE, QUIET_HISTORY, [Sport.WATER_POLO], [])

    assert {c.sport for c in plan.commitments} == {Sport.WATER_POLO}
    assert Check.SPORTS not in _violations(report)
