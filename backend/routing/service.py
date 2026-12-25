"""Entry point for route options: provider choice, caching and corridor search."""

from __future__ import annotations

from django.conf import settings
from django.core.cache import cache

from common.errors import NoRouteFound, ProviderNotConfigured
from routing.corridors import add_corridor_routes
from routing.providers.mapbox import MapboxProvider
from routing.providers.osrm import OsrmProvider
from routing.types import Place, Route, RoutingProvider

MAX_ROUTES = 3
PROVIDERS: dict[str, type[RoutingProvider]] = {"osrm": OsrmProvider, "mapbox": MapboxProvider}


def get_routing_provider() -> RoutingProvider:
    try:
        return PROVIDERS[settings.ROUTING_PROVIDER]()
    except KeyError:
        raise ProviderNotConfigured(
            f"ROUTING_PROVIDER must be one of: {', '.join(PROVIDERS)}."
        ) from None


def find_routes(origin: Place, destination: Place) -> list[Route]:
    """Return one to three real routes, fastest first. Never pads the list."""
    provider = get_routing_provider()
    key = (
        f"routes:{settings.ROUTING_PROVIDER}:{settings.CORRIDOR_SEARCH_ENABLED}:"
        f"{origin.lat:.4f},{origin.lon:.4f}:{destination.lat:.4f},{destination.lon:.4f}"
    )
    if cached := cache.get(key):
        return cached

    routes = provider.directions([origin.point, destination.point], alternatives=True)[:MAX_ROUTES]
    if not routes:
        raise NoRouteFound("No drivable route connects these two places.")
    if len(routes) < MAX_ROUTES and settings.CORRIDOR_SEARCH_ENABLED:
        routes = add_corridor_routes(provider, origin.point, destination.point, routes, MAX_ROUTES)
    routes.sort(key=lambda route: route.duration_seconds)
    cache.set(key, routes, settings.ROUTE_CACHE_SECONDS)
    return routes
