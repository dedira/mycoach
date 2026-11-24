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
already_done is true when the athlete did it, false when they announce it. A session on \
a past day ("hier", "lundi dernier") is done, and so is a session the athlete rates \
with an RPE number or describes how it went. "ce soir, ça va être dur" is announced. \
A habit or a preference ("I prefer long runs on Saturday", "je nage le lundi") is not \
a session, nor is a session the athlete missed or cancelled ("j'ai raté la sortie \
d'hier"): leave them out.
- day: never compute a calendar date, and you do not know today's date. Give one form:
  - a day said relative to today, as an offset: today or aujourd'hui 0, yesterday or \
hier -1, avant-hier -2, tomorrow or demain 1, in two days or après-demain 2;
  - a weekday the athlete names (Saturday, samedi), with its direction: upcoming for a \
day still to come, past for one already gone;
  - a day number in the month ("le 19 novembre", "du 3", "on the 3rd"): that number, \
the month number or null when the month is not said, and the direction.
  A day said once applies to every session after it in the message, until another day \
is said.
- sport: when the message names the sport or its gear: "run", "jog", "course" or \
"footing" is running, "trail" is trail_running, "bike", "ride" or "vélo" is \
road_cycling, "MTB" or "VTT" is mountain_biking, "home trainer", "virtual ride" or \
"Zwift" is indoor_cycling, "swim", "pool", "natation" or "piscine" is swimming, "hike" \
or "rando" is hiking, "gym", "weights" or "muscu" is strength. A workout type alone, \
such as intervals, fractionné, tempo or long session, does not name a sport: null.
- label: the athlete's own short name for the session, such as "intervals", or null.
- duration_minutes: any duration the athlete gives, even approximate, in minutes: \
"about two hours" is 120, "45 min" is 45, "an hour and a half" is 90.
- intensity: only when the athlete says how hard it is or was: easy (very light, \
"easy", "cool", "facile", "tranquille"), moderate ("steady", "moderate", "modéré", \
"moyen"), high (sustained: "hard", "it'll be hard", "solid", "soutenu", "dur", \
"élevé") or maximal (very intense to all-out: "flat out", "all out", "max", "à bloc", \
"à fond"). A level word after RPE, such as "RPE moderate" or "RPE élevé", is an \
intensity. A workout type or a sport alone says nothing about intensity: null.
- effort: only a number the athlete rates from 1 to 10, such as "RPE 6".
- in_group: true when the athlete says friends, a club or a group, false when alone, \
else null.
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
    facts: list[Fact] = []
    for session in content.sessions:
        day = None if session.day is None else session.day.resolve(today)
        facts.append(
            SessionFact(
                message_id=message_id,
                status=_status(session.already_done, day, today),
                day=day,
                sport=session.sport,
                label=session.label,
                duration_minutes=session.duration_minutes,
                intensity=session.intensity,
                effort=session.effort,
                in_group=session.in_group,
            )
        )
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


def _status(already_done: bool, day: date | None, today: date) -> SessionStatus:
    """Tell whether a session is done or announced.

    The calendar decides when it can: a session before today is done, one after today is
    to come. Only for today, or a session without a day, do the athlete's words decide.

    Args:
        already_done: What the model read in the message.
        day: Day of the session, if said.
        today: The athlete's current date.

    Returns:
        Reported or announced.
    """
    is_past = day is not None and day < today
    is_future = day is not None and day > today
    if is_past or (already_done and not is_future):
        return SessionStatus.REPORTED
    return SessionStatus.ANNOUNCED
