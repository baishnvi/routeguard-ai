"""Forecast loading: location de-duplication, batching, caching and time lookup."""

from __future__ import annotations

import logging
import time
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from django.conf import settings
from django.core.cache import cache

from common.errors import AppError
from weather.providers.open_meteo import OpenMeteoProvider
from weather.types import HOUR, Hourly, WeatherProvider, WeatherValues

logger = logging.getLogger(__name__)
Point = tuple[float, float]

GRID_STEPS = (0.05, 0.1, 0.2, 0.4, 0.8)  # degrees; 0.05 is at most about 2.4 miles off
PARALLEL_BATCHES = 4


def nearest_hour(epoch: float) -> int:
    """Closest top-of-hour. A tie goes to the later hour, which is less out of date."""
    return int((epoch + HOUR / 2) // HOUR) * HOUR


def _snap(point: Point, step: float) -> Point:
    return (round(round(point[0] / step) * step, 4), round(round(point[1] / step) * step, 4))


@dataclass
class ForecastSet:
    """Forecasts for a set of points. Lookups return None when there is genuinely no forecast."""

    step: float
    cells: dict[Point, Hourly]
    stale_cells: set[Point] = field(default_factory=set)
    issues: list[str] = field(default_factory=list)

    def at(self, point: Point, epoch: float) -> tuple[WeatherValues | None, int]:
        """Conditions at the hour closest to `epoch`, plus that hour's timestamp."""
        hour = nearest_hour(epoch)
        return self.cells.get(_snap(point, self.step), {}).get(hour), hour

    def is_stale(self, point: Point) -> bool:
        return _snap(point, self.step) in self.stale_cells


class WeatherService:
    def __init__(self, provider: WeatherProvider | None = None) -> None:
        self.provider = provider or OpenMeteoProvider()

    def load(self, points: Iterable[Point], start: datetime, end: datetime) -> ForecastSet:
        """Load every hour in start..end for all points.

        Nearby points (including those on roads shared by several routes) use one grid cell and so
        one request. If a trip still needs too many cells, the grid is coarsened and that is
        reported, which bounds usage of the provider's free tier.
        """
        points = list(points)
        step, cells = self._choose_grid(points)
        forecast = ForecastSet(step=step, cells={})
        if step != GRID_STEPS[0]:
            forecast.issues.append(
                f"This trip is long, so weather was read on a coarser grid (about "
                f"{step * 69:.0f} miles) to stay within the weather provider's limits."
            )

        first = datetime.fromtimestamp(nearest_hour(start.timestamp()), timezone.utc).date()
        last = datetime.fromtimestamp(nearest_hour(end.timestamp()), timezone.utc).date()
        horizon = self.provider.last_forecast_date()
        if last > horizon:
            forecast.issues.append(
                f"Forecasts end on {horizon:%d %b %Y} (UTC). Later hours are shown as unavailable."
            )
        last = min(last, horizon)
        if first > last:
            return forecast
        days = [first + timedelta(days=n) for n in range((last - first).days + 1)]

        needed, stale = self._read_cache(cells, days, forecast)
        if needed:
            self._fetch(needed, days, forecast, stale)
        return forecast

    # -- internals ---------------------------------------------------------------------------

    def _choose_grid(self, points: list[Point]) -> tuple[float, list[Point]]:
        for step in GRID_STEPS:
            cells = list(dict.fromkeys(_snap(point, step) for point in points))
            if len(cells) <= settings.WEATHER_MAX_LOCATIONS:
                break
        return step, cells

    def _key(self, cell: Point, day: date) -> str:
        return f"wx:{type(self.provider).__name__}:{cell[0]}:{cell[1]}:{day.isoformat()}"

    def _read_cache(
        self, cells: list[Point], days: list[date], forecast: ForecastSet
    ) -> tuple[list[Point], dict[Point, Hourly]]:
        """Fill `forecast` from fresh entries; return cells to fetch and their stale fallback."""
        found = cache.get_many([self._key(cell, day) for cell in cells for day in days])
        fresh_after = time.time() - settings.WEATHER_FRESH_SECONDS
        needed: list[Point] = []
        stale: dict[Point, Hourly] = {}
        for cell in cells:
            entries = [found.get(self._key(cell, day)) for day in days]
            merged = {hour: v for entry in entries if entry for hour, v in entry["hours"].items()}
            if all(entry and entry["fetched"] >= fresh_after for entry in entries):
                forecast.cells[cell] = merged
            else:
                needed.append(cell)
                if merged:
                    stale[cell] = merged
        return needed, stale

    def _fetch(
        self,
        cells: list[Point],
        days: list[date],
        forecast: ForecastSet,
        stale: dict[Point, Hourly],
    ) -> None:
        size = self.provider.batch_size
        batches = [cells[i : i + size] for i in range(0, len(cells), size)]

        def run(batch: list[Point]) -> list[Hourly] | AppError:
            try:
                return self.provider.fetch(batch, days[0], days[-1])
            except AppError as exc:
                return exc

        with ThreadPoolExecutor(max_workers=PARALLEL_BATCHES) as pool:
            results = list(pool.map(run, batches))

        now = time.time()
        entries: dict[str, dict] = {}
        for batch, result in zip(batches, results, strict=True):
            if isinstance(result, AppError):
                if result.message not in forecast.issues:
                    forecast.issues.append(result.message)
                for cell in batch:
                    if cell in stale:
                        forecast.cells[cell] = stale[cell]
                        forecast.stale_cells.add(cell)
                continue
            for cell, hours in zip(batch, result, strict=True):
                forecast.cells[cell] = hours
                by_day: dict[date, Hourly] = {day: {} for day in days}
                for epoch, values in hours.items():
                    day = datetime.fromtimestamp(epoch, timezone.utc).date()
                    by_day.setdefault(day, {})[epoch] = values
                for day, values in by_day.items():
                    entries[self._key(cell, day)] = {"fetched": now, "hours": values}
        cache.set_many(entries, settings.WEATHER_STALE_SECONDS)
        if forecast.stale_cells:
            forecast.issues.append(
                "The weather service could not be refreshed, so some values come from a forecast "
                "saved within the last 6 hours. They are marked as stale."
            )
