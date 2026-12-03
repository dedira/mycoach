"""Turn one message of the athlete into recorded facts, through the extraction model.

The model states what the message says, in a fixed structure. Code then computes the
dates and builds the facts. The model never changes the plan and never gives advice.
"""

from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator

from mycoach.clock import ClockTime
from mycoach.constraints import CommitmentKind
from mycoach.days import (
    DayOfMonth,
    DayReference,
    Direction,
    NamedWeekday,
    OffsetDay,
    Weekday,
)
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
    WaterPoloKind,
)
from mycoach.language_model import ChatMessage, MessageRole, ModelRole, TokenUsage
from mycoach.memory import (
    AvailabilityUpdate,
    DatedCommitmentUpdate,
    MemoryUpdate,
    PreferenceUpdate,
    WeeklyCommitmentUpdate,
)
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
a session but memory, below; a session the athlete missed or cancelled ("j'ai raté la \
sortie d'hier") is not a session either: leave it out.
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
- water_polo_kind: for a water-polo session only, and only from the athlete's words: \
practice when they say a practice or training ("practice", "training", \
"entraînement"), match when they say a match or game ("match", "game"). Never guess \
it: "water-polo 30 min" names neither, so null. Null for any other sport.
- duration_minutes: any duration the athlete gives, even approximate, in minutes: \
"about two hours" is 120, "45 min" is 45, "an hour and a half" is 90.
- intensity: only when the athlete says how hard it is or was: easy (very light, \
"easy", "cool", "facile", "tranquille"), moderate ("steady", "moderate", "modéré", \
"moyen"), high (sustained: "hard", "it'll be hard", "solid", "soutenu", "dur", \
"élevé") or maximal (very intense to all-out: "flat out", "all out", "max", "à bloc", \
"à fond"). A level word after RPE, such as "RPE moderate" or "RPE élevé", is an \
intensity. A workout type or a sport alone says nothing about intensity: null.
- effort: only a number the athlete rates from 1 to 10, such as "RPE 6". A number is \
an effort, never an intensity: leave intensity null unless a level word is said.
- in_group: true when the athlete says friends, a club or a group, false when alone, \
else null.
- check_in: how the athlete feels now: sleep, and heavy_legs only when the athlete says \
their legs are heavy or tired (pain is not heavy legs), else null.
- unavailable_days: days the athlete says they cannot train, this time only.
- memory: what the athlete states about their routine from now on, not about one week:
  - preference: the days they prefer for the long run or for rest; the other list null;
  - weekly_commitment: a session fixed every week, such as a team practice, with its \
sport, weekdays, and start, duration_minutes and intensity when said, else null;
  - dated_commitment: a match or event on one day, with its day as above;
  - availability: the time they usually have on one weekday, in minutes, and its \
slots (morning, midday, afternoon, evening).
  "cette semaine je ne peux pas mercredi" is an unavailable day, not memory.
- A message with nothing to record gives an empty sessions list, a null check_in, an \
empty unavailable_days list and an empty memory list.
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
    water_polo_kind: WaterPoloKind | None = Field(
        description="Practice or match, for a water-polo session that says which; else null."
    )
    duration_minutes: PositiveInt | None = Field(description="Duration said by the athlete.")
    intensity: Intensity | None = Field(description="Intensity said by the athlete.")
    effort: int | None = Field(
        ge=MIN_EFFORT, le=MAX_EFFORT, description="Perceived exertion rated by the athlete."
    )
    in_group: bool | None = Field(description="With friends, a club or a group.")

    @model_validator(mode="after")
    def _rated_after_the_session(self) -> Self:
        """Refuse an effort on a session not done, so the model repairs one or the other.

        An effort is rated after a session: a session with an effort is done, on a day
        that is not to come.

        Returns:
            The session, unchanged.

        Raises:
            ValueError: An effort on a session announced, or on a day to come.
        """
        if self.effort is None:
            return self
        day = self.day
        is_to_come = (isinstance(day, OffsetDay) and day.days_from_today > 0) or (
            isinstance(day, NamedWeekday | DayOfMonth) and day.direction is Direction.UPCOMING
        )
        if not self.already_done or is_to_come:
            raise ValueError(
                "an effort is rated after the session: set already_done true and a past "
                "day, or set effort null for a session to come"
            )
        return self

    @model_validator(mode="after")
    def _kind_of_water_polo_only(self) -> Self:
        """Refuse a practice or a match on another sport, so the model repairs it.

        Returns:
            The session, unchanged.

        Raises:
            ValueError: A water-polo kind on a session that is not water-polo.
        """
        if self.water_polo_kind is not None and self.sport is not Sport.WATER_POLO:
            raise ValueError("water_polo_kind is only for a water-polo session: set it null")
        return self


