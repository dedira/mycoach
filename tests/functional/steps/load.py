"""Steps of the load scenarios.

AC-200 is in `load-management.feature`, AC-907 and AC-908 in `understanding.feature`.

The product is driven through its API: the load is read from its route. Activities are
recorded and anonymised Garmin payloads, stored as a fetch stores them; the athlete's
reports are facts as a processed message records them. The day is frozen with the
`freeze_day` fixture of the understanding steps, in the athlete's time zone.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, then, when

from mycoach.activities import METRES_PER_KILOMETRE
from mycoach.application.settings import (
    DATA_DIR_ENV,
    HEART_RATE_ENV,
    REFERENCES_ENV,
    RULES_DIR_ENV,
)
from mycoach.facts import Intensity, SessionFact, SessionStatus, Sport
from mycoach.heart_rate import HeartRateProfile
from mycoach.journal import LocalJournal
from mycoach.load import (
    SECONDS_PER_MINUTE,
    EffortSource,
    LoadOrigin,
    LoadSummary,
    SessionLoad,
)
from mycoach.load_rules import LoadRules
from mycoach.rules import CoefficientSet
from mycoach.sources.garmin_personal_api import SOURCE_NAME, parse_activity
from mycoach.store import LocalActivityStore
from mycoach.write_lock import WriteLock
from tests.fixtures import load_garmin_payload
from tests.fixtures.recorded_week import RECORDED_WEEK, VIRTUAL_RIDE, VIRTUAL_RIDE_DAY
from tests.functional.product import LOAD, Product

BUILT_SCENARIOS = frozenset({"AC-200", "AC-206", "AC-207", "AC-907", "AC-908"})
"""Load scenarios fully built and verified here."""

MISSING_PROFILE = "no-heart-rate.json"
"""Name of a heart rate profile file the athlete never wrote."""

RULES_DIR = Path(__file__).parents[3] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

REFERENCES_FILE = "training-references.json"
"""Name of the athlete's training references in the test's directory, absent until a
scenario writes them, so the athlete's real file is never read."""

TEST_PROFILE = HeartRateProfile(max_bpm=190, resting_bpm=50, coefficient_set=CoefficientSet.MALE)
"""Invented heart rate parameters, so the cross-check runs in the scenarios."""

WEEK_OF_RECORDED_ACTIVITIES = date(2030, 1, 7)
"""Monday after the recorded run, ride and swim of 2 to 5 January 2030 (shifted dates)."""


RECORDED_RUNS = frozenset({"run_with_heart_rate", "run_without_heart_rate"})
"""Which of them are runs."""

MATCH_DAY_IN_RECORDED_WEEK = date(2030, 1, 6)
"""Sunday of that week, when the reported water-polo match took place."""

SCENARIO_SUNDAY = date(2030, 1, 13)
"""Day of the announced ride and match scenarios."""

SCENARIO_DAYS = {"Tuesday": date(2030, 1, 8), "Friday": date(2030, 1, 11)}
"""Weekdays named by those scenarios, in the week ending on `SCENARIO_SUNDAY`."""

MOUNTAIN_BIKE_RIDE = "mountain_bike_ride"
"""Recorded ride of Friday 11 January 2030 (shifted date)."""

DAY_AFTER_VIRTUAL_RIDE = date(2030, 1, 5)
"""Day the athlete rates the ride, afterwards."""

MESSAGE_ID = "functional-message"
"""Message the seeded facts point to."""


@dataclass
class LoadRun:
    """One load computation and what was set up for it.

    Attributes:
        served: Recorded payloads stored, by fixture name.
        summary: Summary the API answered.
    """

    served: dict[str, dict[str, object]] = field(default_factory=dict)
    summary: LoadSummary | None = None

    def result(self) -> LoadSummary:
        """Return the summary, once computed.

        Returns:
            The summary.
        """
        assert self.summary is not None
        return self.summary


