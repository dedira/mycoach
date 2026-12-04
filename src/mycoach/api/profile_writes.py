"""Routes saving a section of the profile page.

Each answers the whole profile, read again after the edit, so the page shows what the
coach now reads. Saving the Morphology section asks for no replanning: no computation of
the plan reads the weight.
"""

from http import HTTPStatus

from fastapi import APIRouter

from mycoach.api.writes import BUSY, FAILED, problems
from mycoach.application.profile_writes import save_morphology
from mycoach.athlete_profile import AthleteProfile
from mycoach.profile_edits import MorphologyEdit

UNREADABLE_FILE = (
    HTTPStatus.CONFLICT,
    "The section's file cannot be read, or changed while it was being saved",
)
"""Answer of a save whose private file cannot be read or changed meanwhile."""

MORPHOLOGY_ERRORS = problems(
    UNREADABLE_FILE,
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The weight is missing or not a plausible weight"),
    BUSY,
    FAILED,
)
"""Error answers of saving the Morphology section."""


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
    return router


def save_morphology_section(edit: MorphologyEdit) -> AthleteProfile:
    """Save the athlete's weight, set today.

    Args:
        edit: The Morphology section as the athlete saves it.

    Returns:
        The profile, read again.
    """
    return save_morphology(edit)
