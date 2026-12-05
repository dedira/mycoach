"""Domain exceptions. Every error raised by MyCoach derives from `MyCoachError`."""

import datetime as dt
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class SourceStep(StrEnum):
    """A step of a fetch from the activity source."""

    KEY_EXCHANGE = "key_exchange"
    ACTIVITY_SEARCH = "activity_search"
    ACTIVITY_DOWNLOAD = "activity_download"


class ErrorValues(BaseModel):
    """What an error names, typed, so a client words it in its own language.

    Each error class says in its docstring which values it gives; the others stay empty.

    Attributes:
        names: The things concerned: a file, or the fields of a profile section refused.
        first: The first day concerned.
        last: The last day concerned.
        today: The day the error was met on.
        count: A count, such as the days of a window or the tokens spent.
        limit: The limit the count breaks.
        source: The name of the activity source.
        step: The step of a fetch it failed at.
    """

    model_config = ConfigDict(frozen=True)

    names: tuple[str, ...] = ()
    first: dt.date | None = None
    last: dt.date | None = None
    today: dt.date | None = None
    count: int | None = None
    limit: int | None = None
    source: str | None = None
    step: SourceStep | None = None


NO_VALUES = ErrorValues()
"""The values of an error that names nothing."""


class MyCoachError(Exception):
    """Base class for all MyCoach errors.

    Attributes:
        values: What the error names, typed.
    """

    def __init__(self, message: str = "", *, values: ErrorValues = NO_VALUES) -> None:
        """Describe the error.

        Args:
            message: What went wrong, in English, for the log and the developer.
            values: What the error names, typed, for the athlete's words.
        """
        super().__init__(message)
        self.values = values


class ConfigurationError(MyCoachError):
    """A required setting is missing or invalid."""


class ActivitySourceError(MyCoachError):
    """The activity source could not be reached or returned unusable data.

    Values: `source`, and `step` when it failed at a step of the fetch.
    """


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


class LanguageModelAnswerError(LanguageModelError):
    """The model answered, but never in the expected structure, repair attempt included."""


class LanguageModelUnavailableError(LanguageModelError):
    """The language model provider could not be reached or failed on its side, for now."""


class LanguageModelBudgetError(LanguageModelError):
    """The monthly token budget is spent, so no further call is made. Values: `count`, `limit`."""


class PersonalDataLeakError(MyCoachError):
    """An outgoing payload still contains a personal identifier."""


class FactReferenceError(MyCoachError):
    """A reference the athlete gave names no single recorded fact or message."""


class JournalChangedError(MyCoachError):
    """The journal changed between reading facts and removing them."""


class DebriefActivityError(MyCoachError):
    """No recorded activity that a rating can reach has the identifier given."""


class TapReusedError(MyCoachError):
    """A tap identifier already recorded another effort."""


class MemoryConflictError(MyCoachError):
    """A change to the memory contradicts the rest of it, or cannot be placed."""


class MemoryReferenceError(MyCoachError):
    """A reference the athlete gave names no single pending memory proposal."""


class WeekStartedError(MyCoachError):
    """The days to plan moved before the new version of the week ended."""


class WeekOverError(MyCoachError):
    """No day of the current week is left to plan."""


class ProposalDecidedError(MyCoachError):
    """A memory proposal was already decided the other way."""


class ConstraintsChangedError(MyCoachError):
    """The constraints file changed between reading it and writing the accepted change."""


class WriteLockTimeoutError(MyCoachError):
    """Another process or thread held the write lock for longer than a write may wait."""


class JobNotFoundError(MyCoachError):
    """No job has the identifier given."""


class JobInterruptedError(MyCoachError):
    """A job stopped with the server before it ended."""


class JobIdentifierTakenError(MyCoachError):
    """A job of another kind already has the identifier given."""


class FetchWindowError(MyCoachError):
    """The days asked for a fetch cannot be fetched; raised as one of its subclasses."""


class FetchAfterTodayError(FetchWindowError):
    """The last day asked for a fetch is after today. Values: `last`, `today`."""


class FetchWindowReversedError(FetchWindowError):
    """The first day asked for a fetch comes after the last. Values: `first`, `last`."""


class FetchWindowTooLongError(FetchWindowError):
    """The days asked for a fetch are too many. Values: `first`, `last`, `count`, `limit`."""


class JobPendingError(MyCoachError):
    """A job of the same kind is already queued or running, for other inputs."""


class MessageProcessedError(MyCoachError):
    """A message was already processed, so it is not processed again."""


class NoEarlierVersionError(MyCoachError):
    """The week has no version before the current one to restore."""


class PlanRestoredError(MyCoachError):
    """The athlete restored a version of the week while a new one was being made."""


class VersionChangedError(MyCoachError):
    """The version a restore was asked to replace is no longer the plan."""


class VersionNotFoundError(MyCoachError):
    """A week has no version of the number asked for."""


class ActivityNotFoundError(MyCoachError):
    """No recorded activity, listed or removed, has the identifier given."""


class BriefSessionNotFoundError(MyCoachError):
    """No session of today in the version named has the place given."""


class FutureDayError(MyCoachError):
    """A day given is after today: a session reported done, a test or a last episode.

    Values: `names`, the field of each day in a profile section, or `first`, the day of a
    session reported done.
    """


class PastRaceError(MyCoachError):
    """A race added or moved on the profile page is dated before today.

    Values: `names`, the field of each race's date, such as `races.2.date`.
    """


class ReportedSessionNotFoundError(MyCoachError):
    """No reported water-polo session, listed or removed, has the day and identifier given."""


class ProfileFileUnreadableError(MyCoachError):
    """A private file the profile page edits cannot be read, so it is not rewritten.

    Values: `names`, the file's name.
    """


class RemovalNotFoundError(MyCoachError):
    """No removal of a water-polo row has the identifier given."""
