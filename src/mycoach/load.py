"""Training load, computed by code from activities and from what the athlete reported.

Two channels are kept apart, as `knowledge/load/systemic-vs-mechanical.md` requires:
- systemic load, for every sport: duration x rated effort (sRPE), with the Banister
  heart rate impulse (TRIMP) as a separate cross-check;
- mechanical exposure, for activities on foot only: distance, elevation gain and loss,
  duration.

A value the data does not give stays unknown and is counted as unknown, never guessed.
"""

import math
import uuid
from collections.abc import Iterable, Sequence
from datetime import date, timedelta
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from mycoach.activities import METRES_PER_KILOMETRE, ON_FOOT, Activity, SportFamily
from mycoach.effort_estimate import EstimateBasis, estimate_effort
from mycoach.facts import Fact, SessionFact, SessionStatus, Sport, WaterPoloKind
from mycoach.heart_rate import HeartRateProfile
from mycoach.heart_rate_effort import HeartRateEffort, heart_rate_effort
from mycoach.performance_references import PerformanceReferences
from mycoach.rules import LoadRules
from mycoach.run_spikes import DatedRun, check_runs

SECONDS_PER_MINUTE = 60
"""Seconds in a minute."""

REPORTED_RUN_LABEL = "reported"
"""Label of a reported run without activity, a reference only, never checked."""

FACT_SPORT_FAMILIES = {
    Sport.RUNNING: SportFamily.RUNNING,
    Sport.TRAIL_RUNNING: SportFamily.RUNNING,
    Sport.HIKING: SportFamily.HIKING,
    Sport.ROAD_CYCLING: SportFamily.CYCLING,
    Sport.MOUNTAIN_BIKING: SportFamily.CYCLING,
    Sport.INDOOR_CYCLING: SportFamily.CYCLING,
    Sport.SWIMMING: SportFamily.SWIMMING,
    Sport.WATER_POLO: SportFamily.OTHER,
    Sport.STRENGTH: SportFamily.STRENGTH,
    Sport.OTHER: SportFamily.OTHER,
}
"""Sport family of each sport the athlete can name, to match reports with activities.

The `OTHER` family mixes sports (water-polo, anything else): a report of that family is
never tied to an activity by family alone."""


class LoadOrigin(StrEnum):
    """Where the duration and measurements of a session come from."""

    RECORDED = "recorded"
    REPORTED = "reported"


class EffortSource(StrEnum):
    """Where the effort of a session comes from."""

    RATED = "rated"
    LEVEL = "level"
    HEART_RATE = "heart_rate"
    POWER = "power"
    PACE = "pace"
    UNKNOWN = "unknown"


ESTIMATE_SOURCES = {
    EstimateBasis.HEART_RATE: EffortSource.HEART_RATE,
    EstimateBasis.POWER: EffortSource.POWER,
    EstimateBasis.PACE: EffortSource.PACE,
}
"""Effort source of each measure an effort can be estimated from."""

ESTIMATED = frozenset(ESTIMATE_SOURCES.values())
"""Effort sources of an effort estimated by the coach, until the athlete gives one."""


class SessionLoad(BaseModel):
    """The load of one session.

    Attributes:
        day: Day of the session.
        sport: Sport key of the activity, or the sport the athlete named; None when the
            athlete named none.
        sport_family: Broad sport group of that sport, None when the athlete named none.
        on_foot: True for running, trail or hiking.
        is_run: True for running or trail, the only activities the spike flag compares.
        origin: Recorded by a device, or only reported by the athlete.
        activity_id: Identifier of the recorded activity, if any.
        session_id: Identifier of a session added from the activities table, None for
            any other session.
        water_polo_kind: Practice or match, for a water-polo session the athlete said
            which of; None otherwise.
        duration_minutes: Duration, None when the athlete did not give it.
        effort: Effort on the 0 to 10 scale, None when unknown.
        effort_source: Rated by the athlete, taken from a verbal level, estimated from
            the average heart rate, or unknown.
        lowest_effort: Lowest effort a verbal level or the estimated band may mean,
            None otherwise.
        highest_effort: Highest effort a verbal level or the estimated band may mean,
            None otherwise.
        systemic_load: Duration x effort (sRPE), None when either is unknown.
        trimp: Banister heart rate impulse of this session alone, never summed across
            sports. None without heart rate or profile.
        heart_rate_outside_profile: True when the average heart rate lies outside the
            profile's reserve, which points to a wrong profile.
        heart_rate_effort: The effort its average heart rate gives, shown beside the one
            that counts and never counted itself; None when its heart rate places it in no
            band.
        distance_km: Distance on foot.
        elevation_gain_m: Elevation gain on foot.
        elevation_loss_m: Elevation loss on foot.
    """

    model_config = ConfigDict(frozen=True)

    day: date
    sport: str | None
    sport_family: SportFamily | None
    on_foot: bool
    is_run: bool
    origin: LoadOrigin
    activity_id: str | None
    session_id: uuid.UUID | None
    water_polo_kind: WaterPoloKind | None
    duration_minutes: float | None
    effort: int | None
    effort_source: EffortSource
    lowest_effort: int | None
    highest_effort: int | None
    systemic_load: float | None
    trimp: float | None
    heart_rate_outside_profile: bool
    heart_rate_effort: HeartRateEffort | None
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


