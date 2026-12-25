from __future__ import annotations

from enum import IntEnum

UNAVAILABLE = "UNAVAILABLE"


class Risk(IntEnum):
    """Ordered so that `max()` picks the worse risk; the value is also the averaging score."""

    LOW = 1
    MODERATE = 2
    HIGH = 3
    SEVERE = 4
    NO_TRAVEL = 5


def risk_name(risk: Risk | None) -> str:
    return risk.name if risk is not None else UNAVAILABLE
