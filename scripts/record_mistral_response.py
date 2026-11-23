"""Record a real Mistral structured answer to an invented message, as a test fixture.

Usage, one line: pdm run python scripts/record_mistral_response.py TARGET.json [MODEL_ID]

Needs `MISTRAL_API_KEY`. MODEL_ID replaces the pinned extraction model, for an account
that cannot call it yet: the fixtures test the adapter, not the model. Only the invented
message of the test fixtures is sent, never athlete data. The response identifier and
timestamp are replaced by fixed values.
"""

import json
import os
import sys
from pathlib import Path

import httpx2

from mycoach.language_model import ChatMessage, MessageRole, ModelRole
from mycoach.providers.mistral import MODEL_IDS, MistralLanguageModel
from tests.fixtures import SYNTHETIC_MESSAGE, SyntheticAnnouncement

FIXED_RESPONSE_ID = "fixture-response"
"""Replaces the response identifier."""

FIXED_CREATED = 1_900_000_000
"""Replaces the response timestamp (2030-03-17)."""

MODEL_ARGUMENT = 2
"""Position of the optional model identifier on the command line."""

SYSTEM_PROMPT = "Extract the announced training session from the athlete's message."
"""Instruction sent with the invented message."""


def main() -> None:
    """Send the invented message and write the anonymised response body."""
    target = Path(sys.argv[1])
    captured: list[httpx2.Response] = []
    http_client = httpx2.Client(event_hooks={"response": [captured.append]})
    model_ids = dict(MODEL_IDS)
    if len(sys.argv) > MODEL_ARGUMENT:
        model_ids[ModelRole.EXTRACTION] = sys.argv[MODEL_ARGUMENT]
    model = MistralLanguageModel(
        os.environ["MISTRAL_API_KEY"], model_ids=model_ids, http_client=http_client
    )
    model.complete_structured(
        ModelRole.EXTRACTION,
        [
            ChatMessage(role=MessageRole.SYSTEM, content=SYSTEM_PROMPT),
            ChatMessage(role=MessageRole.USER, content=SYNTHETIC_MESSAGE),
        ],
        SyntheticAnnouncement,
    )
    body = json.loads(captured[-1].read())
    body["id"] = FIXED_RESPONSE_ID
    body["created"] = FIXED_CREATED
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
