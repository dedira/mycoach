"""Unit tests for the plan command without a stored plan."""

import datetime as dt
from pathlib import Path

import pytest
import time_machine

from mycoach.application.settings import DATA_DIR_ENV
from mycoach.cli.plan import main
from mycoach.cli.settings import EXIT_OK


@time_machine.travel(dt.datetime(2030, 1, 9, 12, tzinfo=dt.UTC), tick=False)
def test_a_week_without_plan_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """No stored plan is not an error: the command says so, for the week asked."""
    monkeypatch.setenv(DATA_DIR_ENV, str(tmp_path))

    assert main(["show", "--week", "next"]) == EXIT_OK
    assert capsys.readouterr().out.startswith("No plan for the week of Monday 2030-01-14")