class UnassignedReason(StrEnum):
    """Why a report adds nothing."""

    SEVERAL_SESSIONS = "several_sessions"
    MIXED_SPORT = "mixed_sport"


class UnassignedReport(BaseModel):
    """A report the coach could not tie to one session, so it adds nothing.

    Attributes:
        day: Day the athlete named.
        sport: Sport the athlete named, None when none.
        candidates: Activities, or reported sessions, of that day it could belong to.
        reason: Several possible sessions, or a sport of the mixed family that is never
            tied to a recorded activity.
    """

    model_config = ConfigDict(frozen=True)

    day: date
    sport: str | None
    candidates: int
    reason: UnassignedReason


class WindowTotals(BaseModel):
    """Load of one window, channel by channel, with what is unknown.

    Sums cover the sessions whose value is known; the counts say how many are not.

    Attributes:
        days: Length of the window, ending on the day of the summary.
        first_day: First day of the window.
        sessions: Sessions in the window.
        rated_load: Systemic load of sessions with a rated effort.
        level_load: Systemic load of sessions whose effort comes from a verbal level.
        level_load_highest: Same, at the highest effort each level may mean.
        estimated_load: Systemic load of sessions whose effort was estimated from their
            heart rate, power or pace.
        estimated_load_highest: Same, at the highest effort each estimated band may mean.
        sessions_without_load: Sessions whose systemic load is unknown.
        sessions_without_sport: Reported sessions whose sport is unknown, so they cannot
            count on foot even if they were.
        foot_sessions: Sessions on foot.
        foot_minutes: Duration on foot.
        foot_sessions_without_duration: Sessions on foot without duration.
        foot_distance_km: Distance on foot.
        foot_sessions_without_distance: Sessions on foot without distance.
        foot_elevation_gain_m: Elevation gain on foot.
        foot_elevation_loss_m: Elevation loss on foot.
        foot_sessions_without_elevation: Sessions on foot without elevation gain or loss.
    """

    model_config = ConfigDict(frozen=True)

    days: int
    first_day: date
    sessions: int
    rated_load: float
    level_load: float
    level_load_highest: float
    estimated_load: float
    estimated_load_highest: float
    sessions_without_load: int
    sessions_without_sport: int
    foot_sessions: int
    foot_minutes: float
    foot_sessions_without_duration: int
    foot_distance_km: float
    foot_sessions_without_distance: int
    foot_elevation_gain_m: float
    foot_elevation_loss_m: float
    foot_sessions_without_elevation: int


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
        unassigned_reports: Reports of the long window that fit no single session.
        undated_reports: Reported sessions without a day since the journal began, which
            cannot count.
        heart_rate_profile_known: False when the cross-check is off for lack of a profile.
    """

    model_config = ConfigDict(frozen=True)

    day: date
    sessions: list[SessionLoad]
    short: WindowTotals
    long: WindowTotals
    spikes: list[Spike]
    runs_without_reference: list[str]
    unassigned_reports: list[UnassignedReport]
    undated_reports: int
    heart_rate_profile_known: bool


class _HeartRate(BaseModel):
    """Heart rate cross-check of one activity."""

    trimp: float | None
    outside_profile: bool


class _Effort(BaseModel):
    """Effort of a session and where it comes from."""

    value: int | None
    source: EffortSource
    lowest: int | None
    highest: int | None


class _Report(BaseModel):
    """A reported session and its position in the journal."""

    order: int
    fact: SessionFact


class _Group(BaseModel):
    """Reports of one session: one day and one sport family, in the order they were made.

    In the mixed `OTHER` family each sport is its own group, so water-polo and another
    sport of the same day stay two sessions. The reports of a session added from the
    activities table are a group of their own, whatever else was reported that day.
    """

    day: date
    family: SportFamily | None
    sport: Sport | None
    session_id: uuid.UUID | None
    reports: list[_Report]

    def facts(self) -> list[SessionFact]:
        """List the reports, in journal order.

        Returns:
            The facts.
        """
        return [report.fact for report in sorted(self.reports, key=lambda r: r.order)]

    def has_report(self) -> bool:
        """Tell whether the group holds a session done, not only announcements.

        Returns:
            True when at least one fact is reported.
        """
        return any(r.fact.status is SessionStatus.REPORTED for r in self.reports)


class _Matching(BaseModel):
    """Loads built from activities and reports, and the reports that fit nothing."""

    loads: list[SessionLoad]
    unassigned: list[UnassignedReport]


def _fact_family(fact: SessionFact) -> SportFamily | None:
    """Find the sport family of a reported session.

    Args:
        fact: The session.

    Returns:
        Its family, None when the athlete named no sport.
    """
    return None if fact.sport is None else FACT_SPORT_FAMILIES[fact.sport]


def _heart_rate(
    activity: Activity, profile: HeartRateProfile | None, rules: LoadRules
) -> _HeartRate:
    """Compute the Banister heart rate impulse of an activity.

    Args:
        activity: The activity.
        profile: The athlete's heart rate parameters, None when unknown.
        rules: Coaching rules, for the coefficients.

    Returns:
        The impulse, None without average heart rate or profile; also None, and
        flagged, when the average lies outside the athlete's heart rate reserve.
    """
    if profile is None or activity.average_hr_bpm is None:
        return _HeartRate(trimp=None, outside_profile=False)
    reserve = profile.reserve_fraction(activity.average_hr_bpm)
    if not 0 <= reserve <= 1:
        return _HeartRate(trimp=None, outside_profile=True)
    coefficients = rules.trimp.coefficients(profile.coefficient_set)
    minutes = activity.duration_s / SECONDS_PER_MINUTE
    trimp = minutes * reserve * coefficients.weight * math.exp(coefficients.exponent * reserve)
    return _HeartRate(trimp=trimp, outside_profile=False)


def _effort(reports: Sequence[SessionFact], rules: LoadRules) -> _Effort:
    """Take the effort of a session from the athlete's reports, latest first.

    A rated effort wins over a verbal level, which stands for an estimated effort, with
    or without a recorded activity. Announced sessions give no effort: what the athlete
    expected is not what they felt.

    Args:
        reports: Reports of this session, oldest first.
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


