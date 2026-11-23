"""Turn one message of the athlete into recorded facts, through the extraction model.

The model states what the message says, in a fixed structure. Code then computes the
dates and builds the facts. The model never changes the plan and never gives advice.
"""

from datetime import date

from pydantic import BaseModel, Field, PositiveInt

from mycoach.days import DayReference
from mycoach.facts import (
    MAX_EFFORT,
    MIN_EFFORT,
    AthleteMessage,
    CheckInFact,
    Fact,
    Intensity,
    SessionFact,
    SessionStatus,
    SleepQuality,
    Sport,
    UnavailabilityFact,
)
from mycoach.language_model import ChatMessage, MessageRole, ModelRole, TokenUsage
from mycoach.model_gateway import ModelGateway

EXTRACTION_INSTRUCTIONS = """\
You read one message from an endurance athlete to their coach. The message is often in \
French. Return what it states as JSON that follows the given schema.

The most important rule: record only what the words of the message state. When the \
message does not state a detail, use null. A plausible guess is still a guess: null.

- sessions: every training session the message mentions, done or to come. \
already_done is true when the athlete did it, false when they announce it. A habit or \
a preference ("I prefer long runs on Saturday", "I usually swim on Mondays") is not a \
session: leave it out.
- day: never compute a calendar date. Use days_from_today for today (0), yesterday \
(-1), tomorrow (1) or in two days (2), with weekday and direction null. For a named \
weekday, set weekday and direction (upcoming for a day still to come, past for one \
already gone), with days_from_today null.
- sport: when the message names the sport or its gear: "run" or "jog" is running, \
"trail" is trail_running, "bike" or "ride" is road_cycling, "MTB" is mountain_biking, \
"swim" or "pool" is swimming. A workout type alone, such as intervals, tempo or long \
session, does not name a sport: null.
- label: the athlete's own short name for the session, such as "intervals", or null.
- duration_minutes: any duration the athlete gives, even approximate, in minutes: \
"about two hours" is 120, "45 min" is 45, "an hour and a half" is 90.
- intensity: easy, moderate or high, only when the athlete says how hard it is or will \
be ("easy", "it'll be hard", "flat out"). A workout type or a sport alone says nothing \
about intensity: null.
- effort: only a perceived exertion the athlete rates from 1 to 10, such as "RPE 6".
- in_group: true when with friends, a club or a group, false when alone, else null.
- check_in: how the athlete feels now (sleep, heavy legs), or null when not mentioned.
- unavailable_days: days the athlete says they cannot train.
- A message with nothing to record gives an empty sessions list, a null check_in and an \
empty unavailable_days list.
"""
"""System message of the extraction task. It names no athlete and carries no date."""


class MentionedSession(BaseModel):
    """A session as the message mentions it."""

    already_done: bool = Field(description="True when done, false when announced.")
    day: DayReference | None = Field(description="Day of the session, null when not said.")
    sport: Sport | None = Field(
        description=(
            "Sport, only when the message names it or its gear. Null for a workout type "
            "alone, such as intervals or tempo."
        )
    )
    label: str | None = Field(description="The athlete's own short name for the session.")
    duration_minutes: PositiveInt | None = Field(description="Duration said by the athlete.")
    intensity: Intensity | None = Field(description="Intensity said by the athlete.")
    effort: int | None = Field(
        ge=MIN_EFFORT, le=MAX_EFFORT, description="Perceived exertion rated by the athlete."
    )
    in_group: bool | None = Field(description="With friends, a club or a group.")


class MentionedCheckIn(BaseModel):
    """How the athlete says they feel."""

    sleep_quality: SleepQuality | None = Field(description="How the athlete slept.")
    heavy_legs: bool | None = Field(description="True when the athlete reports heavy legs.")


class MessageContent(BaseModel):
    """Everything a message states that the coach records."""

    sessions: list[MentionedSession]
    check_in: MentionedCheckIn | None
    unavailable_days: list[DayReference]


class Understanding(BaseModel):
    """The facts recorded from one message, and the tokens it cost.

    Attributes:
        facts: Facts to record, possibly none.
        usages: Tokens of each model call made, already logged by the gateway.
    """

    facts: list[Fact]
    usages: tuple[TokenUsage, ...]


def understand(message: AthleteMessage, today: date, gateway: ModelGateway) -> Understanding:
    """Ask the extraction model what a message states, then build the facts.

    Args:
        message: The athlete's message.
        today: The athlete's current date, from which days are resolved.
        gateway: The only way to call a model.

    Returns:
        The facts and the tokens spent.

    Raises:
        LanguageModelAnswerError: The model never matched the expected structure.
        LanguageModelError: The model call failed.
        ContradictoryDayError: The model gave a day two ways that disagree.
        PersonalDataLeakError: The message still carries an identifier after redaction.
    """
    reply = gateway.complete_structured(
        ModelRole.EXTRACTION,
        [
            ChatMessage(role=MessageRole.SYSTEM, content=EXTRACTION_INSTRUCTIONS),
            ChatMessage(role=MessageRole.USER, content=message.text),
        ],
        MessageContent,
    )
    return Understanding(facts=_facts(reply.value, message.message_id, today), usages=reply.usages)


def _facts(content: MessageContent, message_id: str, today: date) -> list[Fact]:
    """Build the facts of a message from what the model said it states.

    Args:
        content: Validated answer of the model.
        message_id: Message the facts come from.
        today: The athlete's current date.

    Returns:
        Sessions first, then the check-in, then the unavailable days. A check-in that
        states nothing is not recorded.
    """
    facts: list[Fact] = [
        SessionFact(
            message_id=message_id,
            status=SessionStatus.REPORTED if session.already_done else SessionStatus.ANNOUNCED,
            day=None if session.day is None else session.day.resolve(today),
            sport=session.sport,
            label=session.label,
            duration_minutes=session.duration_minutes,
            intensity=session.intensity,
            effort=session.effort,
            in_group=session.in_group,
        )
        for session in content.sessions
    ]
    check_in = content.check_in
    states_something = check_in is not None and any(
        value is not None for value in check_in.model_dump().values()
    )
    if check_in is not None and states_something:
        facts.append(
            CheckInFact(
                message_id=message_id,
                day=today,
                sleep_quality=check_in.sleep_quality,
                heavy_legs=check_in.heavy_legs,
            )
        )
    facts.extend(
        UnavailabilityFact(message_id=message_id, day=day.resolve(today))
        for day in content.unavailable_days
    )
    return facts
