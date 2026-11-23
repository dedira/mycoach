"""Recorded answers of the extraction model to the messages of the acceptance scenarios.

The functional tests replay them: a response is returned only for a request identical to
the recorded one, so a change of prompt, schema or model makes the replay fail until they
are recorded again with `scripts/record_extraction_responses.py`.
"""

import json
import re
from pathlib import Path
from typing import Any

from tests.fixtures import FIXTURES_DIR

RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "extraction.json"
"""Recorded request and response pairs."""

ACCEPTANCE_DIR = Path(__file__).parents[2] / "acceptance"
"""Acceptance scenarios whose messages are recorded: every feature file, because any
scenario that sends a message reaches the extraction model first."""

SYNTHETIC_IDENTIFIERS = ("Camille Exemple", "Bourg-Fictif")
"""Invented personal identifiers, used when recording and replaying. No scenario message
contains them, so the replay does not exercise redaction: the gateway unit tests do."""

WRITTEN_MESSAGE = re.compile(r'the athlete writes "([^"]+)"')
"""A message quoted in a scenario step."""

MENTIONED_DAY_ROW = re.compile(r"^\s*\|\s*([^|]+?)\s*\|\s*\w+day \d", re.MULTILINE)
"""A row of the relative dates example table: the words, then a dated weekday."""


def mention_message(when: str) -> str:
    """Build the message of a scenario that mentions a session on a relative day.

    Args:
        when: The day as the athlete says it, such as "tomorrow".

    Returns:
        The message.
    """
    return f"Easy run {when}."


def scenario_messages() -> list[str]:
    """List every message the acceptance scenarios send to the extraction model.

    Returns:
        The quoted messages, then one message per relative date example.
    """
    text = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(ACCEPTANCE_DIR.glob("*.feature"))
    )
    written = WRITTEN_MESSAGE.findall(text)
    mentioned = [mention_message(when) for when in MENTIONED_DAY_ROW.findall(text)]
    return list(dict.fromkeys(written + mentioned))


def canonical_request(body: bytes) -> Any:
    """Read a model request body, so that equal requests compare equal whatever the spacing.

    Args:
        body: Request body sent to the model provider.

    Returns:
        The decoded JSON body.
    """
    return json.loads(body)


def load_recordings() -> list[dict[str, Any]]:
    """Load the recorded pairs.

    Returns:
        Each recording, with the request sent, the response status and body.
    """
    recordings: list[dict[str, Any]] = json.loads(RECORDINGS_FILE.read_text(encoding="utf-8"))
    return recordings
