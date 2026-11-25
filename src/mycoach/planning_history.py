"""What comes before a planned week, for guardrail windows that reach back.

Sessions done up to today count with their effort; for a week after the current one,
the sessions still planned this week count too. A session planned today counts only
when nothing is recorded today yet, so a day is never counted twice.
"""

import datetime as dt
from collections.abc import Sequence

from mycoach.activities import Activity, SportFamily
from mycoach.guardrails import History, commitment_is_hard, session_is_hard
from mycoach.load import FACT_SPORT_FAMILIES, METRES_PER_KILOMETRE, SessionLoad
from mycoach.planning_rules import PlanningRules, at_least
from mycoach.rules import RpeCategoryAnchors, RunningSessionSpike
from mycoach.run_spikes import DatedRun
from mycoach.week_plan import WeekPlan, week_days


def history_before(
    week_start: dt.date,
    today: dt.date,
    done: Sequence[SessionLoad],
    activities: Sequence[Activity],
    this_week: WeekPlan | None,
    rules: PlanningRules,
    anchors: RpeCategoryAnchors,
    spike: RunningSessionSpike,
) -> History:
    """Gather the hard sessions and runs that the windows of a planned week reach.

    Args:
        week_start: Monday of the planned week.
        today: The athlete's current date.
        done: Sessions recorded or reported, with their efforts.
        activities: Recorded activities, for the runs of the spike look-back.
        this_week: The plan of the current week, for its days still to come.
        rules: The planning rules.
        anchors: The effort bands, to read a recorded effort.
        spike: The run spike rule, for its look-back window.

    Returns:
        Hard days and unrated sessions before the week, and the runs that may serve as
        reference, recorded up to today or planned after it.
    """
    hard_from = week_start - dt.timedelta(days=rules.hard_cap.window_days - 1)
    runs_from = week_start - dt.timedelta(days=spike.lookback_days)
    week_end = week_days(week_start)[-1]
    recent = [s for s in done if hard_from <= s.day < week_start and s.day <= today]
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
    if this_week is not None and this_week.week_start < week_start:
        recorded_today = any(s.day == today for s in done)
        first = today + dt.timedelta(days=1) if recorded_today else today
        hard_days.extend(
            c.day
            for c in this_week.commitments
            if first <= c.day < week_start and commitment_is_hard(c, rules)
        )
        hard_days.extend(
            s.day
            for s in this_week.sessions
            if first <= s.day < week_start and session_is_hard(s, rules)
        )
        runs.extend(
            DatedRun(day=s.day, distance_km=s.distance_km, label=s.title)
            for s in this_week.sessions
            if first <= s.day < week_start
            and FACT_SPORT_FAMILIES[s.sport] is SportFamily.RUNNING
            and s.distance_km
        )
    return History(hard_days=hard_days, unrated_sessions=unrated, runs=runs)
