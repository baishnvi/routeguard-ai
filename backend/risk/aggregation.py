"""Turn checkpoint risks into route miles."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from risk.levels import Risk


@dataclass(frozen=True)
class RouteRisk:
    total_miles: float
    miles: dict[Risk, float]
    unavailable_miles: float
    average_score: float | None  # distance-weighted over miles with a known risk
    has_no_travel: bool
    worst: Risk | None

    @property
    def forecast_coverage(self) -> float:
        return 1 - self.unavailable_miles / self.total_miles if self.total_miles else 0.0


def aggregate(distances: Sequence[float], risks: Sequence[Risk | None]) -> RouteRisk:
    """Give each checkpoint's risk to the segment that follows it.

    Segment i runs from checkpoint i to i+1, so every mile is counted exactly once and the shorter
    last segment is included. The destination has no following segment and adds no miles, but
    `worst` and `has_no_travel` do look at it: arriving into a No Travel wind is still unsafe.
    """
    if len(distances) != len(risks) or len(distances) < 2:
        raise ValueError("Need one risk per checkpoint and at least two checkpoints")

    miles = {level: 0.0 for level in Risk}
    unavailable = 0.0
    for start, end, risk in zip(distances, distances[1:], risks, strict=False):
        if risk is None:
            unavailable += end - start
        else:
            miles[risk] += end - start

    known = sum(miles.values())
    average = sum(level * length for level, length in miles.items()) / known if known else None
    seen = [risk for risk in risks if risk is not None]
    return RouteRisk(
        total_miles=distances[-1] - distances[0],
        miles=miles,
        unavailable_miles=unavailable,
        average_score=average,
        has_no_travel=Risk.NO_TRAVEL in seen,
        worst=max(seen, default=None),
    )
