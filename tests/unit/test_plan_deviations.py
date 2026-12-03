"""Unit tests for how a week departs from its plan, which makes the coach plan it again."""

import datetime as dt
from pathlib import Path

from mycoach.activities import SportFamily
from mycoach.constraints import AthleteConstraints
from mycoach.days import Slot
from mycoach.facts import (
    Fact,
    Intensity,
    SessionFact,
    SessionStatus,
    SkippedSessionFact,
    Sport,
    UnavailabilityFact,
)
from mycoach.guardrail_report import Check, Finding, GuardrailReport
from mycoach.load import EffortSource, LoadOrigin, SessionLoad
from mycoach.plan_deviations import Trigger, WeekState, broken_rules, deviations
from mycoach.planning_rules import PlanningRules
from mycoach.rules import RpeCategoryAnchors
from mycoach.week_plan import WeekPlan
from tests.fixtures.planning import constraints_document, day_of_week, session, week

RULES_DIR = Path(__file__).parents[2] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

RULES = PlanningRules.load(RULES_DIR)
"""Planning rules: zone 2 is easy, zone 4 high."""

ANCHORS = RpeCategoryAnchors.load(RULES_DIR)
"""Bands of the effort scale: 1 to 3 easy, 7 and 8 high."""

WEDNESDAY = day_of_week(2)
"""Today in every test, and the first day a new version decides."""

MESSAGE_ID = "message"
"""Message the invented facts come from."""


def _plan() -> WeekPlan:
    """Build the invented week: an easy run on Monday and Friday, a hard ride on Saturday.

    The constraints add a water-polo practice on Tuesday and a match on Thursday.

    Returns:
        The plan.
    """
    constraints = AthleteConstraints.model_validate(constraints_document())
    sessions = [
        session(0, zone=2),
        session(4, zone=2),
        session(5, sport=Sport.ROAD_CYCLING, zone=4, km=None, title="Ride"),
    ]
    return week(constraints, sessions)


def _done(
    offset: int,
    family: SportFamily = SportFamily.RUNNING,
    effort: int | None = None,
    source: EffortSource = EffortSource.RATED,
) -> SessionLoad:
    """Build a session done in the invented week.

    Args:
        offset: Day, 0 for Monday.
        family: Its sport family.
        effort: Its effort, None when unknown.
        source: Where its effort comes from.

    Returns:
        The session's load.
    """
    is_run = family is SportFamily.RUNNING
    return SessionLoad(
        day=day_of_week(offset),
        sport=str(family),
        sport_family=family,
        on_foot=is_run,
        is_run=is_run,
        origin=LoadOrigin.RECORDED,
        activity_id=f"done-{offset}-{family}",
        session_id=None,
        water_polo_kind=None,
        duration_minutes=45,
        effort=effort,
        effort_source=EffortSource.UNKNOWN if effort is None else source,
        lowest_effort=None,
        highest_effort=None,
        systemic_load=None,
        trimp=None,
        heart_rate_outside_profile=False,
        heart_rate_effort=None,
        distance_km=8 if is_run else None,
        elevation_gain_m=None,
        elevation_loss_m=None,
    )


def _announced(offset: int, sport: Sport, intensity: Intensity | None) -> SessionFact:
    """Build a session the athlete announces.

    Args:
        offset: Day, 0 for Monday.
        sport: Its sport.
        intensity: The level announced, None when not said.

    Returns:
        The fact.
    """
    return SessionFact(
        message_id=MESSAGE_ID,
        status=SessionStatus.ANNOUNCED,
        day=day_of_week(offset),
        sport=sport,
        label=None,
        duration_minutes=None,
        intensity=intensity,
        effort=None,
        in_group=None,
    )


