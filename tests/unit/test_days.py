"""Unit tests for resolving the days the athlete talks about."""

from datetime import date

import pytest
from pydantic import TypeAdapter, ValidationError

from mycoach.days import (
    MAX_DAYS_AWAY,
    DayOfMonth,
    DayReference,
    Direction,
    NamedWeekday,
    OffsetDay,
    Weekday,
)

THURSDAY = date(2026, 11, 26)
"""A Thursday, the day of the acceptance scenarios."""

DAY_ADAPTER: TypeAdapter[DayReference] = TypeAdapter(DayReference)
"""Reads a day in either form, as the model writes it."""


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        (0, date(2026, 11, 26)),
        (-1, date(2026, 11, 25)),
        (1, date(2026, 11, 27)),
        (6, date(2026, 12, 2)),
    ],
)
def test_offset_counts_from_today(days: int, expected: date) -> None:
    """An offset is added to today, across a month end."""
    assert OffsetDay(days_from_today=days).resolve(THURSDAY) == expected


@pytest.mark.parametrize(
    ("weekday", "direction", "expected"),
    [
        (Weekday.SATURDAY, Direction.UPCOMING, date(2026, 11, 28)),
        (Weekday.MONDAY, Direction.UPCOMING, date(2026, 11, 30)),
        (Weekday.THURSDAY, Direction.UPCOMING, date(2026, 12, 3)),
        (Weekday.WEDNESDAY, Direction.PAST, date(2026, 11, 25)),
        (Weekday.SATURDAY, Direction.PAST, date(2026, 11, 21)),
        (Weekday.THURSDAY, Direction.PAST, date(2026, 11, 19)),
    ],
)
def test_weekday_is_the_next_or_last_one_never_today(
    weekday: Weekday, direction: Direction, expected: date
) -> None:
    """A weekday resolves to the next or the last such day, a week away when it is today."""
    assert NamedWeekday(weekday=weekday, direction=direction).resolve(THURSDAY) == expected


def test_each_form_is_read_by_its_kind() -> None:
    """The model's JSON gives either form, told apart by its kind."""
    offset = DAY_ADAPTER.validate_python({"kind": "offset", "days_from_today": -1})
    named = DAY_ADAPTER.validate_python(
        {"kind": "weekday", "weekday": "sunday", "direction": "past"}
    )

    numbered = DAY_ADAPTER.validate_python(
        {"kind": "day_of_month", "day_of_month": 19, "month": 11, "direction": "past"}
    )

    assert isinstance(offset, OffsetDay)
    assert isinstance(named, NamedWeekday)
    assert isinstance(numbered, DayOfMonth)


@pytest.mark.parametrize("days", [MAX_DAYS_AWAY + 1, -MAX_DAYS_AWAY - 1])
def test_offset_too_far_is_rejected(days: int) -> None:
    """An offset beyond a year is a model error, sent back for repair."""
    with pytest.raises(ValidationError):
        OffsetDay(days_from_today=days)


def test_weekday_needs_its_direction() -> None:
    """A weekday without direction is incomplete, sent back for repair."""
    with pytest.raises(ValidationError):
        DAY_ADAPTER.validate_python({"kind": "weekday", "weekday": "sunday"})


def test_weekday_guessed_next_to_an_offset_is_refused() -> None:
    """A guessed weekday next to "yesterday" fits neither form, so the model must repair."""
    with pytest.raises(ValidationError):
        DAY_ADAPTER.validate_python(
            {"days_from_today": -1, "weekday": "monday", "direction": "past"}
        )


@pytest.mark.parametrize(
    ("day_of_month", "month", "direction", "expected"),
    [
        (19, 11, Direction.PAST, date(2026, 11, 19)),
        (26, 11, Direction.PAST, date(2026, 11, 26)),
        (28, 12, Direction.PAST, date(2025, 12, 28)),
        (3, None, Direction.PAST, date(2026, 11, 3)),
        (30, None, Direction.PAST, date(2026, 10, 30)),
        (31, None, Direction.PAST, date(2026, 10, 31)),
        (3, None, Direction.UPCOMING, date(2026, 12, 3)),
        (28, None, Direction.UPCOMING, date(2026, 11, 28)),
        (31, None, Direction.UPCOMING, date(2026, 12, 31)),
        (15, 1, Direction.UPCOMING, date(2027, 1, 15)),
        (26, None, Direction.UPCOMING, date(2026, 11, 26)),
        (29, 2, Direction.UPCOMING, date(2028, 2, 29)),
        (29, 2, Direction.PAST, date(2024, 2, 29)),
    ],
)
def test_day_of_month_is_the_closest_on_its_side(
    day_of_month: int, month: int | None, direction: Direction, expected: date
) -> None:
    """A day number, with or without month, is the closest existing one, today included."""
    day = DayOfMonth(day_of_month=day_of_month, month=month, direction=direction)

    assert day.resolve(THURSDAY) == expected


@pytest.mark.parametrize(("day_of_month", "month"), [(31, 11), (30, 2), (32, None), (0, 5)])
def test_day_the_month_never_has_is_rejected(day_of_month: int, month: int | None) -> None:
    """31 November or day 32 is a model error, sent back for repair."""
    with pytest.raises(ValidationError):
        DayOfMonth(day_of_month=day_of_month, month=month, direction=Direction.PAST)
