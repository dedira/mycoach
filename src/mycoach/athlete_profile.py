"""What the coach reads about the athlete, by section, as the profile page shows it.

Each file is read with the model the coach reads it with, so the page never shows a
file the coach refuses as if it were fine. A value the athlete did not write is listed
missing with what it is used for, never filled in; a file the coach cannot read is named
by its section, with the values the coach needs that it lacks. The training references
are a free JSON object the planner reads whole, so each value the page shows is read
on its own, and one written in a form the coach cannot use is said not readable.
"""

import datetime as dt

from pydantic import BaseModel, ConfigDict, PositiveFloat, TypeAdapter

from mycoach.constraints import AthleteConstraints
from mycoach.profile_health import HealthSection
from mycoach.profile_interaction import InteractionSection
from mycoach.profile_performance import PerformanceSection
from mycoach.profile_reading import (
    DAY,
    JsonObject,
    SectionReading,
    StoredFile,
    key_reading,
    missing_values,
    not_written,
    unreadable_names,
)
from mycoach.profile_sports import ProfileSection
from mycoach.profile_value import ProfileValue
from mycoach.races import TargetRace, TargetRaces
from mycoach.training_zones import TrainingZonesSection

WEIGHT_KEY = "weight_kg"
"""Key of the weight, in kilograms, in the training references."""

WEIGHT_SET_ON_KEY = "weight_set_on"
"""Key of the day the weight was set, written `YYYY-MM-DD`, in the training references."""

WEIGHT: TypeAdapter[float] = TypeAdapter(PositiveFloat)
"""Reads the weight, a positive number of kilograms."""


class MorphologySection(SectionReading):
    """The athlete's body measurements.

    Attributes:
        weight_kg: Weight in kilograms; None when it cannot be shown.
        weight_set_on: The day the weight was set; None when not written or not readable.
    """

    weight_kg: float | None
    weight_set_on: dt.date | None


class GoalsSection(SectionReading):
    """The races the season is planned for.

    Attributes:
        races: The races, in the order of the file, soonest first once saved from the
            page; none when missing or unreadable.
        has_a_race: True when a race is an A race, around which the season's phases are
            laid out.
    """

    races: list[TargetRace]
    has_a_race: bool


class ConstraintsSection(SectionReading):
    """The athlete's commitments, availability, facilities and preferences.

    Attributes:
        constraints: The constraints; None when missing or unreadable.
    """

    constraints: AthleteConstraints | None


class AthleteProfile(BaseModel):
    """The eight sections of the profile, each holding values the coach reads or computes.

    Attributes:
        profile: The sports practised and the usual running volume.
        morphology: Body measurements.
        performance: Performance references.
        training_zones: Training zones computed from the performance references.
        goals: Target races.
        constraints: Constraints and availability.
        health: Body areas at risk.
        interaction: Interaction preferences.
    """

    model_config = ConfigDict(frozen=True)

    profile: ProfileSection
    morphology: MorphologySection
    performance: PerformanceSection
    training_zones: TrainingZonesSection
    goals: GoalsSection
    constraints: ConstraintsSection
    health: HealthSection
    interaction: InteractionSection


def morphology_section(references: StoredFile[JsonObject]) -> MorphologySection:
    """Build the Morphology section.

    Args:
        references: The training references.

    Returns:
        The section.
    """
    weight = key_reading(references, WEIGHT_KEY, WEIGHT)
    set_on = key_reading(references, WEIGHT_SET_ON_KEY, DAY)
    unreadable = {
        ProfileValue.WEIGHT: weight.is_unreadable,
        ProfileValue.WEIGHT_SET_ON: set_on.is_unreadable,
    }
    return MorphologySection(
        weight_kg=weight.value,
        weight_set_on=set_on.value,
        missing=[] if references.is_unreadable else not_written({ProfileValue.WEIGHT: weight}),
        unreadable_values=[value for value, is_unreadable in unreadable.items() if is_unreadable],
        unreadable_files=unreadable_names(references),
    )


def goals_section(races: StoredFile[TargetRaces]) -> GoalsSection:
    """Build the Goals section.

    Args:
        races: The races file.

    Returns:
        The section.
    """
    listed = [] if races.content is None else races.content.races
    return GoalsSection(
        races=listed,
        has_a_race=any(race.is_peak for race in listed),
        missing=[] if races.is_unreadable else missing_values({ProfileValue.RACES: listed or None}),
        unreadable_values=[],
        unreadable_files=unreadable_names(races),
    )


def constraints_section(constraints: StoredFile[AthleteConstraints]) -> ConstraintsSection:
    """Build the Constraints and availability section.

    Args:
        constraints: The constraints file.

    Returns:
        The section.
    """
    return ConstraintsSection(
        constraints=constraints.content,
        missing=[]
        if constraints.is_unreadable
        else missing_values({ProfileValue.CONSTRAINTS: constraints.content}),
        unreadable_values=[],
        unreadable_files=unreadable_names(constraints),
    )
