from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
from typing import Literal, Protocol

from routing.geo import Point

Source = Literal["provider_alternative", "corridor_search"]
TimeProfile = Literal["provider_segments", "distance_proportional"]


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lon: float
    timezone: str

    @property
    def point(self) -> Point:
        return (self.lat, self.lon)


@dataclass(frozen=True)
class Route:
    """One drivable route, normalized so that no later code depends on the provider."""

    points: list[Point]
    miles: list[float]  # cumulative road miles at each point
    seconds: list[float]  # cumulative driving time at each point
    summary: str
    time_profile: TimeProfile
    source: Source = "provider_alternative"
    via: str | None = None

    @property
    def distance_miles(self) -> float:
        return self.miles[-1]

    @property
    def duration_seconds(self) -> float:
        return self.seconds[-1]

    def locate(self, mile: float) -> tuple[Point, float]:
        """Position and elapsed driving seconds at a distance along the road."""
        i = min(max(bisect_left(self.miles, mile), 1), len(self.miles) - 1)
        span = self.miles[i] - self.miles[i - 1]
        t = min(max((mile - self.miles[i - 1]) / span, 0.0), 1.0) if span else 0.0
        (lat1, lon1), (lat2, lon2) = self.points[i - 1], self.points[i]
        point = (lat1 + (lat2 - lat1) * t, lon1 + (lon2 - lon1) * t)
        return point, self.seconds[i - 1] + (self.seconds[i] - self.seconds[i - 1]) * t


class RoutingProvider(Protocol):
    name: str
    profile: str

    def directions(self, waypoints: list[Point], *, alternatives: bool) -> list[Route]: ...