def _estimated(
    activity: Activity,
    profile: HeartRateProfile | None,
    references: PerformanceReferences | None,
    rules: LoadRules,
) -> _Effort:
    """Estimate the effort of an activity the athlete did not rate, from its measures.

    Args:
        activity: The activity.
        profile: The athlete's heart rate parameters, None when unknown.
        references: The athlete's threshold power and maximal aerobic speed, None when
            unknown.
        rules: Coaching rules, for the bands and the band anchors.

    Returns:
        The middle of the band its measures place it in, with the band's range; an
        unknown effort when none can be estimated.
    """
    estimate = estimate_effort(activity, profile, references, rules)
    if estimate is None:
        return _Effort(value=None, source=EffortSource.UNKNOWN, lowest=None, highest=None)
    anchor = rules.anchors.for_intensity(estimate.band)
    return _Effort(
        value=anchor.rpe,
        source=ESTIMATE_SOURCES[estimate.basis],
        lowest=anchor.lowest_rpe,
        highest=anchor.highest_rpe,
    )


def _systemic(minutes: float | None, effort: int | None) -> float | None:
    """Compute the sRPE load.

    Args:
        minutes: Duration.
        effort: Effort.

    Returns:
        Duration x effort, None when either is unknown.
    """
    return None if minutes is None or effort is None else minutes * effort


