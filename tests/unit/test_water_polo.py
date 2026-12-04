"""Unit tests for what a report, a removal or an Undo of a water-polo row does to the journal."""

import datetime as dt
import uuid
from pathlib import Path

import pytest
from pydantic import ValidationError

from mycoach.activities import Activity, SportFamily
from mycoach.application.history import water_polo_on_page
from mycoach.application.water_polo import (
    MINUTES_PER_DAY,
    AddedSession,
    SessionCorrection,
    latest_duration,
    listed_water_polo,
)
from mycoach.errors import (
    FutureDayError,
    JournalChangedError,
    RemovalNotFoundError,
    ReportedSessionNotFoundError,
    TapReusedError,
)
from mycoach.facts import (
    Fact,
    Intensity,
    RemovedFact,
    SessionFact,
    SessionStatus,
    Sport,
    WaterPoloKind,
)
from mycoach.load import SessionLoad, session_loads
from mycoach.load_rules import LoadRules
from mycoach.water_polo_reports import (
    RemovalPlan,
    SessionReference,
    is_new_report,
    removal_plan,
    restore_plan,
)

RULES = LoadRules.load(Path(__file__).parents[2] / "knowledge" / "rules")
"""The real coaching rules of the repository."""

TODAY = dt.date(2030, 1, 11)
"""Today in every test: a Friday."""

TUESDAY = dt.date(2030, 1, 8)
"""The day of the sessions."""

REMOVED_AT = dt.datetime(2030, 1, 11, 12, tzinfo=dt.UTC)
"""When the tests remove facts."""

SESSION = uuid.UUID("00000000-0000-4000-8000-0000000000a1")
"""The session added in the tests."""

CORRECTION = uuid.UUID("00000000-0000-4000-8000-0000000000b1")
"""A correction of it."""

REMOVAL = uuid.UUID("00000000-0000-4000-8000-0000000000c1")
"""A removal of a row."""

OTHER_REMOVAL = uuid.UUID("00000000-0000-4000-8000-0000000000c2")
"""Another removal."""

THIRD_REMOVAL = uuid.UUID("00000000-0000-4000-8000-0000000000c3")
"""A third removal."""

ROW = SessionReference(session_id=SESSION, day=TUESDAY)
"""The row of the session added from the table."""

TOLD = SessionReference(session_id=None, day=TUESDAY)
"""The row of the water-polo session told in the chat on Tuesday."""


def _report(
    message_id: str,
    session_id: uuid.UUID | None,
    minutes: int | None,
    effort: int | None,
    kind: WaterPoloKind | None = None,
    sport: Sport | None = Sport.WATER_POLO,
    intensity: Intensity | None = None,
) -> SessionFact:
    """Write a water-polo report of Tuesday.

    Args:
        message_id: The request or message it comes from.
        session_id: The session added from the table, None for one told in the chat.
        minutes: Its duration.
        effort: Its effort.
        kind: Practice or match.
        sport: Its sport, None for a report without sport.
        intensity: The verbal level told.

    Returns:
        The report.
    """
    return SessionFact(
        message_id=message_id,
        status=SessionStatus.REPORTED,
        day=TUESDAY,
        sport=sport,
        label=None,
        duration_minutes=minutes,
        intensity=intensity,
        effort=effort,
        in_group=None,
        water_polo_kind=kind,
        session_id=session_id,
    )


PRACTICE = _report(str(SESSION), SESSION, 90, 6, WaterPoloKind.PRACTICE)
"""A 90-minute practice with an effort of 6, added for Tuesday."""

CORRECTED = _report(str(CORRECTION), SESSION, 75, 7)
"""The practice corrected to 75 minutes and an effort of 7."""

MATCH = _report("message", None, 60, None, WaterPoloKind.MATCH, intensity=Intensity.HIGH)
"""A 60-minute match at high intensity told in the chat."""

