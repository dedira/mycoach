"""Which session each report describes: a recorded activity, a session of its own, or none.

Reports are grouped by day and sport family, per sport in the mixed family, per session
added from the activities table. Each group is then tied to the one session it
describes, when there is one.
"""

import uuid
from collections.abc import Iterable, Sequence
from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from mycoach.activities import Activity, SportFamily
from mycoach.facts import Fact, SessionFact, SessionStatus, Sport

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


class Report(BaseModel):
    """A reported session and its position in the journal."""

    order: int
    fact: SessionFact


class ReportGroup(BaseModel):
    """Reports of one session: one day and one sport family, in the order they were made.

    In the mixed `OTHER` family each sport is its own group, so water-polo and another
    sport of the same day stay two sessions. The reports of a session added from the
    activities table are a group of their own, whatever else was reported that day.
    """

    day: date
    family: SportFamily | None
    sport: Sport | None
    session_id: uuid.UUID | None
    reports: list[Report]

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


def fact_family(fact: SessionFact) -> SportFamily | None:
    """Find the sport family of a reported session.

    Args:
        fact: The session.

    Returns:
        Its family, None when the athlete named no sport.
    """
    return None if fact.sport is None else FACT_SPORT_FAMILIES[fact.sport]


def report_groups(facts: Iterable[Fact]) -> list[ReportGroup]:
    """Group the dated session reports by session, keeping their order.

    Args:
        facts: Facts recorded from the athlete's messages, oldest first.

    Returns:
        One group per day and family, per sport within the mixed family, per session
        added from the activities table; reports without sport form their own group per
        day.
    """
    groups: dict[tuple[date, SportFamily | None, Sport | None, uuid.UUID | None], ReportGroup] = {}
    for order, fact in enumerate(facts):
        if isinstance(fact, SessionFact) and fact.day is not None:
            family = fact_family(fact)
            sport = fact.sport if family is SportFamily.OTHER else None
            group = groups.setdefault(
                (fact.day, family, sport, fact.session_id),
                ReportGroup(
                    day=fact.day,
                    family=family,
                    sport=sport,
                    session_id=fact.session_id,
                    reports=[],
                ),
            )
            group.reports.append(Report(order=order, fact=fact))
    return list(groups.values())


def _unassigned(group: ReportGroup, candidates: int, reason: UnassignedReason) -> UnassignedReport:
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


class Assignment(BaseModel):
    """Where each group of reports goes."""

    reports_of: dict[str, list[Report]]
    reported: list[ReportGroup]
    unassigned: list[UnassignedReport]


def assign(groups: Sequence[ReportGroup], by_day: dict[date, list[Activity]]) -> Assignment:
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
    assignment = Assignment(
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


def activities_by_day(activities: Iterable[Activity]) -> dict[date, list[Activity]]:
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
    by_day = activities_by_day(activities)
    assignment = assign(report_groups(facts), by_day)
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
    assignment = assign(report_groups(facts), activities_by_day(activities))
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
