"""Propose a week of training through the reasoning model, checked by the guardrails.

Code gathers everything the model may use: the athlete's days, commitments already
placed, recent sessions, races, references, the rules and the decision rules of the
knowledge cards. The model only chooses the coached sessions, by weekday, never a date.
Every proposal is checked by the guardrails; a rejected one goes back to the model with
the rules it breaks, and is never shown to the athlete.
"""

import datetime as dt
from collections.abc import Callable, Sequence

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    PositiveFloat,
    PositiveInt,
    ValidationError,
)

from mycoach.constraints import AthleteConstraints, CommitmentKind, Slot
from mycoach.days import WEEKDAY_ORDER, Weekday
from mycoach.facts import Intensity, Sport
from mycoach.guardrail_report import Check, Finding, GuardrailReport, History, when
from mycoach.heart_rate import HeartRateProfile
from mycoach.knowledge import CardRules
from mycoach.language_model import ChatMessage, MessageRole, ModelRole, TokenUsage
from mycoach.load import EffortSource, SessionLoad
from mycoach.model_gateway import ModelGateway
from mycoach.planning_rules import ZONES, PlanningRules, Zone, at_least
from mycoach.races import RacePriority, TargetRace
from mycoach.rules import RunningSessionSpike
from mycoach.running_guardrails import weekly_baseline_km, weekly_cap_km
from mycoach.week_plan import PlannedCommitment, PlannedSession, WeekGoal, WeekPlan, week_days

MAX_PROPOSALS = 3
"""Proposals asked for one week: the first and two repairs. Each one is a paid call."""

RECENT_DAYS = 14
"""Days of recent sessions shown to the model, enough to see the last two weeks."""

PLANNING_INSTRUCTIONS = """\
You are the planning part of an endurance coach. You plan the coached sessions of one \
week for one athlete, from the JSON context you receive. Return JSON that follows the \
given schema.

- Ground every choice in the context: the athlete's days, recent sessions, races, \
references and the decision rules in `knowledge`. Never invent a figure about the \
athlete: use their references for targets; without references, give the zone and a \
feel cue.
- Fixed commitments are already placed and are not yours: never add, move or repeat \
them. Plan the coached sessions around them.
- Give each session the weekday it falls on, never a date.
- A session goes in one of the slots available that day, and the coached minutes of a \
day fit its available minutes. Leave the days the athlete cannot train free. Rest days \
are fine.
- Respect every rule in `rules`. Matches count as hard, and so do the hard sessions \
of the days before the week. Do not plan a run much longer than the longest recent run. \
The running distance of the week, trail included, stays within \
max_running_km_this_week; when it is 0, plan no running at all. Keep min_rest_days \
days without any session, fixed ones included, and plan min_strength_sessions \
strength or mobility sessions (sport strength), as the injury prevention cards \
describe.
- In recent_sessions, effort_source says where each effort comes from: rated and level \
are what the athlete said; heart_rate, power and pace are estimated by code from a \
device's measure; unknown has no effort.
- zone is the main zone of the 7-zone table. Give distance_km for running and trail \
running, null otherwise.
- Use the knowledge to balance the week: intensity distribution, load progression, \
the phase given by the weeks before each race, strength or mobility for the injury \
areas, and how water-polo weighs on running.
- goal names the axis of the week from the energy systems card: energy_system is \
the system the week mainly develops or maintains, sport is the sport it targets, or \
null for a general week across sports. The sessions support it: an anaerobic_lactic \
week has a session in lactic_axis_zone, an anaerobic_alactic week one in \
alactic_axis_zone, an aerobic week none above aerobic_axis_top_zone. summary says \
which system, why now, and whether the week builds, consolidates or maintains it, in \
one or two sentences.
- Write title, purpose, description, rationale and the goal's summary in French, \
short. description gives the structure, the targets and one feel cue. rationale gives \
the intent of the week in at most four sentences.
"""
"""System message of the planning task. It names no athlete."""


