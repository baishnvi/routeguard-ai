"""Route ranking.

Order inside a group is the assessment's, compared one criterion at a time (never as a weighted
sum): fewest Severe miles, fewest High miles, lowest average risk, shortest travel time.

Groups come first, because that order says nothing about two cases that matter for safety:
  1. eligible   - no No Travel checkpoint, forecast known for at least 90% of the miles
  2. uncertain  - no known No Travel checkpoint, but too much of the forecast is missing
  3. unsafe     - at least one No Travel checkpoint
Only an eligible route is ever recommended.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from math import inf
from typing import Literal

MAX_UNAVAILABLE_SHARE = 0.10


class Group(IntEnum):
    ELIGIBLE = 0
    UNCERTAIN = 1
    UNSAFE = 2


@dataclass(frozen=True)
class Candidate:
    id: str
    label: str
    severe_miles: float
    high_miles: float
    average_risk: float | None
    duration_seconds: float
    total_miles: float
    unavailable_miles: float
    no_travel_miles: float
    has_no_travel: bool

    @property
    def group(self) -> Group:
        if self.has_no_travel:
            return Group.UNSAFE
        if self.unavailable_miles > self.total_miles * MAX_UNAVAILABLE_SHARE:
            return Group.UNCERTAIN
        return Group.ELIGIBLE

    @property
    def criteria(self) -> tuple[float, float, float, float]:
        """Compared at the precision shown to the user, so a tie on screen is a tie here."""
        return (
            round(self.severe_miles, 1),
            round(self.high_miles, 1),
            round(self.average_risk, 2) if self.average_risk is not None else inf,
            round(self.duration_seconds / 60),
        )


@dataclass(frozen=True)
class RankedRoute:
    id: str
    rank: int
    group: Group
    reason: str


@dataclass(frozen=True)
class Recommendation:
    status: Literal["recommended", "no_safe_route", "insufficient_forecast"]
    route_id: str | None
    headline: str
    explanation: str
    ranking: list[RankedRoute]


def sort_key(route: Candidate) -> tuple:
    unsafe_miles = round(route.no_travel_miles, 1) if route.group is Group.UNSAFE else 0
    return (route.group, unsafe_miles, *route.criteria)


def recommend(candidates: list[Candidate]) -> Recommendation:
    if not candidates:
        raise ValueError("At least one route is required")
    ordered = sorted(candidates, key=sort_key)
    best = ordered[0]

    if best.group is Group.ELIGIBLE:
        status, route_id = "recommended", best.id
        headline = f"Take {best.label}"
        explanation = _why_best(best, ordered[1:])
        if best.unavailable_miles > 0:
            explanation += (
                f" The forecast is missing for {best.unavailable_miles:.0f} of its "
                f"{best.total_miles:.0f} miles, so check conditions there before you leave."
            )
    elif best.group is Group.UNCERTAIN:
        status, route_id = "insufficient_forecast", None
        headline = "Not enough forecast data to recommend a route"
        explanation = (
            "Too much of the forecast is missing on every route without a known No Travel "
            "condition. Choose a departure inside the forecast range, or try again later."
        )
    else:
        status, route_id = "no_safe_route", None
        headline = "No safe route is available"
        explanation = (
            "Every route reaches No Travel weather at the time the truck would be there. "
            "Delay the departure or reduce the load, then search again."
        )

    ranking = [
        RankedRoute(route.id, position, route.group, _reason(route, best, position))
        for position, route in enumerate(ordered, start=1)
    ]
    return Recommendation(status, route_id, headline, explanation, ranking)


def _why_best(best: Candidate, others: list[Candidate]) -> str:
    rivals = [route for route in others if route.group is Group.ELIGIBLE]
    if not rivals:
        if others:
            return "It is the only route without No Travel weather and with enough forecast data."
        return "It is the only route the routing service found, so there is nothing to compare."
    severe, high, average, _ = best.criteria
    index = _deciding_criterion(best, rivals[0])
    if index is None:
        return "It ties with the next route on every criterion."
    return (
        f"It has the fewest Severe miles ({severe:.0f}).",
        f"Severe miles are equal, and it has the fewest High-risk miles ({high:.0f}).",
        f"Severe and High miles are equal, and it has the lowest average risk ({average:.2f}).",
        f"Weather risk is equal, and it is the fastest at {_duration(best.duration_seconds)}.",
    )[index]


def _deciding_criterion(a: Candidate, b: Candidate) -> int | None:
    pairs = zip(a.criteria, b.criteria, strict=True)
    return next((i for i, (x, y) in enumerate(pairs) if x != y), None)


def _reason(route: Candidate, best: Candidate, position: int) -> str:
    if route.group is Group.UNSAFE:
        if route.no_travel_miles:
            return f"Unsafe: No Travel weather on {route.no_travel_miles:.0f} miles."
        return "Unsafe: No Travel weather on arrival at the destination."
    if route.group is Group.UNCERTAIN:
        return (
            f"Cannot be judged: the forecast is missing for {route.unavailable_miles:.0f} of "
            f"{route.total_miles:.0f} miles."
        )
    if position == 1:
        return "Best on the ranking criteria."
    index = _deciding_criterion(route, best)
    if index is None:
        return f"Ties with {best.label} on every criterion."
    if index == 3:
        extra = route.criteria[3] - best.criteria[3]
        return f"Same weather risk as {best.label}, but {_duration(extra * 60)} slower."
    mine, theirs = route.criteria[index], best.criteria[index]
    if index == 2:
        return f"Higher average risk than {best.label}: {mine:.2f} against {theirs:.2f}."
    kind = ("Severe", "High-risk")[index]
    return f"More {kind} miles than {best.label}: {mine:.1f} against {theirs:.1f}."


def _duration(seconds: float) -> str:
    hours, minutes = divmod(round(seconds / 60), 60)
    return f"{hours} h {minutes:02d} min" if hours else f"{minutes} min"
