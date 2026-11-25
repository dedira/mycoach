"""Unit tests for reading the decision rules of the knowledge cards."""

from pathlib import Path

import pytest

from mycoach.errors import ConfigurationError
from mycoach.knowledge import PLANNING_CARDS, card_rules, planning_knowledge

KNOWLEDGE_DIR = Path(__file__).parents[2] / "knowledge"
"""The real knowledge folder."""


def test_every_planning_card_has_decision_rules() -> None:
    """Each card the planner uses has a status and a non-empty "How the coach uses it"."""
    rules = planning_knowledge(KNOWLEDGE_DIR)

    assert [r.card for r in rules] == list(PLANNING_CARDS)
    assert all(r.rules and r.status for r in rules)
    assert all("## " not in r.rules for r in rules)


def test_only_the_decision_section_is_read(tmp_path: Path) -> None:
    """The section stops at the next heading; sources stay out."""
    (tmp_path / "principles").mkdir()
    (tmp_path / "principles" / "card.md").write_text(
        "---\nstatus: draft\n---\n## Summary\nS\n"
        "## How the coach uses it\n- Rule\n## Sources\n1. X\n",
        encoding="utf-8",
    )

    rules = card_rules(tmp_path, "principles/card")

    assert (rules.status, rules.rules) == ("draft", "- Rule")


def test_a_card_without_decision_rules_is_refused(tmp_path: Path) -> None:
    """A card missing the section stops the planner."""
    (tmp_path / "card.md").write_text("---\nstatus: draft\n---\n## Summary\nS\n", encoding="utf-8")

    with pytest.raises(ConfigurationError):
        card_rules(tmp_path, "card")
