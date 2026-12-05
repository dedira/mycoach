"""Record the real answer of the reasoning model to the invented replanning scenarios.

Usage, from the repository root, one line, with `after-import`, `after-skip`,
`during-restore`, `after-performance` or `after-goals` at its end for the others:
set -a && . ./.env && set +a && PYTHONPATH=. pdm run python scripts/record_replanning_responses.py

The first records the replanning the athlete asks for, after a run reported on Monday and
Saturday said unavailable. The second records the one the coach asks for by itself once
a ride the plan does not hold is imported for Tuesday. The third records the one it asks
for once the athlete skips Wednesday's session from the brief. The fourth records the one
it asks for over the athlete's restore of a version holding Saturday's sessions, once a
message says Saturday is unavailable; the message's extraction is replayed from its
recording, so only the replanning reaches the real model. The fifth records the one it
asks for once the athlete saves a new threshold power from the Performance section. The
sixth records the one it asks for once the athlete moves the A race a week later from the
Goals section.

Needs `MISTRAL_API_KEY`. Only invented data and the anonymised recorded activities are
sent. The clock is set to the scenario's Wednesday. Response identifiers and timestamps
are replaced by fixed values, and the model's thinking by a placeholder. Prints the days
changed and whether the new version was stored and passes, to check it before committing.
"""

import json
import os
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx2
import time_machine

from mycoach.application.constraints_writes import save_constraints
from mycoach.application.health_writes import save_health
from mycoach.application.interaction_writes import save_interaction
from mycoach.application.messages import process_message, receive_message
from mycoach.application.performance_writes import save_performance
from mycoach.application.profile_writes import save_goals
from mycoach.application.replanning import replan_this_week
from mycoach.application.restore import restore_previous_version
from mycoach.application.sports_writes import save_sports
from mycoach.application.week_inputs import Week
from mycoach.athlete_health import HealthEdit
from mycoach.athlete_interaction import InteractionEdit
from mycoach.athlete_sports import SportsEdit
from mycoach.constraints_edit import ConstraintsEdit
from mycoach.errors import MyCoachError
from mycoach.goals_edit import GoalsEdit
from mycoach.profile_edits import PerformanceEdit
from mycoach.quality import quality_issues
from mycoach.sources.garmin_personal_api import SOURCE_NAME, parse_activity
from mycoach.store import LocalActivityStore
from mycoach.write_lock import WriteLock
from tests.fixtures.extraction import canonical_request, load_recordings
from tests.fixtures.mistral_recording import FIXED_CREATED, FIXED_RESPONSE_ID, without_thinking
from tests.fixtures.planning_scenario import ATHLETE_TIME_ZONE, prepare
from tests.fixtures.replanning_scenario import (
    AFTER_GOALS_RECORDINGS_FILE,
    AFTER_HEALTH_RECORDINGS_FILE,
    AFTER_IMPORT_RECORDINGS_FILE,
    AFTER_INTERACTION_RECORDINGS_FILE,
    AFTER_PERFORMANCE_RECORDINGS_FILE,
    AFTER_PRACTICE_MOVED_RECORDINGS_FILE,
    AFTER_SATURDAY_SHORTENED_RECORDINGS_FILE,
    AFTER_SKIP_RECORDINGS_FILE,
    AFTER_SPORTS_RECORDINGS_FILE,
    DURING_RESTORE_RECORDINGS_FILE,
    REPLAN_NOON,
    REPLANNING_RECORDINGS_FILE,
    SATURDAY,
    SATURDAY_OFF_MESSAGE,
    SAVED_GOALS,
    SAVED_HEALTH,
    SAVED_INTERACTION,
    SAVED_PERFORMANCE,
    SAVED_SPORTS,
    constraints_with_practice_moved,
    constraints_with_short_day,
    record_facts,
    skip_wednesday_session,
    store_proposed_plan,
    store_saturday_moved_out,
    unplanned_ride,
)

AFTER_IMPORT = "after-import"
"""Argument that records the replanning after the unplanned ride is imported."""

