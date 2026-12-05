"""Plan the rest of the current week again, the days already past left as they were.

The model sees the week's context as for a whole week, plus what was done in the days
past, the sessions the athlete announced for the days to come, and the sessions the
current version plans for them, so it changes only what the new inputs call for. Code
keeps the days past from the current version and refuses a session the model places on
one of them.
"""

import datetime as dt
from collections.abc import Callable, Sequence

from pydantic import BaseModel, ConfigDict

from mycoach.days import WEEKDAY_ORDER, Slot, Weekday
from mycoach.facts import Fact, Intensity, SessionFact, SessionStatus, Sport, standing_skips
from mycoach.guardrail_report import GuardrailReport, WeekSoFar
from mycoach.model_gateway import ModelGateway
from mycoach.planning import (
    PLANNING_INSTRUCTIONS,
    Proposal,
    ProposedSession,
    ProposedWeek,
    ask_for_week,
    to_plan,
)
from mycoach.planning_context import PlanningContext
from mycoach.week_plan import PlannedCommitment, PlannedSession, WeekGoal, WeekPlan, week_days

REPLANNING_INSTRUCTIONS = (
    PLANNING_INSTRUCTIONS
    + """
This week has started: plan it again from the day plans_from on.

- Plan only the days whose weekday is plans_from or later. The days before are past and \
stay as they were: done_this_week says what was done in them, and it counts in every \
rule. Its hard sessions are in hard_days_before_week and its runs in recent_runs; \
running_km is the running done, running_km_still_planned_today what the current version \
still plans today, and running_km_left_this_week what the week's running distance still \
allows once both count; runs_without_distance were done but are not counted in it. Rest \
days and strength sessions already done count towards the week.
- announced_sessions are sessions the athlete said they will do: plan each one as a \
coached session on its day, of its sport, around its duration and intensity, unless a \
rule forbids it.
- skipped_sessions are planned sessions the athlete said they skip: do not plan a \
session of that sport again in that part of that day; the day stays available for \
another session if the week needs one.
- previous_sessions are the sessions the current version plans from plans_from on. Keep \
them unless the new inputs call for a change, and change as few as you can.
- Keep previous_goal for the week unless the new inputs call for another axis; when \
you change it, the rationale says so and why.
- rationale says in at most four sentences what changed from previous_sessions and why.
"""
)
"""System message of the replanning task: the planning task, plus the week so far."""


class DoneThisWeek(BaseModel):
    """What was done in the days of the week already past, as the model sees it.

    Attributes:
        days_with_a_session: Weekdays past with a session done or reported.
        rest_days: Weekdays past without any session.
        running_km: Running distance done, trail included, to a tenth.
        running_km_still_planned_today: Running distance the current version still plans
            today, after a session done today; it counts in the week.
        runs_without_distance: Runs done whose distance is unknown, not counted in
            running_km.
        running_km_left_this_week: Running distance the week still allows, once the
            running done and still planned today are counted.
        strength_sessions: Strength or mobility sessions done, with those the current
            version still plans today after a session done today.
    """

    model_config = ConfigDict(frozen=True)

    days_with_a_session: list[Weekday]
    rest_days: int
    running_km: float
    running_km_still_planned_today: float
    runs_without_distance: int
    running_km_left_this_week: float
    strength_sessions: int


class AnnouncedSession(BaseModel):
    """A session the athlete said they will do, without their words for it.

    Attributes:
        weekday: Its day.
        sport: Its sport, None when not said.
        duration_minutes: Its duration, None when not said.
        intensity: Its intensity, None when not said.
        in_group: True with others, None when not said.
    """

    model_config = ConfigDict(frozen=True)

    weekday: Weekday
    sport: Sport | None
    duration_minutes: int | None
    intensity: Intensity | None
    in_group: bool | None


class SkippedSession(BaseModel):
    """A planned session the athlete skipped.

    Attributes:
        weekday: Its day.
        sport: Its sport.
        slot: Its part of the day.
    """

    model_config = ConfigDict(frozen=True)

    weekday: Weekday
    sport: Sport
    slot: Slot


