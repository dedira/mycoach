"""Unit tests for the local activity store."""

import json
from pathlib import Path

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
