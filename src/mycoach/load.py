"""Training load, computed by code from activities and from what the athlete reported.

Two channels are kept apart, as `knowledge/load/systemic-vs-mechanical.md` requires:
- systemic load, for every sport: duration x rated effort (sRPE), with the Banister
  heart rate impulse (TRIMP) as a separate cross-check;
- mechanical exposure, for activities on foot only: distance, elevation gain and loss,
  duration.

A value the data does not give stays unknown and is counted as unknown, never guessed.
"""

import math
from collections.abc import Iterable, Sequence
from datetime import date, timedelta
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from mycoach.activities import ON_FOOT, Activity, SportFamily
from mycoach.facts import Fact, SessionFact, SessionStatus, Sport
from mycoach.heart_rate import HeartRateProfile
from mycoach.rules import LoadRules

SECONDS_PER_MINUTE = 60
"""Seconds in a minute."""

METRES_PER_KILOMETRE = 1000
"""Metres in a kilometre."""

FACT_SPORT_FAMILIES = {
    Sport.RUNNING: SportFamily.RUNNING,
    Sport.TRAIL_RUNNING: SportFamily.RUNNING,
    Sport.ROAD_CYCLING: SportFamily.CYCLING,
    Sport.MOUNTAIN_BIKING: SportFamily.CYCLING,
    Sport.INDOOR_CYCLING: SportFamily.CYCLING,
    Sport.SWIMMING: SportFamily.SWIMMING,
    Sport.WATER_POLO: SportFamily.OTHER,
    Sport.STRENGTH: SportFamily.OTHER,
    Sport.OTHER: SportFamily.OTHER,
}
"""Sport family of each sport the athlete can name, to match reports with activities."""


class LoadOrigin(StrEnum):
    """Where the duration and measurements of a session come from."""

    RECORDED = "recorded"
    REPORTED = "reported"


class EffortSource(StrEnum):
    """Where the effort of a session comes from."""

    RATED = "rated"
    LEVEL = "level"
    UNKNOWN = "unknown"


class SessionLoad(BaseModel):
    """The load of one session.

    Attributes:
        day: Day of the session.
        sport: Sport key of the activity, or the sport the athlete named.
        on_foot: True for running, trail or hiking.
        is_run: True for running or trail, the only activities the spike flag compares.
        origin: Recorded by a device, or only reported by the athlete.
        activity_id: Identifier of the recorded activity, if any.
        duration_minutes: Duration, None when the athlete did not give it.
        effort: Effort on the 0 to 10 scale, None when unknown.
        effort_source: Rated by the athlete, taken from a verbal level, or unknown.
        lowest_effort: Lowest effort a verbal level may mean, None otherwise.
        highest_effort: Highest effort a verbal level may mean, None otherwise.
        systemic_load: Duration x effort (sRPE), None when either is unknown.
        trimp: Banister heart rate impulse, None without heart rate or profile.
        distance_km: Distance on foot.
        elevation_gain_m: Elevation gain on foot.
        elevation_loss_m: Elevation loss on foot.
    """

    model_config = ConfigDict(frozen=True)

    day: date
    sport: str
    on_foot: bool
    is_run: bool
    origin: LoadOrigin
    activity_id: str | None
    duration_minutes: float | None
    effort: int | None
    effort_source: EffortSource
    lowest_effort: int | None
    highest_effort: int | None
    systemic_load: float | None
    trimp: float | None
    distance_km: float | None
    elevation_gain_m: float | None
    elevation_loss_m: float | None


class Spike(BaseModel):
    """A run much longer than the recent ones.

    Attributes:
        day: Day of the activity.
        activity_id: The activity.
        distance_km: Its distance.
        previous_longest_km: Longest run in the look-back window before it.
    """

    model_config = ConfigDict(frozen=True)

    day: date
    activity_id: str
    distance_km: float
    previous_longest_km: float


