"""Read the coaching knowledge the planner reasons from, from `knowledge/`.

Only the decision rules of each card, its "How the coach uses it" section, are sent to
the model: the sources and nuances stay for the human reviewer.
"""

import re
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from mycoach.errors import ConfigurationError

USE_SECTION = "How the coach uses it"
"""Heading of the section of a card that holds its decision rules."""

SECTION_HEADING = re.compile(r"^## (?P<title>.+)$", re.MULTILINE)
"""A second-level heading of a card."""

PLANNING_CARDS = (
    "principles/intensity-zones-and-session-types",
    "principles/intensity-distribution",
    "principles/progressive-overload",
    "principles/periodisation-double-peak",
    "physiology/energy-systems",
    "disciplines/trail-uphill-downhill",
    "disciplines/water-polo-demands",
    "disciplines/cross-training-transfer",
    "injury-prevention/achilles-tendinopathy",
    "injury-prevention/ankle-sprain-recurrence",
    "injury-prevention/pain-red-flags",
)
"""Cards the weekly planner reasons from."""


class CardStatus(StrEnum):
    """Review status of a knowledge card, as `knowledge/README.md` defines it."""

    DRAFT = "draft"
    REVIEWED = "reviewed"
    DEPRECATED = "deprecated"


class CardRules(BaseModel):
    """The decision rules of one knowledge card.

    Attributes:
        card: Id of the card, such as `principles/intensity-distribution`.
        status: Review status of the card, `draft` until a human reviews it.
        rules: Text of its "How the coach uses it" section.
    """

    model_config = ConfigDict(frozen=True)

    card: str
    status: CardStatus
    rules: str


def card_rules(knowledge_dir: Path, card: str) -> CardRules:
    """Read the decision rules of one card.

    Args:
        knowledge_dir: The `knowledge/` folder.
        card: Id of the card.

    Returns:
        Its rules and review status.

    Raises:
        ConfigurationError: The card is missing, or has no such section or status.
    """
    path = knowledge_dir / f"{card}.md"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise ConfigurationError(f"Cannot read knowledge card {path}: {error}") from error
    status = re.search(r"^status: (?P<status>\w+)$", text, re.MULTILINE)
    headings = list(SECTION_HEADING.finditer(text))
    starts = [h for h in headings if h["title"].strip() == USE_SECTION]
    if status is None or status["status"] not in set(CardStatus) or not starts:
        raise ConfigurationError(f"Knowledge card {path} has no known status or no '{USE_SECTION}'")
    start = starts[0]
    following = [h.start() for h in headings if h.start() > start.start()]
    end = following[0] if following else len(text)
    return CardRules(
        card=card, status=CardStatus(status["status"]), rules=text[start.end() : end].strip()
    )


def planning_knowledge(knowledge_dir: Path) -> list[CardRules]:
    """Read the decision rules of every card the planner uses.

    Args:
        knowledge_dir: The `knowledge/` folder.

    Returns:
        The rules, in `PLANNING_CARDS` order.

    Raises:
        ConfigurationError: A card is missing or malformed.
    """
    return [card_rules(knowledge_dir, card) for card in PLANNING_CARDS]
