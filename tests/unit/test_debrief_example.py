"""Unit tests for the example answer of the debrief."""

from datetime import date

import pytest

from mycoach.activities import SportFamily
from mycoach.debrief import ANSWER_WORDS, example_answer
from mycoach.load import EffortSource, LoadOrigin, SessionLoad
from mycoach.understanding import EXTRACTION_INSTRUCTIONS


def _session(family: SportFamily) -> SessionLoad:
    """Build a recorded activity without effort on 4 January 2030.

    Args:
        family: Its sport family.

    Returns:
        The activity's load.
    """
    return SessionLoad(
        day=date(2030, 1, 4),
        sport="source-key",
        sport_family=family,
        on_foot=False,
        is_run=False,
        origin=LoadOrigin.RECORDED,
        activity_id="1",
        session_id=None,
        water_polo_kind=None,
        duration_minutes=45,
        effort=None,
        effort_source=EffortSource.UNKNOWN,
        lowest_effort=None,
        highest_effort=None,
        systemic_load=None,
        trimp=None,
        heart_rate_outside_profile=False,
        heart_rate_effort=None,
        distance_km=None,
        elevation_gain_m=None,
        elevation_loss_m=None,
    )


@pytest.mark.parametrize("family", list(ANSWER_WORDS))
def test_example_names_the_family(family: SportFamily) -> None:
    """The example uses the athlete's word for the family, never the source's key."""
    assert example_answer(_session(family), date(2030, 1, 5)) == (
        f"RPE 5 pour le {ANSWER_WORDS[family]} d'hier"
    )


@pytest.mark.parametrize(
    ("today", "words"),
    [
        (date(2030, 1, 4), "d'aujourd'hui"),
        (date(2030, 1, 5), "d'hier"),
        (date(2030, 1, 9), "de vendredi dernier"),
    ],
)
def test_example_names_a_day_that_can_only_be_past(today: date, words: str) -> None:
    """Today, yesterday, or the last such weekday: never a day number that could be to come."""
    assert example_answer(_session(SportFamily.CYCLING), today).endswith(words)


def test_every_family_an_answer_can_reach_has_a_word() -> None:
    """Only the mixed family has no word, since no answer can reach it."""
    assert set(SportFamily) - set(ANSWER_WORDS) == {SportFamily.OTHER}


@pytest.mark.parametrize("word", list(ANSWER_WORDS.values()))
def test_each_answer_word_is_one_the_extraction_knows(word: str) -> None:
    """The example only uses words the extraction instructions map to a sport."""
    assert f'"{word}"' in EXTRACTION_INSTRUCTIONS
