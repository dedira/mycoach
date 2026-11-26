"""Local log of the tokens spent on language models, one JSON line per call.

It makes the running cost observable per task and lets code enforce a monthly budget.
"""

from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from mycoach.errors import ConfigurationError
from mycoach.language_model import TokenUsage
from mycoach.write_lock import WriteLock


class LocalUsageLog:
    """Appends token usage to a JSON Lines file and sums it per month (a `UsageLog`)."""

    def __init__(self, path: Path, lock: WriteLock) -> None:
        """Set the log file and the lock its writes take.

        Args:
            path: JSON Lines file, such as `data/usage/model_usage.jsonl`.
            lock: The write lock of the data directory the file is in.
        """
        self._path = path
        self._lock = lock

    def record(self, usages: Iterable[TokenUsage]) -> None:
        """Append usage entries.

        Args:
            usages: Entries to append, in call order.

        Raises:
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._lock.held():
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as log:
                log.writelines(usage.model_dump_json() + "\n" for usage in usages)

    def tokens_in_month(self, moment: datetime) -> int:
        """Sum the tokens spent in the UTC calendar month of a moment.

        Args:
            moment: Any time-zone aware moment of the month to sum.

        Returns:
            Input and output tokens of that month.

        Raises:
            ConfigurationError: A line of the log is not a valid usage entry.
        """
        if not self._path.is_file():
            return 0
        total = 0
        for number, line in enumerate(self._path.read_text(encoding="utf-8").splitlines(), 1):
            try:
                usage = TokenUsage.model_validate_json(line)
            except ValidationError as error:
                raise ConfigurationError(
                    f"Invalid usage log line {number} in {self._path}"
                ) from error
            if usage.is_in_month_of(moment):
                total += usage.total_tokens
        return total
