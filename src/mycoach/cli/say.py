"""Command `mycoach-say`: send one message to the coach, which records what it states.

The message is saved first, so that it is never lost, even when the model fails.
"""

import argparse
import os
import sys
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

from mycoach.cli.settings import EXIT_ERROR, EXIT_OK, data_directory
from mycoach.errors import ConfigurationError, MyCoachError
from mycoach.facts import AthleteMessage, CheckInFact, Fact, SessionFact, UnavailabilityFact
from mycoach.journal import LocalJournal
from mycoach.model_gateway import ModelGateway
from mycoach.privacy import PersonalIdentifiers
from mycoach.providers.mistral import MistralLanguageModel
from mycoach.understanding import understand
from mycoach.usage_log import LocalUsageLog

API_KEY_ENV = "MISTRAL_API_KEY"  # pragma: allowlist secret
"""Environment variable holding the Mistral API key."""

IDENTIFIERS_ENV = "MYCOACH_IDENTIFIERS"
"""Environment variable overriding the personal identifiers file."""

DEFAULT_IDENTIFIERS = Path("private/identifiers.json")
"""Personal identifiers file used when the environment variable is not set."""

USAGE_LOG = Path("usage/model_usage.jsonl")
"""Token usage log, under the data directory."""

UNKNOWN = "unknown"
"""Shown for a detail the athlete did not give."""


def main(argv: list[str] | None = None) -> int:
    """Save a message, record the facts it states and print them.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code.
    """
    text = _parse_arguments(argv)
    data_dir = data_directory()
    journal = LocalJournal(data_dir)
    message = AthleteMessage(message_id=str(uuid.uuid4()), received_at=datetime.now(UTC), text=text)
    journal.record_message(message)
    try:
        gateway = ModelGateway(
            MistralLanguageModel(_read_api_key()),
            PersonalIdentifiers.load(_identifiers_path()),
            LocalUsageLog(data_dir / USAGE_LOG),
        )
        understanding = understand(message, date.today(), gateway)
    except MyCoachError as error:
        print(
            f"error: your message is saved, but the coach could not process it ({error}). "
            "Send it again later.",
            file=sys.stderr,
        )
        return EXIT_ERROR
    journal.record_facts(understanding.facts)
    _print_facts(understanding.facts)
    return EXIT_OK


def _parse_arguments(argv: list[str] | None) -> str:
    """Read the message from the command line.

    Args:
        argv: Arguments to parse, `sys.argv[1:]` when `None`.

    Returns:
        The message, its words joined by spaces.
    """
    parser = argparse.ArgumentParser(
        prog="mycoach-say", description="Send one message to the coach."
    )
    parser.add_argument("words", nargs="+", help="the message, quoted or not")
    return " ".join(parser.parse_args(argv).words)


def _read_api_key() -> str:
    """Read the Mistral API key from the environment.

    Returns:
        The key, stripped of surrounding whitespace.

    Raises:
        ConfigurationError: The variable is missing or empty.
    """
    api_key = os.environ.get(API_KEY_ENV, "").strip()
    if not api_key:
        raise ConfigurationError(f"{API_KEY_ENV} is not set: put it in the .env file")
    return api_key


def _identifiers_path() -> Path:
    """Locate the personal identifiers file.

    Returns:
        The file named by `IDENTIFIERS_ENV`, or `DEFAULT_IDENTIFIERS`.
    """
    return Path(os.environ.get(IDENTIFIERS_ENV, DEFAULT_IDENTIFIERS))


def _print_facts(facts: list[Fact]) -> None:
    """Print what was recorded, one line per fact.

    Args:
        facts: Recorded facts.
    """
    if not facts:
        print("Nothing to record from your message.")
        return
    print("Recorded from your message:")
    for fact in facts:
        print(f"  {_describe(fact)}")


def _describe(fact: Fact) -> str:
    """Describe one fact on a line, naming each unknown detail.

    Args:
        fact: The fact.

    Returns:
        The description.
    """
    match fact:
        case SessionFact():
            details = [
                _value(fact.sport, "sport"),
                _value(fact.duration_minutes, "duration", " min"),
                _value(fact.intensity, "intensity", " intensity"),
                _value(fact.effort, "effort", "/10 effort"),
                _value(fact.in_group, "group", ""),
            ]
            label = "" if fact.label is None else f" ({fact.label})"
            return f"{fact.status} session{label}, {_day(fact.day)}: {', '.join(details)}"
        case CheckInFact():
            details = [
                _value(fact.sleep_quality, "sleep", " sleep"),
                _value(fact.heavy_legs, "heavy legs", ""),
            ]
            return f"check-in, {_day(fact.day)}: {', '.join(details)}"
        case UnavailabilityFact():
            return f"unavailable, {_day(fact.day)}"


def _value(value: object, name: str, suffix: str = "") -> str:
    """Show one detail, or say it is unknown.

    Args:
        value: The detail, None when unknown.
        name: Its name, shown when unknown, and before a yes or no answer.
        suffix: Text after a known value.

    Returns:
        The detail as shown.
    """
    if value is None:
        return f"{name} {UNKNOWN}"
    if isinstance(value, bool):
        return f"{name}: {'yes' if value else 'no'}"
    return f"{value}{suffix}"


def _day(day: date | None) -> str:
    """Show a day with its weekday, or say it is unknown.

    Args:
        day: The day, None when unknown.

    Returns:
        The day as shown.
    """
    return f"day {UNKNOWN}" if day is None else f"{day:%A %Y-%m-%d}"


if __name__ == "__main__":
    sys.exit(main())
