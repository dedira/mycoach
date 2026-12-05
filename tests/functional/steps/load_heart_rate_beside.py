"""Steps of the heart rate effort shown beside the effort that counts.

The load is computed from the recorded indoor ride, whose heart rate places it in the
moderate band; its power, or the athlete's rating, is what counts.
"""

import re
from pathlib import Path

from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, then

from mycoach.application.settings import write_lock
from mycoach.facts import Intensity, SessionFact, SessionStatus, Sport
from mycoach.journal import LocalJournal
from mycoach.load import EffortSource
from mycoach.load_rules import LoadRules
from tests.fixtures.recorded_week import VIRTUAL_RIDE_DAY
from tests.functional.steps.load import RULES_DIR, LoadRun
from tests.functional.steps.load_heart_rate import only_session

BUILT_SCENARIOS = frozenset({"AC-216", "AC-217", "AC-318", "AC-320"})
"""Scenarios fully built and verified here."""

RATING_TAP = "00000000-0000-4000-8000-0000000000a7"
"""Source of the rating the athlete gave the ride."""

SHADOW = "element => getComputedStyle(element).boxShadow"
"""Reads the computed shadow of an element, where its outline is drawn."""

NO_SHADOW = "none"
"""The computed shadow of an element without outline."""

RIDE_EFFORT = re.compile(r", Friday,? .*(Rate|Change) it$")
"""Name of the ride's effort button, which finds its row in the activities table."""


@given(parsers.parse("the athlete rated Friday's indoor ride {effort:d}"))
def rated_ride(load_dir: Path, effort: int) -> None:
    """Record the athlete's rating of the ride, as a tap does.

    Args:
        load_dir: Data directory.
        effort: The effort the athlete gave.
    """
    fact = SessionFact(
        message_id=RATING_TAP,
        status=SessionStatus.REPORTED,
        day=VIRTUAL_RIDE_DAY,
        sport=Sport.INDOOR_CYCLING,
        label=None,
        duration_minutes=None,
        intensity=None,
        effort=effort,
        in_group=None,
    )
    LocalJournal(load_dir, write_lock()).record_facts([fact])


@then(parsers.parse("the ride counts with the effort of {effort:d} the athlete gave"))
def counts_rating(load_run: LoadRun, effort: int) -> None:
    """The ride counts with the athlete's effort.

    Args:
        load_run: Run of the scenario.
        effort: The effort the athlete gave.
    """
    assert load_run.summary is not None
    session = only_session(load_run.summary)
    assert (session.effort, session.effort_source) == (effort, EffortSource.RATED)


@then("the ride also shows a moderate effort estimated from its heart rate, which does not count")
def shows_heart_rate(load_run: LoadRun) -> None:
    """The ride carries the moderate band of its heart rate, apart from the effort counted.

    Args:
        load_run: Run of the scenario.
    """
    assert load_run.summary is not None
    session = only_session(load_run.summary)
    anchor = LoadRules.load(RULES_DIR).anchors.for_intensity(Intensity.MODERATE)
    assert session.heart_rate_effort is not None
    assert (session.heart_rate_effort.band, session.heart_rate_effort.effort) == (
        Intensity.MODERATE,
        anchor.rpe,
    )
    assert session.effort_source is not EffortSource.HEART_RATE
    assert session.effort != session.heart_rate_effort.effort


@then(
    "the activities table shows Friday's indoor ride with two effort badges in their band colours"
)
def two_badges(page: Page) -> None:
    """The ride's row shows the maximal effort that counts and the moderate heart rate one.

    Args:
        page: The athlete's browser tab.
    """
    table = page.get_by_role("table", name="Activities")
    row = table.get_by_role("row").filter(has=page.get_by_role("button", name=RIDE_EFFORT))
    expect(row).to_contain_text("Maximal 10")
    expect(row).to_contain_text("Moderate 5")


@then("only the maximal effort estimated from its power is outlined")
def counted_outlined(page: Page) -> None:
    """The badge of the effort that counts has an outline; the heart rate one has none.

    The outline is drawn as an inset shadow, so it is read from the computed style.

    Args:
        page: The athlete's browser tab.
    """
    table = page.get_by_role("table", name="Activities")
    row = table.get_by_role("row").filter(has=page.get_by_role("button", name=RIDE_EFFORT))
    counted = row.get_by_role("button", name=re.compile("estimated from power, counts"))
    heart_rate = row.get_by_title("Heart rate: Moderate 5 of 10, does not count")
    counted_badge = counted.get_by_text("Maximal 10")
    expect(counted_badge).to_have_count(1)
    expect(heart_rate).to_have_count(1)
    assert counted_badge.evaluate(SHADOW) != NO_SHADOW
    assert heart_rate.evaluate(SHADOW) == NO_SHADOW


@then(
    "the activities table shows the virtual ride with an effort estimated from its power,"
    " which counts"
)
def power_estimate_shown(page: Page) -> None:
    """The ride's badge names power as the measure of its effort, and no heart rate badge.

    Args:
        page: The athlete's browser tab.
    """
    table = page.get_by_role("table", name="Activities")
    badge = table.get_by_role("button", name=re.compile("estimated from power, counts"))
    expect(badge).to_have_count(1)
    expect(table.get_by_title(re.compile("^Heart rate:"))).to_have_count(0)
