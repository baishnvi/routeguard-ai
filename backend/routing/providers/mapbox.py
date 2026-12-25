"""Mapbox Directions API v5 (https://docs.mapbox.com/api/navigation/directions/).

`alternatives=true` returns at most two alternatives beside the main route, and often fewer.
"""

from __future__ import annotations

from django.conf import settings

from common.errors import NoRouteFound, ProviderError, ProviderNotConfigured
from common.http import get_json
from routing.geo import Point
from routing.normalize import normalize
from routing.types import Route

TOKEN_HELP = (
    "Mapbox is selected but MAPBOX_ACCESS_TOKEN is not set or was rejected. Add a token from "
    "account.mapbox.com to .env and restart the backend, or set ROUTING_PROVIDER=osrm."
)


class MapboxProvider:
    name = "Mapbox Directions"
    profile = "driving"

    def directions(self, waypoints: list[Point], *, alternatives: bool) -> list[Route]:
        if not settings.MAPBOX_ACCESS_TOKEN:
            raise ProviderNotConfigured(TOKEN_HELP)
        path = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in waypoints)
        status, body = get_json(
            "routing",
            f"{settings.MAPBOX_BASE_URL}/directions/v5/mapbox/driving/{path}",
            {
                "access_token": settings.MAPBOX_ACCESS_TOKEN,
                "alternatives": "true" if alternatives else "false",
                "overview": "full",
                "geometries": "polyline6",
                "annotations": "duration,distance",
                "steps": "true",
            },
        )
        if status in (401, 403):
            raise ProviderNotConfigured(TOKEN_HELP)
        code = body.get("code") if isinstance(body, dict) else None
        if code in {"NoRoute", "NoSegment"}:
            raise NoRouteFound("No drivable route connects these two places.")
        if status != 200 or code != "Ok":
            raise ProviderError("The routing service could not calculate this trip.")
        try:
            return [normalize(route) for route in body["routes"]]
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            raise ProviderError("The routing service returned an unexpected format.") from exc