class ProposedSession(BaseModel):
    """A coached session as the model proposes it.

    Attributes:
        weekday: Day of the week.
        slot: Part of the day.
        sport: Its sport.
        title: Short name.
        purpose: Why it is in the week.
        zone: Main zone of the 7-zone table.
        duration_minutes: Duration.
        distance_km: Distance for running and trail running, else null.
        is_key: True for a session the week is built around.
        description: Structure, targets and a feel cue.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    weekday: Weekday
    slot: Slot
    sport: Sport
    title: str = Field(min_length=1)
    purpose: str = Field(min_length=1)
    zone: Zone
    duration_minutes: PositiveInt
    distance_km: PositiveFloat | None
    is_key: bool
    description: str = Field(min_length=1)


class ProposedWeek(BaseModel):
    """The coached sessions of a week, as the model proposes them.

    Attributes:
        goal: What the week is for: its energy system, general or for one sport.
        sessions: The sessions.
        rationale: Intent of the week.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    goal: WeekGoal
    sessions: list[ProposedSession]
    rationale: str = Field(min_length=1)


class CommitmentContext(BaseModel):
    """A fixed commitment as the model sees it, without the athlete's name for it.

    Attributes:
        kind: Practice, match or other.
        sport: Its sport.
        start: Start time, None when not given.
        duration_minutes: Duration, None when not given.
        intensity: Declared intensity, None when not given.
    """

    model_config = ConfigDict(frozen=True)

    kind: CommitmentKind
    sport: Sport
    start: dt.time | None
    duration_minutes: int | None
    intensity: Intensity | None


class RecentRun(BaseModel):
    """A run of the recent days: day and distance only.

    Attributes:
        date: Its day.
        distance_km: Its distance, to a tenth.
    """

    model_config = ConfigDict(frozen=True)

    date: dt.date
    distance_km: float


class DayContext(BaseModel):
    """One day as the model sees it.

    Attributes:
        weekday: Day of the week.
        date: Its date, for orientation only.
        available_minutes: Minutes for coached sessions, None when unknown.
        slots: Slots available.
        athlete_cannot_train: True when the athlete said so.
        commitments: Fixed commitments of the day, already placed.
    """

    model_config = ConfigDict(frozen=True)

    weekday: Weekday
    date: dt.date
    available_minutes: int | None
    slots: list[Slot]
    athlete_cannot_train: bool
    commitments: list[CommitmentContext]


class RecentSession(BaseModel):
    """A session of the recent days, done or reported.

    Attributes:
        date: Its day.
        sport: Its sport.
        duration_minutes: Its duration, None when unknown.
        distance_km: Its distance on foot, None otherwise.
        elevation_gain_m: Its climbing on foot, None otherwise.
        effort: Its effort on the 0 to 10 scale, the athlete's or one estimated from
            heart rate, power or pace; None when unknown.
        effort_source: Where that effort comes from: rated or given as a level by the
            athlete, estimated from heart rate, power or pace, or unknown.
    """

    model_config = ConfigDict(frozen=True)

    date: dt.date
    sport: str | None
    duration_minutes: float | None
    distance_km: float | None
    elevation_gain_m: float | None
    effort: int | None
    effort_source: EffortSource


class RaceContext(BaseModel):
    """A target race, without its name.

    Attributes:
        weeks_until: Whole weeks from the week's Monday to race day.
        date: Race day.
        sport: Its sport.
        distance_km: Distance.
        climb_m: Climbing, None when unknown.
        priority: A, B or C.
    """

    model_config = ConfigDict(frozen=True)

    weeks_until: int
    date: dt.date
    sport: Sport
    distance_km: float
    climb_m: int | None
    priority: RacePriority