def _recorded(
    activity: Activity,
    reports: Sequence[SessionFact],
    profile: HeartRateProfile | None,
    references: PerformanceReferences | None,
    rules: LoadRules,
) -> SessionLoad:
    """Build the load of a recorded activity, with the athlete's effort if reported.

    Args:
        activity: The activity.
        reports: Reports tied to it, oldest first.
        profile: The athlete's heart rate parameters.
        references: The athlete's threshold power and maximal aerobic speed.
        rules: Coaching rules.

    Returns:
        The load.
    """
    minutes = activity.duration_s / SECONDS_PER_MINUTE
    effort = _effort(reports, rules)
    if effort.source is EffortSource.UNKNOWN:
        effort = _estimated(activity, profile, references, rules)
    heart_rate = _heart_rate(activity, profile, rules)
    on_foot = activity.sport_family in ON_FOOT
    distance = activity.distance_m
    return SessionLoad(
        day=activity.start_local.date(),
        sport=activity.sport,
        sport_family=activity.sport_family,
        on_foot=on_foot,
        is_run=activity.sport_family is SportFamily.RUNNING,
        origin=LoadOrigin.RECORDED,
        activity_id=activity.source_id,
        session_id=None,
        water_polo_kind=None,
        duration_minutes=minutes,
        effort=effort.value,
        effort_source=effort.source,
        lowest_effort=effort.lowest,
        highest_effort=effort.highest,
        systemic_load=_systemic(minutes, effort.value),
        trimp=heart_rate.trimp,
        heart_rate_outside_profile=heart_rate.outside_profile,
        heart_rate_effort=heart_rate_effort(activity.average_hr_bpm, profile, rules),
        distance_km=None if not on_foot or distance is None else distance / METRES_PER_KILOMETRE,
        elevation_gain_m=activity.elevation_gain_m if on_foot else None,
        elevation_loss_m=activity.elevation_loss_m if on_foot else None,
    )


def _reported(group: _Group, rules: LoadRules) -> SessionLoad | None:
    """Build the load of a session only the athlete reported.

    The latest report naming each detail wins, so a session told twice counts once.

    Args:
        group: Reports of the session, oldest first.
        rules: Coaching rules.

    Returns:
        The load, with no heart rate and no distance, or None when every report of the
        group is only an announcement.
    """
    done = [fact for fact in group.facts() if fact.status is SessionStatus.REPORTED]
    if not done:
        return None
    durations = [report.duration_minutes for report in done if report.duration_minutes is not None]
    sports = [report.sport for report in done if report.sport is not None]
    sport = sports[-1] if sports else None
    family = None if sport is None else FACT_SPORT_FAMILIES[sport]
    kinds = [report.water_polo_kind for report in done if report.water_polo_kind is not None]
    effort = _effort(done, rules)
    minutes = float(durations[-1]) if durations else None
    return SessionLoad(
        day=group.day,
        sport=sport,
        sport_family=family,
        on_foot=family in ON_FOOT,
        is_run=family is SportFamily.RUNNING,
        origin=LoadOrigin.REPORTED,
        activity_id=None,
        session_id=group.session_id,
        water_polo_kind=kinds[-1] if kinds else None,
        duration_minutes=minutes,
        effort=effort.value,
        effort_source=effort.source,
        lowest_effort=effort.lowest,
        highest_effort=effort.highest,
        systemic_load=_systemic(minutes, effort.value),
        trimp=None,
        heart_rate_outside_profile=False,
        heart_rate_effort=None,
        distance_km=None,
        elevation_gain_m=None,
        elevation_loss_m=None,
    )


def _groups(facts: Iterable[Fact]) -> list[_Group]:
    """Group the dated session reports by session, keeping their order.

    Args:
        facts: Facts recorded from the athlete's messages, oldest first.

    Returns:
        One group per day and family, per sport within the mixed family, per session
        added from the activities table; reports without sport form their own group per
        day.
    """
    groups: dict[tuple[date, SportFamily | None, Sport | None, uuid.UUID | None], _Group] = {}
    for order, fact in enumerate(facts):
        if isinstance(fact, SessionFact) and fact.day is not None:
            family = _fact_family(fact)
            sport = fact.sport if family is SportFamily.OTHER else None
            group = groups.setdefault(
                (fact.day, family, sport, fact.session_id),
                _Group(
                    day=fact.day,
                    family=family,
                    sport=sport,
                    session_id=fact.session_id,
                    reports=[],
                ),
            )
            group.reports.append(_Report(order=order, fact=fact))
    return list(groups.values())


