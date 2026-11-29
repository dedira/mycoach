"""Tests of how a tap sent again is told from another use of its identifier."""

from datetime import date

import pytest

from mycoach.activities import SportFamily
from mycoach.application.efforts import sent_again
from mycoach.errors import TapReusedError
from mycoach.facts import CheckInFact, SessionFact, SessionStatus, Sport
from tests.unit.test_debrief_example import _session

TAP = "0b4c3c2e-1d6f-4f7a-9c3e-2a5b8d9e1f00"
"""Identifier of the tap."""

RIDE_DAY = date(2030, 1, 4)
"""Day of the ride, as `_session` builds it."""


def _rated(effort: int, day: date = RIDE_DAY) -> SessionFact:
    """Build the session a tap recorded on a ride.

    Args:
        effort: The effort tapped.
        day: Day of the ride.

    Returns:
        The fact.
    """
    return SessionFact(
        message_id=TAP,
        status=SessionStatus.REPORTED,
        day=day,
        sport=Sport.INDOOR_CYCLING,
        label=None,
        duration_minutes=None,
        intensity=None,
        effort=effort,
        in_group=None,
    )


def test_the_same_tap_answers_the_fact_it_recorded() -> None:
    """The same effort on the same ride is the tap sent again: nothing new is recorded."""
    answer = sent_again([_rated(5)], 5, _session(SportFamily.CYCLING))

    assert answer.fact == _rated(5)
    assert answer.recorded is False


def test_another_effort_under_the_same_identifier_is_refused() -> None:
    """An identifier never records two efforts."""
    with pytest.raises(TapReusedError, match="another effort"):
        sent_again([_rated(5)], 7, _session(SportFamily.CYCLING))


@pytest.mark.parametrize(
    ("fact", "family"),
    [(_rated(5, date(2030, 1, 3)), SportFamily.CYCLING), (_rated(5), SportFamily.RUNNING)],
)
def test_another_activity_under_the_same_identifier_is_refused(
    fact: SessionFact, family: SportFamily
) -> None:
    """The same effort on an activity of another day or family is not the same tap."""
    with pytest.raises(TapReusedError):
        sent_again([fact], 5, _session(family))


def test_an_identifier_naming_no_session_is_refused() -> None:
    """An identifier that names a fact of another kind, or no known activity, is reused."""
    check_in = CheckInFact(message_id=TAP, day=RIDE_DAY, sleep_quality=None, heavy_legs=None)
    with pytest.raises(TapReusedError):
        sent_again([check_in], 5, _session(SportFamily.CYCLING))
    with pytest.raises(TapReusedError):
        sent_again([_rated(5)], 5, None)
