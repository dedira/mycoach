"""Unit tests for turning a message into facts, on recorded and constructed model answers."""

from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError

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
    MentionedSession,
    MessageContent,
    understand,
)
from mycoach.usage_log import LocalUsageLog
from mycoach.write_lock import WriteLock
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
        LocalUsageLog(tmp_path / "usage.jsonl", WriteLock(tmp_path)),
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
        "water_polo_kind": None,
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


def _rated(day: dict[str, object] | None, already_done: bool) -> dict[str, object]:
    """Build a mentioned session with an effort.

    Args:
        day: The day as the model writes it.
        already_done: What the model read.

    Returns:
        The session, as the model writes it.
    """
    return {
        "already_done": already_done,
        "day": day,
        "sport": "running",
        "label": None,
        "duration_minutes": None,
        "intensity": None,
        "effort": 6,
        "in_group": None,
        "water_polo_kind": None,
    }


@pytest.mark.parametrize(
    ("day", "already_done"),
    [
        ({"kind": "offset", "days_from_today": -1}, False),
        ({"kind": "offset", "days_from_today": 1}, True),
        ({"kind": "weekday", "weekday": "saturday", "direction": "upcoming"}, True),
        ({"kind": "day_of_month", "day_of_month": 4, "month": None, "direction": "upcoming"}, True),
    ],
)
def test_an_effort_on_a_session_not_done_is_sent_back(
    day: dict[str, object], already_done: bool
) -> None:
    """An effort is rated after the session: a session to come or not done is refused."""
    with pytest.raises(ValidationError, match="rated after the session"):
        MentionedSession.model_validate(_rated(day, already_done))


@pytest.mark.parametrize(
    "day",
    [
        {"kind": "offset", "days_from_today": 0},
        None,
        {"kind": "weekday", "weekday": "monday", "direction": "past"},
    ],
)
def test_an_effort_on_a_session_done_is_kept(day: dict[str, object] | None) -> None:
    """Today, no day said, or a past day, with the session done: the effort stays."""
    assert MentionedSession.model_validate(_rated(day, True)).effort == 6