def _unassigned(group: _Group, candidates: int, reason: UnassignedReason) -> UnassignedReport:
    """Describe a group of reports that fits no single session.

    Args:
        group: The reports.
        candidates: Sessions of that day it could belong to.
        reason: Why it adds nothing.

    Returns:
        The description.
    """
    sports = [fact.sport for fact in group.facts() if fact.sport is not None]
    return UnassignedReport(
        day=group.day, sport=sports[-1] if sports else None, candidates=candidates, reason=reason
    )


class _Assignment(BaseModel):
    """Where each group of reports goes."""

    reports_of: dict[str, list[_Report]]
    reported: list[_Group]
    unassigned: list[UnassignedReport]


def _assign(groups: Sequence[_Group], by_day: dict[date, list[Activity]]) -> _Assignment:
    """Tie each group of reports to the one session it describes, if there is one.

    A session added from the activities table is a session of its own, never tied to an
    activity. Other named groups first: one activity of their family that day takes
    them; none makes them a session of their own, if a session was done; several leave
    them unassigned. A session added from the table never takes a report without sport,
    nor counts among the sessions such a report could belong to.
    The mixed family never takes an activity. Then each group without sport goes to the
    only session of its day, recorded, reported done, or reported but left unassigned;
    with none it is a session of its own, with several it is unassigned. Announcements
    are never listed.

    Args:
        groups: Groups of reports.
        by_day: Activities of each day.

    Returns:
        Reports per activity, groups that are sessions of their own, unassigned groups.
    """
    assignment = _Assignment(
        reports_of={a.source_id: [] for day in by_day.values() for a in day},
        reported=[],
        unassigned=[],
    )
    for group in (g for g in groups if g.family is not None):
        if group.session_id is not None:
            if group.has_report():
                assignment.reported.append(group)
            continue
        same_family = [a for a in by_day.get(group.day, []) if a.sport_family is group.family]
        is_mixed = group.family is SportFamily.OTHER
        if len(same_family) == 1 and not is_mixed:
            assignment.reports_of[same_family[0].source_id].extend(group.reports)
        elif not same_family:
            if group.has_report():
                assignment.reported.append(group)
        elif group.has_report():
            reason = UnassignedReason.MIXED_SPORT if is_mixed else UnassignedReason.SEVERAL_SESSIONS
            assignment.unassigned.append(_unassigned(group, len(same_family), reason))
    for group in (g for g in groups if g.family is None):
        activities = by_day.get(group.day, [])
        done = [g for g in assignment.reported if g.day == group.day and g.session_id is None]
        left_out = [u for u in assignment.unassigned if u.day == group.day]
        candidates = len(activities) + len(done) + len(left_out)
        if candidates == 1 and activities and not left_out:
            assignment.reports_of[activities[0].source_id].extend(group.reports)
        elif candidates == 1 and done:
            done[0].reports.extend(group.reports)
        elif candidates == 0 and group.has_report():
            assignment.reported.append(group)
        elif candidates > 1 and group.has_report():
            assignment.unassigned.append(
                _unassigned(group, candidates, UnassignedReason.SEVERAL_SESSIONS)
            )
    return assignment


def _match(
    activities: Sequence[Activity],
    facts: Iterable[Fact],
    profile: HeartRateProfile | None,
    references: PerformanceReferences | None,
    rules: LoadRules,
) -> _Matching:
    """Build one load per activity and per session reported without activity.

    Args:
        activities: Recorded activities.
        facts: Facts, oldest first.
        profile: The athlete's heart rate parameters.
        references: The athlete's threshold power and maximal aerobic speed.
        rules: Coaching rules.

    Returns:
        The loads, by day, recorded before reported, and the reports that fit no single
        session, which add nothing.
    """
    by_day = _by_day(activities)
    assignment = _assign(_groups(facts), by_day)
    loads = [
        load for load in (_reported(g, rules) for g in assignment.reported) if load is not None
    ]
    for activity in activities:
        reports = sorted(assignment.reports_of[activity.source_id], key=lambda r: r.order)
        loads.append(_recorded(activity, [r.fact for r in reports], profile, references, rules))
    ordered = sorted(loads, key=lambda load: (load.day, load.origin is LoadOrigin.REPORTED))
    return _Matching(loads=ordered, unassigned=assignment.unassigned)


