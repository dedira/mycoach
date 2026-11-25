"""Unit tests for turning a message into facts, on recorded and constructed model answers."""

from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from pydantic import BaseModel

from mycoach.facts import (
    AthleteMessage,
    CheckInFact,
    Fact,
    SessionFact,
    SessionStatus,
    SleepQuality,
    UnavailabilityFact,
)
from mycoach.language_model import ChatMessage, MessageRole, ModelAnswer, ModelRole, TokenUsage
from mycoach.model_gateway import ModelGateway
from mycoach.privacy import PersonalIdentifiers
from mycoach.understanding import (
    EXTRACTION_INSTRUCTIONS,
    MentionedCheckIn,
    MessageContent,
    understand,
)
from mycoach.usage_log import LocalUsageLog
from tests.fixtures.extraction import SYNTHETIC_IDENTIFIERS, load_recordings

TODAY = date(2026, 11, 26)
"""Thursday of the acceptance scenarios."""

SEVERAL_FACTS = "slept badly, RPE 7 on yesterday's intervals, and I can't train on Saturday"
"""Scenario message stating a session, a check-in and an unavailable day."""

REPORTED_EFFORT = 7
"""Effort the athlete rated in the message stating several facts."""

TOKENS = 10
"""Tokens billed by the fake model for each call, input and output alike."""


class ScriptedModel:
    """Answers one fixed text and keeps the messages it received."""

    def __init__(self, content: str) -> None:
        """Set the answer.

        Args:
            content: Text of every answer.
        """
        self._content = content
        self.received: list[ChatMessage] = []

    def complete_json(
        self, role: ModelRole, messages: Sequence[ChatMessage], output_type: type[BaseModel]
    ) -> ModelAnswer:
        """Return the fixed answer.

        Args:
            role: Logical model name.
            messages: Messages sent.
            output_type: Expected answer type.

        Returns:
            The answer, billed with fixed tokens.
        """
        self.received = list(messages)
        return ModelAnswer(
            content=self._content,
            usage=TokenUsage(
                model_role=role,
                model_id="scripted",
                input_tokens=TOKENS,
                output_tokens=TOKENS,
                called_at=datetime(2026, 11, 26, 12, tzinfo=UTC),
            ),
            is_truncated=False,
        )


def _understand(content: str, text: str, tmp_path: Path) -> tuple[list[Fact], ScriptedModel]:
    """Run the extraction on a scripted answer.

    Args:
        content: Answer of the model.
        text: The athlete's message.
        tmp_path: Directory for the usage log.

    Returns:
        The facts, and the model with what it received.
    """
    model = ScriptedModel(content)
    gateway = ModelGateway(
        model,
        PersonalIdentifiers(identifiers=SYNTHETIC_IDENTIFIERS),
        LocalUsageLog(tmp_path / "usage.jsonl"),
    )
    message = AthleteMessage(
        message_id="message-1", received_at=datetime(2026, 11, 26, 12, tzinfo=UTC), text=text
    )
    return list(understand(message, TODAY, gateway).facts), model


def _recorded_content(text: str) -> str:
    """Find the recorded answer of the extraction model to a scenario message.

    Args:
        text: The message.

    Returns:
        The answer text.
    """
    (recording,) = [
        entry for entry in load_recordings() if entry["request"]["messages"][-1]["content"] == text
    ]
    content: str = recording["response"]["choices"][0]["message"]["content"]
    return content


def test_recorded_answer_becomes_dated_facts(tmp_path: Path) -> None:
    """Days are resolved by code from today, and every fact points to its message."""
    facts, model = _understand(_recorded_content(SEVERAL_FACTS), SEVERAL_FACTS, tmp_path)

    session, check_in, unavailable = facts
    assert isinstance(session, SessionFact)
    assert session.status is SessionStatus.REPORTED
    assert session.day == date(2026, 11, 25)
    assert session.effort == REPORTED_EFFORT
    assert isinstance(check_in, CheckInFact)
    assert check_in.day == TODAY
    assert check_in.sleep_quality is SleepQuality.POOR
    assert isinstance(unavailable, UnavailabilityFact)
    assert unavailable.day == date(2026, 11, 28)
    assert {fact.message_id for fact in facts} == {"message-1"}
    assert [message.role for message in model.received] == [MessageRole.SYSTEM, MessageRole.USER]
    assert model.received[0].content == EXTRACTION_INSTRUCTIONS
    assert model.received[1].content == SEVERAL_FACTS


def test_check_in_stating_nothing_is_not_recorded(tmp_path: Path) -> None:
    """A check-in whose every detail is unknown records no fact."""
    content = MessageContent(
        sessions=[],
        check_in=MentionedCheckIn(sleep_quality=None, heavy_legs=None),
        unavailable_days=[],
        memory=[],
    ).model_dump_json()

    facts, _ = _understand(content, "ok", tmp_path)

    assert facts == []


def _one_session(day: dict[str, object] | None, already_done: bool) -> str:
    """Write a model answer with one running session.

    Args:
        day: The day as the model writes it, or None.
        already_done: What the model read.

    Returns:
        The answer text.
    """
    session = {
        "already_done": already_done,
        "day": day,
        "sport": "running",
        "label": None,
        "duration_minutes": None,
        "intensity": None,
        "effort": None,
        "in_group": None,
    }
    return MessageContent.model_validate(
        {"sessions": [session], "check_in": None, "unavailable_days": [], "memory": []}
    ).model_dump_json()


@pytest.mark.parametrize(
    ("days_from_today", "already_done", "expected"),
    [
        (-1, False, SessionStatus.REPORTED),
        (1, True, SessionStatus.ANNOUNCED),
        (0, True, SessionStatus.REPORTED),
        (0, False, SessionStatus.ANNOUNCED),
        (None, True, SessionStatus.REPORTED),
        (None, False, SessionStatus.ANNOUNCED),
    ],
)
def test_calendar_decides_done_or_announced_when_it_can(
    tmp_path: Path, days_from_today: int | None, already_done: bool, expected: SessionStatus
) -> None:
    """A past day is done and a future day is to come, whatever the model read."""
    day = (
        None if days_from_today is None else {"kind": "offset", "days_from_today": days_from_today}
    )

    (session,), _ = _understand(_one_session(day, already_done), "run", tmp_path)

    assert isinstance(session, SessionFact)
    assert session.status is expected


def test_a_rated_session_is_done_on_the_last_such_day(tmp_path: Path) -> None:
    """An effort is rated after the session: "du 4 : RPE 5" is the last 4th, done."""
    content = MessageContent.model_validate(
        {
            "sessions": [
                {
                    "already_done": False,
                    "day": {
                        "kind": "day_of_month",
                        "day_of_month": 4,
                        "month": None,
                        "direction": "upcoming",
                    },
                    "sport": "road_cycling",
                    "label": None,
                    "duration_minutes": None,
                    "intensity": None,
                    "effort": 5,
                    "in_group": None,
                }
            ],
            "check_in": None,
            "unavailable_days": [],
            "memory": [],
        }
    ).model_dump_json()

    (session,), _ = _understand(content, "vélo du 4 : RPE 5", tmp_path)

    assert isinstance(session, SessionFact)
    assert (session.day, session.status) == (date(2026, 11, 4), SessionStatus.REPORTED)
