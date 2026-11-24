"""Which imported activities the coach debriefs: those whose effort is still unknown.

Without the athlete's effort, a session adds an unknown systemic load. The coach asks
only about the sessions of the short load window, the one an unknown value hurts first.
An answer reaches an activity through the load matching, by day and sport family: an
activity that shares its day and family with another, or whose family mixes sports,
cannot be reached yet, so it is shown apart instead of being asked about forever.
"""

from collections import Counter
from datetime import date

from pydantic import BaseModel, ConfigDict

from mycoach.activities import SportFamily
from mycoach.load import EffortSource, LoadOrigin, LoadSummary, SessionLoad


class Debrief(BaseModel):
    """Activities of the short window that wait for the athlete's effort.

    Attributes:
        to_ask: Activities an answer can reach, newest day first.
        cannot_reach: Activities no answer can reach yet, newest day first.
    """

    model_config = ConfigDict(frozen=True)

    to_ask: list[SessionLoad]
    cannot_reach: list[SessionLoad]


def pending_debriefs(summary: LoadSummary) -> Debrief:
    """Find the recorded activities of the short window that have no effort yet.

    Args:
        summary: The load up to today.

    Returns:
        The activities to ask about, and those an answer cannot reach yet.
    """
    window = [s for s in summary.sessions if s.day >= summary.short.first_day]
    recorded = [s for s in window if s.origin is LoadOrigin.RECORDED]
    same_kind = Counter((s.day, s.sport_family) for s in recorded)
    unrated = sorted(
        (s for s in recorded if s.effort_source is EffortSource.UNKNOWN),
        key=lambda session: session.day,
        reverse=True,
    )
    return Debrief(
        to_ask=[s for s in unrated if _reachable(s, same_kind)],
        cannot_reach=[s for s in unrated if not _reachable(s, same_kind)],
    )


def _reachable(session: SessionLoad, same_kind: Counter[tuple[date, SportFamily | None]]) -> bool:
    """Tell whether an answer naming the day and the sport can reach an activity.

    Args:
        session: A recorded activity.
        same_kind: Recorded activities of the window, counted by day and family.

    Returns:
        True when it is the only one of its family that day, in a family of one kind.
    """
    is_mixed = session.sport_family in (SportFamily.OTHER, None)
    is_alone = same_kind[(session.day, session.sport_family)] == 1
    return is_alone and not is_mixed
