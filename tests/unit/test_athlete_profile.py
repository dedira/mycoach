"""Unit tests for what each section of the athlete's profile shows and says missing."""

import datetime as dt

import pytest
from pydantic import JsonValue

from mycoach.athlete_profile import constraints_section, goals_section, morphology_section
from mycoach.constraints import AthleteConstraints
from mycoach.heart_rate import HeartRateProfile
from mycoach.profile_performance import performance_section
from mycoach.profile_reading import VALUE_USES, JsonObject, MissingValue, StoredFile
from mycoach.profile_value import ProfileValue
from mycoach.races import TargetRaces
from mycoach.rules import CoefficientSet

HEART_RATE = HeartRateProfile(
    max_bpm=190, resting_bpm=50, coefficient_set=CoefficientSet.MALE, lactate_threshold_bpm=170
)
"""Invented heart rate profile, every reference written."""

REFERENCES: dict[str, JsonValue] = {
    "tested_on": "2030-01-02",
    "weight_kg": 70,
    "ftp_w": 230,
    "vma_kmh": 16.0,
    "notes": "free text the planner reads",
}
"""Invented training references, every value the profile shows written."""

HEART_RATE_FILE = "heart_rate.json"
"""Name of the heart rate file."""

REFERENCES_FILE = "training-references.json"
"""Name of the training references file."""


def _heart_rate(content: HeartRateProfile | None) -> StoredFile[HeartRateProfile]:
    """Stand for a heart rate file read as written, or never written.

    Args:
        content: What it holds, None when the athlete wrote no file.

    Returns:
        The file read.
    """
    return StoredFile[HeartRateProfile](name=HEART_RATE_FILE, content=content, is_unreadable=False)


def _references(content: dict[str, JsonValue] | None) -> StoredFile[JsonObject]:
    """Stand for the training references read as written, or never written.

    Args:
        content: What they hold, None when the athlete wrote no file.

    Returns:
        The file read.
    """
    held = None if content is None else JsonObject(content)
    return StoredFile[JsonObject](name=REFERENCES_FILE, content=held, is_unreadable=False)


def _missing(value: ProfileValue) -> MissingValue:
    """Say a value missing, as the profile says it.

    Args:
        value: The value.

    Returns:
        The missing value, with what it is used for.
    """
    return MissingValue(value=value, used_for=VALUE_USES[value])


def test_every_value_written_shows_and_none_is_missing() -> None:
    """Performance takes the heart rate from its own file, the rest from the references."""
    section = performance_section(_heart_rate(HEART_RATE), _references(REFERENCES))

    assert (section.max_heart_rate_bpm, section.resting_heart_rate_bpm) == (190, 50)
    assert (section.threshold_power_w, section.maximal_aerobic_speed_kmh) == (230.0, 16.0)
    assert section.threshold_power_tested_on == dt.date(2030, 1, 2)
    assert (section.missing, section.unreadable_values, section.unreadable_files) == ([], [], [])


def test_a_heart_rate_file_without_resting_heart_rate_says_what_it_lacks() -> None:
    """The coach refuses such a file: it is named, the resting heart rate said missing."""
    lacking = StoredFile[HeartRateProfile](
        name=HEART_RATE_FILE, content=None, is_unreadable=True, missing_keys=["resting_bpm"]
    )

    section = performance_section(lacking, _references(REFERENCES))

    assert section.unreadable_files == [HEART_RATE_FILE]
    assert section.missing == [_missing(ProfileValue.RESTING_HEART_RATE)]
    assert (section.max_heart_rate_bpm, section.resting_heart_rate_bpm) == (None, None)
    assert section.threshold_power_w == 230.0


def test_a_heart_rate_file_never_written_leaves_its_three_values_missing() -> None:
    """No heart rate file: each of its references is said missing, the others still show."""
    section = performance_section(_heart_rate(None), _references(REFERENCES))

    assert [m.value for m in section.missing] == [
        ProfileValue.MAX_HEART_RATE,
        ProfileValue.RESTING_HEART_RATE,
        ProfileValue.LACTATE_THRESHOLD_HEART_RATE,
    ]
    assert section.unreadable_files == []


def test_a_value_written_in_a_form_the_coach_cannot_use_is_said_on_its_own() -> None:
    """A date in words or a weight in text is said not readable; the others still show."""
    written: dict[str, JsonValue] = {
        **REFERENCES,
        "tested_on": "March 2030",
        "weight_kg": "seventy",
    }

    performance = performance_section(_heart_rate(HEART_RATE), _references(written))
    morphology = morphology_section(_references(written))

    assert performance.unreadable_values == [ProfileValue.TESTED_ON]
    assert (performance.threshold_power_tested_on, performance.threshold_power_w) == (None, 230.0)
    assert morphology.unreadable_values == [ProfileValue.WEIGHT]
    assert (morphology.weight_kg, morphology.missing) == (None, [])


def test_a_reference_day_of_its_own_wins_over_the_date_of_all_the_tests() -> None:
    """The one date of all the tests dates only a reference without a day of its own."""
    written: dict[str, JsonValue] = {**REFERENCES, "ftp_tested_on": "2030-01-01"}

    section = performance_section(_heart_rate(HEART_RATE), _references(written))

    assert section.threshold_power_tested_on == dt.date(2030, 1, 1)
    assert section.maximal_aerobic_speed_tested_on == dt.date(2030, 1, 2)


def test_a_reference_not_written_has_no_day() -> None:
    """The date of all the tests dates only a reference that is written."""
    written: dict[str, JsonValue] = {k: v for k, v in REFERENCES.items() if k != "ftp_w"}

    section = performance_section(_heart_rate(HEART_RATE), _references(written))

    assert section.threshold_power_tested_on is None
    assert section.maximal_aerobic_speed_tested_on == dt.date(2030, 1, 2)


