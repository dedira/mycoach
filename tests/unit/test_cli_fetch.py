"""Unit tests for command line argument validation."""

import pytest

from mycoach.cli.fetch import main


def test_since_after_until_is_rejected() -> None:
    """An inverted window stops before any call to the activity source."""
    with pytest.raises(SystemExit) as stop:
        main(["--since", "2026-11-20", "--until", "2026-11-01"])

    assert stop.value.code == 2
