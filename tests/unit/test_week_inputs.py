"""Unit tests for telling which inputs of a week changed while a version was asked for."""

from mycoach.application.week_inputs import ChangedInput, WeekInputs
from mycoach.athlete_health import AthleteHealth
from mycoach.athlete_sports import AthleteSports
from mycoach.constraints import AthleteConstraints
from tests.fixtures.planning import constraints_document


def _inputs(
    this_week_version: int | None,
    sports: AthleteSports | None = None,
    health: AthleteHealth | None = None,
) -> WeekInputs:
    """Build inputs with the same constraints, facts and activities, and a plan version.

    The inputs are set without reading any file, since only the comparison is tested.

    Args:
        this_week_version: Version of the current week's plan read.
        sports: The sports file read, none by default.
        health: The health file read, none by default.

    Returns:
        The inputs.
    """
    inputs = WeekInputs.__new__(WeekInputs)
    inputs.constraints = AthleteConstraints.model_validate(constraints_document())
    inputs.facts = []
    inputs.activities = []
    inputs.this_week_version = this_week_version
    inputs.sports = sports
    inputs.health = health
    return inputs


def test_a_new_version_of_the_current_week_is_a_changed_input() -> None:
    """A replanning stored meanwhile changes the plan the history read."""
    assert _inputs(2).changes_since(_inputs(1)) == (ChangedInput.PLAN,)


def test_the_same_inputs_have_not_changed() -> None:
    """Nothing changed, nothing is said."""
    assert _inputs(1).changes_since(_inputs(1)) == ()


def test_sports_saved_meanwhile_are_a_changed_input() -> None:
    """The guardrails read the sports, so a save of them meanwhile is said."""
    sports = AthleteSports.model_validate(
        {
            "schema_version": 1,
            "sports": [{"sport": "road_cycling", "role": "not_practised", "level": None}],
        }
    )

    assert _inputs(1, sports).changes_since(_inputs(1)) == (ChangedInput.SPORTS,)


def test_health_saved_meanwhile_is_a_changed_input() -> None:
    """The guardrails read the painful areas, so a save of the health meanwhile is said."""
    health = AthleteHealth.model_validate(
        {
            "schema_version": 1,
            "areas": [
                {
                    "area": "ankle",
                    "history": "invented sprain",
                    "status": "painful",
                    "last_episode": "2030-01-14",
                }
            ],
        }
    )

    assert _inputs(1, health=health).changes_since(_inputs(1)) == (ChangedInput.HEALTH,)
