from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

HOUR = 3600


@dataclass(frozen=True)
class WeatherValues:
    """Hourly conditions in the units the risk rules use. None means the provider had no value."""

    wind_mph: float | None
    rain_in_hr: float | None
    snow_in_hr: float | None


Hourly = dict[int, WeatherValues]  # UTC epoch seconds, on the hour -> conditions


class WeatherProvider(Protocol):
    """Implement this to add another weather source; nothing else needs to change."""

    name: str
    batch_size: int

    def last_forecast_date(self) -> date: ...

    def fetch(self, points: list[tuple[float, float]], start: date, end: date) -> list[Hourly]:
        """Return one hourly series per point, in order, for whole UTC days start..end."""
        ...
