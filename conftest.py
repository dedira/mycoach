"""Root pytest configuration: loads the step definitions of the acceptance scenarios.

Pytest only accepts `pytest_plugins` in the root conftest. Every module of
`tests.functional.steps` is loaded, so a new step module cannot be forgotten. Their
fixtures (`data_dir`, `garmin`, `fetch_run`) are therefore visible to every test: unit
tests must not request them. `tests.functional.product` adds the `product` fixture, the
API every scenario drives.
"""

from tests.functional.steps import step_modules

pytest_plugins = ["tests.functional.product", *step_modules()]