class RulesContext(BaseModel):
    """The rules the proposal is checked against, as the model sees them.

    Attributes:
        max_hard_sessions: Hard sessions allowed in any window.
        window_days: Length of that window.
        hard_from_zone: Lowest zone that counts as hard.
        hard_days_before_week: Days of the hard sessions of the days before the week.
        hours_after_match_before_hard_run: Delay after a water-polo match.
        hard_run_from_zone: Lowest zone of a hard run for that delay.
        run_spike_ratio: A run may not exceed this times the longest recent run.
        run_spike_lookback_days: Days that count as recent for that rule.
        recent_runs: Runs of those days, with their distance.
        baseline_weekly_running_km: Weekly mean of running distance of the weeks before,
            None when the history covers less than a week.
        max_running_km_this_week: Running distance allowed this week, 0 when the history
            covers less than a week.
        min_rest_days: Days without any session, coached or fixed.
        min_strength_sessions: Strength or mobility sessions a week.
        lactic_axis_zone: A week whose axis is anaerobic lactic has a session in this
            zone.
        alactic_axis_zone: A week whose axis is anaerobic alactic has a session in this
            zone.
        aerobic_axis_top_zone: A week whose axis is aerobic has no session above this
            zone.
    """

    model_config = ConfigDict(frozen=True)

    max_hard_sessions: int
    window_days: int
    hard_from_zone: int
    hard_days_before_week: list[dt.date]
    hours_after_match_before_hard_run: int
    hard_run_from_zone: int
    run_spike_ratio: float
    run_spike_lookback_days: int
    recent_runs: list[RecentRun]
    baseline_weekly_running_km: float | None
    max_running_km_this_week: float
    min_rest_days: int
    min_strength_sessions: int
    lactic_axis_zone: Zone
    alactic_axis_zone: Zone
    aerobic_axis_top_zone: Zone


class HeartRateContext(BaseModel):
    """The athlete's heart rate references, from the heart rate file.

    Attributes:
        max_bpm: Maximal heart rate.
        resting_bpm: Resting heart rate.
        lactate_threshold_bpm: Heart rate at the lactate threshold, None when unknown.
    """

    model_config = ConfigDict(frozen=True)

    max_bpm: int
    resting_bpm: int
    lactate_threshold_bpm: int | None


class PlanningContext(BaseModel):
    """Everything the model may use to plan the week.

    Attributes:
        week_start: Monday of the week.
        days: The seven days.
        races: Upcoming target races.
        recent_sessions: Sessions of the recent days.
        athlete_references: The athlete's training references, as they wrote them, None
            when they have not written any.
        heart_rate: The athlete's heart rate references, None when not recorded.
        rules: The rules the proposal is checked against.
        knowledge: Decision rules of the knowledge cards.
    """

    model_config = ConfigDict(frozen=True)

    week_start: dt.date
    days: list[DayContext]
    races: list[RaceContext]
    recent_sessions: list[RecentSession]
    athlete_references: dict[str, JsonValue] | None
    heart_rate: HeartRateContext | None
    rules: RulesContext
    knowledge: list[CardRules]


class Attempt(BaseModel):
    """One proposal and what the guardrails said of it.

    Attributes:
        violations: The rules it broke, none for the accepted one.
    """

    model_config = ConfigDict(frozen=True)

    violations: list[Finding]


class Proposal(BaseModel):
    """The outcome of proposing a week.

    Attributes:
        plan: The accepted plan, None when no proposal passed.
        report: Guardrail report of the last proposal.
        attempts: Every proposal, in order.
        usages: Tokens of every model call.
    """

    model_config = ConfigDict(frozen=True)

    plan: WeekPlan | None
    report: GuardrailReport
    attempts: list[Attempt]
    usages: tuple[TokenUsage, ...]


def _first_zone(rules: PlanningRules, threshold: Intensity) -> int:
    """Find the lowest zone whose band is the threshold or harder.

    Args:
        rules: The planning rules, for the band of each zone.
        threshold: The lightest band that counts.

    Returns:
        The zone number.
    """
    return next(z for z in ZONES if at_least(rules.zone_bands.band(z), threshold))


def _rounded(value: float | None, digits: int) -> float | None:
    """Round a measure for the model, which needs no more precision.

    Args:
        value: The measure, None when unknown.
        digits: Decimals kept.

    Returns:
        The rounded measure, None when unknown.
    """
    return None if value is None else round(value, digits)