AFTER_SKIP = "after-skip"
"""Argument that records the replanning after Wednesday's session is skipped."""

AFTER_PERFORMANCE = "after-performance"
"""Argument that records the replanning after the Performance section is saved."""

AFTER_GOALS = "after-goals"
"""Argument that records the replanning after the Goals section is saved."""

AFTER_PRACTICE_MOVED = "after-practice-moved"
"""Argument that records the replanning after the practice is moved to Thursday."""

AFTER_SPORTS = "after-sports"
"""Argument that records the replanning after the sports of the Profile section are saved."""

AFTER_HEALTH = "after-health"
"""Argument that records the replanning after the Health section is saved."""

AFTER_INTERACTION = "after-interaction"
"""Argument that records the replanning asked after the Interaction preferences are saved."""

AFTER_SATURDAY_SHORTENED = "after-saturday-shortened"
"""Argument that records the replanning after Saturday's available time is shortened."""


@dataclass(frozen=True)
class ProfileSave:
    """A profile save recorded, and the file its replanning goes to.

    Attributes:
        save: Saves the section, run on Wednesday.
        recordings: The file the replanning's recordings go to.
    """

    save: Callable[[], object]
    recordings: Path


PROFILE_SAVES: dict[str, ProfileSave] = {
    AFTER_PERFORMANCE: ProfileSave(
        lambda: save_performance(PerformanceEdit.model_validate(SAVED_PERFORMANCE)),
        AFTER_PERFORMANCE_RECORDINGS_FILE,
    ),
    AFTER_GOALS: ProfileSave(
        lambda: save_goals(GoalsEdit.model_validate(SAVED_GOALS)),
        AFTER_GOALS_RECORDINGS_FILE,
    ),
    AFTER_PRACTICE_MOVED: ProfileSave(
        lambda: save_constraints(ConstraintsEdit.model_validate(constraints_with_practice_moved())),
        AFTER_PRACTICE_MOVED_RECORDINGS_FILE,
    ),
    AFTER_SATURDAY_SHORTENED: ProfileSave(
        lambda: save_constraints(ConstraintsEdit.model_validate(constraints_with_short_day())),
        AFTER_SATURDAY_SHORTENED_RECORDINGS_FILE,
    ),
    AFTER_SPORTS: ProfileSave(
        lambda: save_sports(SportsEdit.model_validate(SAVED_SPORTS)),
        AFTER_SPORTS_RECORDINGS_FILE,
    ),
    AFTER_HEALTH: ProfileSave(
        lambda: save_health(HealthEdit.model_validate(SAVED_HEALTH)),
        AFTER_HEALTH_RECORDINGS_FILE,
    ),
    AFTER_INTERACTION: ProfileSave(
        lambda: save_interaction(InteractionEdit.model_validate(SAVED_INTERACTION)),
        AFTER_INTERACTION_RECORDINGS_FILE,
    ),
}
"""Each profile save recorded, run on Wednesday, with the file its replanning goes to."""

DURING_RESTORE = "during-restore"
"""Argument that records the replanning over a restore made while a message is processed."""

RESTORE_MESSAGE_ID = "00000000-0000-4000-8000-0000000e5703"
"""Message saying Saturday is unavailable when the replanning over a restore is recorded."""


def import_unplanned_ride(data_dir: Path) -> None:
    """Store the ride of Tuesday as a fetch stores it.

    Args:
        data_dir: Data folder of the invented athlete, already prepared.
    """
    payload = unplanned_ride()
    activity = parse_activity(payload)
    store = LocalActivityStore(data_dir, SOURCE_NAME, WriteLock(data_dir))
    store.save_payload(activity.source_id, payload, quality_issues(activity))


def restore_then_say_saturday_off(data_dir: Path) -> None:
    """Restore the version holding Saturday's sessions, then process the message saying it is off.

    The restore comes before the facts, as it does when made while the message is processed.

    Args:
        data_dir: Data folder of the invented athlete, already prepared.
    """
    store_saturday_moved_out(data_dir)
    restore_previous_version(Week.CURRENT, replaces=2)
    process_message(receive_message(RESTORE_MESSAGE_ID, SATURDAY_OFF_MESSAGE))


