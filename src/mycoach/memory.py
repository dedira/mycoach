"""The coach's memory of the athlete's routine, and the changes it may propose to it.

The memory is the athlete's constraints file. A change the athlete states in a message
becomes a proposal; code applies it to the current constraints and validates the result,
so a change that contradicts the rest is refused with its reason. Nothing is written
before the athlete confirms.
"""

import datetime as dt
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveInt,
    ValidationError,
    model_validator,
)

from mycoach.clock import ClockTime, format_clock_time
from mycoach.constraints import AthleteConstraints, CommitmentKind, Slot
from mycoach.days import WEEKDAY_ORDER, Weekday
from mycoach.errors import MemoryConflictError
from mycoach.facts import Intensity, Sport


class PreferenceUpdate(BaseModel):
    """Preferred days for the long run or for rest.

    Attributes:
        kind: Always "preference".
        long_run_weekdays: New long-run days, None to keep them.
        rest_weekdays: New rest days, None to keep them.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["preference"] = "preference"
    long_run_weekdays: list[Weekday] | None
    rest_weekdays: list[Weekday] | None

    @model_validator(mode="after")
    def _says_something(self) -> Self:
        """Refuse a preference that changes nothing.

        Returns:
            The preference, unchanged.

        Raises:
            ValueError: Both lists are left out.
        """
        if self.long_run_weekdays is None and self.rest_weekdays is None:
            raise ValueError("a preference names long-run days or rest days")
        return self


class WeeklyCommitmentUpdate(BaseModel):
    """A session fixed every week, new or changed.

    Attributes:
        kind: Always "weekly_commitment".
        sport: Its sport.
        commitment_kind: Practice, match or other, None when not said: it then changes
            the only commitment of that sport, or is proposed as a practice when there is
            none, which the athlete sees and may reject.
        weekdays: Its days.
        start: Start time, None to keep it or when not given.
        duration_minutes: Duration, None to keep it or when not given.
        intensity: Usual intensity, None to keep it or when not given.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["weekly_commitment"] = "weekly_commitment"
    sport: Sport
    commitment_kind: CommitmentKind | None
    weekdays: list[Weekday] = Field(min_length=1)
    start: ClockTime | None
    duration_minutes: PositiveInt | None
    intensity: Intensity | None


class DatedCommitmentUpdate(BaseModel):
    """A session on one date, such as a match.

    Attributes:
        kind: Always "dated_commitment".
        sport: Its sport.
        commitment_kind: Practice, match or other.
        date: Its date, computed by code.
        start: Start time, None when not given.
        duration_minutes: Duration, None when not given.
        intensity: Expected intensity, None when not given.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["dated_commitment"] = "dated_commitment"
    sport: Sport
    commitment_kind: CommitmentKind
    date: dt.date
    start: ClockTime | None
    duration_minutes: PositiveInt | None
    intensity: Intensity | None


class AvailabilityUpdate(BaseModel):
    """The usual time the athlete has on one weekday.

    Attributes:
        kind: Always "availability".
        weekday: The day.
        minutes: Minutes besides fixed commitments, None when not given.
        slots: Parts of the day when it is possible.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["availability"] = "availability"
    weekday: Weekday
    minutes: NonNegativeInt | None
    slots: list[Slot]


MemoryUpdate = Annotated[
    PreferenceUpdate | WeeklyCommitmentUpdate | DatedCommitmentUpdate | AvailabilityUpdate,
    Field(discriminator="kind"),
]
"""A change to the memory, told apart by its kind."""


NO_DAY = "no set day"
"""Said for an empty list of days."""

NEW_WEEKLY_KIND = CommitmentKind.PRACTICE
"""Kind proposed for a new weekly commitment whose kind was not said: a weekly session is
usually a practice, and the athlete sees it in the proposal before accepting."""


def _title(sport: Sport, kind: CommitmentKind) -> str:
    """Name a commitment from its sport and kind.

    Args:
        sport: Its sport.
        kind: Its kind.

    Returns:
        A name such as "Water polo practice".
    """
    return f"{sport.value.replace('_', ' ').capitalize()} {kind}"


def _days(days: list[Weekday]) -> str:
    """Write weekdays for a person.

    Args:
        days: The days.

    Returns:
        Such as "tuesday and thursday".
    """
    names = [d.value for d in days]
    if len(names) < 2:
        return names[0] if names else NO_DAY
    return f"{', '.join(names[:-1])} and {names[-1]}"


