"""Which imported activities the coach debriefs: those whose effort is still unknown.

Without the athlete's effort, a session adds an unknown systemic load. The coach asks
only about the sessions of the short load window, the one an unknown value hurts first.
"""

from datetime import timedelta

from mycoach.load import EffortSource, LoadOrigin, LoadSummary, SessionLoad


def pending_debriefs(summary: LoadSummary) -> list[SessionLoad]:
    """List the recorded activities of the short window that have no effort yet.

    Args:
        summary: The load up to today.

    Returns:
        The activities to ask about, newest first.
    """
    first_day = summary.day - timedelta(days=summary.short.days - 1)
    pending = [
        session
        for session in summary.sessions
        if session.origin is LoadOrigin.RECORDED
        and session.effort_source is EffortSource.UNKNOWN
        and session.day >= first_day
    ]
    return sorted(pending, key=lambda session: session.day, reverse=True)