RATING = _report("rating", None, None, 9, sport=None)
"""An effort of 9 told for Tuesday without a sport."""

RUN = Activity(
    source="test",
    source_id="run",
    name=None,
    sport=SportFamily.RUNNING.value,
    sport_family=SportFamily.RUNNING,
    start_local=dt.datetime.combine(TUESDAY, dt.time(8)),
    duration_s=45 * 60,
    moving_duration_s=None,
    distance_m=8000,
    elevation_gain_m=None,
    elevation_loss_m=None,
    min_elevation_m=None,
    max_elevation_m=None,
    average_hr_bpm=None,
    max_hr_bpm=None,
    normalized_power_w=None,
)
"""A 45-minute run recorded by the watch on Tuesday."""


def _unread() -> list[Activity]:
    """Stand for activities that cannot be read.

    Raises:
        AssertionError: Always, since a decision that needs no activity never reads them.
    """
    raise AssertionError("the activities were read")


def _none_removed() -> list[RemovedFact]:
    """Stand for a journal where nothing was removed.

    Returns:
        No removed fact.
    """
    return []


def _unread_removed() -> list[RemovedFact]:
    """Stand for removed facts that cannot be read.

    Raises:
        AssertionError: Always, since a request sent again never reads them.
    """
    raise AssertionError("the removed facts were read")


class _Journal:
    """The facts recorded and removed, changed as the operations change them on disk."""

    def __init__(self, *facts: Fact) -> None:
        """Start with facts recorded.

        Args:
            facts: The facts, oldest first.
        """
        self.facts: list[Fact] = list(facts)
        self.removed: list[RemovedFact] = []
        self.activities: list[Activity] = []

    def recorded(self) -> list[Activity]:
        """Read the recorded activities, as the operations do.

        Returns:
            The activities.
        """
        return self.activities

    def read_removed(self) -> list[RemovedFact]:
        """Read the removed facts, as the operations do.

        Returns:
            The removed facts, oldest removal first.
        """
        return self.removed

    def add(self, fact: SessionFact, joins: SessionReference | None = None) -> bool:
        """Record a report from the table, as the operation does.

        Args:
            fact: The report.
            joins: The row it joins, None for a new session.

        Returns:
            True when it was recorded now.
        """
        is_new = is_new_report(fact, self.facts, self.read_removed, TODAY, joins, self.recorded)
        if is_new:
            self.facts.append(fact)
        return is_new

    def remove(self, row: SessionReference, removal_id: uuid.UUID = REMOVAL) -> RemovalPlan:
        """Remove a row, as the operation does.

        Args:
            row: The row.
            removal_id: The identifier the table drew.

        Returns:
            What the removal decided.
        """
        plan = removal_plan(removal_id, row, self.facts, self.removed, self.recorded)
        self.facts = [f for i, f in enumerate(self.facts) if i not in plan.leaving]
        self.removed += [
            RemovedFact(removed_at=REMOVED_AT, fact=f, removal_id=plan.removal_id)
            for f in plan.leaving.values()
        ]
        return plan

    def restore(self, removal_id: uuid.UUID = REMOVAL) -> list[Fact]:
        """Undo a removal, as the operation does.

        Args:
            removal_id: The removal.

        Returns:
            The reports recorded again.
        """
        back = restore_plan(removal_id, self.facts, self.removed, self.recorded)
        self.facts += back
        return back

    def remove_elsewhere(self, fact: Fact) -> None:
        """Remove a fact as the facts page does, under no removal identifier.

        Args:
            fact: The fact.
        """
        self.facts.remove(fact)
        self.removed.append(RemovedFact(removed_at=REMOVED_AT, fact=fact))

    def water_polo(self) -> list[SessionLoad]:
        """Read the water-polo sessions the load counts.

        Returns:
            Their loads, oldest first.
        """
        loads = session_loads(self.activities, self.facts, None, None, RULES)
        return [s for s in loads if s.sport == Sport.WATER_POLO]


