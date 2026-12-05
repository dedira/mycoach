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
        "- The athlete prefers detailed answers: description may be longer than short, "
        "with every block of the session, its targets and a feel cue; title stays short."
    ),
}
"""The line said for each answer length."""

RATIONALE_LINES: dict[RationaleMode, str] = {
    RationaleMode.ALWAYS: (
        "- The athlete wants the reasons every time: rationale uses its sentence limit to "
        "give the why of what it says."
    ),
    RationaleMode.ON_DEMAND: (
        "- The athlete asks for the reasons when they want them: rationale says only its "
        "main point and why, in one or two sentences."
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
