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
