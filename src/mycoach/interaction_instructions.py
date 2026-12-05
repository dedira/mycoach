"""The lines a model request whose text the athlete reads gets from their preferences.

They are added to the end of the task's system message only when the athlete saved
preferences, so a request without them is the one it always was.
"""

from mycoach.athlete_interaction import AnswerLength, InteractionEdit, RationaleMode

ANSWER_LENGTH_LINES: dict[AnswerLength, str] = {
    AnswerLength.SHORT: (
        "- The athlete prefers short answers: keep title, purpose and description to the "
        "essentials, the reason first."
    ),
    AnswerLength.DETAILED: (
        "- The athlete prefers detailed answers: give each description its full structure, "
        "its targets and a feel cue."
    ),
}
"""The line said for each answer length."""

RATIONALE_LINES: dict[RationaleMode, str] = {
    RationaleMode.ALWAYS: (
        "- The athlete wants the reasons every time: rationale explains each choice of the "
        "week, within its sentence limit."
    ),
    RationaleMode.ON_DEMAND: (
        "- The athlete asks for the reasons when they want them: rationale gives the intent "
        "of the week in one sentence."
    ),
}
"""The line said for each rationale mode."""


def with_preferences(instructions: str, preferences: InteractionEdit | None) -> str:
    """Add the athlete's preferences to the system message of a task.

    Args:
        instructions: The system message of the task.
        preferences: The athlete's preferences, None when not saved.

    Returns:
        The system message, unchanged when no preference is saved.
    """
    if preferences is None:
        return instructions
    lines = [ANSWER_LENGTH_LINES[preferences.answer_length], RATIONALE_LINES[preferences.rationale]]
    return instructions + "\n".join(lines) + "\n"
