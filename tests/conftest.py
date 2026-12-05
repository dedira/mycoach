"""Settings every test shares.

The sports file is pointed at a missing file of the test's own folder, so no test reads
or writes the athlete's real one; a scenario that needs one names its own.
"""

from pathlib import Path

import pytest

from mycoach.application.settings import SPORTS_ENV


@pytest.fixture(autouse=True)
def no_real_sports_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the sports file at a missing file of the test's folder.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    monkeypatch.setenv(SPORTS_ENV, str(tmp_path / "absent" / "sports.json"))
