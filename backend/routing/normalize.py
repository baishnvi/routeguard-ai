"""Convert an OSRM-style route object (used by both OSRM and Mapbox) into a `Route`."""

from __future__ import annotations

from collections import defaultdict
from itertools import accumulate
from typing import Any

from routing.geo import MILES_PER_METER, decode_polyline, haversine_miles
from routing.types import Route, TimeProfile

MAIN_ROADS_SHOWN = 3


def _cumulative(steps: list[float], total: float) -> list[float]:
    """Running total starting at 0, scaled to finish exactly on the provider's own total."""
    running = [0.0, *accumulate(steps)]
    scale = total / running[-1] if running[-1] else 0.0
    return [value * scale for value in running]


def normalize(raw: dict[str, Any]) -> Route:
    points = decode_polyline(raw["geometry"])
    if len(points) < 2:
        raise ValueError("route geometry has fewer than two points")
    total_miles = raw["distance"] * MILES_PER_METER

    legs = [leg.get("annotation") or {} for leg in raw["legs"]]
    distances = [d for leg in legs for d in leg.get("distance") or []]
    durations = [d for leg in legs for d in leg.get("duration") or []]
    segments = len(points) - 1

    # Per-segment data is only usable if it lines up with the geometry one to one.
    if len(distances) != segments or not sum(distances):
        distances = [haversine_miles(a, b) for a, b in zip(points, points[1:], strict=False)]
    profile: TimeProfile = "provider_segments"
    if len(durations) != segments or not sum(durations):
        durations, profile = distances, "distance_proportional"

    return Route(
        points=points,
        miles=_cumulative(distances, total_miles),
        seconds=_cumulative(durations, raw["duration"]),
        summary=_road_summary(raw),
        time_profile=profile,
    )


def _road_summary(raw: dict[str, Any]) -> str:
    """Name the highways that carry most of the route, in driving order."""
    length: dict[str, float] = defaultdict(float)
    order: dict[str, int] = {}
    for leg in raw["legs"]:
        for step in leg.get("steps") or []:
            road = (step.get("ref") or "").split(";")[0].strip()
            if road:
                order.setdefault(road, len(order))
                length[road] += step.get("distance", 0)
    main = sorted(length, key=length.__getitem__, reverse=True)[:MAIN_ROADS_SHOWN]
    if main:
        return ", ".join(sorted(main, key=order.__getitem__))
    return "; ".join(leg["summary"] for leg in raw["legs"] if leg.get("summary")) or "Local roads"
