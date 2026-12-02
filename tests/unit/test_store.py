"""Unit tests for the local activity store."""

import json
from pathlib import Path

import pytest
from pydantic import JsonValue

from mycoach.errors import ActivityNotFoundError
from mycoach.quality import QualityIssue
from mycoach.store import LocalActivityStore
from mycoach.write_lock import WriteLock
from tests.fixtures import load_garmin_payload


def test_quarantined_activity_leaves_the_activity_folder(tmp_path: Path) -> None:
    """Saving with issues moves the activity to quarantine, with its reasons."""
    store = LocalActivityStore(tmp_path, "source", WriteLock(tmp_path))
    payload = load_garmin_payload("run_elevation_spike")
    store.save_payload("1", payload, [])

    path = store.save_payload("1", payload, [QualityIssue.ELEVATION_GAIN_TOO_STEEP])

    assert not (tmp_path / "source" / "activities" / "1.json").exists()
    assert path == tmp_path / "source" / "quarantine" / "1.json"
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "issues": ["elevation_gain_too_steep"],
        "payload": payload,
    }


def test_a_removed_activity_is_no_longer_read_and_comes_back_with_its_facts(
    tmp_path: Path,
) -> None:
    """A removal moves the activity aside with its facts; bringing it back returns both."""
    store = LocalActivityStore(tmp_path, "source", WriteLock(tmp_path))
    payload = load_garmin_payload("virtual_ride")
    store.save_payload("1", payload, [])
    facts: list[JsonValue] = [{"kind": "session", "effort": 5}]

    assert store.remove("1", facts) is True
    assert store.plausible_payloads() == []
    assert store.remove("1", []) is False

    assert store.bring_back("1") == facts
    assert store.plausible_payloads() == [payload]
    assert store.bring_back("1") is None


def test_an_activity_fetched_again_after_its_removal_comes_back_without_its_facts(
    tmp_path: Path,
) -> None:
    """Saving the activity again clears its removal: undoing it then brings nothing."""
    store = LocalActivityStore(tmp_path, "source", WriteLock(tmp_path))
    payload = load_garmin_payload("virtual_ride")
    store.save_payload("1", payload, [])
    store.remove("1", [{"kind": "session"}])

    store.save_payload("1", payload, [])

    assert store.plausible_payloads() == [payload]
    assert store.bring_back("1") is None


def test_an_unknown_activity_cannot_be_removed_or_brought_back(tmp_path: Path) -> None:
    """Neither listed nor removed, the activity is not found."""
    store = LocalActivityStore(tmp_path, "source", WriteLock(tmp_path))

    with pytest.raises(ActivityNotFoundError):
        store.remove("1", [])
    with pytest.raises(ActivityNotFoundError):
        store.bring_back("1")
