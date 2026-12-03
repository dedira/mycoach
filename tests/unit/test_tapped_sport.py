"""Tests of the sport recorded for an effort tapped on a recorded activity."""

import pytest

from mycoach.activities import SportFamily
from mycoach.debrief import ANSWER_WORDS, TAPPED_SPORTS, tapped_sport
from mycoach.facts import Sport
from mycoach.report_matching import FACT_SPORT_FAMILIES
from tests.unit.test_debrief_example import _session


def test_an_activity_naming_a_sport_keeps_it() -> None:
    """An indoor ride is recorded as an indoor ride, not as any ride."""
    session = _session(SportFamily.CYCLING).model_copy(update={"sport": Sport.INDOOR_CYCLING})

    assert tapped_sport(session) is Sport.INDOOR_CYCLING


def test_a_source_key_naming_no_sport_takes_its_family_sport() -> None:
    """A key the athlete cannot name is recorded as the sport of its family."""
    assert tapped_sport(_session(SportFamily.SWIMMING)) is Sport.SWIMMING


def test_a_sport_of_another_family_is_not_kept() -> None:
    """A sport key that names a sport of another family never moves the rating away."""
    session = _session(SportFamily.CYCLING).model_copy(update={"sport": Sport.RUNNING})

    assert tapped_sport(session) is Sport.ROAD_CYCLING


def test_every_family_the_debrief_asks_about_has_a_sport() -> None:
    """Each family an answer can reach is also one a tap can reach."""
    assert set(TAPPED_SPORTS) == set(ANSWER_WORDS)


@pytest.mark.parametrize(("family", "sport"), list(TAPPED_SPORTS.items()))
def test_each_family_sport_belongs_to_that_family(family: SportFamily, sport: Sport) -> None:
    """The sport recorded reaches the activity through the load matching by family."""
    assert FACT_SPORT_FAMILIES[sport] is family
