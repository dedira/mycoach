"""Which imported activities the coach debriefs: those whose effort is still unknown.

Without the athlete's effort, a session adds an unknown systemic load. The coach asks
only about the sessions of the short load window, the one an unknown value hurts first.
An answer reaches an activity through the load matching, by day and sport family: an
activity that shares its day and family with another, or whose family mixes sports,
cannot be reached yet, so it is shown apart instead of being asked about forever. An
activity whose effort was estimated from its measures is not asked about either: it is
listed apart, so the athlete can still correct the estimate.

The coach asks for the efforts in a single question, with an example answer the
extraction understands: the athlete's word for the sport and a day that can only be past.
"""

from collections import Counter
from collections.abc import Sequence
from datetime import date
from types import MappingProxyType

from pydantic import BaseModel, ConfigDict

from mycoach.activities import SportFamily
from mycoach.days import WEEKDAY_ORDER, Weekday
from mycoach.facts import MAX_EFFORT, MIN_EFFORT, Sport
from mycoach.load import (
    ESTIMATED,
    FACT_SPORT_FAMILIES,
    EffortSource,
    LoadOrigin,
    LoadSummary,
    SessionLoad,
)

EFFORT_QUESTION = (
    f"How hard did each one feel, from {MIN_EFFORT} to {MAX_EFFORT}? Answer in one message"
)
"""The single question of the debrief, on the scale the coach records."""

EXAMPLE_EFFORT = (MIN_EFFORT + MAX_EFFORT) // 2
"""Effort shown in the example answer, the middle of the scale."""

ANSWER_WORDS = MappingProxyType(
    {
        SportFamily.RUNNING: "course",
        SportFamily.HIKING: "rando",
        SportFamily.CYCLING: "vélo",
        SportFamily.STRENGTH: "muscu",
        SportFamily.SWIMMING: "natation",
    }
)
"""Word the athlete can use for each sport family that an answer can reach, one the
extraction instructions map to a sport of that family."""

UNSETTLED_SOURCES = frozenset({EffortSource.UNKNOWN, *ESTIMATED})
"""Sources of an effort the athlete did not give: unknown, or estimated by the coach."""

TAPPED_SPORTS = MappingProxyType(
    {
        SportFamily.RUNNING: Sport.RUNNING,
        SportFamily.HIKING: Sport.HIKING,
        SportFamily.CYCLING: Sport.ROAD_CYCLING,
        SportFamily.STRENGTH: Sport.STRENGTH,
        SportFamily.SWIMMING: Sport.SWIMMING,
    }
)
"""Sport recorded for an effort tapped on an activity whose own sport key names none the
athlete can: one of its family, so the rating reaches it as an answer would."""

EXAMPLE_ANSWER = "RPE {effort} pour le {sport} {day}"
"""Shape of the example answer, in the athlete's language: the effort, the sport word,
then the day said so that it can only be past."""

TODAY_WORDS = "d'aujourd'hui"
"""Names today in the example answer."""

YESTERDAY_WORDS = "d'hier"
"""Names yesterday in the example answer."""

LAST_WEEKDAY_WORDS = "de {weekday} dernier"
"""Names an earlier day of the last week in the example answer, such as "de mardi dernier"."""

FRENCH_WEEKDAYS = MappingProxyType(
    {
        Weekday.MONDAY: "lundi",
        Weekday.TUESDAY: "mardi",
        Weekday.WEDNESDAY: "mercredi",
        Weekday.THURSDAY: "jeudi",
        Weekday.FRIDAY: "vendredi",
        Weekday.SATURDAY: "samedi",
        Weekday.SUNDAY: "dimanche",
    }
)
"""The athlete's word for each weekday, in the example answer."""


class EffortQuestion(BaseModel):
    """The single question asking the efforts of the activities to debrief.

    Attributes:
        question: The question, on the scale the coach records.
        example_answer: An answer the coach understands, for the newest activity.
    """

    model_config = ConfigDict(frozen=True)

    question: str
    example_answer: str


class Debrief(BaseModel):
    """Activities of the short window that wait for the athlete's effort.

    Attributes:
        to_ask: Activities an answer can reach, newest day first.
        estimated: Activities whose effort was estimated from heart rate, power or pace,
            which an answer or a tap can still correct, newest day first; they are not
            asked.
        cannot_reach: Activities without the athlete's effort that no answer or tap can
            reach yet, whether their effort is unknown or estimated, newest day first.
        ask: The question asking their efforts, with an example; `None` when there is
            no activity to ask about.
        answer_words: The athlete's word for the sport family of each activity to ask
            about, the one an answer uses to reach it.
    """

    model_config = ConfigDict(frozen=True)

    to_ask: list[SessionLoad]
    estimated: list[SessionLoad]
    cannot_reach: list[SessionLoad]
    ask: EffortQuestion | None
    answer_words: dict[SportFamily, str]


