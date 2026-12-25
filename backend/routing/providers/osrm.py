"""OSRM route service (https://project-osrm.org/docs/v5.24.0/api/#route-service)."""

from __future__ import annotations

from django.conf import settings

from common.errors import NoRouteFound, ProviderError
from common.http import get_json
from routing.geo import Point
from routing.normalize import normalize
from routing.types import Route

MAX_ALTERNATIVES = 3
NO_ROUTE_CODES = {"NoRoute", "NoSegment"}


class OsrmProvider:
    name = "OSRM (OpenStreetMap)"
    profile = "car"

    def directions(self, waypoints: list[Point], *, alternatives: bool) -> list[Route]:
        path = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in waypoints)
        status, body = get_json(
            "routing",
            f"{settings.OSRM_BASE_URL}/route/v1/driving/{path}",
            {
                "alternatives": MAX_ALTERNATIVES if alternatives else "false",
                "overview": "full",
                "geometries": "polyline6",
                "annotations": "duration,distance",
                "steps": "true",
            },
        )
        code = body.get("code") if isinstance(body, dict) else None
        if code in NO_ROUTE_CODES:
            raise NoRouteFound("No drivable route connects these two places.")
        if status != 200 or code != "Ok":
            raise ProviderError("The routing service could not calculate this trip.")
        try:
            return [normalize(route) for route in body["routes"]]
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            raise ProviderError("The routing service returned an unexpected format.") from exc
