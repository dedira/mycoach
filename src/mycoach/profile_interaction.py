"""The Interaction preferences section of the profile page, read from the interaction file."""

from mycoach.athlete_interaction import AthleteInteraction, InteractionEdit, preferences_of
from mycoach.profile_reading import SectionReading, StoredFile, missing_values, unreadable_names
from mycoach.profile_value import ProfileValue


class InteractionSection(SectionReading):
    """How the athlete likes the coach to talk to them.

    Attributes:
        preferences: The answer length and rationale mode; None when not saved or unreadable.
    """

    preferences: InteractionEdit | None


def interaction_section(interaction: StoredFile[AthleteInteraction]) -> InteractionSection:
    """Build the Interaction preferences section.

    Args:
        interaction: The interaction file.

    Returns:
        The section.
    """
    preferences = preferences_of(interaction.content)
    said = {ProfileValue.INTERACTION: preferences}
    return InteractionSection(
        preferences=preferences,
        missing=[] if interaction.is_unreadable else missing_values(said),
        unreadable_values=[],
        unreadable_files=unreadable_names(interaction),
    )
