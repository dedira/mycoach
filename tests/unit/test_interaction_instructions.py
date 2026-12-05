"""Unit tests of the preferences read from the file and the lines they add to a model request."""

from mycoach.athlete_interaction import (
    AnswerLength,
    AthleteInteraction,
    InteractionEdit,
    RationaleMode,
    preferences_of,
)
from mycoach.interaction_instructions import (
    ANSWER_LENGTH_LINES,
    RATIONALE_LINES,
    with_preferences,
)

INSTRUCTIONS = "Plan the week.\n"
"""An invented system message."""


def test_no_preference_leaves_the_message_as_it_was() -> None:
    """A request without preferences is the one it always was."""
    assert with_preferences(INSTRUCTIONS, None) == INSTRUCTIONS


def test_each_preference_adds_its_line() -> None:
    """The answer length and the rationale mode each add their line, in that order."""
    preferences = InteractionEdit(
        answer_length=AnswerLength.DETAILED, rationale=RationaleMode.ON_DEMAND
    )
    assert with_preferences(INSTRUCTIONS, preferences) == (
        f"{INSTRUCTIONS}{ANSWER_LENGTH_LINES[AnswerLength.DETAILED]}\n"
        f"{RATIONALE_LINES[RationaleMode.ON_DEMAND]}\n"
    )


def test_every_choice_has_a_line() -> None:
    """No answer length or rationale mode is offered without its line."""
    assert set(ANSWER_LENGTH_LINES) == set(AnswerLength)
    assert set(RATIONALE_LINES) == set(RationaleMode)


def test_the_preferences_of_a_file_leave_its_version_out() -> None:
    """The preferences read from the file are the edit alone, without the file's version."""
    saved = AthleteInteraction(
        schema_version=1, answer_length=AnswerLength.SHORT, rationale=RationaleMode.ALWAYS
    )

    preferences = preferences_of(saved)

    assert type(preferences) is InteractionEdit
    assert preferences.model_dump() == {"answer_length": "short", "rationale": "always"}
