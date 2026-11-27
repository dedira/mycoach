"""Today operation: what is due when the athlete opens the coach.

For now, what is due is the debrief of the recent activities whose effort is unknown.
"""

from pydantic import BaseModel, ConfigDict

from mycoach.application.settings import rules_directory
from mycoach.application.training import current_summary
from mycoach.debrief import Debrief, pending_debriefs
from mycoach.load import LoadSummary
from mycoach.rules import EffortRange, RpeCategoryAnchors


class DueToday(BaseModel):
    """What is due today.

    Attributes:
        summary: The load up to today.
        debrief: The activities waiting for an effort.
        effort_bands: The efforts of the 0 to 10 scale each level covers, so a client
            shows an effort's level as the coach counts it.
    """

    model_config = ConfigDict(frozen=True)

    summary: LoadSummary
    debrief: Debrief
    effort_bands: list[EffortRange]


def due_today() -> DueToday:
    """Find what is due today.

    Returns:
        The load and the debrief.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    summary = current_summary()
    bands = RpeCategoryAnchors.load(rules_directory()).ranges()
    return DueToday(summary=summary, debrief=pending_debriefs(summary), effort_bands=bands)