def describe_update(update: MemoryUpdate, constraints: AthleteConstraints) -> str:
    """Say what a change would remember, in one line, as it would be written.

    Args:
        update: The change.
        constraints: The current constraints, for the kind of a weekly commitment whose
            kind was not said.

    Returns:
        The description.
    """
    match update:
        case PreferenceUpdate():
            parts = []
            if update.long_run_weekdays is not None:
                parts.append(f"long run on {_days(update.long_run_weekdays)}")
            if update.rest_weekdays is not None:
                parts.append(f"rest on {_days(update.rest_weekdays)}")
            return f"preference: {'; '.join(parts)}"
        case WeeklyCommitmentUpdate():
            start = "" if update.start is None else f" at {format_clock_time(update.start)}"
            kinds = [c.kind for c in constraints.weekly_commitments if c.sport is update.sport]
            kind = update.commitment_kind or (kinds[0] if len(kinds) == 1 else NEW_WEEKLY_KIND)
            return f"{_title(update.sport, kind)} every {_days(update.weekdays)}{start}"
        case DatedCommitmentUpdate():
            start = "" if update.start is None else f" at {format_clock_time(update.start)}"
            return (
                f"{_title(update.sport, update.commitment_kind)} on "
                f"{update.date:%A %Y-%m-%d}{start}"
            )
        case AvailabilityUpdate():
            minutes = "unknown time" if update.minutes is None else f"{update.minutes} min"
            slots = ", ".join(s.value for s in update.slots) or "no slot"
            return f"available on {update.weekday.value}: {minutes}, {slots}"


def apply_update(constraints: AthleteConstraints, update: MemoryUpdate) -> AthleteConstraints:
    """Apply a change to the constraints and validate the result.

    A weekly commitment replaces the one of the same sport and kind, keeping what the
    change leaves out; without one, it is added. A dated commitment replaces the one of
    the same sport on the same date. Preferences and availability replace what they name.

    Args:
        constraints: The current constraints.
        update: The change.

    Returns:
        The constraints with the change.

    Raises:
        MemoryConflictError: The change matches several commitments, or the result
            contradicts itself, with the reason.
    """
    document: dict[str, Any] = constraints.model_dump(mode="json")
    match update:
        case PreferenceUpdate():
            for field in ("long_run_weekdays", "rest_weekdays"):
                value = getattr(update, field)
                if value is not None:
                    document["preferences"][field] = [d.value for d in value]
        case WeeklyCommitmentUpdate():
            _apply_weekly(document, update)
        case DatedCommitmentUpdate():
            kept = [
                c
                for c in document["dated_commitments"]
                if not (c["sport"] == update.sport and c["date"] == update.date.isoformat())
            ]
            new = update.model_dump(mode="json", exclude={"kind", "commitment_kind"})
            new.update(
                name=_title(update.sport, update.commitment_kind), kind=update.commitment_kind
            )
            document["dated_commitments"] = [*kept, new]
        case AvailabilityUpdate():
            document["availability"][update.weekday.value] = {
                "minutes": update.minutes,
                "slots": [s.value for s in update.slots],
            }
    try:
        return AthleteConstraints.model_validate(document)
    except ValidationError as error:
        reasons = "; ".join(str(detail["msg"]) for detail in error.errors())
        raise MemoryConflictError(f"this change contradicts the rest: {reasons}") from None


def _apply_weekly(document: dict[str, Any], update: WeeklyCommitmentUpdate) -> None:
    """Replace or add a weekly commitment in a constraints document.

    Args:
        document: The constraints, as JSON values.
        update: The change.

    Raises:
        MemoryConflictError: Several commitments have that sport and kind.
    """
    same = [
        c
        for c in document["weekly_commitments"]
        if c["sport"] == update.sport and update.commitment_kind in (None, c["kind"])
    ]
    if len(same) > 1:
        raise MemoryConflictError(
            f"several weekly {update.sport.value} entries: change the file to say which one"
        )
    changes = update.model_dump(mode="json", exclude={"kind", "commitment_kind", "sport"})
    if update.commitment_kind is not None:
        changes["kind"] = update.commitment_kind
    elif not same:
        changes["kind"] = NEW_WEEKLY_KIND
    if same:
        same[0].update({k: v for k, v in changes.items() if v is not None})
        same[0]["skipped_dates"] = [
            day
            for day in same[0]["skipped_dates"]
            if WEEKDAY_ORDER[dt.date.fromisoformat(day).weekday()] in update.weekdays
        ]
        return
    document["weekly_commitments"].append(
        {
            "name": _title(update.sport, update.commitment_kind or NEW_WEEKLY_KIND),
            "sport": update.sport,
            **changes,
            "skipped_dates": [],
        }
    )