def build_context(
    week_start: dt.date,
    constraints: AthleteConstraints,
    commitments: Sequence[PlannedCommitment],
    unavailable_days: Sequence[dt.date],
    races: Sequence[TargetRace],
    sessions: Sequence[SessionLoad],
    references: dict[str, JsonValue] | None,
    heart_rate: HeartRateProfile | None,
    rules: PlanningRules,
    spike: RunningSessionSpike,
    history: History,
    knowledge: Sequence[CardRules],
) -> PlanningContext:
    """Gather what the model may use, computed by code.

    Args:
        week_start: Monday of the week.
        constraints: The athlete's constraints.
        commitments: Commitments of the week, already placed.
        unavailable_days: Days the athlete said they cannot train.
        races: Upcoming target races.
        sessions: Sessions done or reported, with their efforts.
        references: The athlete's training references, None when not written.
        heart_rate: The athlete's heart rate references, None when not recorded.
        rules: The planning rules.
        spike: The run spike rule.
        history: Hard sessions, runs and history coverage before the week.
        knowledge: Decision rules of the knowledge cards.

    Returns:
        The context.
    """
    days = [
        DayContext(
            weekday=WEEKDAY_ORDER[day.weekday()],
            date=day,
            available_minutes=constraints.availability.of(WEEKDAY_ORDER[day.weekday()]).minutes,
            slots=constraints.availability.of(WEEKDAY_ORDER[day.weekday()]).slots,
            athlete_cannot_train=day in unavailable_days,
            commitments=[
                CommitmentContext(
                    kind=c.kind,
                    sport=c.sport,
                    start=c.start,
                    duration_minutes=c.duration_minutes,
                    intensity=c.intensity,
                )
                for c in commitments
                if c.day == day
            ],
        )
        for day in week_days(week_start)
    ]
    recent_from = week_start - dt.timedelta(days=RECENT_DAYS)
    baseline = weekly_baseline_km(week_start, rules, history.runs, history.data_since)
    return PlanningContext(
        week_start=week_start,
        days=days,
        races=[
            RaceContext(
                weeks_until=r.weeks_until(week_start),
                date=r.date,
                sport=r.sport,
                distance_km=r.distance_km,
                climb_m=r.climb_m,
                priority=r.priority,
            )
            for r in races
        ],
        recent_sessions=[
            RecentSession(
                date=s.day,
                sport=s.sport,
                duration_minutes=_rounded(s.duration_minutes, 0),
                distance_km=_rounded(s.distance_km, 1),
                elevation_gain_m=_rounded(s.elevation_gain_m, 0),
                effort=s.effort,
                effort_source=s.effort_source,
            )
            for s in sessions
            if recent_from <= s.day < history.plans_from(week_start)
        ],
        athlete_references=references,
        heart_rate=None
        if heart_rate is None
        else HeartRateContext(
            max_bpm=heart_rate.max_bpm,
            resting_bpm=heart_rate.resting_bpm,
            lactate_threshold_bpm=heart_rate.lactate_threshold_bpm,
        ),
        rules=RulesContext(
            max_hard_sessions=rules.hard_cap.max_hard_sessions,
            window_days=rules.hard_cap.window_days,
            hard_from_zone=_first_zone(rules, rules.hard_cap.hard_from_band),
            hard_days_before_week=list(history.hard_days),
            hours_after_match_before_hard_run=rules.match_recovery.hours_after_match,
            hard_run_from_zone=_first_zone(rules, rules.match_recovery.hard_running_from_band),
            run_spike_ratio=spike.distance_ratio,
            run_spike_lookback_days=spike.lookback_days,
            recent_runs=[
                RecentRun(date=r.day, distance_km=round(r.distance_km, 1)) for r in history.runs
            ],
            baseline_weekly_running_km=None if baseline is None else round(baseline, 1),
            max_running_km_this_week=weekly_cap_km(baseline, rules),
            min_rest_days=rules.rest_days.min_rest_days,
            min_strength_sessions=rules.strength.min_sessions,
            lactic_axis_zone=rules.axis.lactic_zone,
            alactic_axis_zone=rules.axis.alactic_zone,
            aerobic_axis_top_zone=rules.axis.aerobic_top_zone,
        ),
        knowledge=list(knowledge),
    )


def to_plan(
    proposed: ProposedWeek, week_start: dt.date, commitments: Sequence[PlannedCommitment]
) -> WeekPlan:
    """Turn a proposal into a plan: weekdays become dates, commitments are added by code.

    Args:
        proposed: The model's proposal.
        week_start: Monday of the week.
        commitments: Commitments of the week, already placed.

    Returns:
        The plan.

    Raises:
        ValidationError: A session breaks the plan's shape, such as a run without
            distance.
    """
    days = week_days(week_start)
    return WeekPlan(
        week_start=week_start,
        commitments=list(commitments),
        sessions=[
            PlannedSession(
                day=days[WEEKDAY_ORDER.index(s.weekday)],
                **s.model_dump(exclude={"weekday"}),
            )
            for s in proposed.sessions
        ],
        rationale=proposed.rationale,
        goal=proposed.goal,
    )


