"""Step definitions of the acceptance criteria, one module per feature file.

Each module declares `BUILT_SCENARIOS`, the `AC-xxx` whose behaviour it fully builds. A
built scenario that meets a step without a definition fails instead of being reported
as not built yet.
"""

import importlib
import pkgutil

BUILT_ATTRIBUTE = "BUILT_SCENARIOS"
"""Name of the set of built scenario IDs in each step module."""


def step_modules() -> list[str]:
    """List the step modules of this package.

    Returns:
        Their dotted names.
    """
    return [f"{__name__}.{module.name}" for module in pkgutil.iter_modules(__path__)]


def built_scenarios() -> frozenset[str]:
    """Collect the scenario IDs that the step modules declare as built.

    Returns:
        The `AC-xxx` IDs, without `@`.
    """
    built: set[str] = set()
    for name in step_modules():
        built |= getattr(importlib.import_module(name), BUILT_ATTRIBUTE)
    return frozenset(built)
