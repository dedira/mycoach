"""What the coach records from the athlete's messages.

Every fact points to the message it came from. A detail the athlete did not give stays
`None`: it is never filled with a default value.
"""

import uuid
from collections.abc import Sequence
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, PositiveInt

from mycoach.days import Slot

MIN_EFFORT = 1
"""Lowest rating of perceived exertion, on the usual 1 to 10 scale."""

MAX_EFFORT = 10
"""Highest rating of perceived exertion."""


class Sport(StrEnum):
    """Sport of a session the athlete talks about."""

    RUNNING = "running"
    TRAIL_RUNNING = "trail_running"
    HIKING = "hiking"
    ROAD_CYCLING = "road_cycling"
    MOUNTAIN_BIKING = "mountain_biking"
    INDOOR_CYCLING = "indoor_cycling"
    SWIMMING = "swimming"
    WATER_POLO = "water_polo"
    STRENGTH = "strength"
    OTHER = "other"

    @property
    def label(self) -> str:
        """Name the sport in words, such as "water polo"."""
        return self.value.replace("_", " ")


class WaterPoloKind(StrEnum):
    """Whether a water-polo session is a practice or a match."""

    PRACTICE = "practice"
    MATCH = "match"


class Intensity(StrEnum):
    """Intensity of a session, in the athlete's terms."""

    EASY = "easy"
    MODERATE = "moderate"
    HIGH = "high"
    MAXIMAL = "maximal"


INTENSITY_ORDER = tuple(Intensity)
"""Intensity levels from the lightest to the hardest, to compare two levels."""


class SleepQuality(StrEnum):
    """How the athlete says they slept."""

    POOR = "poor"
    AVERAGE = "average"
    GOOD = "good"


class SessionStatus(StrEnum):
    """Whether the athlete announces a session or reports one already done."""

    ANNOUNCED = "announced"
    REPORTED = "reported"


class ProcessingOutcome(StrEnum):
    """What became of a message once the coach tried to process it."""

    UNDERSTOOD = "understood"
    RETRY_LATER = "retry_later"
    NOT_UNDERSTOOD = "not_understood"
    NOT_PROCESSED = "not_processed"


class FactKind(StrEnum):
    """Kind of a recorded fact, stored with it."""

    SESSION = "session"
    CHECK_IN = "check_in"
    UNAVAILABILITY = "unavailability"
    SKIPPED_SESSION = "skipped_session"


class AthleteMessage(BaseModel):
    """One message written by the athlete, kept whatever happens to it next.

    Attributes:
        message_id: Unique identifier.
        received_at: When the coach received it.
        text: The message as written.
    """

    model_config = ConfigDict(frozen=True)

    message_id: str
    received_at: AwareDatetime
    text: str


class MessageOutcome(BaseModel):
    """The outcome of processing one message.

    It keeps a failed message from being mistaken for one that stated nothing.

    Attributes:
        message_id: The message.
        outcome: What became of it.
    """

    model_config = ConfigDict(frozen=True)

    message_id: str
    outcome: ProcessingOutcome


class SessionFact(BaseModel):
    """A session the athlete announced or reported.

    Attributes:
        kind: Always `FactKind.SESSION`.
        message_id: Message the fact came from, or the tap, for an effort tapped in the
            debrief.
        status: Announced or already done.
        day: Date of the session, None when the athlete did not say.
        sport: Sport, None when the athlete did not say.
        label: The athlete's own short name for the session, such as "intervals".
        duration_minutes: Duration given by the athlete.
        intensity: Intensity given by the athlete.
        effort: Rating of perceived exertion, from 1 to 10.
        in_group: True with friends, a club or a group; False when alone.
        water_polo_kind: Practice or match, for a water-polo session that says which.
        session_id: The session added from the activities table this fact belongs to,
            drawn by the web app; None for a session told in a message or tapped.
    """

    model_config = ConfigDict(frozen=True)

    kind: Literal[FactKind.SESSION] = FactKind.SESSION
    message_id: str
    status: SessionStatus
    day: date | None
    sport: Sport | None
    label: str | None
    duration_minutes: PositiveInt | None
    intensity: Intensity | None
    effort: Annotated[int, Field(ge=MIN_EFFORT, le=MAX_EFFORT)] | None
    in_group: bool | None
    water_polo_kind: WaterPoloKind | None = None
    session_id: uuid.UUID | None = None


class CheckInFact(BaseModel):
    """How the athlete feels, on the day of the message.

    Attributes:
        kind: Always `FactKind.CHECK_IN`.
        message_id: Message the fact came from.
        day: Date of the message.
        sleep_quality: How the athlete slept.
        heavy_legs: True when the athlete reports heavy legs.
    """

    model_config = ConfigDict(frozen=True)

    kind: Literal[FactKind.CHECK_IN] = FactKind.CHECK_IN
    message_id: str
    day: date
    sleep_quality: SleepQuality | None
    heavy_legs: bool | None


class UnavailabilityFact(BaseModel):
    """A day the athlete cannot train.

    Attributes:
        kind: Always `FactKind.UNAVAILABILITY`.
        message_id: Message the fact came from.
        day: The day.
    """

    model_config = ConfigDict(frozen=True)

    kind: Literal[FactKind.UNAVAILABILITY] = FactKind.UNAVAILABILITY
    message_id: str
    day: date


class SkippedSessionFact(BaseModel):
    """A planned session the athlete said they skip, from the brief of the day.

    Only that session falls: the day stays available for another one. The session is
    named by its sport and part of the day, so another session of the same sport family
    that day stays as it was.

    Attributes:
        kind: Always `FactKind.SKIPPED_SESSION`.
        message_id: The tap that skipped it.
        day: Its day.
        sport: Its sport, as planned.
        slot: Its part of the day, as planned.
    """

    model_config = ConfigDict(frozen=True)

    kind: Literal[FactKind.SKIPPED_SESSION] = FactKind.SKIPPED_SESSION
    message_id: str
    day: date
    sport: Sport
    slot: Slot


type Fact = Annotated[
    SessionFact | CheckInFact | UnavailabilityFact | SkippedSessionFact,
    Field(discriminator="kind"),
]
"""Any recorded fact, told apart by its kind."""


class RemovedFact(BaseModel):
    """A fact the athlete removed, kept apart so it can be found again.

    Attributes:
        removed_at: When the athlete removed it, with the time zone.
        fact: The fact, as it was recorded.
        removal_id: The removal it left with, when the operation removing it names one
            so it can be undone; None otherwise.
    """

    model_config = ConfigDict(frozen=True)

    removed_at: datetime
    fact: Fact
    removal_id: uuid.UUID | None = None


def standing_skips(facts: Sequence[Fact]) -> list[SkippedSessionFact]:
    """Keep the skipped sessions the athlete did not take back since.

    A skip is taken back by a session of the same day and sport announced after it: the
    athlete says they do it after all. A session reported done does not take it back,
    since it may be another session of that sport that day; the brief tells them apart.

    Args:
        facts: Every fact recorded, oldest first.

    Returns:
        The skips still standing, oldest first.
    """
    standing: list[SkippedSessionFact] = []
    for place, fact in enumerate(facts):
        if not isinstance(fact, SkippedSessionFact):
            continue
        is_taken_back = any(
            isinstance(later, SessionFact)
            and later.status is SessionStatus.ANNOUNCED
            and later.day == fact.day
            and later.sport is fact.sport
            for later in facts[place + 1 :]
        )
        if not is_taken_back:
            standing.append(fact)
    return standing
