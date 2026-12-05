"""Settings every test shares.

The sports, health and interaction files are pointed at missing files of the test's own
folder, so no test reads or writes the athlete's real ones; a scenario that needs one
names its own.
"""

from pathlib import Path

import pytest

from mycoach.application.settings import HEALTH_ENV, INTERACTION_ENV, SPORTS_ENV


@pytest.fixture(autouse=True)
def no_real_private_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the sports, health and interaction files at missing files of the test's folder.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    monkeypatch.setenv(SPORTS_ENV, str(tmp_path / "absent" / "sports.json"))
    monkeypatch.setenv(HEALTH_ENV, str(tmp_path / "absent" / "health.json"))
    monkeypatch.setenv(INTERACTION_ENV, str(tmp_path / "absent" / "interaction.json"))
