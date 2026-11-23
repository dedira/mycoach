"""Root pytest configuration: loads the step definitions of the acceptance scenarios.

Pytest only accepts `pytest_plugins` in the root conftest. Every module of
`tests.functional.steps` is loaded, so a new step module cannot be forgotten.
"""

from tests.functional.steps import step_modules

pytest_plugins = step_modules()
