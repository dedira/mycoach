"""What the say command answered, shared by the scenario steps that send messages."""

from dataclasses import dataclass


@dataclass
class SayRun:
    """One message sent to the coach and what the command answered.

    Attributes:
        text: The message.
        exit_code: Exit code of the command.
        output: Standard output.
        errors: Standard error.
    """

    text: str = ""
    exit_code: int | None = None
    output: str = ""
    errors: str = ""