class WindowTotals(BaseModel):
    """Load of one window, channel by channel, with what is unknown.

    Attributes:
        days: Length of the window, ending on the day of the summary.
        sessions: Sessions in the window.
        rated_load: Systemic load of sessions with a rated effort.
        level_load: Systemic load of sessions whose effort comes from a verbal level.
        level_load_highest: Same, at the highest effort each level may mean.
        sessions_without_load: Sessions whose systemic load is unknown.
        trimp: Sum of the heart rate cross-check, over the sessions that have one.
        sessions_without_trimp: Sessions without a heart rate cross-check.
        foot_minutes: Duration on foot.
        foot_distance_km: Distance on foot.
        foot_elevation_gain_m: Elevation gain on foot.
        foot_elevation_loss_m: Elevation loss on foot.
    """

    model_config = ConfigDict(frozen=True)

    days: int
    sessions: int
    rated_load: float
    level_load: float
    level_load_highest: float
    sessions_without_load: int
    trimp: float
    sessions_without_trimp: int
    foot_minutes: float
    foot_distance_km: float
    foot_elevation_gain_m: float
    foot_elevation_loss_m: float


class LoadSummary(BaseModel):
    """Load up to one day.

    Attributes:
        day: Last day of the summary.
        sessions: Sessions of the long window, oldest first.
        short: Totals of the short window.
        long: Totals of the long window.
        spikes: Runs of the short window flagged as spikes.
        runs_without_reference: Runs of the short window with no earlier run in their
            look-back window, so they could not be checked.
        heart_rate_profile_known: False when the cross-check is off for lack of a profile.
    """

    model_config = ConfigDict(frozen=True)

    day: date
    sessions: list[SessionLoad]
    short: WindowTotals
    long: WindowTotals
    spikes: list[Spike]
    runs_without_reference: list[str]
    heart_rate_profile_known: bool


def _fact_family(fact: SessionFact) -> SportFamily | None:
    """Find the sport family of a reported session.

    Args:
        fact: The session.

    Returns:
        Its family, None when the athlete named no sport.
    """
    return None if fact.sport is None else FACT_SPORT_FAMILIES[fact.sport]


def _trimp(activity: Activity, profile: HeartRateProfile | None, rules: LoadRules) -> float | None:
    """Compute the Banister heart rate impulse of an activity.

    Args:
        activity: The activity.
        profile: The athlete's heart rate parameters, None when unknown.
        rules: Coaching rules, for the coefficients.

    Returns:
        The impulse, None without average heart rate or profile, or when the average
        lies outside the athlete's heart rate reserve.
    """
    if profile is None or activity.average_hr_bpm is None:
        return None
    reserve = (activity.average_hr_bpm - profile.resting_bpm) / (
        profile.max_bpm - profile.resting_bpm
    )
    if not 0 <= reserve <= 1:
        return None
    coefficients = rules.trimp.coefficients(profile.coefficient_set)
    minutes = activity.duration_s / SECONDS_PER_MINUTE
    return minutes * reserve * coefficients.weight * math.exp(coefficients.exponent * reserve)


class _Effort(BaseModel):
    """Effort of a session and where it comes from."""

    value: int | None
    source: EffortSource
    lowest: int | None
    highest: int | None


def _effort(reports: Sequence[SessionFact], rules: LoadRules) -> _Effort:
    """Take the effort of a session from the athlete's reports, latest first.

    A rated effort wins over a verbal level. Announced sessions give no effort: what
    the athlete expected is not what they felt.

    Args:
        reports: Reported sessions matched to this session, oldest first.
        rules: Coaching rules, for the verbal level anchors.

    Returns:
        The effort.
    """
    done = [report for report in reports if report.status is SessionStatus.REPORTED]
    for report in reversed(done):
        if report.effort is not None:
            return _Effort(
                value=report.effort, source=EffortSource.RATED, lowest=None, highest=None
            )
    for report in reversed(done):
        if report.intensity is not None:
            anchor = rules.anchors.for_intensity(report.intensity)
            return _Effort(
                value=anchor.rpe,
                source=EffortSource.LEVEL,
                lowest=anchor.lowest_rpe,
                highest=anchor.highest_rpe,
            )
    return _Effort(value=None, source=EffortSource.UNKNOWN, lowest=None, highest=None)


def _systemic(minutes: float | None, effort: int | None) -> float | None:
    """Compute the sRPE load.

    Args:
        minutes: Duration.
        effort: Effort.

    Returns:
        Duration x effort, None when either is unknown.
    """
    return None if minutes is None or effort is None else minutes * effort


