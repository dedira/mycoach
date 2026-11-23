"""Domain exceptions. Every error raised by MyCoach derives from `MyCoachError`."""


class MyCoachError(Exception):
    """Base class for all MyCoach errors."""


class ConfigurationError(MyCoachError):
    """A required setting is missing or invalid."""


class ActivitySourceError(MyCoachError):
    """The activity source could not be reached or returned unusable data."""


class ActivitySourceAuthError(ActivitySourceError):
    """The activity source rejected the key or the token."""


class ActivitySourceRateLimitError(ActivitySourceError):
    """The activity source refused the request because of too many calls."""


class LanguageModelError(MyCoachError):
    """The language model could not be reached or did not return a usable answer."""


class LanguageModelAuthError(LanguageModelError):
    """The language model provider rejected the API key."""


class LanguageModelRateLimitError(LanguageModelError):
    """The language model provider refused the request because of too many calls."""


class LanguageModelBudgetError(LanguageModelError):
    """The monthly token budget is spent, so no further call is made."""


class PersonalDataLeakError(MyCoachError):
    """An outgoing payload still contains a personal identifier."""


class ContradictoryDayError(MyCoachError):
    """A day was given both as an offset and as a weekday, and they disagree."""