class MentionedCheckIn(BaseModel):
    """How the athlete says they feel."""

    sleep_quality: SleepQuality | None = Field(description="How the athlete slept.")
    heavy_legs: bool | None = Field(description="True when the athlete reports heavy legs.")


class MentionedWeeklyCommitment(BaseModel):
    """A session fixed every week, as the message mentions it; its kind is left to code."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["weekly_commitment"] = "weekly_commitment"
    sport: Sport
    weekdays: list[Weekday] = Field(min_length=1, description="Days it happens.")
    start: ClockTime | None = Field(description="Start time, such as 20:45, null when not said.")
    duration_minutes: PositiveInt | None = Field(description="Duration said by the athlete.")
    intensity: Intensity | None = Field(description="Intensity said by the athlete.")


class MentionedDatedCommitment(BaseModel):
    """A match or event on one day, as the message mentions it."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["dated_commitment"] = "dated_commitment"
    sport: Sport
    commitment_kind: CommitmentKind
    day: DayReference = Field(description="Day of the commitment.")
    start: ClockTime | None = Field(description="Start time, such as 20:45, null when not said.")
    duration_minutes: PositiveInt | None = Field(description="Duration said by the athlete.")
    intensity: Intensity | None = Field(description="Intensity said by the athlete.")


MentionedMemory = (
    PreferenceUpdate | MentionedWeeklyCommitment | MentionedDatedCommitment | AvailabilityUpdate
)
"""A change to the memory as the message states it, days not yet resolved. A plain union,
stated as `anyOf` in the model's schema like `DayReference`; the `kind` of each form and
their refusal of other keys tell them apart."""


class MessageContent(BaseModel):
    """Everything a message states that the coach records."""

    sessions: list[MentionedSession]
    check_in: MentionedCheckIn | None
    unavailable_days: list[DayReference]
    memory: list[MentionedMemory]


class Understanding(BaseModel):
    """The facts recorded from one message, and the tokens it cost.

    Attributes:
        facts: Facts to record, possibly none.
        memory_updates: Changes to the memory to propose, days resolved.
        usages: Tokens of each model call made, already logged by the gateway.
    """

    facts: list[Fact]
    memory_updates: list[MemoryUpdate]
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
    return Understanding(
        facts=_facts(reply.value, message.message_id, today),
        memory_updates=[_resolved(m, today) for m in reply.value.memory],
        usages=reply.usages,
    )


def _resolved(mentioned: MentionedMemory, today: date) -> MemoryUpdate:
    """Turn a mentioned change into a memory change, its day computed by code.

    Args:
        mentioned: The change as the model gave it.
        today: The athlete's current date.

    Returns:
        The change.
    """
    if isinstance(mentioned, MentionedWeeklyCommitment):
        return WeeklyCommitmentUpdate(
            commitment_kind=None, **mentioned.model_dump(exclude={"kind"})
        )
    if not isinstance(mentioned, MentionedDatedCommitment):
        return mentioned
    return DatedCommitmentUpdate(
        sport=mentioned.sport,
        commitment_kind=mentioned.commitment_kind,
        date=mentioned.day.resolve(today),
        start=mentioned.start,
        duration_minutes=mentioned.duration_minutes,
        intensity=mentioned.intensity,
    )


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
                water_polo_kind=session.water_polo_kind,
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
