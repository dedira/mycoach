"""Unit tests for choosing the activities the coach debriefs."""

from datetime import timedelta

from mycoach.activities import SportFamily
from mycoach.debrief import (
    EFFORT_QUESTION,
    YESTERDAY_WORDS,
    example_answer,
    pending_debriefs,
    rateable_activities,
)
from mycoach.facts import Fact
from mycoach.load import load_summary, session_loads
from tests.unit.test_load import PROFILE, RATED_EFFORT, RULES, TODAY, _activity, _fact

SHORT_DAYS = RULES.windows.short_days
"""Days of the short load window, the debrief's horizon."""


def test_unrated_recorded_activities_of_the_short_window_newest_first() -> None:
    """Only recorded activities without effort, inside the window, newest first."""
    first_day = TODAY - timedelta(days=SHORT_DAYS - 1)
    activities = [
        _activity(first_day - timedelta(days=1), identifier="before-window"),
        _activity(first_day, identifier="first-day"),
        _activity(TODAY - timedelta(days=1), identifier="rated"),
        _activity(TODAY, identifier="today"),
    ]
    facts: list[Fact] = [
        _fact(TODAY - timedelta(days=1), effort=RATED_EFFORT),
        _fact(TODAY - timedelta(days=2), effort=RATED_EFFORT, minutes=30),
    ]

    summary = load_summary(activities, facts, None, None, RULES, TODAY)

    assert [session.activity_id for session in pending_debriefs(summary).to_ask] == [
        "today",
        "first-day",
    ]


def test_nothing_pending_without_activity() -> None:
    """Sessions reported without an activity are never debriefed."""
    facts: list[Fact] = [_fact(TODAY, minutes=30)]

    debrief = pending_debriefs(load_summary([], facts, None, None, RULES, TODAY))

    assert (debrief.to_ask, debrief.cannot_reach) == ([], [])


def test_activities_no_answer_can_reach_are_set_apart() -> None:
    """Two runs of one day, or a mixed sport, cannot take an answer: listed apart."""
    activities = [
        _activity(TODAY, identifier="morning-run"),
        _activity(TODAY, identifier="evening-run"),
        _activity(TODAY, family=SportFamily.OTHER, identifier="yoga"),
        _activity(TODAY, family=SportFamily.SWIMMING, identifier="swim"),
    ]

    debrief = pending_debriefs(load_summary(activities, [], None, None, RULES, TODAY))

    assert [s.activity_id for s in debrief.to_ask] == ["swim"]
    assert sorted(str(s.activity_id) for s in debrief.cannot_reach) == [
        "evening-run",
        "morning-run",
        "yoga",
    ]


def test_the_debrief_asks_one_question_with_an_example_for_the_newest() -> None:
    """The question and the example come with the debrief, so every client shows the same."""
    activities = [
        _activity(TODAY - timedelta(days=2), identifier="older"),
        _activity(TODAY - timedelta(days=1), identifier="newest"),
    ]

    debrief = pending_debriefs(load_summary(activities, [], None, None, RULES, TODAY))

    assert debrief.ask is not None
    assert debrief.ask.question == EFFORT_QUESTION
    assert debrief.ask.example_answer == example_answer(debrief.to_ask[0], TODAY)
    assert debrief.ask.example_answer.endswith(YESTERDAY_WORDS)
    assert debrief.answer_words == {SportFamily.RUNNING: "course"}


def test_nothing_to_ask_gives_no_question_and_no_example() -> None:
    """With no activity to ask about, the debrief asks nothing."""
    debrief = pending_debriefs(load_summary([], [], None, None, RULES, TODAY))

    assert debrief.ask is None
    assert debrief.answer_words == {}


def test_activities_with_an_estimated_effort_are_listed_apart_not_asked() -> None:
    """An effort estimated from heart rate needs no question, but stays correctable."""
    activities = [
        _activity(TODAY, identifier="with-heart-rate"),
        _activity(TODAY - timedelta(days=1), average_hr=None, identifier="without"),
    ]

    debrief = pending_debriefs(load_summary(activities, [], PROFILE, None, RULES, TODAY))

    assert [session.activity_id for session in debrief.to_ask] == ["without"]
    assert [session.activity_id for session in debrief.estimated] == ["with-heart-rate"]
    assert set(debrief.answer_words) == {SportFamily.RUNNING}


def test_an_estimated_activity_no_tap_can_reach_is_listed_as_unreachable() -> None:
    """Two runs on one day: their estimates count, and the debrief says they cannot be reached."""
    activities = [
        _activity(TODAY, identifier="morning"),
        _activity(TODAY, identifier="evening"),
    ]

    debrief = pending_debriefs(load_summary(activities, [], PROFILE, None, RULES, TODAY))

    assert debrief.estimated == []
    assert {session.activity_id for session in debrief.cannot_reach} == {"morning", "evening"}


def test_any_recorded_activity_alone_of_its_kind_can_be_rated_even_rated_or_old() -> None:
    """A rating reaches an activity rated before or far back, never an ambiguous one."""
    long_ago = TODAY - timedelta(days=SHORT_DAYS * 10)
    activities = [
        _activity(long_ago, identifier="old-run"),
        _activity(TODAY - timedelta(days=1), identifier="rated-run"),
        _activity(TODAY, identifier="morning-run"),
        _activity(TODAY, identifier="evening-run"),
        _activity(TODAY, family=SportFamily.OTHER, identifier="yoga"),
    ]
    facts: list[Fact] = [_fact(TODAY - timedelta(days=1), effort=RATED_EFFORT)]

    sessions = session_loads(activities, facts, None, None, RULES)

    assert [s.activity_id for s in rateable_activities(sessions)] == ["old-run", "rated-run"]