def test_a_session_added_counts_once_however_often_it_is_sent() -> None:
    """The same form sent twice records one report, the second answer says so."""
    journal = _Journal()

    assert (journal.add(PRACTICE), journal.add(PRACTICE)) == (True, False)
    assert [(s.session_id, s.systemic_load) for s in journal.water_polo()] == [(SESSION, 540)]


def test_an_identifier_sent_again_with_other_values_is_refused() -> None:
    """A session identifier names one session only."""
    journal = _Journal(PRACTICE)

    with pytest.raises(TapReusedError):
        journal.add(PRACTICE.model_copy(update={"effort": 7}))


def test_a_session_after_today_is_refused() -> None:
    """A session reported done cannot be on a day to come."""
    tomorrow = PRACTICE.model_copy(update={"day": TODAY + dt.timedelta(days=1)})

    with pytest.raises(FutureDayError):
        _Journal().add(tomorrow)


def test_a_report_removed_since_cannot_be_sent_again() -> None:
    """A request whose report was removed records nothing under its identifier."""
    journal = _Journal(PRACTICE)
    journal.remove(ROW)

    with pytest.raises(TapReusedError):
        journal.add(PRACTICE)


def test_a_correction_wins_and_is_recorded_once() -> None:
    """The latest duration and effort count; the correction sent twice is one report."""
    journal = _Journal(PRACTICE)

    assert (journal.add(CORRECTED, ROW), journal.add(CORRECTED, ROW)) == (True, False)
    assert [(s.water_polo_kind, s.systemic_load) for s in journal.water_polo()] == [
        (WaterPoloKind.PRACTICE, 525)
    ]


def test_a_session_told_in_the_chat_is_corrected_by_its_day() -> None:
    """A correction of a row told in the chat joins that session and wins."""
    journal = _Journal(MATCH)

    journal.add(_report(str(CORRECTION), None, 70, 9), TOLD)

    assert [(s.water_polo_kind, s.systemic_load) for s in journal.water_polo()] == [
        (WaterPoloKind.MATCH, 630)
    ]


def test_a_correction_of_a_row_not_listed_is_refused() -> None:
    """No session is made up by a correction."""
    with pytest.raises(ReportedSessionNotFoundError):
        _Journal().add(_report(str(CORRECTION), None, 70, 9), TOLD)


def test_a_table_session_never_merges_with_one_told_in_the_chat() -> None:
    """A practice added the day a match was told is a session of its own."""
    journal = _Journal(MATCH)

    journal.add(PRACTICE)

    assert sorted(s.systemic_load or 0 for s in journal.water_polo()) == [480, 540]


def test_undoing_a_removal_brings_the_correction_back_as_the_latest() -> None:
    """Removed with its correction, the session comes back with the corrected values."""
    journal = _Journal(PRACTICE, CORRECTED)

    removed = journal.remove(ROW)
    assert journal.water_polo() == []
    assert journal.remove(ROW) == RemovalPlan(removal_id=REMOVAL, leaving={}, facts=removed.facts)

    assert journal.restore() == [PRACTICE, CORRECTED]
    assert journal.restore() == []
    assert journal.remove(ROW).leaving == {}
    assert [s.systemic_load for s in journal.water_polo()] == [525]


def test_a_row_another_removal_took_is_answered_without_removing() -> None:
    """A second removal of the same row, as from another tab, names the one that took it."""
    journal = _Journal(PRACTICE)
    journal.remove(ROW)

    again = journal.remove(ROW, OTHER_REMOVAL)

    assert again == RemovalPlan(removal_id=REMOVAL, leaving={}, facts=[])


def test_a_removal_identifier_names_one_row() -> None:
    """The identifier of a removal never removes a second row."""
    journal = _Journal(MATCH, PRACTICE)
    journal.remove(TOLD)

    with pytest.raises(TapReusedError):
        journal.remove(ROW)


