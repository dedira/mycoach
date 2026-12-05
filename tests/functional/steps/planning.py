"""Steps of the planning scenarios, driven through the API as the week view drives it.

The athlete's private files are replaced by invented ones in a temporary folder, with
the real coaching rules. The day is frozen on the Monday of the invented week.
"""

import datetime as dt
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import given, parsers, then, when

from mycoach.application.memory import propose_changes
from mycoach.application.model import API_KEY_ENV
from mycoach.application.settings import (
    CONSTRAINTS_ENV,
    DATA_DIR_ENV,
    HEART_RATE_ENV,
    REFERENCES_ENV,
    RULES_DIR_ENV,
    SPORTS_ENV,
)
from mycoach.application.week_inputs import ChangedInput
from mycoach.constraints import AthleteConstraints, Slot
from mycoach.days import WEEKDAY_ORDER, Weekday
from mycoach.facts import Sport, UnavailabilityFact
from mycoach.job_store import JobStatus
from mycoach.journal import LocalJournal
from mycoach.memory import AvailabilityUpdate
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from mycoach.week_plan import EnergySystem
from mycoach.write_lock import WriteLock
from tests.fixtures.planning import (
    AVAILABLE_MINUTES,
    MONDAY,
    constraints_document,
    session,
    week,
)
from tests.fixtures.planning_scenario import (
    MATCH_OFFSET,
    PLACEHOLDER_KEY,
    SCENARIO_NOON,
    load_planning_recordings,
    prepare,
)
from tests.fixtures.simulated_mistral import SimulatedMistral
from tests.functional.product import (
    ACCEPT_PROPOSAL,
    CURRENT_WEEK,
    NEXT_WEEK,
    WEEK_PROPOSALS,
    Product,
)

BUILT_SCENARIOS = frozenset({"AC-406", "AC-1000", "AC-1001", "AC-1002", "AC-1003", "AC-1132"})
"""Scenarios fully built and verified here."""

RULES_DIR = Path(__file__).parents[3] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

NO_ROAD_CYCLING = {
    "schema_version": 1,
    "sports": [
        {"sport": "trail_running", "role": "goal", "level": "intermediate"},
        {"sport": "road_cycling", "role": "not_practised", "level": None},
    ],
}
"""Invented sports file: trail running the goal, road cycling not practised."""

STORED_AT = dt.datetime(2030, 1, 6, 18, tzinfo=dt.UTC)
"""When the invented plan is stored, the evening before its week."""

CHANGED_INPUTS = {
    "memory": ChangedInput.MEMORY,
    "recorded facts": ChangedInput.FACTS,
    "activities": ChangedInput.ACTIVITIES,
}
"""The input changed meanwhile, as a scenario names it."""

CONFLICT = "conflict"
"""Kind of problem the API answers for a week that started while it was proposed."""

UNAVAILABLE_DAY = "planned on a day you said you cannot train"
"""Words of the rule against a session on a day the athlete cannot train."""

WEEK_STARTED = "started while it was proposed"
"""Words saying the week proposed started before the proposal ended."""

ASK_FOR_NEXT_WEEK = "ask again for next week"
"""Words inviting the athlete to ask for next week again."""

MESSAGE_ID = "message-1"
"""Message the invented change and fact come from."""

PROPOSED_WEEK_START = SCENARIO_NOON.date() + dt.timedelta(days=1)
"""Monday of the week proposed: the day after the scenario's Sunday."""


@dataclass
class PlanRun:
    """What the API answered about a week.

    Attributes:
        week: The week shown, once read.
        job: The proposal of next week, once it ended.
    """

    week: dict[str, Any] | None = None
    job: dict[str, Any] | None = None

    def ended(self) -> dict[str, Any]:
        """Return the proposal job, once it ended.

        Returns:
            The job.
        """
        assert self.job is not None
        return self.job

    def proposal(self) -> dict[str, Any]:
        """Return the outcome of a proposal that ran to its end.

        Returns:
            The result of the job.
        """
        job = self.ended()
        assert job["status"] == JobStatus.SUCCEEDED, job["failure"]
        result: dict[str, Any] = job["result"]
        return result


