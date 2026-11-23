"""Unit tests for resolving the days the athlete talks about."""

from datetime import date

import pytest
from pydantic import ValidationError

from mycoach.days import MAX_DAYS_AWAY, DayReference, Direction, Weekday
from mycoach.errors import ContradictoryDayError

THURSDAY = date(2026, 11, 26)
"""A Thursday, the day of the acceptance scenarios."""


def _offset(days: int) -> DayReference:
    """Build a reference given as an offset.

    Args:
        days: Days from today.

    Returns:
        The reference.
    """
    return DayReference(days_from_today=days, weekday=None, direction=None)


def _weekday(weekday: Weekday, direction: Direction) -> DayReference:
    """Build a reference given as a weekday.

    Args:
        weekday: The weekday.
        direction: Past or upcoming.

    Returns:
        The reference.
    """
    return DayReference(days_from_today=None, weekday=weekday, direction=direction)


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
    assert _offset(days).resolve(THURSDAY) == expected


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
    assert _weekday(weekday, direction).resolve(THURSDAY) == expected


def test_offset_and_matching_weekday_agree() -> None:
    """An offset given with the weekday it lands on resolves normally."""
    reference = DayReference(
        days_from_today=2, weekday=Weekday.SATURDAY, direction=Direction.UPCOMING
    )

    assert reference.resolve(THURSDAY) == date(2026, 11, 28)


def test_offset_and_other_weekday_contradict() -> None:
    """An offset that lands on another weekday than the one given is refused."""
    reference = DayReference(
        days_from_today=1, weekday=Weekday.SATURDAY, direction=Direction.UPCOMING
    )

    with pytest.raises(ContradictoryDayError):
        reference.resolve(THURSDAY)


@pytest.mark.parametrize(
    ("days", "weekday", "direction"),
    [(None, None, None), (None, Weekday.MONDAY, None)],
)
def test_a_day_must_be_said(
    days: int | None, weekday: Weekday | None, direction: Direction | None
) -> None:
    """Neither an offset nor a complete weekday is rejected, so the model must repair."""
    with pytest.raises(ValidationError):
        DayReference(days_from_today=days, weekday=weekday, direction=direction)


@pytest.mark.parametrize(
    ("days", "direction"),
    [
        (MAX_DAYS_AWAY + 1, None),
        (-MAX_DAYS_AWAY - 1, None),
        (-1, Direction.UPCOMING),
        (2, Direction.PAST),
    ],
)
def test_offset_out_of_range_or_against_its_direction_is_rejected(
    days: int, direction: Direction | None
) -> None:
    """An offset too far away, or pointing against its direction, is sent back for repair."""
    with pytest.raises(ValidationError):
        DayReference(days_from_today=days, weekday=None, direction=direction)