def test_removing_a_row_never_listed_is_refused() -> None:
    """A removal names a session that exists, or that a removal of the table took."""
    with pytest.raises(ReportedSessionNotFoundError):
        _Journal().remove(TOLD)


def test_removing_a_row_the_facts_page_removed_is_refused() -> None:
    """Only a removal of the table can be named for Undo."""
    journal = _Journal(PRACTICE)
    journal.remove_elsewhere(PRACTICE)

    with pytest.raises(ReportedSessionNotFoundError):
        journal.remove(ROW)


def test_a_removal_undone_then_removed_elsewhere_is_never_named() -> None:
    """Once its reports came back and left by the facts page, the removal keeps nothing out."""
    journal = _Journal(PRACTICE)
    journal.remove(ROW)
    journal.restore()
    journal.remove_elsewhere(PRACTICE)

    with pytest.raises(ReportedSessionNotFoundError):
        journal.remove(ROW, OTHER_REMOVAL)
    assert journal.water_polo() == []


def test_a_row_names_the_removal_still_in_force_behind_one_undone() -> None:
    """A later removal undone and emptied elsewhere never hides the one keeping the match out."""
    later = _report("later", None, 30, None, WaterPoloKind.MATCH)
    journal = _Journal(MATCH)
    journal.remove(TOLD)
    journal.facts.append(later)
    journal.remove(TOLD, OTHER_REMOVAL)
    journal.restore(OTHER_REMOVAL)
    journal.remove_elsewhere(later)

    again = journal.remove(TOLD, THIRD_REMOVAL)

    assert again == RemovalPlan(removal_id=REMOVAL, leaving={}, facts=[])
    assert journal.restore() == [MATCH]


def test_removing_a_row_told_in_the_chat_takes_its_reports_without_sport() -> None:
    """An effort told without sport for the match leaves with it: nothing of it counts."""
    journal = _Journal(MATCH, RATING)

    removed = journal.remove(TOLD)

    assert removed.facts == [MATCH, RATING]
    assert session_loads([], journal.facts, None, None, RULES) == []


def test_undoing_a_removal_never_made_is_refused() -> None:
    """Only a removal of a water-polo row can be undone, and an unknown one says so."""
    with pytest.raises(RemovalNotFoundError):
        _Journal(PRACTICE).restore()


def test_undo_is_refused_once_the_session_was_told_again() -> None:
    """A report told after the removal is never overtaken by the older ones."""
    journal = _Journal(MATCH)
    journal.remove(TOLD)
    journal.facts.append(MATCH.model_copy(update={"message_id": "later message"}))

    with pytest.raises(JournalChangedError):
        journal.restore()


def test_a_report_removed_again_elsewhere_never_comes_back() -> None:
    """Undo sent again after the report left through the facts page records nothing."""
    journal = _Journal(PRACTICE)
    journal.remove(ROW)
    journal.restore()
    journal.remove_elsewhere(PRACTICE)

    assert journal.restore() == []
    assert journal.water_polo() == []


def test_undo_is_refused_once_a_report_without_sport_would_join_the_session() -> None:
    """A report told since the removal never changes the session brought back."""
    journal = _Journal(MATCH)
    journal.remove(TOLD)
    journal.facts.append(RATING)

    with pytest.raises(JournalChangedError):
        journal.restore()


def test_the_page_lists_the_sessions_and_the_duration_to_start_from() -> None:
    """Both water-polo rows are listed, the latest giving the duration a new one starts from."""
    loads = session_loads([], [MATCH, PRACTICE], None, None, RULES)

    listed = listed_water_polo(loads)

    assert [(s.session_id, s.water_polo_kind) for s in listed] == [
        (None, WaterPoloKind.MATCH),
        (SESSION, WaterPoloKind.PRACTICE),
    ]
    assert latest_duration(listed) == PRACTICE.duration_minutes


