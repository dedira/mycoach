"""The run spike rule, in one place: a run much longer than the longest run before it.

Used on recorded runs by the load engine and on planned runs by the guardrails. Runs of
the same day are not compared with each other: the look-back window ends the day before.
A run with no earlier run in its window has no reference: it is reported as such, never
silently accepted.
"""

import datetime as dt
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, PositiveFloat

from mycoach.rules import RunningSessionSpike


class DatedRun(BaseModel):
    """A run, recorded or planned.

    Attributes:
        day: Its day.
        distance_km: Its distance.
        label: What identifies it, such as an activity id or a planned title.
    """

    model_config = ConfigDict(frozen=True)

    day: dt.date
    distance_km: PositiveFloat
    label: str


class RunCheck(BaseModel):
    """The spike check of one run.

    Attributes:
        run: The run.
        previous_longest_km: Longest run in its look-back window, None without any.
        is_spike: True when it is longer than the rule's ratio times that run.
    """

    model_config = ConfigDict(frozen=True)

    run: DatedRun
    previous_longest_km: PositiveFloat | None
    is_spike: bool


def check_runs(
    runs: Sequence[DatedRun], checked: Sequence[DatedRun], rule: RunningSessionSpike
) -> list[RunCheck]:
    """Check runs against the longest run of the days before each.

    Args:
        runs: Every run that may serve as reference.
        checked: The runs to check, also counted as references for later ones.
        rule: The spike rule.

    Returns:
        One check per checked run, in the order given.
    """
    every = [*runs, *checked]
    results: list[RunCheck] = []
    for run in checked:
        start = run.day - dt.timedelta(days=rule.lookback_days)
        earlier = [r.distance_km for r in every if start <= r.day < run.day]
        longest = max(earlier) if earlier else None
        is_spike = longest is not None and run.distance_km > rule.distance_ratio * longest
        results.append(RunCheck(run=run, previous_longest_km=longest, is_spike=is_spike))
    return results
