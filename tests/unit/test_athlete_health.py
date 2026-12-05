"""Unit tests of the body areas at risk the Health section saves."""

import datetime as dt

import pytest
from pydantic import ValidationError

from mycoach.athlete_health import BodyArea, HealthEdit, HealthStatus, RiskArea, health_of

TODAY = dt.date(2030, 1, 16)
"""The athlete's today in these tests."""


def _area(area: BodyArea, last_episode: dt.date | None = None) -> RiskArea:
    """Build an invented area at risk.

    Args:
        area: The body area.
        last_episode: Its last episode.

    Returns:
        The area.
    """
    return RiskArea(
        area=area, history="recurrent sprains", status=HealthStatus.FINE, last_episode=last_episode
    )


def test_an_area_listed_twice_is_refused() -> None:
    """Each body area is said once."""
    with pytest.raises(ValidationError, match="listed twice"):
        HealthEdit(areas=[_area(BodyArea.ANKLE), _area(BodyArea.ANKLE)])


def test_an_empty_history_is_refused() -> None:
    """An area says what happened to it: blank text is no history."""
    with pytest.raises(ValidationError):
        RiskArea(area=BodyArea.KNEE, history="  ", status=HealthStatus.FINE, last_episode=None)


def test_episodes_after_today_are_named() -> None:
    """Only the areas whose last episode is after today are named, by their field."""
    edit = HealthEdit(
        areas=[
            _area(BodyArea.KNEE, TODAY),
            _area(BodyArea.ANKLE, TODAY + dt.timedelta(days=1)),
            _area(BodyArea.CALF),
        ]
    )
    assert edit.episodes_after(TODAY) == ["areas.1.last_episode"]


def test_the_file_lists_areas_in_body_order() -> None:
    """The file saved orders the areas as the list of body areas does."""
    saved = health_of(HealthEdit(areas=[_area(BodyArea.KNEE), _area(BodyArea.ANKLE)]))
    assert [entry.area for entry in saved.areas] == [BodyArea.ANKLE, BodyArea.KNEE]