def test_a_page_lists_the_sessions_of_its_days_newest_first() -> None:
    """Page 1 shows the latest sessions first; an older one waits for the page covering it."""
    earlier = MATCH.model_copy(update={"message_id": "earlier", "day": dt.date(2030, 1, 1)})
    listed = listed_water_polo(session_loads([], [earlier, MATCH, PRACTICE], None, None, RULES))
    first_page_oldest = dt.date(2030, 1, 5)

    first = water_polo_on_page(listed, 1, 2, None, first_page_oldest)
    second = water_polo_on_page(listed, 2, 2, first_page_oldest, None)

    assert [(s.day, s.water_polo_kind) for s in first] == [
        (TUESDAY, WaterPoloKind.PRACTICE),
        (TUESDAY, WaterPoloKind.MATCH),
    ]
    assert [s.day for s in second] == [dt.date(2030, 1, 1)]
    assert water_polo_on_page(listed, 3, 2, None, None) == []


def test_a_session_longer_than_a_day_is_refused() -> None:
    """A duration no session can have is a typo, refused before anything is recorded."""
    too_long = {
        "session_id": SESSION,
        "day": TUESDAY,
        "water_polo_kind": WaterPoloKind.PRACTICE,
        "duration_minutes": MINUTES_PER_DAY + 1,
        "effort": 6,
    }

    with pytest.raises(ValidationError):
        AddedSession.model_validate(too_long)


def test_a_new_session_or_a_request_sent_again_reads_no_activity() -> None:
    """Only a decision that needs the activities reads them, so a broken one blocks less."""
    journal = _Journal()
    journal.add(PRACTICE)
    journal.remove(ROW)
    journal.restore()

    assert is_new_report(CORRECTED, [], _none_removed, TODAY, None, _unread)
    assert removal_plan(REMOVAL, ROW, journal.facts, journal.removed, _unread).leaving == {}
    assert restore_plan(REMOVAL, journal.facts, journal.removed, _unread) == []


def test_a_rating_without_sport_stays_with_the_activity_it_describes() -> None:
    """With a run recorded that day, the effort told without sport is the run's, not the match's."""
    journal = _Journal(MATCH, RATING)
    journal.activities = [RUN]

    removed = journal.remove(TOLD)

    assert removed.facts == [MATCH]
    assert journal.facts == [RATING]
    assert journal.water_polo() == []


def test_undo_brings_a_session_back_beside_a_recorded_activity() -> None:
    """The match removed on a day with a run comes back whole, the run's effort untouched."""
    journal = _Journal(MATCH, RATING)
    journal.activities = [RUN]
    journal.remove(TOLD)

    back = journal.restore()

    assert back == [MATCH]
    assert [s.duration_minutes for s in journal.water_polo()] == [60]


def test_a_form_sent_again_reads_no_removed_fact() -> None:
    """A request already recorded is answered even when the removed facts cannot be read."""
    is_new = is_new_report(PRACTICE, [PRACTICE], _unread_removed, TODAY, None, _unread)

    assert not is_new


def test_a_session_added_is_reported_under_the_identifier_the_table_drew() -> None:
    """Its message and session identifiers are the client's, beside its kind, day and values."""
    added = AddedSession(
        session_id=SESSION,
        day=TUESDAY,
        water_polo_kind=WaterPoloKind.PRACTICE,
        duration_minutes=90,
        effort=6,
    )

    assert added.fact() == PRACTICE


def test_a_correction_names_no_kind_and_the_session_keeps_its_own() -> None:
    """The correction joins the row under its own identifier, and the load keeps the practice."""
    correction = SessionCorrection(
        correction_id=CORRECTION, session=ROW, duration_minutes=75, effort=7
    )
    journal = _Journal(PRACTICE)

    assert correction.fact() == CORRECTED
    assert journal.add(correction.fact(), ROW)
    assert [s.water_polo_kind for s in journal.water_polo()] == [WaterPoloKind.PRACTICE]