@pytest.fixture
def plan_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, freeze_day: Callable[[dt.date], None]
) -> Path:
    """Point the product at an empty data folder, invented constraints and the real rules.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.

    Returns:
        The data directory.
    """
    constraints = tmp_path / "constraints.json"
    constraints.write_text(json.dumps(constraints_document()), encoding="utf-8")
    data_dir = tmp_path / "data"
    monkeypatch.setenv(DATA_DIR_ENV, str(data_dir))
    monkeypatch.setenv(RULES_DIR_ENV, str(RULES_DIR))
    monkeypatch.setenv(CONSTRAINTS_ENV, str(constraints))
    monkeypatch.setenv(HEART_RATE_ENV, str(tmp_path / "no_heart_rate.json"))
    monkeypatch.setenv(REFERENCES_ENV, str(tmp_path / "no_training_references.json"))
    freeze_day(MONDAY)
    return data_dir


@pytest.fixture
def plan_run() -> PlanRun:
    """Share what the API answered between the steps of a scenario.

    Returns:
        An empty run.
    """
    return PlanRun()


@given("the week's plan holds four hard sessions in seven days with the commitments")
def plan_over_the_cap(plan_dir: Path) -> None:
    """Store a week with the hard practice, the match and two hard runs.

    Args:
        plan_dir: Data directory.
    """
    constraints = AthleteConstraints.model_validate(constraints_document())
    plan = week(constraints, [session(0, zone=4), session(6, zone=3)])
    LocalPlanStore(plan_dir, WriteLock(plan_dir)).add(plan, PlanAuthor.COACH, STORED_AT)