def _repair_request(violations: Sequence[Finding]) -> str:
    """Ask the model to repair its week, naming each rule it breaks.

    Args:
        violations: What the guardrails rejected.

    Returns:
        The repair message.
    """
    lines = [f"- {when(v)}: {v.reason} ({v.check})" for v in violations]
    return (
        "The guardrails rejected this week:\n"
        + "\n".join(lines)
        + "\nChange only what is needed and answer the whole week again."
    )


def propose_week(
    context: PlanningContext,
    commitments: Sequence[PlannedCommitment],
    gateway: ModelGateway,
    check: Callable[[WeekPlan], GuardrailReport],
) -> Proposal:
    """Ask the reasoning model for a whole week until one passes the guardrails.

    Args:
        context: What the model may use.
        commitments: Commitments of the week, already placed.
        gateway: The only way to call a model.
        check: The guardrails, bound to the athlete's constraints and history.

    Returns:
        The accepted plan, or none after `MAX_PROPOSALS` proposals, with every attempt.

    Raises:
        LanguageModelError: The model call failed or never matched the schema.
        PersonalDataLeakError: A message carries an identifier.
    """

    def build(proposed: ProposedWeek) -> WeekPlan:
        """Turn the model's week into a plan.

        Args:
            proposed: The model's proposal.

        Returns:
            The plan.
        """
        return to_plan(proposed, context.week_start, commitments)

    return ask_for_week(PLANNING_INSTRUCTIONS, context, build, gateway, check)


def ask_for_week(
    instructions: str,
    context: PlanningContext,
    build: Callable[[ProposedWeek], WeekPlan],
    gateway: ModelGateway,
    check: Callable[[WeekPlan], GuardrailReport],
) -> Proposal:
    """Ask the reasoning model for a week until one passes the guardrails.

    Args:
        instructions: The system message of the task.
        context: What the model may use.
        build: Turns the model's answer into a plan; raises ValueError for an answer
            that does not fit the week, which goes back to the model.
        gateway: The only way to call a model.
        check: The guardrails, bound to the athlete's constraints and history.

    Returns:
        The accepted plan, or none after `MAX_PROPOSALS` proposals, with every attempt.

    Raises:
        LanguageModelError: The model call failed or never matched the schema.
        PersonalDataLeakError: A message carries an identifier.
    """
    conversation = [
        ChatMessage(role=MessageRole.SYSTEM, content=instructions),
        ChatMessage(role=MessageRole.USER, content=context.model_dump_json()),
    ]
    attempts: list[Attempt] = []
    usages: list[TokenUsage] = []
    report = GuardrailReport(violations=[], notices=[])
    for _ in range(MAX_PROPOSALS):
        reply = gateway.complete_structured(ModelRole.REASONING, conversation, ProposedWeek)
        usages.extend(reply.usages)
        try:
            plan = build(reply.value)
        except ValueError as error:
            problem = Finding(
                check=Check.PLAN_SHAPE,
                day=None,
                reason=f"the week does not have the expected shape: {_shape_problems(error)}",
            )
            report = GuardrailReport(violations=[problem], notices=[])
        else:
            report = check(plan)
            if report.passes:
                attempts.append(Attempt(violations=[]))
                return Proposal(plan=plan, report=report, attempts=attempts, usages=tuple(usages))
        attempts.append(Attempt(violations=report.violations))
        conversation += [
            ChatMessage(role=MessageRole.ASSISTANT, content=reply.value.model_dump_json()),
            ChatMessage(role=MessageRole.USER, content=_repair_request(report.violations)),
        ]
    return Proposal(plan=None, report=report, attempts=attempts, usages=tuple(usages))


def _shape_problems(error: ValueError) -> str:
    """Say what makes an answer not fit the week, without quoting its values.

    Args:
        error: The validation error of the plan, or the reason the week was refused.

    Returns:
        The problems, one per kind.
    """
    if isinstance(error, ValidationError):
        return "; ".join(sorted({str(detail["msg"]) for detail in error.errors()}))
    return str(error)
