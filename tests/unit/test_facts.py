"""Unit tests for the facts recorded from the athlete."""

from datetime import date

from mycoach.days import Slot
from mycoach.facts import SessionFact, SessionStatus, SkippedSessionFact, Sport, standing_skips


def test_a_skip_is_taken_back_by_the_same_session_announced_after_it() -> None:
    """Skipped this morning, announced for tonight after all: the skip no longer stands."""
    day = date(2030, 1, 16)
    skip = SkippedSessionFact(message_id="tap", day=day, sport=Sport.RUNNING, slot=Slot.MORNING)
    other = SkippedSessionFact(message_id="tap2", day=day, sport=Sport.SWIMMING, slot=Slot.EVENING)
    run = SessionFact(
        message_id="m",
        status=SessionStatus.ANNOUNCED,
        day=day,
        sport=Sport.RUNNING,
        label=None,
        duration_minutes=None,
        intensity=None,
        effort=None,
        in_group=None,
    )

    assert standing_skips([skip, other, run]) == [other]
    assert standing_skips([run, skip]) == [skip]


def test_a_session_reported_done_does_not_take_a_skip_back() -> None:
    """Another run reported that day may be the evening one: the skip still stands."""
    day = date(2030, 1, 16)
    skip = SkippedSessionFact(message_id="tap", day=day, sport=Sport.RUNNING, slot=Slot.MORNING)
    done = SessionFact(
        message_id="m",
        status=SessionStatus.REPORTED,
        day=day,
        sport=Sport.RUNNING,
        label=None,
        duration_minutes=None,
        intensity=None,
        effort=3,
        in_group=None,
    )

    assert standing_skips([skip, done]) == [skip]
