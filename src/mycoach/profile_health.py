"""The Health section of the profile page: each body area at risk, read from the health file."""

from mycoach.athlete_health import AthleteHealth, RiskArea
from mycoach.profile_reading import SectionReading, StoredFile, missing_values, unreadable_names
from mycoach.profile_value import ProfileValue


class HealthSection(SectionReading):
    """The body areas the coach keeps its prevention and caution on.

    Attributes:
        areas: Each body area at risk; none when not saved or unreadable.
    """

    areas: list[RiskArea]


def health_section(health: StoredFile[AthleteHealth]) -> HealthSection:
    """Build the Health section.

    Args:
        health: The health file.

    Returns:
        The section.
    """
    listed = [] if health.content is None else health.content.areas
    return HealthSection(
        areas=listed,
        missing=[]
        if health.is_unreadable
        else missing_values({ProfileValue.HEALTH: listed or None}),
        unreadable_values=[],
        unreadable_files=unreadable_names(health),
    )
