"""Open-Meteo forecast API (https://open-meteo.com/en/docs)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from django.conf import settings

from common.errors import ProviderError
from common.http import get_json
from weather.types import Hourly, WeatherValues
from weather.units import rain_from_precipitation, to_inches, to_mph

FORECAST_DAYS = 16  # today plus 15 days


class OpenMeteoProvider:
    name = "Open-Meteo"
    batch_size = 50  # keeps the query string well under common URL limits

    def last_forecast_date(self) -> date:
        return datetime.now(timezone.utc).date() + timedelta(days=FORECAST_DAYS - 1)

    def fetch(self, points: list[tuple[float, float]], start: date, end: date) -> list[Hourly]:
        params = {
            "latitude": ",".join(f"{lat:.4f}" for lat, _ in points),
            "longitude": ",".join(f"{lon:.4f}" for _, lon in points),
            "hourly": "wind_speed_10m,precipitation,snowfall",
            "timezone": "GMT",
            "timeformat": "unixtime",
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        }
        if settings.WEATHER_API_KEY:
            params["apikey"] = settings.WEATHER_API_KEY
        status, body = get_json("weather", f"{settings.WEATHER_API_BASE_URL}/forecast", params)
        if status != 200:
            raise ProviderError("The weather service rejected the forecast request.")

        locations = body if isinstance(body, list) else [body]  # one point -> bare object
        if len(locations) != len(points):
            raise ProviderError("The weather service returned an incomplete forecast.")
        try:
            return [parse_location(location) for location in locations]
        except (KeyError, TypeError, ValueError) as exc:
            raise ProviderError("The weather service returned an unexpected format.") from exc


def parse_location(location: dict[str, Any]) -> Hourly:
    """Convert one location to mph and inches per hour, trusting the units it declares.

    Values are rounded before classification so that the number shown to the user is always the
    number that was classified. The rounding is finer than the provider's own precision.
    """
    hourly, units = location["hourly"], location["hourly_units"]
    result: Hourly = {}
    rows = zip(
        hourly["time"],
        hourly["wind_speed_10m"],
        hourly["precipitation"],
        hourly["snowfall"],
        strict=True,
    )
    for epoch, wind, precipitation, snowfall in rows:
        wind_mph = None if wind is None else to_mph(wind, units["wind_speed_10m"])
        snow = None if snowfall is None else to_inches(snowfall, units["snowfall"])
        rain = None
        if precipitation is not None:
            rain = rain_from_precipitation(
                to_inches(precipitation, units["precipitation"]), snow or 0.0
            )
        result[int(epoch)] = WeatherValues(
            wind_mph=None if wind_mph is None else round(wind_mph, 1),
            rain_in_hr=None if rain is None else round(rain, 3),
            snow_in_hr=None if snow is None else round(snow, 3),
        )
    return result
