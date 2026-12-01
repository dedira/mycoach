"""The athlete's threshold power and maximal aerobic speed, kept in `private/`.

They are read from the athlete's training references, a file the athlete writes and the
coach also shows the model whole. Only the two values the effort estimate needs are
read here, and typed; the other keys of the file are left to their own readers.
"""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, PositiveFloat, ValidationError

from mycoach.errors import ConfigurationError


class PerformanceReferences(BaseModel):
    """References the effort estimate places power and speed against.

    Attributes:
        ftp_w: Functional threshold power in watts; None when the athlete wrote none.
        vma_kmh: Maximal aerobic speed in kilometres per hour; None when the athlete
            wrote none.
    """

    model_config = ConfigDict(frozen=True, extra="ignore")

    ftp_w: PositiveFloat | None = None
    vma_kmh: PositiveFloat | None = None

    @classmethod
    def load(cls, path: Path) -> PerformanceReferences | None:
        """Read the two references from the athlete's training references, if written.

        Args:
            path: JSON object holding, among other keys, `"ftp_w"` and `"vma_kmh"`.

        Returns:
            The references, or None when the file does not exist: no effort is then
            estimated from power or speed, never from guessed values.

        Raises:
            ConfigurationError: The file exists but cannot be read, or a reference is
                not a positive number. Its values are not quoted.
        """
        if not path.is_file():
            return None
        try:
            return cls.model_validate_json(path.read_text(encoding="utf-8"))
        except OSError as error:
            raise ConfigurationError(f"Unreadable training references {path}: {error}") from None
        except ValidationError as error:
            raise ConfigurationError(
                f"Invalid training references {path}: {error.error_count()} errors"
            ) from None
