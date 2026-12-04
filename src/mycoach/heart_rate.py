"""The athlete's heart rate parameters, kept in `private/` because they are personal."""

import datetime as dt
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, PositiveInt, ValidationError, model_validator

from mycoach.errors import ConfigurationError
from mycoach.rules import CoefficientSet


class HeartRateProfile(BaseModel):
    """Parameters the heart rate cross-check and the effort estimate need.

    Attributes:
        max_bpm: Maximum heart rate.
        resting_bpm: Resting heart rate.
        coefficient_set: Banister coefficient set that applies to the athlete.
        lactate_threshold_bpm: Heart rate at the lactate threshold, from which an
            average heart rate counts as a high effort; None when unknown.
        max_bpm_tested_on: The day the maximum was tested; None when not recorded.
        resting_bpm_tested_on: The day the resting heart rate was measured; None when
            not recorded.
        lactate_threshold_bpm_tested_on: The day the lactate threshold was tested; None
            when not recorded.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    max_bpm: PositiveInt
    resting_bpm: PositiveInt
    coefficient_set: CoefficientSet
    lactate_threshold_bpm: PositiveInt | None = None
    max_bpm_tested_on: dt.date | None = None
    resting_bpm_tested_on: dt.date | None = None
    lactate_threshold_bpm_tested_on: dt.date | None = None

    @model_validator(mode="after")
    def _resting_below_max(self) -> Self:
        """Require a resting heart rate below the maximum.

        Returns:
            The profile, unchanged.

        Raises:
            ValueError: The resting heart rate is not below the maximum.
        """
        if self.resting_bpm >= self.max_bpm:
            raise ValueError("resting_bpm must be below max_bpm")
        threshold = self.lactate_threshold_bpm
        is_threshold_inside = threshold is None or self.resting_bpm < threshold < self.max_bpm
        if not is_threshold_inside:
            raise ValueError("lactate_threshold_bpm must lie between resting_bpm and max_bpm")
        return self

    def reserve_fraction(self, bpm: float) -> float:
        """Place a heart rate in the athlete's heart rate reserve.

        Args:
            bpm: The heart rate.

        Returns:
            0 at the resting heart rate, 1 at the maximum; outside that range for a heart
            rate outside the profile.
        """
        return (bpm - self.resting_bpm) / (self.max_bpm - self.resting_bpm)

    @classmethod
    def load(cls, path: Path) -> HeartRateProfile | None:
        """Read the profile file, if the athlete wrote one.

        Args:
            path: JSON file shaped like
                `{"max_bpm": ..., "resting_bpm": ..., "coefficient_set": "male"}`, with
                an optional `"lactate_threshold_bpm"`.

        Returns:
            The profile, or None when the file does not exist: the cross-check is then
            reported as off and no effort is estimated, never from guessed values.

        Raises:
            ConfigurationError: The file exists but cannot be read or is invalid. Its values
                are not quoted.
        """
        if not path.is_file():
            return None
        try:
            return cls.model_validate_json(path.read_text(encoding="utf-8"))
        except OSError as error:
            raise ConfigurationError(f"Unreadable heart rate profile {path}: {error}") from None
        except ValidationError as error:
            raise ConfigurationError(
                f"Invalid heart rate profile {path}: {error.error_count()} errors"
            ) from None
