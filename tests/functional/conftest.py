"""Select the acceptance scenarios that run as functional tests.

Only `@poc` and `@active` scenarios run, and only the `@deterministic` ones: `@evaluated`
scenarios belong to the evaluation harness. A scenario with a step that has no
definition yet is reported as an expected failure, "not built yet", so the gap stays
visible in every run instead of failing the build or disappearing. A scenario declared
built by a step module fails instead, so a broken step wording cannot hide it.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from pytest_bdd.parser import Feature, Scenario, Step

from tests.functional.steps import built_scenarios

FUNCTIONAL_DIR = Path(__file__).parent
"""Directory of the functional tests. Collection hooks leave other tests untouched."""

RUN_STATUSES = frozenset({"poc", "active"})
"""Scenario statuses that must be executed by a functional test."""

VERIFIED_HERE = "deterministic"
"""Verification tag of the scenarios run here, with exact assertions."""

MARKER_TAGS = RUN_STATUSES | {"draft", "deprecated", "evaluated", VERIFIED_HERE}
"""Tags turned into pytest markers. ID tags (AC, N, J) only trace and are not markers."""


def pytest_bdd_apply_tag(tag: str, function: Callable[..., object]) -> bool | None:
    """Turn only the status and verification tags into markers.

    Args:
        tag: Tag of the scenario, without `@`.
        function: Test function of the scenario.

    Returns:
        None to let pytest-bdd mark the function, True to skip an ID tag.
    """
    return None if tag in MARKER_TAGS else True


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Deselect the scenarios that are not run as functional tests.

    Args:
        config: Pytest configuration.
        items: Collected tests, edited in place.
    """
    kept: list[pytest.Item] = []
    dropped: list[pytest.Item] = []
    for item in items:
        is_functional = FUNCTIONAL_DIR in item.path.parents
        has_run_status = any(item.get_closest_marker(status) for status in RUN_STATUSES)
        is_verified_here = item.get_closest_marker(VERIFIED_HERE) is not None
        is_kept = not is_functional or (has_run_status and is_verified_here)
        (kept if is_kept else dropped).append(item)
    if dropped:
        config.hook.pytest_deselected(items=dropped)
        items[:] = kept


def pytest_bdd_step_func_lookup_error(
    request: pytest.FixtureRequest,
    feature: Feature,
    scenario: Scenario,
    step: Step,
    exception: Exception,
) -> None:
    """Report a scenario whose behaviour is not built yet as an expected failure.

    Args:
        request: Request of the scenario test.
        feature: Feature of the scenario.
        scenario: Scenario being run.
        step: Step without a definition.
        exception: Error pytest-bdd would raise.
    """
    missing = f"no definition for '{step.keyword} {step.name}'"
    if scenario.tags & built_scenarios():
        pytest.fail(f"built scenario {sorted(scenario.tags & built_scenarios())}: {missing}")
    pytest.xfail(f"not built yet: {missing}")
