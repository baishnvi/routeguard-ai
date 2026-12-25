"""Find additional real routes when the provider returns fewer than three.

Routing APIs often return one or two alternatives for long trips. When that happens we ask the same
provider for a route through a freight hub on a different corridor (for example, Chicago to Dallas
via Memphis). The provider calculates it on real roads like any other route. A result is kept only
if it is mostly different road and not unreasonably slow, so a trip can still have fewer than three.
"""

from __future__ import annotations

import logging
from dataclasses import replace

from common.errors import AppError
from routing.geo import Point, haversine_miles
from routing.hubs import HUBS
from routing.types import Route, RoutingProvider

logger = logging.getLogger(__name__)

MIN_TRIP_MILES = 80  # straight line; shorter trips have no meaningful second corridor
MAX_HUB_DETOUR = 1.35  # straight-line miles through the hub / straight-line miles direct
MAX_DURATION_RATIO = 1.35  # compared with the fastest route
MAX_SHARED_ROAD = 0.80  # fraction of the new route that may repeat an existing one
MAX_REQUESTS = 3

_CELL = 0.02  # degrees, about 1.4 miles


def _cell(point: Point) -> tuple[int, int]:
    return (round(point[0] / _CELL), round(point[1] / _CELL))


def _sample(route: Route, every_miles: float) -> list[Point]:
    count = max(int(route.distance_miles / every_miles), 2)
    return [route.locate(route.distance_miles * i / count)[0] for i in range(count + 1)]


def shared_fraction(candidate: Route, existing: Route) -> float:
    """Approximate share of `candidate` that runs on (or right beside) `existing`."""
    cells = {_cell(point) for point in _sample(existing, 0.5)}
    points = _sample(candidate, 2)
    shared = 0
    for point in points:
        row, column = _cell(point)
        shared += any((row + i, column + j) in cells for i in (-1, 0, 1) for j in (-1, 0, 1))
    return shared / len(points)


def rank_hubs(origin: Point, destination: Point, existing: list[Route]) -> list[str]:
    """Hubs that lie between the end points but away from every existing route."""
    direct = haversine_miles(origin, destination)
    if direct < MIN_TRIP_MILES:
        return []
    clearance = max(15.0, direct * 0.05)
    road = [point for route in existing for point in _sample(route, 10)]
    scored = []
    for name, hub in HUBS.items():
        before, after = haversine_miles(origin, hub), haversine_miles(hub, destination)
        detour = (before + after) / direct
        if detour > MAX_HUB_DETOUR or min(before, after) < max(25.0, direct * 0.12):
            continue
        if any(haversine_miles(hub, point) < clearance for point in road):
            continue
        scored.append((detour, name))
    return [name for _, name in sorted(scored)]


def add_corridor_routes(
    provider: RoutingProvider, origin: Point, destination: Point, routes: list[Route], wanted: int
) -> list[Route]:
    routes = list(routes)
    tried: set[str] = set()
    while len(routes) < wanted and len(tried) < MAX_REQUESTS:
        hubs = [hub for hub in rank_hubs(origin, destination, routes) if hub not in tried]
        if not hubs:
            break
        hub = hubs[0]
        tried.add(hub)
        try:
            found = provider.directions([origin, HUBS[hub], destination], alternatives=False)
        except AppError as exc:
            logger.warning("Corridor search via %s failed: %s", hub, exc.code)
            break  # the routes we already have are still valid
        candidate = replace(found[0], source="corridor_search", via=hub)
        fastest = min(route.duration_seconds for route in routes)
        if candidate.duration_seconds > fastest * MAX_DURATION_RATIO:
            continue
        if any(shared_fraction(candidate, route) > MAX_SHARED_ROAD for route in routes):
            continue
        routes.append(candidate)
    return routes
