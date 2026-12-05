"""Unit tests for the Constraints and availability edit: the file it writes, what it refuses."""

from typing import Any

import pytest
from pydantic import ValidationError

from mycoach.constraints_edit import ConstraintsEdit, constraints_of
from tests.fixtures.planning import constraints_document


def _section(**changes: Any) -> dict[str, Any]:
    """Write the invented constraints as the section sends them.

    Args:
        **changes: Parts of the section changed.

    Returns:
        The section.
    """
    document = constraints_document()
    del document["schema_version"]
    return {**document, **changes}


def test_the_file_holds_the_section_and_its_version() -> None:
    """The section saved is the constraints file, versioned."""
    written = constraints_of(ConstraintsEdit.model_validate(_section()))

    assert written.schema_version == 1
    assert written.weekly_commitments[0].weekdays[0].value == "tuesday"


def test_the_dated_commitments_are_written_soonest_first() -> None:
    """Whatever the order of the section, dated commitments are listed by date."""
    match = constraints_document()["dated_commitments"][0]
    earlier = {**match, "name": "Friendly", "date": "2020-01-01"}
    edit = ConstraintsEdit.model_validate(_section(dated_commitments=[match, earlier]))

    assert [c.name for c in constraints_of(edit).dated_commitments] == ["Friendly", "Match"]


@pytest.mark.parametrize(
    ("changes", "named"),
    [
        ({"duration_minutes": 0}, "duration_minutes"),
        ({"weekdays": []}, "weekdays"),
        ({"skipped_dates": ["2030-01-16"]}, "skipped dates not on the commitment's weekdays"),
    ],
)
def test_a_commitment_that_cannot_be_true_is_refused_naming_it(
    changes: dict[str, Any], named: str
) -> None:
    """A commitment lasting no time, on no day, or skipped on another day is refused."""
    practice = {**constraints_document()["weekly_commitments"][0], **changes}

    with pytest.raises(ValidationError, match=named):
        ConstraintsEdit.model_validate(_section(weekly_commitments=[practice]))