@pytest.fixture
def load_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the product at empty data, the real rules, a test profile and no references.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.

    Returns:
        The data directory.
    """
    profile = tmp_path / "heart_rate.json"
    profile.write_text(TEST_PROFILE.model_dump_json(), encoding="utf-8")
    data_dir = tmp_path / "data"
    monkeypatch.setenv(DATA_DIR_ENV, str(data_dir))
    monkeypatch.setenv(RULES_DIR_ENV, str(RULES_DIR))
    monkeypatch.setenv(HEART_RATE_ENV, str(profile))
    monkeypatch.setenv(REFERENCES_ENV, str(tmp_path / REFERENCES_FILE))
    return data_dir


@pytest.fixture
def load_run() -> LoadRun:
    """Share one load computation between the steps of a scenario.

    Returns:
        An empty run.
    """
    return LoadRun()


def import_recorded(load_dir: Path, load_run: LoadRun, name: str) -> None:
    """Store one recorded activity as a fetch stores it.

    Args:
        load_dir: Data directory.
        load_run: Run that records what is stored.
        name: Fixture name.
    """
    payload = load_garmin_payload(name)
    activity = parse_activity(payload)
    LocalActivityStore(load_dir, SOURCE_NAME, WriteLock(load_dir)).save_payload(
        activity.source_id, payload, []
    )
    load_run.served[name] = payload


def _report(load_dir: Path, fact: SessionFact) -> None:
    """Record a session the athlete reported, as a processed message records it.

    Args:
        load_dir: Data directory.
        fact: The session.
    """
    LocalJournal(load_dir, WriteLock(load_dir)).record_facts([fact])


def _session(
    day: date, minutes: int, sport: Sport, intensity: Intensity, status: SessionStatus
) -> SessionFact:
    """Build a session fact with no other detail.

    Args:
        day: Day of the session.
        minutes: Duration.
        sport: Sport.
        intensity: Level the athlete gave.
        status: Announced or reported.

    Returns:
        The fact.
    """
    return SessionFact(
        message_id=MESSAGE_ID,
        status=status,
        day=day,
        sport=sport,
        label=None,
        duration_minutes=minutes,
        intensity=intensity,
        effort=None,
        in_group=None,
    )


def _on(summary: LoadSummary, day: date) -> SessionLoad:
    """Find the one session of a day.

    Args:
        summary: The summary.
        day: The day.

    Returns:
        The session.
    """
    sessions = [session for session in summary.sessions if session.day == day]
    assert len(sessions) == 1
    return sessions[0]


@given("running, cycling and swimming activities were imported this week")
def recorded_week(load_dir: Path, load_run: LoadRun, freeze_day: Callable[[date], None]) -> None:
    """Store the recorded week and set today to its last day.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
        freeze_day: Freezes the clock.
    """
    freeze_day(WEEK_OF_RECORDED_ACTIVITIES)
    for name in RECORDED_WEEK:
        import_recorded(load_dir, load_run, name)


@given(
    parsers.parse(
        "the athlete reported a {minutes:d}-minute water-polo match this week at {level} intensity"
    )
)
def reported_match_this_week(load_dir: Path, minutes: int, level: str) -> None:
    """Record the match the athlete reported.

    Args:
        load_dir: Data directory.
        minutes: Duration of the match.
        level: Level the athlete gave.
    """
    _report(
        load_dir,
        _session(
            MATCH_DAY_IN_RECORDED_WEEK,
            minutes,
            Sport.WATER_POLO,
            Intensity(level),
            SessionStatus.REPORTED,
        ),
    )


@given(
    parsers.parse(
        "an announced mountain-bike session on {weekday} "
        "of {minutes:d} minutes at {level} intensity"
    )
)
def announced_ride(
    load_dir: Path, freeze_day: Callable[[date], None], weekday: str, minutes: int, level: str
) -> None:
    """Record the ride the athlete announced, and set today to the following Sunday.

    Args:
        load_dir: Data directory.
        freeze_day: Freezes the clock.
        weekday: Day of the ride.
        minutes: Announced duration.
        level: Announced level.
    """
    freeze_day(SCENARIO_SUNDAY)
    _report(
        load_dir,
        _session(
            SCENARIO_DAYS[weekday],
            minutes,
            Sport.MOUNTAIN_BIKING,
            Intensity(level),
            SessionStatus.ANNOUNCED,
        ),
    )


@given(
    parsers.parse(
        "the athlete reported a {minutes:d}-minute water-polo match "
        "on {weekday} at {level} intensity"
    )
)
def reported_match(
    load_dir: Path, freeze_day: Callable[[date], None], minutes: int, weekday: str, level: str
) -> None:
    """Record the match the athlete reported, and set today to the following Sunday.

    Args:
        load_dir: Data directory.
        freeze_day: Freezes the clock.
        minutes: Duration of the match.
        weekday: Day of the match.
        level: Level the athlete gave.
    """
    freeze_day(SCENARIO_SUNDAY)
    _report(
        load_dir,
        _session(
            SCENARIO_DAYS[weekday],
            minutes,
            Sport.WATER_POLO,
            Intensity(level),
            SessionStatus.REPORTED,
        ),
    )


@given(parsers.parse("a {minutes:d}-minute indoor ride was imported for Friday"))
def indoor_ride_imported(
    load_dir: Path, load_run: LoadRun, freeze_day: Callable[[date], None], minutes: int
) -> None:
    """Store the recorded indoor ride, checking its day and duration.

    Today is set to the day after the ride, when the athlete rates it.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
        freeze_day: Freezes the clock.
        minutes: Duration named by the scenario.
    """
    freeze_day(DAY_AFTER_VIRTUAL_RIDE)
    import_recorded(load_dir, load_run, VIRTUAL_RIDE)
    activity = parse_activity(load_run.served[VIRTUAL_RIDE])
    assert round(activity.duration_s / SECONDS_PER_MINUTE) == minutes
    assert activity.start_local.date() == VIRTUAL_RIDE_DAY


@given(parsers.parse("the athlete reported afterwards a {level} effort for Friday's indoor ride"))
def indoor_ride_rated(load_dir: Path, level: str) -> None:
    """Record the level the athlete gave the day after, with no duration.

    Args:
        load_dir: Data directory.
        level: Level the athlete gave.
    """
    _report(
        load_dir,
        SessionFact(
            message_id=MESSAGE_ID,
            status=SessionStatus.REPORTED,
            day=VIRTUAL_RIDE_DAY,
            sport=Sport.INDOOR_CYCLING,
            label=None,
            duration_minutes=None,
            intensity=Intensity(level),
            effort=None,
            in_group=None,
        ),
    )


@given("no activity is imported for Tuesday's match")
def no_activity(load_dir: Path) -> None:
    """Check that no activity is stored.

    Args:
        load_dir: Data directory.
    """
    assert LocalActivityStore(load_dir, SOURCE_NAME, WriteLock(load_dir)).plausible_payloads() == []


@when(parsers.parse("a {minutes:d}-minute mountain-bike activity is imported for Friday"))
def ride_imported(load_dir: Path, load_run: LoadRun, product: Product, minutes: int) -> None:
    """Store the recorded ride, checking it lasts what the scenario says, then look at the load.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
        product: The product's API.
        minutes: Duration named by the scenario.
    """
    import_recorded(load_dir, load_run, MOUNTAIN_BIKE_RIDE)
    activity = parse_activity(load_run.served[MOUNTAIN_BIKE_RIDE])
    assert round(activity.duration_s / SECONDS_PER_MINUTE) == minutes
    assert activity.start_local.date() == SCENARIO_DAYS["Friday"]
    compute(load_dir, load_run, product)


@given("the athlete wrote no heart rate profile")
def no_profile(load_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the product at a heart rate profile file that does not exist.

    Args:
        load_dir: Data directory, set up first so this file replaces its profile.
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    monkeypatch.setenv(HEART_RATE_ENV, str(tmp_path / MISSING_PROFILE))


@when("the load is computed")
def compute(load_dir: Path, load_run: LoadRun, product: Product) -> None:
    """Read the load from the API.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
        product: The product's API.
    """
    load_run.summary = LoadSummary.model_validate(product.get(LOAD))


@then("the load says the heart rate cross-check is off and names the file it looks for")
def names_missing_profile(tmp_path: Path, product: Product) -> None:
    """The load answer says the profile is unknown and where it is read from.

    Args:
        tmp_path: Temporary directory of the test.
        product: The product's API.
    """
    answer = product.get(LOAD)
    assert answer["heart_rate_profile_known"] is False
    assert answer["heart_rate_profile_missing_at"] == str(tmp_path / MISSING_PROFILE)


@then("each activity and the match contribute to the weekly load")
def all_contribute(load_run: LoadRun) -> None:
    """The weekly window holds every stored activity and the reported match.

    Args:
        load_run: Run of the scenario.
    """
    summary = load_run.result()
    recorded = {s.activity_id for s in summary.sessions if s.origin is LoadOrigin.RECORDED}
    expected = {str(payload["activityId"]) for payload in load_run.served.values()}
    assert recorded == expected
    match = _on(summary, MATCH_DAY_IN_RECORDED_WEEK)
    assert match.origin is LoadOrigin.REPORTED
    assert summary.short.sessions == len(expected) + 1


@then("the load is split into systemic and mechanical components")
def split(load_run: LoadRun) -> None:
    """Systemic load (sRPE and heart rate cross-check) and exposure on foot are apart.

    Args:
        load_run: Run of the scenario.
    """
    summary = load_run.result()
    match = _on(summary, MATCH_DAY_IN_RECORDED_WEEK)
    assert summary.short.level_load == match.systemic_load
    with_heart_rate = {
        str(payload["activityId"])
        for payload in load_run.served.values()
        if payload.get("averageHR") is not None
    }
    assert {s.activity_id for s in summary.sessions if s.trimp is not None} == with_heart_rate
    assert summary.short.foot_distance_km > 0


@then("only the activities on foot add mechanical load")
def only_runs_on_foot(load_run: LoadRun) -> None:
    """Distance on foot is exactly the distance of the runs.

    Args:
        load_run: Run of the scenario.
    """
    summary = load_run.result()
    run_ids = {str(load_run.served[name]["activityId"]) for name in RECORDED_RUNS}
    assert {s.activity_id for s in summary.sessions if s.on_foot} == run_ids
    run_km = (
        sum(parse_activity(load_run.served[name]).distance_m or 0.0 for name in RECORDED_RUNS)
        / METRES_PER_KILOMETRE
    )
    assert summary.short.foot_distance_km == pytest.approx(run_km)


@then("the session counts in the load with the imported duration and intensity")
def imported_values(load_run: LoadRun) -> None:
    """The Friday session is the recorded ride, with its duration and heart rate.

    Args:
        load_run: Run of the scenario.
    """
    ride = parse_activity(load_run.served[MOUNTAIN_BIKE_RIDE])
    session = _on(load_run.result(), SCENARIO_DAYS["Friday"])
    assert session.origin is LoadOrigin.RECORDED
    assert session.activity_id == ride.source_id
    assert session.duration_minutes == pytest.approx(ride.duration_s / SECONDS_PER_MINUTE)
    assert session.trimp is not None


@then("the announced duration and intensity are kept only as what was announced")
def announced_kept_apart(load_dir: Path, load_run: LoadRun) -> None:
    """The announcement stays recorded, but gives neither duration nor effort.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
    """
    session = _on(load_run.result(), SCENARIO_DAYS["Friday"])
    assert session.effort_source is EffortSource.UNKNOWN
    assert session.systemic_load is None
    (announced,) = LocalJournal(load_dir, WriteLock(load_dir)).facts()
    assert isinstance(announced, SessionFact)
    assert announced.status is SessionStatus.ANNOUNCED
    assert session.duration_minutes != announced.duration_minutes


@then(parsers.parse("the match counts in the load with {minutes:d} minutes at {level} intensity"))
def match_counts(load_run: LoadRun, minutes: int, level: str) -> None:
    """The match counts with its duration and the effort of its level.

    Args:
        load_run: Run of the scenario.
        minutes: Duration of the match.
        level: Level the athlete gave.
    """
    match = _on(load_run.result(), SCENARIO_DAYS["Tuesday"])
    anchor = LoadRules.load(RULES_DIR).anchors.for_intensity(Intensity(level))
    assert match.duration_minutes == minutes
    assert match.effort == anchor.rpe
    assert match.systemic_load == minutes * anchor.rpe
    assert (match.lowest_effort, match.highest_effort) == (anchor.lowest_rpe, anchor.highest_rpe)


@then("these values are marked as reported by the athlete")
def marked_reported(load_run: LoadRun) -> None:
    """The match is marked as reported, with an effort taken from a level.

    Args:
        load_run: Run of the scenario.
    """
    match = _on(load_run.result(), SCENARIO_DAYS["Tuesday"])
    assert match.origin is LoadOrigin.REPORTED
    assert match.effort_source is EffortSource.LEVEL


@then(
    parsers.parse(
        "the ride counts with its imported duration and an effort estimated "
        "from the {level} level, with its range"
    )
)
def ride_rated_from_level(load_run: LoadRun, level: str) -> None:
    """The ride is the recorded one, its effort taken from the level the athlete gave.

    Args:
        load_run: Run of the scenario.
        level: Level the athlete gave.
    """
    ride = parse_activity(load_run.served[VIRTUAL_RIDE])
    session = _on(load_run.result(), VIRTUAL_RIDE_DAY)
    anchor = LoadRules.load(RULES_DIR).anchors.for_intensity(Intensity(level))
    minutes = ride.duration_s / SECONDS_PER_MINUTE
    assert session.origin is LoadOrigin.RECORDED
    assert session.activity_id == ride.source_id
    assert session.duration_minutes == pytest.approx(minutes)
    assert session.effort_source is EffortSource.LEVEL
    assert session.effort == anchor.rpe
    assert (session.lowest_effort, session.highest_effort) == (
        anchor.lowest_rpe,
        anchor.highest_rpe,
    )
    assert session.systemic_load == pytest.approx(minutes * anchor.rpe)
