"""Coaching rules: the numbers of `knowledge/rules/`, read and validated, never hard-coded.

Each rule file names the knowledge card that justifies its values. A rule that does not
match its expected shape stops the program instead of being guessed.
"""

import tomllib
from enum import StrEnum
from pathlib import Path
from typing import ClassVar, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveFloat,
    PositiveInt,
    ValidationError,
    model_validator,
)

from mycoach.errors import ConfigurationError
from mycoach.facts import MAX_EFFORT, Intensity


class Evidence(StrEnum):
    """Evidence level of a rule, as defined in `knowledge/README.md`."""

    STRONG = "strong"
    MODERATE = "moderate"
    LIMITED = "limited"
    PRACTICE = "practice"


class Rule(BaseModel):
    """What every rule file states about itself.

    Attributes:
        id: Same as the file name, without extension.
        card: Knowledge card the values come from.
        evidence: Evidence level of the values.
        summary: What the rule does.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    FILE_NAME: ClassVar[str]
    """Name of the rule file, without extension. Set by each rule."""

    id: str
    card: str
    evidence: Evidence
    summary: str

    @classmethod
    def load(cls, rules_dir: Path) -> Self:
        """Read and validate this rule from its file.

        Args:
            rules_dir: Folder of the rule files, such as `knowledge/rules`.

        Returns:
            The rule.

        Raises:
            ConfigurationError: The file is missing, is not TOML or does not match.
        """
        path = rules_dir / f"{cls.FILE_NAME}.toml"
        try:
            values = tomllib.loads(path.read_text(encoding="utf-8"))
            return cls.model_validate(values)
        except (OSError, tomllib.TOMLDecodeError, ValidationError) as error:
            raise ConfigurationError(f"Invalid coaching rule {path}: {error}") from error


class EffortAnchor(BaseModel):
    """The effort a verbal level stands for, with the range it may cover.

    Attributes:
        rpe: Effort used for the level.
        lowest_rpe: Lowest effort the level may mean.
        highest_rpe: Highest effort the level may mean.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    rpe: NonNegativeInt = Field(le=MAX_EFFORT)
    lowest_rpe: NonNegativeInt = Field(le=MAX_EFFORT)
    highest_rpe: NonNegativeInt = Field(le=MAX_EFFORT)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        """Require lowest <= rpe <= highest.

        Returns:
            The anchor, unchanged.

        Raises:
            ValueError: The range does not contain the effort.
        """
        if not self.lowest_rpe <= self.rpe <= self.highest_rpe:
            raise ValueError("rpe must lie between lowest_rpe and highest_rpe")
        return self


class EffortRange(BaseModel):
    """The efforts of the 0 to 10 scale that one level covers.

    Attributes:
        band: The level.
        lowest: Its lowest effort.
        highest: Its highest effort.
    """

    model_config = ConfigDict(frozen=True)

    band: Intensity
    lowest: NonNegativeInt = Field(le=MAX_EFFORT)
    highest: NonNegativeInt = Field(le=MAX_EFFORT)


class RpeCategoryAnchors(Rule):
    """Effort used when the athlete gives only a level."""

    FILE_NAME = "rpe-category-anchors"

    easy: EffortAnchor
    moderate: EffortAnchor
    high: EffortAnchor
    maximal: EffortAnchor

    def for_intensity(self, intensity: Intensity) -> EffortAnchor:
        """Find the anchor of a level.

        Args:
            intensity: The athlete's level.

        Returns:
            Its anchor.
        """
        anchors = {
            Intensity.EASY: self.easy,
            Intensity.MODERATE: self.moderate,
            Intensity.HIGH: self.high,
            Intensity.MAXIMAL: self.maximal,
        }
        return anchors[intensity]

    def ranges(self) -> list[EffortRange]:
        """List the efforts each level covers, from the lightest level to the hardest.

        Returns:
            One range per level.
        """
        return [
            EffortRange(
                band=intensity,
                lowest=self.for_intensity(intensity).lowest_rpe,
                highest=self.for_intensity(intensity).highest_rpe,
            )
            for intensity in Intensity
        ]

    def band_of(self, effort: int) -> Intensity | None:
        """Find the level whose range holds an effort.

        Args:
            effort: An effort on the 0 to 10 scale.

        Returns:
            The level, None when no range holds it, such as 0 for a rest.
        """
        levels = [i for i in Intensity if self._range(i, effort)]
        return levels[0] if levels else None

    def _range(self, intensity: Intensity, effort: int) -> bool:
        """Tell whether a level's range holds an effort.

        Args:
            intensity: The level.
            effort: The effort.

        Returns:
            True when the effort lies in the level's range.
        """
        anchor = self.for_intensity(intensity)
        return anchor.lowest_rpe <= effort <= anchor.highest_rpe


class RunningSessionSpike(Rule):
    """When a run (running or trail, not hiking) is flagged as much longer than recent ones."""

    FILE_NAME = "running-session-spike"

    distance_ratio: PositiveFloat = Field(gt=1)
    lookback_days: PositiveInt


class LoadWindows(Rule):
    """Windows over which each load channel is summed."""

    FILE_NAME = "load-windows"

    short_days: PositiveInt
    long_days: PositiveInt

    @model_validator(mode="after")
    def _short_before_long(self) -> Self:
        """Require the short window to be shorter.

        Returns:
            The rule, unchanged.

        Raises:
            ValueError: The short window is not shorter.
        """
        if self.short_days >= self.long_days:
            raise ValueError("short_days must be below long_days")
        return self