def _triggers(
    sessions: list[SessionLoad] | None = None,
    facts: list[Fact] | None = None,
    plans_from: dt.date = WEDNESDAY,
) -> list[tuple[Trigger, dt.date | None]]:
    """List the deviations of the invented week, by trigger and day.

    Args:
        sessions: Sessions done.
        facts: Facts recorded.
        plans_from: First day a new version decides.

    Returns:
        Each deviation's trigger and day, in order.
    """
    state = WeekState(
        plan=_plan(),
        plans_from=plans_from,
        today=WEDNESDAY,
        sessions=sessions or [],
        facts=facts or [],
    )
    found = deviations(state, RULES, ANCHORS)
    return sorted(((d.trigger, d.day) for d in found), key=lambda pair: str(pair))


def test_a_week_done_as_planned_has_no_deviation() -> None:
    """An easy run on Monday rated easy, the practice on Tuesday: nothing to replan."""
    sessions = [_done(0, effort=3), _done(1, SportFamily.OTHER)]

    assert _triggers(sessions) == []


def test_an_effort_within_the_planned_band_is_no_deviation() -> None:
    """An easy run rated 2 or 3 stays in the easy band of zone 2."""
    assert _triggers([_done(0, effort=2)]) == []


def test_an_effort_outside_the_planned_band_is_a_deviation() -> None:
    """An easy run rated 7, harder than its zone, is a deviation of its day."""
    assert _triggers([_done(0, effort=7)]) == [(Trigger.EFFORT_OUTSIDE_BAND, day_of_week(0))]


def test_an_effort_rated_again_in_the_same_band_is_the_same_deviation() -> None:
    """Rating 7 then 8, both high, brings nothing new: the coach is not asked again."""
    state = WeekState(plan=_plan(), plans_from=WEDNESDAY, today=WEDNESDAY, sessions=[], facts=[])
    first = deviations(state.model_copy(update={"sessions": [_done(0, effort=7)]}), RULES, ANCHORS)
    again = deviations(state.model_copy(update={"sessions": [_done(0, effort=8)]}), RULES, ANCHORS)

    assert again == first


def test_an_estimated_effort_is_not_compared() -> None:
    """Only what the athlete said counts: an effort from the heart rate is left out."""
    sessions = [_done(0, effort=7, source=EffortSource.HEART_RATE)]

    assert _triggers(sessions) == []


def test_a_session_on_a_day_without_one_is_a_deviation() -> None:
    """A ride done on Wednesday, a day the plan leaves free, departs from it."""
    sessions = [_done(2, SportFamily.CYCLING)]

    assert _triggers(sessions) == [(Trigger.UNPLANNED_SESSION, WEDNESDAY)]


def test_a_session_of_another_sport_is_a_deviation() -> None:
    """A ride on Monday in place of the planned run departs from the plan."""
    sessions = [_done(0, SportFamily.CYCLING)]

    assert _triggers(sessions) == [(Trigger.UNPLANNED_SESSION, day_of_week(0))]


def test_a_session_done_after_today_is_not_counted() -> None:
    """A session dated after today is not done yet."""
    assert _triggers([_done(3, SportFamily.CYCLING)]) == []


def test_an_unavailable_day_holding_a_session_to_come_is_a_deviation() -> None:
    """Friday said unavailable while its run is planned departs from the plan."""
    facts: list[Fact] = [UnavailabilityFact(message_id=MESSAGE_ID, day=day_of_week(4))]

    assert _triggers(facts=facts) == [(Trigger.UNAVAILABLE_DAY, day_of_week(4))]


def test_an_unavailable_day_without_a_session_or_past_is_no_deviation() -> None:
    """Sunday holds nothing, Monday is past: nothing to replan."""
    facts: list[Fact] = [
        UnavailabilityFact(message_id=MESSAGE_ID, day=day_of_week(6)),
        UnavailabilityFact(message_id=MESSAGE_ID, day=day_of_week(0)),
    ]

    assert _triggers(facts=facts) == []


