"""Geometry helpers. Points are always (lat, lon); distances are miles."""

from __future__ import annotations

from collections.abc import Sequence
from math import asin, cos, radians, sin, sqrt

Point = tuple[float, float]

EARTH_RADIUS_MILES = 3958.7613
MILES_PER_METER = 1 / 1609.344


def haversine_miles(a: Point, b: Point) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * asin(min(1.0, sqrt(h)))


def decode_polyline(encoded: str, precision: int = 6) -> list[Point]:
    """Decode Google's encoded polyline format (precision 6 for OSRM/Mapbox `polyline6`)."""
    points: list[Point] = []
    factor = 10**precision
    index = lat = lon = 0
    while index < len(encoded):
        deltas = []
        for _ in range(2):
            shift = value = 0
            while True:
                byte = ord(encoded[index]) - 63
                index += 1
                value |= (byte & 0x1F) << shift
                shift += 5
                if byte < 0x20:
                    break
            deltas.append(~(value >> 1) if value & 1 else value >> 1)
        lat += deltas[0]
        lon += deltas[1]
        points.append((lat / factor, lon / factor))
    return points


def simplify_indices(points: Sequence[Point], tolerance_deg: float) -> list[int]:
    """Douglas-Peucker; returns kept indices so that parallel arrays can be thinned as well."""
    if len(points) < 3:
        return list(range(len(points)))
    squash = cos(radians(points[len(points) // 2][0]))  # shrink longitude to match latitude
    xy = [(lon * squash, lat) for lat, lon in points]
    limit = tolerance_deg**2
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        ax, ay = xy[first]
        dx, dy = xy[last][0] - ax, xy[last][1] - ay
        length = dx * dx + dy * dy
        worst, worst_index = limit, -1
        for i in range(first + 1, last):
            px, py = xy[i][0] - ax, xy[i][1] - ay
            t = min(max((px * dx + py * dy) / length, 0.0), 1.0) if length else 0.0
            distance = (px - t * dx) ** 2 + (py - t * dy) ** 2
            if distance > worst:
                worst, worst_index = distance, i
        if worst_index >= 0:
            keep.add(worst_index)
            stack += [(first, worst_index), (worst_index, last)]
    return sorted(keep)
