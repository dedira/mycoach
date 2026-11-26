"""Fixtures shared by the unit tests of the API."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mycoach.api.app import create_app
from tests.fixtures.planning_scenario import prepare


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Point the server at the invented athlete of the proposal scenarios.

    Args:
        tmp_path: Temporary folder.
        monkeypatch: Pytest helper to change the environment.

    Returns:
        A client of the application, in process.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    return TestClient(create_app())