def _matches(fact: SessionFact, activity: Activity, same_day: Sequence[Activity]) -> bool:
    """Tell whether a reported session is a recorded activity.

    Args:
        fact: The reported session.
        activity: The activity.
        same_day: Every activity of the activity's day.

    Returns:
        True on the same day and sport family; a session without sport matches only
        when it is the only activity of the day.
    """
    if fact.day != activity.start_local.date():
        return False
    family = _fact_family(fact)
    if family is None:
        return len(same_day) == 1
    return family is activity.sport_family


def _recorded(
    activity: Activity,
    reports: Sequence[SessionFact],
    profile: HeartRateProfile | None,
    rules: LoadRules,
) -> SessionLoad:
    """Build the load of a recorded activity, with the athlete's effort if reported.

    Args:
        activity: The activity.
        reports: Reported sessions matched to it, oldest first.
        profile: The athlete's heart rate parameters.
        rules: Coaching rules.

    Returns:
        The load.
    """
    minutes = activity.duration_s / SECONDS_PER_MINUTE
    effort = _effort(reports, rules)
    on_foot = activity.sport_family in ON_FOOT
    distance = activity.distance_m
    return SessionLoad(
        day=activity.start_local.date(),
        sport=activity.sport,
        on_foot=on_foot,
        is_run=activity.sport_family is SportFamily.RUNNING,
        origin=LoadOrigin.RECORDED,
        activity_id=activity.source_id,
        duration_minutes=minutes,
        effort=effort.value,
        effort_source=effort.source,
        lowest_effort=effort.lowest,
        highest_effort=effort.highest,
        systemic_load=_systemic(minutes, effort.value),
        trimp=_trimp(activity, profile, rules),
        distance_km=None if not on_foot or distance is None else distance / METRES_PER_KILOMETRE,
        elevation_gain_m=activity.elevation_gain_m if on_foot else None,
        elevation_loss_m=activity.elevation_loss_m if on_foot else None,
    )


def _reported(fact: SessionFact, day: date, rules: LoadRules) -> SessionLoad:
    """Build the load of a session only the athlete reported.

    Args:
        fact: The reported session.
        day: Its day.
        rules: Coaching rules.

    Returns:
        The load, with no heart rate and no distance.
    """
    effort = _effort([fact], rules)
    minutes = None if fact.duration_minutes is None else float(fact.duration_minutes)
    return SessionLoad(
        day=day,
        sport=fact.sport or Sport.OTHER,
        on_foot=_fact_family(fact) in ON_FOOT,
        is_run=_fact_family(fact) is SportFamily.RUNNING,
        origin=LoadOrigin.REPORTED,
        activity_id=None,
        duration_minutes=minutes,
        effort=effort.value,
        effort_source=effort.source,
        lowest_effort=effort.lowest,
        highest_effort=effort.highest,
        systemic_load=_systemic(minutes, effort.value),
        trimp=None,
        distance_km=None,
        elevation_gain_m=None,
        elevation_loss_m=None,
    )


def session_loads(
    activities: Iterable[Activity],
    facts: Iterable[Fact],
    profile: HeartRateProfile | None,
    rules: LoadRules,
) -> list[SessionLoad]:
    """Compute the load of every session, recorded or only reported.

    A reported session on the day and in the sport family of an activity is that
    activity: it gives its effort, and the activity gives duration and measurements. A
    reported session with no activity counts on the athlete's own values. Announced
    sessions count only through the activity that confirms them.

    Args:
        activities: Recorded activities.
        facts: Facts recorded from the athlete's messages, oldest first.
        profile: The athlete's heart rate parameters, None when unknown.
        rules: Coaching rules.

    Returns:
        The loads, oldest first.
    """
    recorded = sorted(activities, key=lambda activity: activity.start_local)
    sessions = [fact for fact in facts if isinstance(fact, SessionFact) and fact.day is not None]
    by_day: dict[date, list[Activity]] = {}
    for activity in recorded:
        by_day.setdefault(activity.start_local.date(), []).append(activity)
    matched: set[int] = set()
    loads: list[SessionLoad] = []
    for activity in recorded:
        same_day = by_day[activity.start_local.date()]
        reports = [fact for fact in sessions if _matches(fact, activity, same_day)]
        matched.update(id(fact) for fact in reports)
        loads.append(_recorded(activity, reports, profile, rules))
    unmatched = [
        fact
        for fact in sessions
        if id(fact) not in matched and fact.status is SessionStatus.REPORTED and fact.day
    ]
    loads.extend(_reported(fact, fact.day, rules) for fact in unmatched if fact.day is not None)
    return sorted(loads, key=lambda load: load.day)


