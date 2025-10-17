"""Normalization helpers for Task Planner Agent."""

from typing import Optional

# Canonical priority values
PRIORITIES_CANON = ("high", "medium", "low")

# Priority aliases mapping to canonical values
PRIORITIES_ALIASES = {
    "p1": "high",
    "p2": "medium",
    "p3": "low",
    "1": "high",
    "2": "medium",
    "3": "low",
    "urgent": "high",
    "normal": "medium",
    "high": "high",
    "medium": "medium",
    "low": "low"
}

# Canonical risk values
RISKS_CANON = ("high", "medium", "low")


def norm_priority(v: Optional[str]) -> Optional[str]:
    """
    Normalize priority value to canonical form (high|medium|low).

    Args:
        v: Priority value (may be alias like P1, urgent, etc.)

    Returns:
        Canonical priority (high|medium|low) or None if invalid
    """
    if v is None:
        return None

    # Lowercase and strip whitespace
    normalized = str(v).lower().strip()

    # Map via aliases
    canonical = PRIORITIES_ALIASES.get(normalized)

    if canonical and canonical in PRIORITIES_CANON:
        return canonical

    # Return None for invalid values
    return None


def norm_risk(v: Optional[str]) -> Optional[str]:
    """
    Normalize risk value to canonical form (high|medium|low).

    Args:
        v: Risk value

    Returns:
        Canonical risk (high|medium|low) or None if invalid
    """
    if v is None:
        return None

    # Lowercase and strip whitespace
    normalized = str(v).lower().strip()

    # Accept only canonical values
    if normalized in RISKS_CANON:
        return normalized

    # Return None for invalid values
    return None