def pending_debriefs(summary: LoadSummary) -> Debrief:
    """Find the recorded activities of the short window that have no effort yet.

    Args:
        summary: The load up to today.

    Returns:
        The activities to ask about, those whose effort was estimated, those an answer
        cannot reach yet, and the question asking the efforts with an example answer for
        the newest one.
    """
    window = [s for s in summary.sessions if s.day >= summary.short.first_day]
    recorded = [s for s in window if s.origin is LoadOrigin.RECORDED]
    same_kind = Counter((s.day, s.sport_family) for s in recorded)
    unrated = sorted(
        (s for s in recorded if s.effort_source is EffortSource.UNKNOWN),
        key=lambda session: session.day,
        reverse=True,
    )
    to_ask = [s for s in unrated if _reachable(s, same_kind)]
    estimated = sorted(
        (s for s in recorded if s.effort_source in ESTIMATED and _reachable(s, same_kind)),
        key=lambda session: session.day,
        reverse=True,
    )
    has_activity_to_ask = bool(to_ask)
    ask = (
        EffortQuestion(
            question=EFFORT_QUESTION, example_answer=example_answer(to_ask[0], summary.day)
        )
        if has_activity_to_ask
        else None
    )
    return Debrief(
        to_ask=to_ask,
        estimated=estimated,
        cannot_reach=sorted(
            (
                s
                for s in recorded
                if s.effort_source in UNSETTLED_SOURCES and not _reachable(s, same_kind)
            ),
            key=lambda session: session.day,
            reverse=True,
        ),
        ask=ask,
        answer_words={
            SportFamily(str(s.sport_family)): answer_word(s) for s in [*to_ask, *estimated]
        },
    )


def example_answer(session: SessionLoad, today: date) -> str:
    """Write an answer the coach understands for one activity, its day clearly past.

    Args:
        session: An activity an answer can reach, of the last week.
        today: The athlete's current date.

    Returns:
        The example, such as "RPE 5 pour le vélo d'hier".
    """
    days_ago = (today - session.day).days
    if days_ago == 0:
        day = TODAY_WORDS
    elif days_ago == 1:
        day = YESTERDAY_WORDS
    else:
        day = LAST_WEEKDAY_WORDS.format(
            weekday=FRENCH_WEEKDAYS[WEEKDAY_ORDER[session.day.weekday()]]
        )
    return EXAMPLE_ANSWER.format(sport=answer_word(session), day=day, effort=EXAMPLE_EFFORT)


def answer_word(session: SessionLoad) -> str:
    """Find the athlete's word for the sport of an activity an answer can reach.

    Args:
        session: An activity of a family other than the mixed one.

    Returns:
        The word, such as "vélo".
    """
    return ANSWER_WORDS[SportFamily(str(session.sport_family))]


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


def rateable_activities(sessions: Sequence[SessionLoad]) -> list[SessionLoad]:
    """Find the recorded activities a rating can reach, whatever their effort source.

    A rating reaches an activity by its day and sport family, so the athlete can rate,
    or rate again, any activity alone of its family that day, in a family of one kind.

    Args:
        sessions: The loads of every session.

    Returns:
        The activities a rating can reach, in the order given.
    """
    recorded = [s for s in sessions if s.origin is LoadOrigin.RECORDED]
    same_kind = Counter((s.day, s.sport_family) for s in recorded)
    return [s for s in recorded if _reachable(s, same_kind)]


def tapped_sport(session: SessionLoad) -> Sport:
    """Name the sport of an effort tapped on an activity, so it reaches that activity.

    Args:
        session: The activity, one a rating can reach.

    Returns:
        The activity's own sport when the athlete can name it, otherwise the sport
        recorded for its family.
    """
    names_sport = session.sport is not None and session.sport in Sport
    own = Sport(session.sport) if names_sport and session.sport is not None else None
    is_own_of_family = own is not None and FACT_SPORT_FAMILIES[own] is session.sport_family
    if own is not None and is_own_of_family:
        return own
    return TAPPED_SPORTS[SportFamily(str(session.sport_family))]
