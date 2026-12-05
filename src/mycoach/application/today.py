"""Today operation: what is due when the athlete opens the coach.

What is due is the brief of the day, from the latest version of the current week, and
the debrief of the recent activities whose effort is unknown.
"""

import datetime as dt

from pydantic import BaseModel, ConfigDict

from mycoach.application.settings import data_directory, health_path, rules_directory, write_lock
from mycoach.application.training import current_summary
from mycoach.athlete_health import AthleteHealth
from mycoach.brief import TodayBrief, brief_of
from mycoach.debrief import Debrief, pending_debriefs
from mycoach.journal import LocalJournal
from mycoach.load import LoadSummary
from mycoach.pain_check_ins import PainCheckIn, due_check_ins
from mycoach.plan_store import LocalPlanStore
from mycoach.planning_rules import ConservativeMode, PlanningRules
from mycoach.rules import EffortRange, RpeCategoryAnchors
from mycoach.week_plan import week_start_of


class DueToday(BaseModel):
    """What is due today.

    Attributes:
        summary: The load up to today.
        brief: Today's sessions in the latest version of the week, and why; None when
            the current week has no plan.
        debrief: The activities waiting for an effort.
        effort_bands: The efforts of the 0 to 10 scale each level covers, so a client
            shows an effort's level as the coach counts it.
        pain_check_ins: The painful body areas the coach asks about today.
    """

    model_config = ConfigDict(frozen=True)

    summary: LoadSummary
    brief: TodayBrief | None
    debrief: Debrief
    effort_bands: list[EffortRange]
    pain_check_ins: list[PainCheckIn]


def due_today() -> DueToday:
    """Find what is due today.

    Returns:
        The load, the brief, the debrief and the check-ins on painful areas.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    summary = current_summary()
    rules_dir = rules_directory()
    bands = RpeCategoryAnchors.load(rules_dir).ranges()
    today = dt.datetime.now().astimezone().date()
    stored = LocalPlanStore(data_directory(), write_lock()).latest(week_start_of(today))
    brief = (
        None
        if stored is None
        else brief_of(
            stored,
            today,
            summary.sessions,
            LocalJournal(data_directory(), write_lock()).facts(),
            PlanningRules.load(rules_dir),
        )
    )
    return DueToday(
        summary=summary,
        brief=brief,
        debrief=pending_debriefs(summary),
        effort_bands=bands,
        pain_check_ins=due_check_ins(
            AthleteHealth.load(health_path()), today, ConservativeMode.load(rules_dir)
        ),
    )
