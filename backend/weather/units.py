"""Unit conversions, keyed by the unit labels the provider reports with its data."""

from __future__ import annotations

MPH_PER_KMH = 0.621371
INCHES_PER_MM = 0.0393701
INCHES_PER_CM = 0.393701
SNOW_DEPTH_PER_WATER = 7.0  # Open-Meteo derives snowfall as 0.7 cm of snow per mm of water

_TO_MPH = {"km/h": MPH_PER_KMH, "mp/h": 1.0, "mph": 1.0, "m/s": 3.6 * MPH_PER_KMH}
_TO_INCHES = {"mm": INCHES_PER_MM, "cm": INCHES_PER_CM, "inch": 1.0}


def to_mph(value: float, unit: str) -> float:
    return value * _TO_MPH[unit]


def to_inches(value: float, unit: str) -> float:
    return value * _TO_INCHES[unit]


def rain_from_precipitation(precipitation_in: float, snow_in: float) -> float:
    """Total precipitation counts melted snow, so remove it to avoid scoring snow twice."""
    return max(precipitation_in - snow_in / SNOW_DEPTH_PER_WATER, 0.0)