def main_record() -> None:
    """Replan the invented week on its Wednesday and write every request and response."""
    arguments = sys.argv[1:]
    variants = [AFTER_IMPORT, AFTER_SKIP, DURING_RESTORE, *PROFILE_SAVES]
    if arguments not in ([], *([variant] for variant in variants)):
        print(
            f"unknown arguments {arguments}: give none or one of {', '.join(variants)}",
            file=sys.stderr,
        )
        sys.exit(2)
    is_after_import = arguments == [AFTER_IMPORT]
    is_after_skip = arguments == [AFTER_SKIP]
    is_during_restore = arguments == [DURING_RESTORE]
    profile_save = PROFILE_SAVES.get(arguments[0]) if arguments else None
    captured: list[dict[str, Any]] = []
    replayed = load_recordings()
    original = httpx2.HTTPTransport.handle_request

    def handle_request(transport: httpx2.HTTPTransport, request: httpx2.Request) -> httpx2.Response:
        """Send the request for real and keep it with its response.

        Args:
            transport: The transport.
            request: The request.

        A request already recorded for the extraction is answered from its recording.

        Returns:
            The real response, read, or the recorded one.
        """
        sent = canonical_request(request.content)
        recorded = [recording for recording in replayed if recording["request"] == sent]
        if recorded:
            return httpx2.Response(
                recorded[0]["status"], json=recorded[0]["response"], request=request
            )
        response = original(transport, request)
        body = without_thinking(json.loads(response.read()))
        body["id"] = FIXED_RESPONSE_ID
        body["created"] = FIXED_CREATED
        captured.append(
            {
                "request": canonical_request(request.content),
                "status": response.status_code,
                "response": body,
            }
        )
        return httpx2.Response(response.status_code, json=body, request=request)

    setattr(httpx2.HTTPTransport, "handle_request", handle_request)  # noqa: B010
    os.environ["TZ"] = ATHLETE_TIME_ZONE
    time.tzset()
    with tempfile.TemporaryDirectory() as folder:
        os.environ.update(prepare(Path(folder)))
        if not is_during_restore:
            store_proposed_plan(Path(folder) / "data")
        if is_after_import:
            import_unplanned_ride(Path(folder) / "data")
        elif is_after_skip:
            skip_wednesday_session(Path(folder) / "data")
        elif not is_during_restore and profile_save is None:
            record_facts(Path(folder) / "data")
        with time_machine.travel(REPLAN_NOON, tick=False):
            try:
                if is_during_restore:
                    restore_then_say_saturday_off(Path(folder) / "data")
                if profile_save is not None:
                    profile_save.save()
                outcome = replan_this_week()
            except MyCoachError as error:
                print(f"the replanning failed: {error}; nothing written", file=sys.stderr)
                sys.exit(1)
    if outcome.checked is None or not outcome.checked.report.passes:
        print("the new version was not stored or does not pass; nothing written", file=sys.stderr)
        sys.exit(1)
    plan = outcome.checked.stored.plan
    on_saturday = [s.title for s in plan.sessions if s.day == SATURDAY]
    print(f"stored and passing, {len(captured)} calls recorded")
    print(f"changed days: {[f'{day:%A}' for day in outcome.changed_days]}")
    print(f"sessions: {[(f'{s.day:%A}', s.sport.value, s.title) for s in plan.sessions]}")
    print(f"on Saturday: {on_saturday}")
    print(f"rationale: {plan.rationale}")
    target = REPLANNING_RECORDINGS_FILE
    if is_after_import:
        target = AFTER_IMPORT_RECORDINGS_FILE
    if is_after_skip:
        target = AFTER_SKIP_RECORDINGS_FILE
    if is_during_restore:
        target = DURING_RESTORE_RECORDINGS_FILE
    if profile_save is not None:
        target = profile_save.recordings
    target.write_text(json.dumps(captured, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main_record()