def test_an_announced_session_harder_than_planned_is_a_deviation() -> None:
    """A hard run announced for Friday, where an easy one is planned, departs from it."""
    facts: list[Fact] = [_announced(4, Sport.RUNNING, Intensity.HIGH)]

    assert _triggers(facts=facts) == [(Trigger.EFFORT_OUTSIDE_BAND, day_of_week(4))]


def test_an_announced_session_as_planned_is_no_deviation() -> None:
    """An easy run announced for Friday, or one without a level, is what the plan holds."""
    facts: list[Fact] = [
        _announced(4, Sport.RUNNING, Intensity.EASY),
        _announced(4, Sport.TRAIL_RUNNING, None),
    ]

    assert _triggers(facts=facts) == []


def test_an_announced_session_on_a_free_day_is_a_deviation() -> None:
    """A mountain bike ride announced for Sunday, a day the plan leaves free."""
    facts: list[Fact] = [_announced(6, Sport.MOUNTAIN_BIKING, Intensity.HIGH)]

    assert _triggers(facts=facts) == [(Trigger.UNPLANNED_SESSION, day_of_week(6))]


def test_a_fixed_commitment_holds_its_session() -> None:
    """A match announced on its Thursday is in the plan, whatever its level."""
    facts: list[Fact] = [_announced(3, Sport.WATER_POLO, Intensity.MAXIMAL)]

    assert _triggers(facts=facts) == []


def test_a_week_with_no_day_left_to_plan_has_no_deviation() -> None:
    """Once the week is over, nothing is planned again."""
    sessions = [_done(2, SportFamily.CYCLING)]

    assert _triggers(sessions, plans_from=day_of_week(7)) == []


def test_a_broken_rule_on_the_days_to_come_is_a_deviation() -> None:
    """After a memory change, each violation of the current version is one."""
    state = WeekState(plan=_plan(), plans_from=WEDNESDAY, today=WEDNESDAY, sessions=[], facts=[])
    violation = Finding(check=Check.AVAILABILITY, day=day_of_week(4), reason="too long")
    report = GuardrailReport(violations=[violation], notices=[])

    [found] = broken_rules(state, report)

    assert found.trigger is Trigger.RULE_BROKEN
    assert found.day == day_of_week(4)
    assert Check.AVAILABILITY in found.detail
    assert "too long" not in found.detail


def test_the_same_rule_broken_again_on_a_day_by_another_session_is_a_new_deviation() -> None:
    """A second session breaking a rule a day already breaks is new; the same one is not."""
    state = WeekState(plan=_plan(), plans_from=WEDNESDAY, today=WEDNESDAY, sessions=[], facts=[])
    friday = day_of_week(4)
    run = Finding(check=Check.HARD_SESSIONS, day=friday, reason="makes 3", subject="Intervals")
    worse = Finding(check=Check.HARD_SESSIONS, day=friday, reason="makes 4", subject="Intervals")
    ride = Finding(check=Check.HARD_SESSIONS, day=friday, reason="makes 4", subject="Ride")
    before = broken_rules(state, GuardrailReport(violations=[run], notices=[]))

    same = broken_rules(state, GuardrailReport(violations=[worse], notices=[]))
    more = broken_rules(state, GuardrailReport(violations=[worse, ride], notices=[]))

    assert same - before == frozenset()
    [new] = more - before
    assert "Ride" in new.detail
    assert "4" not in new.detail


def test_a_session_to_come_skipped_from_the_brief_is_a_deviation() -> None:
    """Friday's run skipped: a deviation of Friday; one skipped on a past day is not."""
    facts: list[Fact] = [
        SkippedSessionFact(
            message_id="tap", day=day_of_week(4), sport=Sport.RUNNING, slot=Slot.MORNING
        ),
        SkippedSessionFact(
            message_id="old", day=day_of_week(0), sport=Sport.RUNNING, slot=Slot.MORNING
        ),
    ]

    assert _triggers(facts=facts) == [(Trigger.SKIPPED_SESSION, day_of_week(4))]
