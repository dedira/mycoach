"""What the reasoning model is given to plan a week, as typed records.

Code computes every value; the model reads them, never the athlete's names for their
commitments or races.
"""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from mycoach.athlete_health import RiskArea
from mycoach.athlete_interaction import InteractionEdit
from mycoach.athlete_sports import SportProfile
from mycoach.constraints import CommitmentKind, Slot
from mycoach.days import Weekday
from mycoach.facts import Intensity, Sport
from mycoach.knowledge import CardRules
from mycoach.load import EffortSource
from mycoach.planning_rules import Zone
from mycoach.races import RacePriority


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


def _is_not_said(value: object) -> bool:
    """Tell whether a value of the context was not said, and is left out of what the model reads.

    Args:
        value: The value.

    Returns:
        True when it is None.
    """
    return value is None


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
        sports: Each sport the athlete said, with its role in the season and the level
            in a goal sport; None, and left out of what the model reads, when not said.
        risk_areas: Each body area at risk the athlete recorded, with its history, its
            status and its last episode; None, and left out of what the model reads,
            when not said.
        interaction: How the athlete likes the coach to talk to them, also said in the
            system message; None, and left out of what the model reads, when not said.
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
    sports: list[SportProfile] | None = Field(default=None, exclude_if=_is_not_said)
    risk_areas: list[RiskArea] | None = Field(default=None, exclude_if=_is_not_said)
    interaction: InteractionEdit | None = Field(default=None, exclude_if=_is_not_said)
