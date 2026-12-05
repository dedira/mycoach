"""The invented athlete of the proposal scenario, on the Wednesday of the week proposed.

The week the model proposed in the proposal scenario is stored as the plan. On Monday
the athlete reported a run; they said they cannot train on Saturday, the day of the
week's key trail session. The rest of the week is then planned again, recorded once
against the real model with `scripts/record_replanning_responses.py`.
"""

import datetime as dt
import json
from pathlib import Path
from typing import Any

from mycoach.constraints import AthleteConstraints
from mycoach.days import Weekday
from mycoach.facts import (
    Fact,
    Intensity,
    SessionFact,
    SessionStatus,
    SkippedSessionFact,
    Sport,
    UnavailabilityFact,
)
from mycoach.journal import LocalJournal
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from mycoach.planning import ProposedWeek, to_plan
from mycoach.races import TargetRaces
from mycoach.week_plan import PlannedSession, WeekPlan, commitments_on, week_days
from mycoach.write_lock import WriteLock
from tests.fixtures import FIXTURES_DIR, load_garmin_payload
from tests.fixtures.garmin_payloads import FAKE_ID_BASE, moved, start_of
from tests.fixtures.planning import constraints_document
from tests.fixtures.planning_scenario import (
    MATCH_OFFSET,
    MOUNTAIN_BIKE_RIDE,
    RACES,
    REFERENCES,
    SCENARIO_NOON,
    load_planning_recordings,
)

REPLANNING_RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "replanning.json"
"""Recorded request and response pairs of the replanning scenario."""

AFTER_IMPORT_RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "replanning_after_import.json"
"""Recorded pairs of the replanning the coach asks by itself after an unplanned ride."""

AFTER_SKIP_RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "replanning_after_skip.json"
"""Recorded pairs of the replanning the coach asks by itself after a session skipped."""

DURING_RESTORE_RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "replanning_during_restore.json"
"""Recorded pairs of the replanning the coach asks by itself over a restore."""

AFTER_PERFORMANCE_RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "replanning_after_performance.json"
"""Recorded pairs of the replanning the coach asks by itself after a Performance save."""

AFTER_GOALS_RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "replanning_after_goals.json"
"""Recorded pairs of the replanning the coach asks by itself after a Goals save."""

AFTER_PRACTICE_MOVED_RECORDINGS_FILE = (
    FIXTURES_DIR / "mistral" / "replanning_after_practice_moved.json"
)
"""Recorded pairs of the replanning asked after the practice is moved to Thursday."""

AFTER_SATURDAY_SHORTENED_RECORDINGS_FILE = (
    FIXTURES_DIR / "mistral" / "replanning_after_saturday_shortened.json"
)
"""Recorded pairs of the replanning asked after Saturday's available time is shortened."""

AFTER_SPORTS_RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "replanning_after_sports.json"
"""Recorded pairs of the replanning asked after the sports of the Profile section are saved."""

SAVED_SPORTS: dict[str, Any] = {
    "sports": [
        {"sport": "trail_running", "role": "goal", "level": "intermediate"},
        {"sport": "road_cycling", "role": "cross_training", "level": None},
        {"sport": "water_polo", "role": "fixed_commitment", "level": None},
        {"sport": "strength", "role": "cross_training", "level": None},
    ]
}
"""The sports of the Profile section as the invented athlete saves them on Wednesday."""

AFTER_HEALTH_RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "replanning_after_health.json"
"""Recorded pairs of the replanning asked after the Health section is saved."""

SAVED_HEALTH: dict[str, Any] = {
    "areas": [
        {
            "area": "ankle",
            "history": "recurrent sprains",
            "status": "fine",
            "last_episode": "2026-09-14",
        }
    ]
}
"""The Health section as the invented athlete saves it on Wednesday."""

AFTER_INTERACTION_RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "replanning_after_interaction.json"
"""Recorded pairs of the replanning asked after the Interaction preferences are saved."""

SAVED_INTERACTION: dict[str, Any] = {"answer_length": "detailed", "rationale": "always"}
"""The Interaction preferences section as the invented athlete saves it on Wednesday."""

SATURDAY_OFF_MESSAGE = "slept badly, RPE 7 on yesterday's intervals, and I can't train on Saturday"
"""Message saying Saturday is unavailable, whose extraction is recorded."""

