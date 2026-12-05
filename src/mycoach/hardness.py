"""Whether a planned session or a fixed commitment counts as hard.

One definition, from the hard session cap's band, read by every check that counts or
refuses hard work.
"""

from mycoach.constraints import CommitmentKind
from mycoach.planning_rules import PlanningRules, at_least
from mycoach.week_plan import PlannedCommitment, PlannedSession


def commitment_is_hard(commitment: PlannedCommitment, rules: PlanningRules) -> bool:
    """Tell whether a commitment counts as hard.

    Args:
        commitment: The commitment.
        rules: The planning rules.

    Returns:
        True for a match whatever its declared intensity, since a match is assumed hard
        for planning, as the water-polo card says; otherwise True from the cap's band up,
        and True when the intensity is not declared, the cautious side.
    """
    if commitment.kind is CommitmentKind.MATCH or commitment.intensity is None:
        return True
    return at_least(commitment.intensity, rules.hard_cap.hard_from_band)


def session_is_hard(session: PlannedSession, rules: PlanningRules) -> bool:
    """Tell whether a coached session counts as hard.

    Args:
        session: The session.
        rules: The planning rules.

    Returns:
        True when its zone's band reaches the cap's band.
    """
    return at_least(rules.zone_bands.band(session.zone), rules.hard_cap.hard_from_band)
