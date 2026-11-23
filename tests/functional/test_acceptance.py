"""Bind every scenario of `acceptance/` to a functional test.

The conftest of this package decides which scenarios run. Step definitions live in
`tests.functional.steps`, one module per feature file.
"""

from pytest_bdd import scenarios

scenarios(".")
