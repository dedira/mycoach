"""What the simulated Mistral of the functional tests does, shared by their step modules."""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class SimulatedMistral:
    """What the simulated Mistral answers.

    Attributes:
        is_unavailable: True to answer every request with the recorded rate limit error.
        requests: How many requests it answered.
        while_answering: What the athlete does while the next request is answered, then
            None; it runs once, before the answer is sent.
    """

    is_unavailable: bool = False
    requests: int = 0
    while_answering: Callable[[], None] | None = None
