"""Unit tests for the local token usage log."""

from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from mycoach.errors import ConfigurationError
from mycoach.language_model import ModelRole, TokenUsage
from mycoach.usage_log import LocalUsageLog
from mycoach.write_lock import WriteLock


def _usage(called_at: datetime, input_tokens: int, output_tokens: int) -> TokenUsage:
    """Build a usage entry.

    Args:
        called_at: Time of the call.
        input_tokens: Input tokens.
        output_tokens: Output tokens.

    Returns:
        The entry.
    """
    return TokenUsage(
        model_role=ModelRole.EXTRACTION,
        model_id="test-model",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        called_at=called_at,
    )


def test_tokens_in_month_sums_only_that_month(tmp_path: Path) -> None:
    """Entries of other months are ignored."""
    log = LocalUsageLog(tmp_path / "usage" / "model_usage.jsonl", WriteLock(tmp_path))
    log.record(
        [
            _usage(datetime(2030, 1, 31, 23, tzinfo=UTC), 100, 10),
            _usage(datetime(2030, 2, 1, 8, tzinfo=UTC), 200, 20),
            _usage(datetime(2030, 2, 15, 8, tzinfo=UTC), 300, 30),
        ]
    )

    assert log.tokens_in_month(datetime(2030, 2, 10, tzinfo=UTC)) == 550


def test_months_are_compared_in_utc(tmp_path: Path) -> None:
    """A call just after midnight in Paris on the 1st still belongs to the previous UTC month."""
    paris = timezone(timedelta(hours=1))
    log = LocalUsageLog(tmp_path / "model_usage.jsonl", WriteLock(tmp_path))
    log.record([_usage(datetime(2030, 2, 1, 0, 30, tzinfo=paris), 100, 10)])

    assert log.tokens_in_month(datetime(2030, 1, 15, tzinfo=UTC)) == 110
    assert log.tokens_in_month(datetime(2030, 2, 15, tzinfo=UTC)) == 0


def test_tokens_in_month_is_zero_without_log(tmp_path: Path) -> None:
    """Nothing spent yet."""
    log = LocalUsageLog(tmp_path / "model_usage.jsonl", WriteLock(tmp_path))

    assert log.tokens_in_month(datetime(2030, 2, 10, tzinfo=UTC)) == 0


def test_tokens_in_month_rejects_a_corrupt_line(tmp_path: Path) -> None:
    """A corrupt log is an error, never read as zero."""
    path = tmp_path / "model_usage.jsonl"
    path.write_text("not json\n", encoding="utf-8")

    with pytest.raises(ConfigurationError):
        LocalUsageLog(path, WriteLock(path.parent)).tokens_in_month(
            datetime(2030, 2, 10, tzinfo=UTC)
        )
