"""Read an optional private file of the profile into its typed record."""

from pathlib import Path

from pydantic import BaseModel, ValidationError

from mycoach.errors import ConfigurationError


def load_optional[Record: BaseModel](model: type[Record], path: Path, name: str) -> Record | None:
    """Read a private file the athlete may not have saved yet.

    Args:
        model: The record the file holds.
        path: The athlete's private JSON file.
        name: What the file is, such as "sports", said when it cannot be read.

    Returns:
        The record, or None when the file does not exist.

    Raises:
        ConfigurationError: The file exists but cannot be read or is invalid.
    """
    if not path.is_file():
        return None
    try:
        return model.model_validate_json(path.read_bytes())
    except (OSError, ValidationError) as error:
        raise ConfigurationError(f"Unreadable {name} file {path.name}") from error
