"""How the command line shows recorded facts to the athlete, one line each."""

from datetime import date

from mycoach.facts import CheckInFact, Fact, SessionFact, UnavailabilityFact

UNKNOWN = "unknown"
"""Shown for a detail the athlete did not give."""


def describe(fact: Fact) -> str:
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
            return f"{fact.status} session{label}, {day_text(fact.day)}: {', '.join(details)}"
        case CheckInFact():
            details = [
                _value(fact.sleep_quality, "sleep", " sleep"),
                _value(fact.heavy_legs, "heavy legs", ""),
            ]
            return f"check-in, {day_text(fact.day)}: {', '.join(details)}"
        case UnavailabilityFact():
            return f"unavailable, {day_text(fact.day)}"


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


def day_text(day: date | None) -> str:
    """Show a day with its weekday, or say it is unknown.

    Args:
        day: The day, None when unknown.

    Returns:
        The day as shown.
    """
    return f"day {UNKNOWN}" if day is None else f"{day:%A %Y-%m-%d}"