def _totals(sessions: Sequence[SessionLoad], days: int) -> WindowTotals:
    """Sum one window.

    Args:
        sessions: Sessions of the window.
        days: Length of the window.

    Returns:
        The totals.
    """
    on_foot = [session for session in sessions if session.on_foot]
    rated = [s for s in sessions if s.effort_source is EffortSource.RATED]
    level = [s for s in sessions if s.effort_source is EffortSource.LEVEL]
    return WindowTotals(
        days=days,
        sessions=len(sessions),
        rated_load=sum(s.systemic_load or 0.0 for s in rated),
        level_load=sum(s.systemic_load or 0.0 for s in level),
        level_load_highest=sum(
            (s.duration_minutes or 0.0) * (s.highest_effort or 0) for s in level
        ),
        sessions_without_load=sum(1 for s in sessions if s.systemic_load is None),
        trimp=sum(s.trimp for s in sessions if s.trimp is not None),
        sessions_without_trimp=sum(1 for s in sessions if s.trimp is None),
        foot_minutes=sum(s.duration_minutes or 0.0 for s in on_foot),
        foot_distance_km=sum(s.distance_km or 0.0 for s in on_foot),
        foot_elevation_gain_m=sum(s.elevation_gain_m or 0.0 for s in on_foot),
        foot_elevation_loss_m=sum(s.elevation_loss_m or 0.0 for s in on_foot),
    )


class _SpikeCheck(BaseModel):
    """Result of checking the recent runs."""

    spikes: list[Spike]
    without_reference: list[str]


def _spikes(sessions: Sequence[SessionLoad], since: date, rules: LoadRules) -> _SpikeCheck:
    """Flag the recorded runs much longer than the longest run before them.

    Args:
        sessions: Every session, oldest first.
        since: First day whose activities are checked.
        rules: Coaching rules, for the ratio and the look-back window.

    Returns:
        The spikes, oldest first, and the runs without any earlier run in their
        look-back window, which have no reference and are not flagged. Hiking is never
        compared.
    """
    runs = [s for s in sessions if s.is_run and s.distance_km is not None]
    spikes: list[Spike] = []
    without_reference: list[str] = []
    for session in runs:
        if session.day < since or session.activity_id is None or session.distance_km is None:
            continue
        start = session.day - timedelta(days=rules.spike.lookback_days)
        earlier = [
            s.distance_km
            for s in runs
            if s.distance_km is not None and start <= s.day < session.day
        ]
        if not earlier:
            without_reference.append(session.activity_id)
            continue
        longest = max(earlier)
        if session.distance_km > rules.spike.distance_ratio * longest:
            spikes.append(
                Spike(
                    day=session.day,
                    activity_id=session.activity_id,
                    distance_km=session.distance_km,
                    previous_longest_km=longest,
                )
            )
    return _SpikeCheck(spikes=spikes, without_reference=without_reference)


def load_summary(
    activities: Iterable[Activity],
    facts: Iterable[Fact],
    profile: HeartRateProfile | None,
    rules: LoadRules,
    day: date,
) -> LoadSummary:
    """Summarise the load up to a day.

    Args:
        activities: Recorded activities.
        facts: Facts recorded from the athlete's messages, oldest first.
        profile: The athlete's heart rate parameters, None when unknown.
        rules: Coaching rules.
        day: Last day of the summary, included.

    Returns:
        Sessions of the long window, totals of both windows and spikes of the short one.
    """
    every = [s for s in session_loads(activities, facts, profile, rules) if s.day <= day]
    long_start = day - timedelta(days=rules.windows.long_days - 1)
    short_start = day - timedelta(days=rules.windows.short_days - 1)
    long_sessions = [s for s in every if s.day >= long_start]
    short_sessions = [s for s in long_sessions if s.day >= short_start]
    check = _spikes(every, short_start, rules)
    return LoadSummary(
        day=day,
        sessions=long_sessions,
        short=_totals(short_sessions, rules.windows.short_days),
        long=_totals(long_sessions, rules.windows.long_days),
        spikes=check.spikes,
        runs_without_reference=check.without_reference,
        heart_rate_profile_known=profile is not None,
    )