class TrimpCoefficients(BaseModel):
    """One coefficient set of the Banister training impulse.

    Attributes:
        weight: Factor before the exponential.
        exponent: Factor of the heart rate reserve fraction in the exponential.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    weight: PositiveFloat
    exponent: PositiveFloat


class CoefficientSet(StrEnum):
    """Which Banister coefficient set applies to the athlete."""

    MALE = "male"
    FEMALE = "female"


class BanisterTrimp(Rule):
    """Coefficients of the Banister training impulse."""

    FILE_NAME = "banister-trimp"

    male: TrimpCoefficients
    female: TrimpCoefficients

    def coefficients(self, coefficient_set: CoefficientSet) -> TrimpCoefficients:
        """Find the coefficients of a set.

        Args:
            coefficient_set: The athlete's set.

        Returns:
            Its coefficients.
        """
        return self.male if coefficient_set is CoefficientSet.MALE else self.female


class HeartRateReserveEffortBands(Rule):
    """Fractions of heart rate reserve placing an average heart rate in an effort band."""

    FILE_NAME = "heart-rate-reserve-effort-bands"

    moderate_from_reserve_fraction: float = Field(gt=0, lt=1)
    unknown_without_threshold_from_reserve_fraction: float = Field(gt=0, lt=1)
    maximal_from_reserve_fraction: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def _in_order(self) -> Self:
        """Require the bounds from the lightest band to the hardest.

        Returns:
            The rule, unchanged.

        Raises:
            ValueError: A bound is not above the one before it.
        """
        _require_increasing(
            "heart rate reserve",
            self.moderate_from_reserve_fraction,
            self.unknown_without_threshold_from_reserve_fraction,
            self.maximal_from_reserve_fraction,
        )
        return self


class ThresholdPowerEffortBands(Rule):
    """Fractions of threshold power placing a ride's normalized power in an effort band."""

    FILE_NAME = "threshold-power-effort-bands"

    moderate_above_threshold_fraction: PositiveFloat
    high_above_threshold_fraction: PositiveFloat
    maximal_above_threshold_fraction: PositiveFloat

    @model_validator(mode="after")
    def _in_order(self) -> Self:
        """Require the bounds from the lightest band to the hardest.

        Returns:
            The rule, unchanged.

        Raises:
            ValueError: A bound is not above the one before it.
        """
        _require_increasing(
            "threshold power",
            self.moderate_above_threshold_fraction,
            self.high_above_threshold_fraction,
            self.maximal_above_threshold_fraction,
        )
        return self


class AerobicSpeedEffortBands(Rule):
    """Fractions of maximal aerobic speed placing a flat run's speed in an effort band."""

    FILE_NAME = "aerobic-speed-effort-bands"

    moderate_from_speed_fraction: PositiveFloat
    high_from_speed_fraction: PositiveFloat
    maximal_from_speed_fraction: PositiveFloat
    flat_up_to_gain_m_per_km: PositiveFloat

    @model_validator(mode="after")
    def _in_order(self) -> Self:
        """Require the bounds from the lightest band to the hardest.

        Returns:
            The rule, unchanged.

        Raises:
            ValueError: A bound is not above the one before it.
        """
        _require_increasing(
            "maximal aerobic speed",
            self.moderate_from_speed_fraction,
            self.high_from_speed_fraction,
            self.maximal_from_speed_fraction,
        )
        return self


def _require_increasing(name: str, *bounds: float) -> None:
    """Require the bounds of effort bands to increase strictly.

    Args:
        name: What the bounds are fractions of, for the error.
        bounds: The bounds, from the lightest band to the hardest.

    Raises:
        ValueError: A bound is not above the one before it.
    """
    if list(bounds) != sorted(set(bounds)):
        raise ValueError(f"the {name} bounds must increase")


class LoadRules(BaseModel):
    """Every rule the load engine applies.

    Attributes:
        anchors: Efforts of verbal levels.
        spike: Flag on runs.
        windows: Summing windows.
        trimp: Banister coefficients.
        heart_rate_bands: Effort bands of an average heart rate.
        power_bands: Effort bands of a ride's normalized power.
        speed_bands: Effort bands of a flat run's speed.
    """

    model_config = ConfigDict(frozen=True)

    anchors: RpeCategoryAnchors
    spike: RunningSessionSpike
    windows: LoadWindows
    trimp: BanisterTrimp
    heart_rate_bands: HeartRateReserveEffortBands
    power_bands: ThresholdPowerEffortBands
    speed_bands: AerobicSpeedEffortBands

    @classmethod
    def load(cls, rules_dir: Path) -> LoadRules:
        """Read every load rule.

        Args:
            rules_dir: Folder of the rule files.

        Returns:
            The rules.

        Raises:
            ConfigurationError: A rule file is missing or invalid.
        """
        return cls(
            anchors=RpeCategoryAnchors.load(rules_dir),
            spike=RunningSessionSpike.load(rules_dir),
            windows=LoadWindows.load(rules_dir),
            trimp=BanisterTrimp.load(rules_dir),
            heart_rate_bands=HeartRateReserveEffortBands.load(rules_dir),
            power_bands=ThresholdPowerEffortBands.load(rules_dir),
            speed_bands=AerobicSpeedEffortBands.load(rules_dir),
        )
