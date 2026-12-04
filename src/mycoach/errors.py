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


class LanguageModelAnswerError(LanguageModelError):
    """The model answered, but never in the expected structure, repair attempt included."""


class LanguageModelUnavailableError(LanguageModelError):
    """The language model provider could not be reached or failed on its side, for now."""


class LanguageModelBudgetError(LanguageModelError):
    """The monthly token budget is spent, so no further call is made."""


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
    """The days asked for a fetch are in the wrong order."""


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
    """A session reported done names a day after today."""


class ReportedSessionNotFoundError(MyCoachError):
    """No reported water-polo session, listed or removed, has the day and identifier given."""


class ProfileFileUnreadableError(MyCoachError):
    """A private file the profile page edits cannot be read, so it is not rewritten."""


class ProfileChangedError(MyCoachError):
    """A private file changed while the profile page was rewriting it."""


class RemovalNotFoundError(MyCoachError):
    """No removal of a water-polo row has the identifier given."""