def test_a_reference_day_that_cannot_be_read_is_not_replaced() -> None:
    """The date of all the tests never stands in for a day of its own written wrong."""
    written: dict[str, JsonValue] = {**REFERENCES, "ftp_tested_on": "March 2030"}

    section = performance_section(_heart_rate(HEART_RATE), _references(written))

    assert section.threshold_power_tested_on is None
    assert section.unreadable_values == [ProfileValue.THRESHOLD_POWER_TESTED_ON]


def test_an_invalid_threshold_power_makes_both_effort_values_not_readable() -> None:
    """The effort estimate refuses both when one is invalid, so the page shows neither."""
    written: dict[str, JsonValue] = {**REFERENCES, "ftp_w": -5}

    section = performance_section(_heart_rate(HEART_RATE), _references(written))

    assert section.unreadable_values == [
        ProfileValue.THRESHOLD_POWER,
        ProfileValue.MAXIMAL_AEROBIC_SPEED,
    ]
    assert (section.threshold_power_w, section.maximal_aerobic_speed_kmh) == (None, None)


def test_a_value_written_null_is_said_missing() -> None:
    """A null weight or power is not written, the same for every value."""
    written: dict[str, JsonValue] = {**REFERENCES, "weight_kg": None, "ftp_w": None}

    performance = performance_section(_heart_rate(HEART_RATE), _references(written))
    morphology = morphology_section(_references(written))

    assert performance.missing == [_missing(ProfileValue.THRESHOLD_POWER)]
    assert (performance.unreadable_values, performance.maximal_aerobic_speed_kmh) == ([], 16.0)
    assert morphology.missing == [_missing(ProfileValue.WEIGHT)]


def test_references_not_written_say_each_value_missing() -> None:
    """Without training references, weight, power and speed are each said missing, no date."""
    performance = performance_section(_heart_rate(HEART_RATE), _references(None))
    morphology = morphology_section(_references(None))

    assert [m.value for m in performance.missing] == [
        ProfileValue.THRESHOLD_POWER,
        ProfileValue.MAXIMAL_AEROBIC_SPEED,
    ]
    assert morphology.missing == [_missing(ProfileValue.WEIGHT)]


def test_an_unreadable_file_is_named_and_its_values_are_not_said_missing() -> None:
    """References that are not a JSON object are named once, instead of each value."""
    unreadable = StoredFile[JsonObject](name=REFERENCES_FILE, content=None, is_unreadable=True)

    performance = performance_section(_heart_rate(HEART_RATE), unreadable)
    morphology = morphology_section(unreadable)

    assert performance.unreadable_files == [REFERENCES_FILE]
    assert performance.missing == []
    assert performance.max_heart_rate_bpm == 190
    assert (morphology.weight_kg, morphology.missing) == (None, [])


def test_goals_and_constraints_never_written_are_said_missing() -> None:
    """Without races or constraints, each section says what they are used for."""
    goals = goals_section(
        StoredFile[TargetRaces](name="races.json", content=None, is_unreadable=False)
    )
    constraints = constraints_section(
        StoredFile[AthleteConstraints](name="constraints.json", content=None, is_unreadable=False)
    )

    assert (goals.races, goals.missing) == ([], [_missing(ProfileValue.RACES)])
    assert constraints.missing == [_missing(ProfileValue.CONSTRAINTS)]


@pytest.mark.parametrize(("priorities", "has_a_race"), [(["B", "A"], True), (["B", "C"], False)])
def test_the_goals_say_whether_the_season_has_an_a_race(
    priorities: list[str], has_a_race: bool
) -> None:
    """The section says whether a race is an A race, around which the season is laid out."""
    race = {"sport": "trail_running", "start": None, "distance_km": 25, "climb_m": None}
    races = TargetRaces.model_validate(
        {
            "schema_version": 1,
            "races": [
                {
                    **race,
                    "name": f"Invented race {index}",
                    "date": dt.date(2030, index + 3, 1).isoformat(),
                    "priority": priority,
                }
                for index, priority in enumerate(priorities)
            ],
        }
    )

    goals = goals_section(
        StoredFile[TargetRaces](name="races.json", content=races, is_unreadable=False)
    )

    assert goals.has_a_race is has_a_race


def test_every_value_says_what_it_is_used_for() -> None:
    """No value of the profile can be said missing without its use."""
    assert set(VALUE_USES) == set(ProfileValue)


def test_each_reference_shows_the_day_it_was_tested() -> None:
    """Every reference carries its own date, from the file it is read from."""
    beats = HEART_RATE.model_copy(
        update={
            "max_bpm_tested_on": dt.date(2030, 1, 5),
            "resting_bpm_tested_on": dt.date(2030, 1, 6),
            "lactate_threshold_bpm_tested_on": dt.date(2030, 1, 7),
        }
    )
    references = {**REFERENCES, "ftp_tested_on": "2030-01-8", "vma_tested_on": "2030-01-09"}

    performance = performance_section(_heart_rate(beats), _references(references))

    assert performance.max_heart_rate_tested_on == dt.date(2030, 1, 5)
    assert performance.resting_heart_rate_tested_on == dt.date(2030, 1, 6)
    assert performance.lactate_threshold_tested_on == dt.date(2030, 1, 7)
    assert performance.coefficient_set == HEART_RATE.coefficient_set
    assert performance.threshold_power_tested_on is None
    assert performance.unreadable_values == [ProfileValue.THRESHOLD_POWER_TESTED_ON]
    assert performance.maximal_aerobic_speed_tested_on == dt.date(2030, 1, 9)
