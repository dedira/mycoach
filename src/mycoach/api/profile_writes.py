"""Routes saving a section of the profile page.

Each answers the whole profile, read again after the edit, so the page shows what the
coach now reads. Saving the Morphology section asks for no replanning: no computation of
the plan reads the weight. Saving the Performance section asks for one of the rest of
the week when it has a plan: the efforts and the references the plan is built on changed.
Saving the Goals section asks for one too: the season the week belongs to changed.
Saving the sports of the Profile section asks for one: what the week aims at changed.
Saving the Constraints and availability section does as well: the days and the time
the week is planned in changed. Saving the Health section does too: the body areas the
week's prevention and caution aim at changed. Saving the Interaction preferences
section asks for none: the next text the coach writes follows them.
"""

from functools import partial
from http import HTTPStatus

from fastapi import APIRouter, Request

from mycoach.api.jobs import runner_of
from mycoach.api.writes import BUSY, FAILED, problems
from mycoach.application.constraints_writes import save_constraints
from mycoach.application.health_writes import save_health
from mycoach.application.interaction_writes import save_interaction
from mycoach.application.jobs import start_follow_up_replan
from mycoach.application.performance_writes import save_performance
from mycoach.application.profile_writes import save_goals, save_morphology
from mycoach.application.replan_on_save import replan_when_planned
from mycoach.application.sports_writes import save_sports
from mycoach.athlete_health import HealthEdit
from mycoach.athlete_interaction import InteractionEdit
from mycoach.athlete_profile import AthleteProfile
from mycoach.athlete_sports import SportsEdit
from mycoach.constraints_edit import ConstraintsEdit
from mycoach.goals_edit import GoalsEdit
from mycoach.profile_edits import MorphologyEdit, PerformanceEdit

UNREADABLE_FILE = (HTTPStatus.CONFLICT, "A file of the section cannot be read")
"""Answer of a save whose private file cannot be read."""

MORPHOLOGY_ERRORS = problems(
    UNREADABLE_FILE,
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The weight is missing or not a plausible weight"),
    BUSY,
    FAILED,
)
"""Error answers of saving the Morphology section."""

PERFORMANCE_ERRORS = problems(
    UNREADABLE_FILE,
    (
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "A reference is not plausible or tested after today, "
        "or the heart rates cannot be true together",
    ),
    BUSY,
    FAILED,
)
"""Error answers of saving the Performance section."""

GOALS_ERRORS = problems(
    UNREADABLE_FILE,
    (
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "A race lacks a field, holds one that cannot be true, is added or moved before today, "
        "or is listed twice",
    ),
    BUSY,
    FAILED,
)
"""Error answers of saving the Goals section."""

CONSTRAINTS_ERRORS = problems(
    UNREADABLE_FILE,
    (
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "A commitment, a day's availability, a facility or a preferred day is missing, "
        "cannot be true, or contradicts another",
    ),
    BUSY,
    FAILED,
)
"""Error answers of saving the Constraints and availability section."""

SPORTS_ERRORS = problems(
    UNREADABLE_FILE,
    (
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "A sport is listed twice, or its level does not match its role",
    ),
    BUSY,
    FAILED,
)
"""Error answers of saving the sports of the Profile section."""

HEALTH_ERRORS = problems(
    UNREADABLE_FILE,
    (
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "A body area is listed twice, its history is missing or too long, "
        "or its last episode is after today",
    ),
    BUSY,
    FAILED,
)
"""Error answers of saving the Health section."""

INTERACTION_ERRORS = problems(
    UNREADABLE_FILE,
    (HTTPStatus.UNPROCESSABLE_ENTITY, "An answer length or a rationale mode is not one offered"),
    BUSY,
    FAILED,
)
"""Error answers of saving the Interaction preferences section."""


