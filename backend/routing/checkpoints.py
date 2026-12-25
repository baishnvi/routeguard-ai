"""Checkpoint sampling along the road and arrival times."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from routing.geo import Point
from routing.types import Route

_EPSILON_MILES = 0.01


@dataclass(frozen=True)
class Checkpoint:
    mile: float
    point: Point
    eta: datetime  # aware UTC


def checkpoint_miles(total_miles: float, interval_miles: float) -> list[float]:
    """0, interval, 2 x interval, ... and always the exact end of the route."""
    if interval_miles <= 0 or total_miles <= 0:
        raise ValueError("distance and interval must be positive")
    miles = [0.0]
    step = 1
    while step * interval_miles < total_miles - _EPSILON_MILES:
        miles.append(step * interval_miles)
        step += 1
    return [*miles, total_miles]


def build_checkpoints(route: Route, departure: datetime, interval_miles: float) -> list[Checkpoint]:
    checkpoints = []
    for mile in checkpoint_miles(route.distance_miles, interval_miles):
        point, seconds = route.locate(mile)
        checkpoints.append(Checkpoint(mile, point, departure + timedelta(seconds=seconds)))
    return checkpoints
