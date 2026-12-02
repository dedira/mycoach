"""What comes before the days a plan decides, for guardrail windows that reach back.

Sessions done up to today count with their effort; for a week after the current one,
the sessions still planned this week count too. A session planned today counts unless a
session of the same sport family is already recorded today, so it is never counted twice.
When the current week is planned again, its days already past count with what was done
on them, never with what was planned.
"""

import datetime as dt
from collections.abc import Sequence

from mycoach.activities import METRES_PER_KILOMETRE, Activity, SportFamily
from mycoach.facts import Sport
from mycoach.guardrail_report import History, WeekSoFar
from mycoach.guardrails import commitment_is_hard, session_is_hard
from mycoach.load import FACT_SPORT_FAMILIES, SessionLoad
from mycoach.planning_rules import PlanningRules, at_least
from mycoach.rules import RpeCategoryAnchors, RunningSessionSpike
from mycoach.run_spikes import DatedRun
from mycoach.week_plan import PlannedCommitment, PlannedSession, WeekPlan, week_days


def first_day_to_plan(week_start: dt.date, today: dt.date, done: Sequence[SessionLoad]) -> dt.date:
    """Find the first day of a week a new plan may decide.

    Args:
        week_start: Monday of the week.
        today: The athlete's current date.
        done: Sessions recorded or reported.

    Returns:
        The Monday for a week not started; otherwise today, or tomorrow once a session
        is done today, so a day already trained is never planned again.
    """
    if week_start > today:
        return week_start
    is_trained_today = any(s.day == today for s in done)
    return today + dt.timedelta(days=1) if is_trained_today else today


def history_before(
    week_start: dt.date,
    plans_from: dt.date,
    today: dt.date,
    done: Sequence[SessionLoad],
    activities: Sequence[Activity],
    this_week: WeekPlan | None,
    rules: PlanningRules,
    anchors: RpeCategoryAnchors,
    spike: RunningSessionSpike,
    unavailable_days: Sequence[dt.date],
    declared_today: Sequence[PlannedCommitment] = (),
) -> History:
    """Gather the hard sessions and runs that the windows of a planned week reach.

    Args:
        week_start: Monday of the planned week.
        plans_from: First day the plan decides: the Monday, or a later day of the
            current week when its days before are past.
        today: The athlete's current date.
        done: Sessions recorded or reported, with their efforts.
        activities: Recorded activities, for the runs of the spike look-back.
        this_week: The plan of the current week, for its days still to come.
        rules: The planning rules.
        anchors: The effort bands, to read a recorded effort.
        spike: The run spike rule, for its look-back window.
        unavailable_days: Days the athlete said they cannot train.
        declared_today: The athlete's commitments of today, as declared, which count
            when the current week has no plan to read them from.

    Returns:
        Hard days and unrated sessions before the week, the runs that may serve as
        reference, recorded up to today or planned after it, the day the recorded
        history starts, the unavailable days, and what was done in the week before the
        first day planned.
    """
    hard_from = week_start - dt.timedelta(days=rules.hard_cap.window_days - 1)
    runs_from = week_start - max(
        dt.timedelta(days=spike.lookback_days),
        dt.timedelta(weeks=rules.weekly_volume.baseline_weeks),
    )
    week_end = week_days(week_start)[-1]
    recent = [s for s in done if hard_from <= s.day < plans_from and s.day <= today]
    hard_days: list[dt.date] = []
    unrated = 0
    for session in recent:
        if session.effort is None:
            unrated += 1
            continue
        band = anchors.band_of(session.effort)
        if band is not None and at_least(band, rules.hard_cap.hard_from_band):
            hard_days.append(session.day)
    runs = [
        DatedRun(
            day=a.start_local.date(),
            distance_km=a.distance_m / METRES_PER_KILOMETRE,
            label=a.source_id,
        )
        for a in activities
        if a.sport_family is SportFamily.RUNNING
        and a.distance_m
        and runs_from <= a.start_local.date() <= min(today, week_end)
    ]
    done_today = {s.sport_family for s in done if s.day == today}

    def still_planned(day: dt.date, sport: Sport) -> bool:
        """Tell whether a planned item is still to come and not already recorded.

        Args:
            day: Its day.
            sport: Its sport.

        Returns:
            True from today to the day before the first day planned, today only when no
            session of its family is recorded.
        """
        is_covered = day == today and FACT_SPORT_FAMILIES[sport] in done_today
        return today <= day < plans_from and not is_covered

    still_today: list[PlannedSession] = []
    is_this_week_read = this_week is not None and this_week.week_start <= week_start
    commitments = list(declared_today) if this_week is None else this_week.commitments
    is_commitments_read = this_week is None or is_this_week_read
    commitments_still = (
        [c for c in commitments if still_planned(c.day, c.sport)] if is_commitments_read else []
    )
    hard_days.extend(c.day for c in commitments_still if commitment_is_hard(c, rules))
    if this_week is not None and is_this_week_read:
        hard_days.extend(
            s.day
            for s in this_week.sessions
            if still_planned(s.day, s.sport) and session_is_hard(s, rules)
        )
        runs.extend(
            DatedRun(day=s.day, distance_km=s.distance_km, label=s.title)
            for s in this_week.sessions
            if still_planned(s.day, s.sport)
            and FACT_SPORT_FAMILIES[s.sport] is SportFamily.RUNNING
            and s.distance_km
        )
        still_today = [
            s for s in this_week.sessions if s.day >= week_start and still_planned(s.day, s.sport)
        ]
    first_days = [a.start_local.date() for a in activities if a.start_local.date() <= today]
    return History(
        hard_days=hard_days,
        unrated_sessions=unrated,
        runs=runs,
        data_since=min(first_days) if first_days else None,
        unavailable_days=list(unavailable_days),
        week_so_far=_week_so_far(week_start, plans_from, done, still_today, commitments_still),
    )


def _week_so_far(
    week_start: dt.date,
    plans_from: dt.date,
    done: Sequence[SessionLoad],
    still_today: Sequence[PlannedSession],
    commitments_today: Sequence[PlannedCommitment],
) -> WeekSoFar | None:
    """Sum what was done in the week before its first day planned, and what is left today.

    Args:
        week_start: Monday of the week.
        plans_from: First day planned.
        done: Sessions recorded or reported.
        still_today: Sessions of the current version planned today and not yet recorded,
            once a session is done today; they stay in the week and count.
        commitments_today: Commitments still to come today, once a session is done
            today.

    Returns:
        The days with a session, the running distance, the runs without a distance and
        the strength sessions, or None when the whole week is planned.
    """
    if plans_from <= week_start:
        return None
    past = [s for s in done if week_start <= s.day < plans_from]
    past_runs = [s for s in past if s.is_run]
    planned_runs = [s for s in still_today if FACT_SPORT_FAMILIES[s.sport] is SportFamily.RUNNING]
    planned_km = sum(s.distance_km for s in planned_runs if s.distance_km is not None)
    return WeekSoFar(
        plans_from=plans_from,
        active_days=sorted({s.day for s in past} | {s.day for s in still_today}),
        running_km=sum(s.distance_km for s in past_runs if s.distance_km is not None) + planned_km,
        running_km_planned_today=planned_km,
        runs_without_distance=sum(1 for s in past_runs if s.distance_km is None),
        running_commitments_today=[
            c.name
            for c in commitments_today
            if c.day < plans_from and FACT_SPORT_FAMILIES[c.sport] is SportFamily.RUNNING
        ],
        strength_sessions=sum(1 for s in past if s.sport_family is SportFamily.STRENGTH)
        + sum(1 for s in still_today if s.sport is Sport.STRENGTH),
    )