WEEK_START = SCENARIO_NOON.date() + dt.timedelta(days=1)
"""Monday of the week planned again: the week proposed in the proposal scenario."""

REPLAN_NOON = dt.datetime.combine(WEEK_START + dt.timedelta(days=2), dt.time(12), tzinfo=dt.UTC)
"""When the athlete asks to replan: the Wednesday of that week, at noon."""

NEW_THRESHOLD_POWER_W = 250
"""Threshold power the athlete saves from the Performance section."""

SAVED_PERFORMANCE: dict[str, Any] = {
    "max_heart_rate": None,
    "resting_heart_rate": None,
    "lactate_threshold_heart_rate": None,
    "coefficient_set": None,
    "threshold_power": {
        "watts": NEW_THRESHOLD_POWER_W,
        "tested_on": f"{REPLAN_NOON.date():%Y-%m-%d}",
    },
    "maximal_aerobic_speed": {"kmh": REFERENCES["vma_kmh"], "tested_on": REFERENCES["tested_on"]},
}
"""The Performance section as the athlete saves it on Wednesday: a new threshold power,
tested that day, the aerobic speed kept, and no heart rate, as the invented athlete has no
heart rate file."""

MOVED_RACE_DAY = dt.date(2030, 4, 14)
"""Day the athlete moves the A race to from the Goals section, a week after its first one."""

SAVED_GOALS: dict[str, Any] = {
    "races": [
        race.model_copy(update={"date": MOVED_RACE_DAY}).model_dump(mode="json")
        for race in TargetRaces.model_validate(RACES).races
    ]
}
"""The Goals section as the athlete saves it on Wednesday: the A race moved a week later."""

PRACTICE_DAY = Weekday.THURSDAY
"""Weekday the athlete moves the weekly practice to, from Tuesday."""

SHORT_DAY = Weekday.SATURDAY
"""Weekday whose available time the athlete shortens."""

SHORT_DAY_MINUTES = 20
"""Minutes the athlete leaves available on that weekday, less than the session planned on it."""


def _constraints_section() -> dict[str, Any]:
    """Write the invented constraints as the Constraints and availability section sends them.

    Returns:
        The section, without the file's version.
    """
    section = constraints_document(match_offset=MATCH_OFFSET)
    del section["schema_version"]
    return section


def constraints_with_practice_moved() -> dict[str, Any]:
    """Write the section as the athlete saves it on Wednesday, the practice moved.

    Returns:
        The invented constraints, the weekly practice moved to its new weekday.
    """
    section = _constraints_section()
    section["weekly_commitments"][0]["weekdays"] = [PRACTICE_DAY.value]
    return section


def constraints_with_short_day() -> dict[str, Any]:
    """Write the section as the athlete saves it on Wednesday, one day's time shortened.

    Returns:
        The invented constraints, the short day given fewer minutes.
    """
    section = _constraints_section()
    section["availability"][SHORT_DAY.value]["minutes"] = SHORT_DAY_MINUTES
    return section


TUESDAY = WEEK_START + dt.timedelta(days=1)
"""The day of the ride the plan does not hold."""

UNPLANNED_RIDE_NUMBER = 99
"""Fixture number of the ride the plan does not hold, unlike any recorded one."""

UNPLANNED_RIDE_ID = FAKE_ID_BASE + UNPLANNED_RIDE_NUMBER
"""Activity identifier of that ride."""

SATURDAY = WEEK_START + dt.timedelta(days=5)
"""The day the athlete cannot train."""

SKIP_TAP = "00000000-0000-4000-8000-00000000c0de"
"""Tap that skips Wednesday's session when the replanning after it is recorded."""

MESSAGE_ID = "replanning-message"
"""Message the invented facts come from."""

FACTS: list[Fact] = [
    SessionFact(
        message_id=MESSAGE_ID,
        status=SessionStatus.REPORTED,
        day=WEEK_START,
        sport=Sport.RUNNING,
        label=None,
        duration_minutes=45,
        intensity=Intensity.EASY,
        effort=3,
        in_group=False,
    ),
    UnavailabilityFact(message_id=MESSAGE_ID, day=SATURDAY),
]
"""The easy run reported on Monday, and Saturday said unavailable."""