@given("the athlete said they do not practise road cycling")
def no_road_cycling(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Write the sports file with road cycling not practised.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    sports = tmp_path / "sports.json"
    sports.write_text(json.dumps(NO_ROAD_CYCLING), encoding="utf-8")
    monkeypatch.setenv(SPORTS_ENV, str(sports))


@given("the week's plan holds a road cycling session")
def plan_with_a_ride(plan_dir: Path) -> None:
    """Store a week with the commitments and a road cycling session on Wednesday.

    Args:
        plan_dir: Data directory.
    """
    constraints = AthleteConstraints.model_validate(constraints_document())
    ride = session(2, sport=Sport.ROAD_CYCLING, km=None, title="Endurance ride")
    plan = week(constraints, [ride])
    LocalPlanStore(plan_dir, WriteLock(plan_dir)).add(plan, PlanAuthor.COACH, STORED_AT)


@when("the athlete shows the week's plan")
def show_plan(plan_dir: Path, plan_run: PlanRun, product: Product) -> None:
    """Read the current week.

    Args:
        plan_dir: Data directory.
        plan_run: Run of the scenario.
        product: The product's API.
    """
    plan_run.week = product.get(CURRENT_WEEK)


@then(parsers.parse('the plan is shown as not passing the rules, naming "{rule}"'))
def shown_as_failing(plan_run: PlanRun, rule: str) -> None:
    """The week comes with its plan and a violation of the rule.

    Args:
        plan_run: Run of the scenario.
        rule: The rule the scenario expects.
    """
    assert plan_run.week is not None
    assert plan_run.week["week_start"] == f"{MONDAY:%Y-%m-%d}"
    violations = plan_run.week["checked"]["report"]["violations"]
    assert rule in [violation["check"] for violation in violations]


@given("the athlete's commitments, availability, races and recent activities are known")
def invented_athlete(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    freeze_day: Callable[[dt.date], None],
    mistral: object,
) -> None:
    """Write the invented athlete, recorded in the proposal scenario, and set its day.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
        mistral: The simulated Mistral, replaying the recorded answers.
    """
    _prepare(tmp_path, monkeypatch, freeze_day)


@given("the athlete asked the coach for next week's plan")
def asked_for_next_week(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    freeze_day: Callable[[dt.date], None],
    mistral: SimulatedMistral,
) -> None:
    """Write the invented athlete of the proposal scenario, who asks for next week.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
        mistral: The simulated Mistral, replaying the recorded answers.
    """
    _prepare(tmp_path, monkeypatch, freeze_day)


def _prepare(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, freeze_day: Callable[[dt.date], None]
) -> None:
    """Point the product at the invented athlete of the proposal scenario, on its day.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(API_KEY_ENV, PLACEHOLDER_KEY)
    freeze_day(SCENARIO_NOON.date())


@given(
    "while the coach works, the athlete accepts a memory change: "
    "on Monday, only that part of the day is free"
)
def accepts_monday_slot_only(mistral: SimulatedMistral, product: Product) -> None:
    """Propose that only the part of Monday the proposed sessions take is free now.

    The availability is what the guardrails read, so the week is really checked against
    it; it is accepted while the model answers.

    Args:
        mistral: The simulated Mistral.
        product: The product's API.
    """
    update = AvailabilityUpdate(
        weekday=Weekday.MONDAY, minutes=AVAILABLE_MINUTES, slots=[_monday_slot()]
    )
    (outcome,) = propose_changes([update], MESSAGE_ID, SCENARIO_NOON)
    assert outcome.proposal is not None
    proposal_id = outcome.proposal.proposal_id

    def accept() -> None:
        """Accept the proposal through its route, as the memory column does."""
        product.post(ACCEPT_PROPOSAL.format(proposal_id=proposal_id))

    mistral.while_answering = accept


@given("while the coach works, the athlete says they cannot train on Saturday of next week")
def unavailable_on_saturday(tmp_path: Path, mistral: SimulatedMistral) -> None:
    """Record, while the model answers, that the athlete cannot train on Saturday.

    Args:
        tmp_path: Temporary directory of the test.
        mistral: The simulated Mistral.
    """
    data_dir = tmp_path / "data"

    def record() -> None:
        """Record the fact as a processed message stores it once understood.

        The scenario is about the proposal, not about understanding the message, so the
        fact is written to the journal directly rather than extracted by the model.
        """
        fact = UnavailabilityFact(message_id=MESSAGE_ID, day=_next_week_day(Weekday.SATURDAY))
        LocalJournal(data_dir, WriteLock(data_dir)).record_facts([fact])

    mistral.while_answering = record


@given("the coach is still working when that week starts")
def week_starts_meanwhile(mistral: SimulatedMistral, freeze_day: Callable[[dt.date], None]) -> None:
    """Move the clock to the Monday of the proposed week while the model answers.

    Args:
        mistral: The simulated Mistral.
        freeze_day: Freezes the clock.
    """
    mistral.while_answering = lambda: freeze_day(PROPOSED_WEEK_START)


@then("the athlete is told that the week started while it was proposed, so they can ask again")
def told_the_week_started(plan_run: PlanRun) -> None:
    """The proposal fails with a conflict saying the week started, and inviting to ask again.

    Args:
        plan_run: Run of the scenario.
    """
    job = plan_run.ended()
    assert job["status"] == JobStatus.FAILED
    assert job["failure"]["kind"] == CONFLICT
    assert WEEK_STARTED in job["failure"]["detail"]
    assert ASK_FOR_NEXT_WEEK in job["failure"]["detail"]


@given("the proposed week has its Monday sessions in one part of the day")
def monday_sessions_in_one_slot() -> None:
    """The recorded answer of the model places every Monday session in one part of the day."""
    _monday_slot()


def _monday_slot() -> Slot:
    """Read the one part of Monday the recorded answer of the model plans sessions in.

    Returns:
        That part of the day.
    """
    slots = {slot for day, _, slot in _recorded_sessions() if day is Weekday.MONDAY}
    assert len(slots) == 1, slots
    return slots.pop()


@given("the proposed week has a run on that Saturday")
def run_on_saturday() -> None:
    """The recorded answer of the model holds a run on Saturday, on the road or on trail."""
    runs = [day for day, sport, _ in _recorded_sessions() if sport in RUNS]
    assert Weekday.SATURDAY in runs


RUNS = frozenset({Sport.RUNNING, Sport.TRAIL_RUNNING})
"""Sports that count as a run in the recorded answer of the model."""


def _recorded_sessions() -> list[tuple[Weekday, Sport, Slot]]:
    """Read the day, sport and slot of each session the recorded model answer proposes.

    Returns:
        One triple per session.
    """
    (recording,) = load_planning_recordings()
    content = recording["response"]["choices"][0]["message"]["content"]
    text = (
        content
        if isinstance(content, str)
        else "".join(part["text"] for part in content if part["type"] == "text")
    )
    sessions = json.loads(text)["sessions"]
    return [
        (Weekday(item["weekday"]), Sport(item["sport"]), Slot(item["slot"])) for item in sessions
    ]


def _next_week_day(weekday: Weekday) -> dt.date:
    """Find a day of the week proposed.

    Args:
        weekday: The day of the week.

    Returns:
        Its date.
    """
    return PROPOSED_WEEK_START + dt.timedelta(days=WEEKDAY_ORDER.index(weekday))


@when("the proposal ends")
def proposal_ends(plan_run: PlanRun, product: Product) -> None:
    """Ask for next week and follow the proposal until it ends.

    Args:
        plan_run: Run of the scenario.
        product: The product's API.
    """
    ask_for_next_week(plan_run, product)


@then("the week is stored, checked against the memory as it is now")
def stored_after_check(tmp_path: Path, plan_run: PlanRun) -> None:
    """One version is stored, checked again against the changed inputs, and it passes.

    The week passes both before and after the change, so this proves the change was seen
    and said; AC-1002 proves the check runs against the inputs as they are at the end.

    Args:
        tmp_path: Temporary directory of the test.
        plan_run: Run of the scenario.
    """
    proposal = plan_run.proposal()
    assert [v.version for v in _stored(tmp_path).versions(PROPOSED_WEEK_START)] == [1]
    assert proposal["changed_inputs"]
    assert proposal["checked"]["report"]["violations"] == []


@then(parsers.parse("the athlete is told that their {inputs} changed while the week was proposed"))
def told_what_changed(plan_run: PlanRun, inputs: str) -> None:
    """The proposal names the inputs that changed.

    Args:
        plan_run: Run of the scenario.
        inputs: The inputs, as the athlete reads them.
    """
    assert plan_run.proposal()["changed_inputs"] == [CHANGED_INPUTS[inputs]]


@then(
    parsers.parse(
        "the athlete is told that their {inputs} changed while the week was proposed, "
        "so they can ask again"
    )
)
def told_to_ask_again(plan_run: PlanRun, inputs: str) -> None:
    """The proposal names the inputs that changed, and stores nothing to ask again for.

    Args:
        plan_run: Run of the scenario.
        inputs: The inputs, as the athlete reads them.
    """
    proposal = plan_run.proposal()
    assert proposal["changed_inputs"] == [CHANGED_INPUTS[inputs]]
    assert proposal["refused"] is not None
    assert proposal["checked"] is None


@then("no week is stored")
def nothing_stored(tmp_path: Path, plan_run: PlanRun) -> None:
    """The proposal was refused or ended in a conflict, and no version of the week exists.

    Args:
        tmp_path: Temporary directory of the test.
        plan_run: Run of the scenario.
    """
    job = plan_run.ended()
    is_refused = job["status"] == JobStatus.SUCCEEDED and job["result"]["refused"] is not None
    is_conflict = job["status"] == JobStatus.FAILED and job["failure"]["kind"] == CONFLICT
    assert is_refused or is_conflict, job
    assert _stored(tmp_path).versions(PROPOSED_WEEK_START) == []


@then("the athlete sees that the run is planned on a day they said they cannot train")
def sees_the_broken_rule(plan_run: PlanRun) -> None:
    """The refusal names the rule the week now breaks.

    Args:
        plan_run: Run of the scenario.
    """
    refused = plan_run.proposal()["refused"]
    assert any(UNAVAILABLE_DAY in violation["reason"] for violation in refused["violations"])


@then("the model was asked once")
def model_asked_once(mistral: SimulatedMistral) -> None:
    """The change made meanwhile did not make the coach ask the model again.

    Args:
        mistral: The simulated Mistral.
    """
    assert mistral.requests == 1


@when("the athlete asks the coach for next week's plan")
def ask_for_next_week(plan_run: PlanRun, product: Product) -> None:
    """Ask for next week and follow the proposal until it ends, as the week view does.

    Args:
        plan_run: Run of the scenario.
        product: The product's API.
    """
    plan_run.job = product.run_job(WEEK_PROPOSALS)


def _stored(tmp_path: Path) -> LocalPlanStore:
    """Open the plans of the invented athlete.

    Args:
        tmp_path: Temporary directory of the test.

    Returns:
        The store.
    """
    return LocalPlanStore(tmp_path / "data", WriteLock(tmp_path / "data"))


@then("a week is stored that passes every rule")
def stored_and_passing(tmp_path: Path, plan_run: PlanRun, product: Product) -> None:
    """The proposal succeeded, one version is stored, and next week passes every rule.

    Args:
        tmp_path: Temporary directory of the test.
        plan_run: Run of the scenario.
        product: The product's API.
    """
    assert plan_run.proposal()["changed_inputs"] == []
    assert [v.version for v in _stored(tmp_path).versions(PROPOSED_WEEK_START)] == [1]
    plan_run.week = product.get(NEXT_WEEK)
    assert plan_run.week["checked"]["report"]["violations"] == []


@then(
    "the week states its axis: the energy system it works, general or for one sport, with a summary"
)
def states_its_axis(plan_run: PlanRun) -> None:
    """The stored plan's goal names one of the energy systems, a sport or none, a summary.

    Args:
        plan_run: Run of the scenario.
    """
    assert plan_run.week is not None
    goal = plan_run.week["checked"]["stored"]["plan"]["goal"]
    assert goal["energy_system"] in set(EnergySystem)
    assert goal["sport"] is None or goal["sport"] in set(Sport)
    assert goal["summary"]


@then("the fixed commitments appear at their declared times, marked as fixed")
def commitments_shown(plan_run: PlanRun) -> None:
    """The practice and the match are among the fixed commitments, at their declared start.

    Args:
        plan_run: Run of the scenario.
    """
    document = constraints_document()
    practice = document["weekly_commitments"][0]
    match = document["dated_commitments"][0]
    assert plan_run.week is not None
    placed = plan_run.week["checked"]["stored"]["plan"]["commitments"]
    fixed = {(item["name"], item["kind"], item["start"]) for item in placed}
    assert (practice["name"], practice["kind"], f"{practice['start']}:00") in fixed
    assert (match["name"], match["kind"], f"{match['start']}:00") in fixed


@then("every coached session sits in a slot the athlete has that day")
def sessions_in_slots(tmp_path: Path) -> None:
    """Each coached session of the stored week is in an available slot of its day.

    Args:
        tmp_path: Temporary directory of the test.
    """
    constraints = AthleteConstraints.model_validate(constraints_document(MATCH_OFFSET))
    stored = _stored(tmp_path).latest(SCENARIO_NOON.date() + dt.timedelta(days=1))
    assert stored is not None
    assert stored.plan.sessions
    for session_ in stored.plan.sessions:
        day = constraints.availability.of(WEEKDAY_ORDER[session_.day.weekday()])
        assert session_.slot in day.slots
