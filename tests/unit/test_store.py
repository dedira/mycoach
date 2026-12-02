"""Unit tests for the local activity store."""

import json
from pathlib import Path

import pytest

from mycoach.errors import ConfigurationError
from mycoach.quality import QualityIssue
from mycoach.store import LocalActivityStore, RemovedDocument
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


def test_a_removed_activity_is_kept_aside_until_forgotten(tmp_path: Path) -> None:
    """What is kept of a removed activity is read back as written, then forgotten."""
    store = LocalActivityStore(tmp_path, "source", WriteLock(tmp_path))
    payload = load_garmin_payload("virtual_ride")
    store.save_payload("1", payload, [])
    document = RemovedDocument(payload=payload, facts=[{"kind": "session", "effort": 5}])

    store.keep_removed("1", document)
    store.drop_listed("1")

    assert store.plausible_payloads() == []
    assert store.removed("1") == document
    store.put_back("1", payload)
    store.forget_removed("1")
    assert store.listed_payload("1") == payload
    assert store.removed("1") is None


def test_an_activity_fetched_again_after_its_removal_is_no_longer_removed(tmp_path: Path) -> None:
    """Saving the activity again deletes what was kept of its removal."""
    store = LocalActivityStore(tmp_path, "source", WriteLock(tmp_path))
    payload = load_garmin_payload("virtual_ride")
    store.keep_removed("1", RemovedDocument(payload=payload, facts=[]))

    store.save_payload("1", payload, [])

    assert store.removed("1") is None
    assert store.plausible_payloads() == [payload]


def test_a_removed_document_that_is_not_valid_stops_with_its_path(tmp_path: Path) -> None:
    """A document without its facts is refused as a configuration error, naming it."""
    store = LocalActivityStore(tmp_path, "source", WriteLock(tmp_path))
    path = tmp_path / "source" / "removed" / "1.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"payload": {}}), encoding="utf-8")

    with pytest.raises(ConfigurationError, match="removed"):
        store.removed("1")
