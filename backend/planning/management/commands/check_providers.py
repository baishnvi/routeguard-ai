"""`python manage.py check_providers` - call each live provider once and report what came back."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from django.core.management.base import BaseCommand, CommandError

from common.errors import AppError
from routing.geocoding import get_geocoder, resolve
from routing.service import find_routes, get_routing_provider
from weather.service import WeatherService


class Command(BaseCommand):
    help = "Check geocoding, routing and weather against the real services."

    def handle(self, *args, **options) -> None:
        try:
            origin = resolve("Chicago, IL", "origin")
            destination = resolve("Dallas, TX", "destination")
            self._ok(get_geocoder().name, f"{origin.label} -> {destination.label}")

            routes = find_routes(origin, destination)
            self._ok(get_routing_provider().name, f"{len(routes)} routes")
            for route in routes:
                hours = route.duration_seconds / 3600
                via = f" (via {route.via})" if route.via else ""
                self.stdout.write(
                    f"     {route.distance_miles:.0f} mi, {hours:.1f} h: {route.summary}{via}"
                )

            now = datetime.now(timezone.utc)
            service = WeatherService()
            forecast = service.load([origin.point], now, now + timedelta(hours=1))
            values, _ = forecast.at(origin.point, now.timestamp())
            if values is None:
                raise CommandError(" ".join(forecast.issues) or "No forecast was returned.")
            self._ok(service.provider.name, f"{origin.label}: {values}")
        except AppError as exc:
            raise CommandError(f"{exc.code}: {exc.message}") from exc

    def _ok(self, name: str, detail: str) -> None:
        self.stdout.write(self.style.SUCCESS("OK   ") + f"{name}: {detail}")