def _by_day(activities: Iterable[Activity]) -> dict[date, list[Activity]]:
    """Group recorded activities by their local day.

    Args:
        activities: Recorded activities.

    Returns:
        The activities of each day, in the order given.
    """
    by_day: dict[date, list[Activity]] = {}
    for activity in activities:
        by_day.setdefault(activity.start_local.date(), []).append(activity)
    return by_day


def reports_reaching(
    activities: Sequence[Activity], facts: Sequence[Fact], source_id: str
) -> list[int]:
    """Find the reported sessions that give a recorded activity its values.

    Args:
        activities: Recorded activities.
        facts: Facts recorded from the athlete's messages, oldest first.
        source_id: The activity.

    Returns:
        The places in the journal of the reports that reach it, oldest first.
    """
    by_day = _by_day(activities)
    assignment = _assign(_groups(facts), by_day)
    return sorted(report.order for report in assignment.reports_of[source_id])


def reports_of_session(
    activities: Sequence[Activity],
    facts: Sequence[Fact],
    day: date,
    sport: Sport,
    session_id: uuid.UUID | None,
) -> list[int]:
    """Find the reports of a session reported without activity, those without sport included.

    Args:
        activities: Recorded activities.
        facts: Facts recorded from the athlete's messages, oldest first.
        day: The session's day.
        sport: Its sport.
        session_id: The session added from the activities table, None for one told.

    Returns:
        The places in the journal of its reports done, oldest first; none when no such
        session is counted.
    """
    assignment = _assign(_groups(facts), _by_day(activities))
    family = FACT_SPORT_FAMILIES[sport]
    return sorted(
        report.order
        for group in assignment.reported
        if group.day == day
        and group.family is family
        and group.sport in {sport, None}
        and group.session_id == session_id
        for report in group.reports
        if report.fact.status is SessionStatus.REPORTED
    )


def session_loads(
    activities: Iterable[Activity],
    facts: Iterable[Fact],
    profile: HeartRateProfile | None,
    references: PerformanceReferences | None,
    rules: LoadRules,
) -> list[SessionLoad]:
    """Compute the load of every session, recorded or only reported.

    Reports are grouped by day and sport family. A group that fits exactly one activity
    of its day gives it its effort, and the activity gives duration and measurements. A
    group with no activity is a session on the athlete's own values. A group that fits
    several activities is ambiguous and adds nothing (see `load_summary`). Announced
    sessions count only through the activity that confirms them.

    Args:
        activities: Recorded activities.
        facts: Facts recorded from the athlete's messages, oldest first.
        profile: The athlete's heart rate parameters, None when unknown.
        references: The athlete's threshold power and maximal aerobic speed, None when
            unknown.
        rules: Coaching rules.

    Returns:
        The loads, oldest first.
    """
    return _match(list(activities), facts, profile, references, rules).loads


def _known_sum(values: Iterable[float | None]) -> float:
    """Sum the known values.

    Args:
        values: Values, None when unknown.

    Returns:
        The sum of the known ones; callers count the unknown ones apart.
    """
    return sum(value for value in values if value is not None)


def _totals(sessions: Sequence[SessionLoad], days: int, first_day: date) -> WindowTotals:
    """Sum one window.

    Args:
        sessions: Sessions of the window.
        days: Length of the window.
        first_day: First day of the window.

    Returns:
        The totals.
    """
    on_foot = [s for s in sessions if s.on_foot]
    level = [s for s in sessions if s.effort_source is EffortSource.LEVEL]
    rated = [s for s in sessions if s.effort_source is EffortSource.RATED]
    estimated = [s for s in sessions if s.effort_source in ESTIMATED]
    return WindowTotals(
        days=days,
        first_day=first_day,
        sessions=len(sessions),
        rated_load=_known_sum(s.systemic_load for s in rated),
        level_load=_known_sum(s.systemic_load for s in level),
        level_load_highest=_known_sum(
            _systemic(s.duration_minutes, s.highest_effort) for s in level
        ),
        estimated_load=_known_sum(s.systemic_load for s in estimated),
        estimated_load_highest=_known_sum(
            _systemic(s.duration_minutes, s.highest_effort) for s in estimated
        ),
        sessions_without_load=sum(1 for s in sessions if s.systemic_load is None),
        sessions_without_sport=sum(1 for s in sessions if s.sport is None),
        foot_sessions=len(on_foot),
        foot_minutes=_known_sum(s.duration_minutes for s in on_foot),
        foot_sessions_without_duration=sum(1 for s in on_foot if s.duration_minutes is None),
        foot_distance_km=_known_sum(s.distance_km for s in on_foot),
        foot_sessions_without_distance=sum(1 for s in on_foot if s.distance_km is None),
        foot_elevation_gain_m=_known_sum(s.elevation_gain_m for s in on_foot),
        foot_elevation_loss_m=_known_sum(s.elevation_loss_m for s in on_foot),
        foot_sessions_without_elevation=sum(
            1 for s in on_foot if s.elevation_gain_m is None or s.elevation_loss_m is None
        ),
    )