class ReplanningContext(PlanningContext):
    """Everything the model may use to plan the rest of the current week.

    Attributes:
        plans_from: First weekday to plan.
        done_this_week: What was done in the days before it.
        announced_sessions: Sessions the athlete announced from that day on.
        skipped_sessions: Planned sessions the athlete skipped from that day on.
        previous_sessions: Sessions the current version plans from that day on.
        previous_goal: The goal of the current version, None when it has no plan or a
            plan stored before plans had a goal.
    """

    plans_from: Weekday
    done_this_week: DoneThisWeek
    announced_sessions: list[AnnouncedSession]
    skipped_sessions: list[SkippedSession]
    previous_sessions: list[ProposedSession]
    previous_goal: WeekGoal | None


def build_replanning_context(
    context: PlanningContext,
    plans_from: dt.date,
    so_far: WeekSoFar | None,
    facts: Sequence[Fact],
    previous: WeekPlan | None,
) -> ReplanningContext:
    """Add the week so far, the announced sessions and the current version to a context.

    Args:
        context: The context of the whole week.
        plans_from: First day planned.
        so_far: What was done in the days past, None when none is past.
        facts: Every fact recorded from the athlete's messages.
        previous: The current version of the week, None when it has none.

    Returns:
        The replanning context.
    """
    days = week_days(context.week_start)
    to_plan_days = [day for day in days if day >= plans_from]
    active_days = [] if so_far is None else so_far.active_days
    running_km = 0.0 if so_far is None else so_far.running_km
    planned_today_km = 0.0 if so_far is None else so_far.running_km_planned_today
    runs_without_distance = 0 if so_far is None else so_far.runs_without_distance
    strength_sessions = 0 if so_far is None else so_far.strength_sessions
    past_days = len(days) - len(to_plan_days)
    announced = [
        f
        for f in facts
        if isinstance(f, SessionFact)
        and f.status is SessionStatus.ANNOUNCED
        and f.day in to_plan_days
    ]
    kept = [] if previous is None else previous.from_day(plans_from).sessions
    left = max(0.0, context.rules.max_running_km_this_week - running_km)
    return ReplanningContext(
        **context.model_dump(),
        plans_from=_weekday(plans_from),
        done_this_week=DoneThisWeek(
            days_with_a_session=[_weekday(day) for day in active_days],
            rest_days=past_days - len(active_days),
            running_km=round(running_km - planned_today_km, 1),
            running_km_still_planned_today=round(planned_today_km, 1),
            runs_without_distance=runs_without_distance,
            running_km_left_this_week=round(left, 1),
            strength_sessions=strength_sessions,
        ),
        announced_sessions=[
            AnnouncedSession(
                weekday=_weekday(f.day),
                sport=f.sport,
                duration_minutes=f.duration_minutes,
                intensity=f.intensity,
                in_group=f.in_group,
            )
            for f in announced
            if f.day is not None
        ],
        skipped_sessions=[
            SkippedSession(weekday=_weekday(f.day), sport=f.sport, slot=f.slot)
            for f in standing_skips(facts)
            if f.day in to_plan_days
        ],
        previous_sessions=[
            ProposedSession(weekday=_weekday(s.day), **s.model_dump(exclude={"day"})) for s in kept
        ],
        previous_goal=None if previous is None else previous.goal,
    )