def proposed_plan() -> WeekPlan:
    """Rebuild the week the model proposed in the proposal scenario.

    Returns:
        The plan, with the invented commitments.
    """
    (recording,) = load_planning_recordings()
    content: Any = recording["response"]["choices"][0]["message"]["content"]
    text = (
        content
        if isinstance(content, str)
        else "".join(part["text"] for part in content if part["type"] == "text")
    )
    constraints = AthleteConstraints.model_validate(constraints_document(match_offset=MATCH_OFFSET))
    commitments = commitments_on(constraints, week_days(WEEK_START))
    return to_plan(ProposedWeek.model_validate_json(text), WEEK_START, commitments)


def store_proposed_plan(data_dir: Path) -> None:
    """Store the proposed week as the plan, as the proposal scenario stores it.

    Args:
        data_dir: Data folder of the invented athlete, already prepared.
    """
    LocalPlanStore(data_dir, WriteLock(data_dir)).add(
        proposed_plan(), PlanAuthor.COACH, SCENARIO_NOON
    )


def record_facts(data_dir: Path) -> None:
    """Record the run reported on Monday and Saturday said unavailable.

    Args:
        data_dir: Data folder of the invented athlete, already prepared.
    """
    LocalJournal(data_dir, WriteLock(data_dir)).record_facts(FACTS)


def unplanned_ride() -> dict[str, Any]:
    """Build the recorded mountain bike ride, shifted to the Tuesday of the week planned.

    The plan holds a water-polo practice that day, no ride. The payload is the recorded
    one, its dates shifted like every recorded fixture, under an identifier of its own.

    Returns:
        The Garmin payload.
    """
    payload = load_garmin_payload(MOUNTAIN_BIKE_RIDE)
    shift = TUESDAY - start_of(payload).date()
    return moved(payload, shift, UNPLANNED_RIDE_NUMBER)


def wednesday_session() -> PlannedSession:
    """Find the session the proposed week plans on its Wednesday, the day of the scenarios.

    Returns:
        The session.
    """
    [session] = [s for s in proposed_plan().sessions if s.day == REPLAN_NOON.date()]
    return session


def skip_wednesday_session(data_dir: Path) -> None:
    """Record Wednesday's session as skipped, as the brief does.

    Args:
        data_dir: Data folder of the invented athlete, already prepared.
    """
    session = wednesday_session()
    fact = SkippedSessionFact(
        message_id=SKIP_TAP, day=REPLAN_NOON.date(), sport=session.sport, slot=session.slot
    )
    LocalJournal(data_dir, WriteLock(data_dir)).record_facts([fact])


def store_saturday_moved_out(data_dir: Path) -> None:
    """Store the proposed week, then a version of the coach without Saturday's sessions.

    Restoring the first version brings Saturday's sessions back.

    Args:
        data_dir: Data folder of the invented athlete, already prepared.
    """
    proposed = proposed_plan()
    without_saturday = [s for s in proposed.sessions if s.day != SATURDAY]
    store = LocalPlanStore(data_dir, WriteLock(data_dir))
    store.add(proposed, PlanAuthor.COACH, SCENARIO_NOON)
    store.add(
        proposed.model_copy(update={"sessions": without_saturday}), PlanAuthor.COACH, SCENARIO_NOON
    )


def load_replanning_recordings() -> list[dict[str, Any]]:
    """Load the recorded pairs of the replanning scenarios.

    Returns:
        Each recording, with the request sent, the response status and body.
    """
    recordings: list[dict[str, Any]] = []
    for path in (
        REPLANNING_RECORDINGS_FILE,
        AFTER_IMPORT_RECORDINGS_FILE,
        AFTER_SKIP_RECORDINGS_FILE,
        DURING_RESTORE_RECORDINGS_FILE,
        AFTER_PERFORMANCE_RECORDINGS_FILE,
        AFTER_GOALS_RECORDINGS_FILE,
        AFTER_PRACTICE_MOVED_RECORDINGS_FILE,
        AFTER_SATURDAY_SHORTENED_RECORDINGS_FILE,
        AFTER_SPORTS_RECORDINGS_FILE,
        AFTER_HEALTH_RECORDINGS_FILE,
        AFTER_INTERACTION_RECORDINGS_FILE,
    ):
        recordings += json.loads(path.read_text(encoding="utf-8"))
    return recordings