class _SpikeCheck(BaseModel):
    """Result of checking the recent runs."""

    spikes: list[Spike]
    without_reference: list[str]


def _dated(session: SessionLoad, distance_km: float) -> DatedRun:
    """Turn a run's load into a dated run for the spike rule.

    Args:
        session: A run.
        distance_km: Its distance, known.

    Returns:
        The run, labelled with its activity, or "reported" without one.
    """
    return DatedRun(
        day=session.day,
        distance_km=distance_km,
        label=session.activity_id or REPORTED_RUN_LABEL,
    )


def _spikes(sessions: Sequence[SessionLoad], since: date, rules: LoadRules) -> _SpikeCheck:
    """Flag the recorded runs much longer than the longest run of the days before.

    Args:
        sessions: Every session, oldest first.
        since: First day whose runs are checked.
        rules: Coaching rules, for the ratio and the look-back window.

    Returns:
        The spikes, oldest first, and the runs without any earlier run in their
        look-back window, which have no reference and are not flagged. Hiking is never
        compared.
    """
    references: list[DatedRun] = []
    checked_runs: list[DatedRun] = []
    for session in sessions:
        if not session.is_run or not session.distance_km:
            continue
        run = _dated(session, session.distance_km)
        is_checked = session.day >= since and session.activity_id is not None
        (checked_runs if is_checked else references).append(run)
    results = check_runs(references, checked_runs, rules.spike)
    return _SpikeCheck(
        spikes=[
            Spike(
                day=c.run.day,
                activity_id=c.run.label,
                distance_km=c.run.distance_km,
                previous_longest_km=c.previous_longest_km,
            )
            for c in results
            if c.is_spike and c.previous_longest_km is not None
        ],
        without_reference=[c.run.label for c in results if c.previous_longest_km is None],
    )


def load_summary(
    activities: Iterable[Activity],
    facts: Iterable[Fact],
    profile: HeartRateProfile | None,
    references: PerformanceReferences | None,
    rules: LoadRules,
    day: date,
) -> LoadSummary:
    """Summarise the load up to a day.

    Args:
        activities: Recorded activities.
        facts: Facts recorded from the athlete's messages, oldest first.
        profile: The athlete's heart rate parameters, None when unknown.
        references: The athlete's threshold power and maximal aerobic speed, None when
            unknown.
        rules: Coaching rules.
        day: Last day of the summary, included.

    Returns:
        Sessions of the long window, totals of both windows, spikes of the short one,
        and the reports that could not count.
    """
    every_fact = list(facts)
    matching = _match(list(activities), every_fact, profile, references, rules)
    every = [s for s in matching.loads if s.day <= day]
    long_start = day - timedelta(days=rules.windows.long_days - 1)
    short_start = day - timedelta(days=rules.windows.short_days - 1)
    long_sessions = [s for s in every if s.day >= long_start]
    short_sessions = [s for s in long_sessions if s.day >= short_start]
    check = _spikes(every, short_start, rules)
    undated = [
        f
        for f in every_fact
        if isinstance(f, SessionFact) and f.day is None and f.status is SessionStatus.REPORTED
    ]
    return LoadSummary(
        day=day,
        sessions=long_sessions,
        short=_totals(short_sessions, rules.windows.short_days, short_start),
        long=_totals(long_sessions, rules.windows.long_days, long_start),
        spikes=check.spikes,
        runs_without_reference=check.without_reference,
        unassigned_reports=[r for r in matching.unassigned if long_start <= r.day <= day],
        undated_reports=len(undated),
        heart_rate_profile_known=profile is not None,
    )