def replan_week(
    context: ReplanningContext,
    plans_from: dt.date,
    previous: WeekPlan | None,
    commitments: Sequence[PlannedCommitment],
    gateway: ModelGateway,
    check: Callable[[WeekPlan], GuardrailReport],
) -> Proposal:
    """Ask the reasoning model for the rest of the week until it passes the guardrails.

    Args:
        context: What the model may use.
        plans_from: First day planned.
        previous: The current version, whose days past are kept; None without one.
        commitments: Commitments of the whole week, placed by code; those of the days
            past come from the current version when there is one.
        gateway: The only way to call a model.
        check: The guardrails, bound to the athlete's constraints and the week so far.

    Returns:
        The new version, or none after the allowed proposals, with every attempt.

    Raises:
        LanguageModelError: The model call failed or never matched the schema.
        PersonalDataLeakError: A message carries an identifier.
    """

    def build(proposed: ProposedWeek) -> WeekPlan:
        """Keep the days past and place the model's sessions on the days to come.

        Args:
            proposed: The model's sessions.

        Returns:
            The new version.

        Raises:
            ValueError: A session falls on a day already past, or a session skipped is
                planned again on its day.
        """
        to_come = [c for c in commitments if c.day >= plans_from]
        planned = to_plan(proposed, context.week_start, to_come)
        early = sorted({f"{s.day:%A}" for s in planned.sessions if s.day < plans_from})
        if early:
            raise ValueError(f"sessions on days already past: {', '.join(early)}")
        skipped = {(s.weekday, s.sport, s.slot) for s in context.skipped_sessions}
        again = sorted(
            f"{s.title} on {s.day:%A} {s.slot}"
            for s in planned.sessions
            if (_weekday(s.day), s.sport, s.slot) in skipped
        )
        if again:
            raise ValueError(f"sessions the athlete skipped, planned again: {', '.join(again)}")
        past_sessions = [] if previous is None else previous.sessions
        past_commitments = commitments if previous is None else previous.commitments
        kept_sessions = [s for s in past_sessions if s.day < plans_from]
        kept_commitments = [c for c in past_commitments if c.day < plans_from]
        return WeekPlan(
            week_start=context.week_start,
            commitments=[*kept_commitments, *planned.commitments],
            sessions=[*kept_sessions, *planned.sessions],
            rationale=planned.rationale,
            goal=planned.goal,
        )

    return ask_for_week(REPLANNING_INSTRUCTIONS, context, build, gateway, check)


def changed_days(previous: WeekPlan | None, plan: WeekPlan, plans_from: dt.date) -> list[dt.date]:
    """List the days whose coached sessions differ from the previous version.

    Args:
        previous: The previous version, None when the week had none.
        plan: The new version.
        plans_from: First day planned again.

    Returns:
        Each day from it on whose sessions changed, in order.
    """
    before = [] if previous is None else previous.sessions
    return [
        day
        for day in plan.days()
        if day >= plans_from and _sessions_on(before, day) != _sessions_on(plan.sessions, day)
    ]


def restored(
    latest: WeekPlan,
    earlier: WeekPlan,
    plans_from: dt.date,
    commitments_to_come: Sequence[PlannedCommitment],
) -> WeekPlan:
    """Bring an earlier version back for the days to come, the days past as they are.

    Args:
        latest: The version that is the plan now, whose days past are kept.
        earlier: The version brought back, for its sessions, rationale and goal.
        plans_from: First day the restored version decides.
        commitments_to_come: The athlete's commitments of the days to come, as declared
            now, since a commitment is never the plan's to change.

    Returns:
        The restored version.
    """
    return WeekPlan(
        week_start=latest.week_start,
        commitments=[
            *(c for c in latest.commitments if c.day < plans_from),
            *commitments_to_come,
        ],
        sessions=[
            *(s for s in latest.sessions if s.day < plans_from),
            *(s for s in earlier.sessions if s.day >= plans_from),
        ],
        rationale=earlier.rationale,
        goal=earlier.goal,
    )


def _sessions_on(sessions: Sequence[PlannedSession], day: dt.date) -> list[str]:
    """Describe the sessions of a day, in a stable order, to compare two versions.

    Args:
        sessions: The sessions of a version.
        day: The day.

    Returns:
        One canonical text per session of that day.
    """
    return sorted(s.model_dump_json() for s in sessions if s.day == day)


def _weekday(day: dt.date) -> Weekday:
    """Name the weekday of a date.

    Args:
        day: The date.

    Returns:
        Its weekday.
    """
    return WEEKDAY_ORDER[day.weekday()]
