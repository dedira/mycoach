"""What comes before a planned week, for guardrail windows that reach back.

Sessions done up to today count with their effort; for a week after the current one,
the sessions still planned this week count too. A session planned today counts unless a
session of the same sport family is already recorded today, so it is never counted twice.
"""

import datetime as dt
from collections.abc import Sequence

from mycoach.activities import METRES_PER_KILOMETRE, Activity, SportFamily
from mycoach.facts import Sport
from mycoach.guardrail_report import History
from mycoach.guardrails import commitment_is_hard, session_is_hard
from mycoach.load import FACT_SPORT_FAMILIES, SessionLoad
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
    unavailable_days: Sequence[dt.date],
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
        unavailable_days: Days the athlete said they cannot train.

    Returns:
        Hard days and unrated sessions before the week, the runs that may serve as
        reference, recorded up to today or planned after it, the day the recorded
        history starts, and the unavailable days.
    """
    hard_from = week_start - dt.timedelta(days=rules.hard_cap.window_days - 1)
    runs_from = week_start - max(
        dt.timedelta(days=spike.lookback_days),
        dt.timedelta(weeks=rules.weekly_volume.baseline_weeks),
    )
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
        done_today = {s.sport_family for s in done if s.day == today}

        def still_planned(day: dt.date, sport: Sport) -> bool:
            """Tell whether a planned item is still to come and not already recorded.

            Args:
                day: Its day.
                sport: Its sport.

            Returns:
                True after today, or today when no session of its family is recorded.
            """
            is_covered = day == today and FACT_SPORT_FAMILIES[sport] in done_today
            return today <= day < week_start and not is_covered

        hard_days.extend(
            c.day
            for c in this_week.commitments
            if still_planned(c.day, c.sport) and commitment_is_hard(c, rules)
        )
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
    first_days = [a.start_local.date() for a in activities if a.start_local.date() <= today]
    return History(
        hard_days=hard_days,
        unrated_sessions=unrated,
        runs=runs,
        data_since=min(first_days) if first_days else None,
        unavailable_days=list(unavailable_days),
    )