def profile_write_routes() -> APIRouter:
    """Build the routes saving a section of the profile.

    Returns:
        A router holding them, without the version prefix.
    """
    router = APIRouter()
    router.add_api_route(
        "/profile/morphology",
        save_morphology_section,
        methods=["PUT"],
        response_model=AthleteProfile,
        responses=MORPHOLOGY_ERRORS,
    )
    router.add_api_route(
        "/profile/performance",
        save_performance_section,
        methods=["PUT"],
        response_model=AthleteProfile,
        responses=PERFORMANCE_ERRORS,
    )
    router.add_api_route(
        "/profile/goals",
        save_goals_section,
        methods=["PUT"],
        response_model=AthleteProfile,
        responses=GOALS_ERRORS,
    )
    router.add_api_route(
        "/profile/constraints",
        save_constraints_section,
        methods=["PUT"],
        response_model=AthleteProfile,
        responses=CONSTRAINTS_ERRORS,
    )
    router.add_api_route(
        "/profile/sports",
        save_sports_section,
        methods=["PUT"],
        response_model=AthleteProfile,
        responses=SPORTS_ERRORS,
    )
    router.add_api_route(
        "/profile/health",
        save_health_section,
        methods=["PUT"],
        response_model=AthleteProfile,
        responses=HEALTH_ERRORS,
    )
    router.add_api_route(
        "/profile/interaction",
        save_interaction_section,
        methods=["PUT"],
        response_model=AthleteProfile,
        responses=INTERACTION_ERRORS,
    )
    return router


def save_morphology_section(edit: MorphologyEdit) -> AthleteProfile:
    """Save the athlete's weight, set today.

    Args:
        edit: The Morphology section as the athlete saves it.

    Returns:
        The profile, read again.
    """
    return save_morphology(edit)


def save_performance_section(edit: PerformanceEdit, request: Request) -> AthleteProfile:
    """Save the athlete's performance references, then replan the rest of the week.

    Args:
        edit: The Performance section as the athlete saves it.
        request: The request, for the application's jobs.

    Returns:
        The profile, read again.
    """
    return replan_when_planned(
        partial(save_performance, edit), partial(start_follow_up_replan, runner_of(request))
    )


def save_goals_section(edit: GoalsEdit, request: Request) -> AthleteProfile:
    """Save the athlete's target races, then replan the rest of the week.

    Args:
        edit: The Goals section as the athlete saves it.
        request: The request, for the application's jobs.

    Returns:
        The profile, read again.
    """
    return replan_when_planned(
        partial(save_goals, edit), partial(start_follow_up_replan, runner_of(request))
    )


def save_constraints_section(edit: ConstraintsEdit, request: Request) -> AthleteProfile:
    """Save the athlete's commitments, availability and facilities, then replan the week.

    Args:
        edit: The Constraints and availability section as the athlete saves it.
        request: The request, for the application's jobs.

    Returns:
        The profile, read again.
    """
    return replan_when_planned(
        partial(save_constraints, edit), partial(start_follow_up_replan, runner_of(request))
    )


def save_sports_section(edit: SportsEdit, request: Request) -> AthleteProfile:
    """Save the athlete's sports, each with its role and level, then replan the week.

    Args:
        edit: The sports of the Profile section as the athlete saves them.
        request: The request, for the application's jobs.

    Returns:
        The profile, read again.
    """
    return replan_when_planned(
        partial(save_sports, edit), partial(start_follow_up_replan, runner_of(request))
    )


def save_health_section(edit: HealthEdit, request: Request) -> AthleteProfile:
    """Save the athlete's body areas at risk, then replan the week.

    Args:
        edit: The Health section as the athlete saves it.
        request: The request, for the application's jobs.

    Returns:
        The profile, read again.
    """
    return replan_when_planned(
        partial(save_health, edit), partial(start_follow_up_replan, runner_of(request))
    )


def save_interaction_section(edit: InteractionEdit) -> AthleteProfile:
    """Save how the athlete likes the coach to talk to them; nothing is planned again.

    Args:
        edit: The Interaction preferences section as the athlete saves it.

    Returns:
        The profile, read again.
    """
    return save_interaction(edit)
