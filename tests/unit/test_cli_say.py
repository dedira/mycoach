"""Unit tests for how a failed message is classified for the athlete."""

import pytest

from mycoach.cli.say import _failed_outcome
from mycoach.errors import (
    ConfigurationError,
    ContradictoryDayError,
    LanguageModelAnswerError,
    LanguageModelBudgetError,
    LanguageModelError,
    LanguageModelRateLimitError,
    LanguageModelUnavailableError,
    MyCoachError,
    PersonalDataLeakError,
)
from mycoach.facts import ProcessingOutcome


@pytest.mark.parametrize(
    ("error", "outcome"),
    [
        (LanguageModelRateLimitError("x"), ProcessingOutcome.RETRY_LATER),
        (LanguageModelUnavailableError("x"), ProcessingOutcome.RETRY_LATER),
        (LanguageModelAnswerError("x"), ProcessingOutcome.NOT_UNDERSTOOD),
        (ContradictoryDayError("x"), ProcessingOutcome.NOT_UNDERSTOOD),
        (LanguageModelBudgetError("x"), ProcessingOutcome.NOT_PROCESSED),
        (LanguageModelError("x"), ProcessingOutcome.NOT_PROCESSED),
        (ConfigurationError("x"), ProcessingOutcome.NOT_PROCESSED),
        (PersonalDataLeakError("x"), ProcessingOutcome.NOT_PROCESSED),
    ],
)
def test_failure_is_classified_by_what_the_athlete_can_do(
    error: MyCoachError, outcome: ProcessingOutcome
) -> None:
    """Temporary failures ask to retry later, wrong answers to rephrase, the rest to fix."""
    assert _failed_outcome(error) is outcome
