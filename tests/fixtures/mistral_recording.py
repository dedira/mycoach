"""What a recording script changes in a real Mistral answer before it is committed."""

from typing import Any

FIXED_RESPONSE_ID = "fixture-response"
"""Replaces the response identifier."""

FIXED_CREATED = 1_900_000_000
"""Replaces the response timestamp."""

THINKING_PLACEHOLDER = "Thinking left out of the recording."
"""Replaces the model's thinking: the product never reads it, and it is not ours to keep."""


def without_thinking(body: dict[str, Any]) -> dict[str, Any]:
    """Replace the text of every thinking chunk, keeping the chunks and their shape.

    Args:
        body: Response body.

    Returns:
        The same body, thinking text replaced.
    """
    for choice in body.get("choices", []):
        content = choice["message"].get("content")
        if not isinstance(content, list):
            continue
        for chunk in content:
            if chunk.get("type") == "thinking":
                chunk["thinking"] = [{"type": "text", "text": THINKING_PLACEHOLDER}]
    return body
