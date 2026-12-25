"""Weather thresholds from the assessment, as non-overlapping intervals.

The brief's printed ranges share their end points (0.25 in/hr is both Moderate and High). A shared
value belongs to the higher class. The one exception is the last boundary for rain and snow: the
brief says No Travel is strictly "> 1.00" and "> 3.0", so exactly 1.00 or 3.0 is still Severe.
"""

from __future__ import annotations

from dataclasses import dataclass

from risk.levels import Risk


@dataclass(frozen=True)
class Scale:
    moderate: float
    high: float
    severe: float
    no_travel: float
    no_travel_is_strict: bool  # True: No Travel needs value > no_travel, not >=

    def classify(self, value: float) -> Risk:
        above = value > self.no_travel if self.no_travel_is_strict else value >= self.no_travel
        if above:
            return Risk.NO_TRAVEL
        if value >= self.severe:
            return Risk.SEVERE
        if value >= self.high:
            return Risk.HIGH
        if value >= self.moderate:
            return Risk.MODERATE
        return Risk.LOW

    def position_in_class(self, value: float) -> float:
        """How far through its class a value sits, 0 to 1. Only shades the heatmap."""
        edges = (0.0, self.moderate, self.high, self.severe, self.no_travel)
        risk = self.classify(value)
        if risk is Risk.NO_TRAVEL:
            return 1.0
        low, high = edges[risk - 1], edges[risk]
        return min(max((value - low) / (high - low), 0.0), 1.0)


WIND_MPH = Scale(25, 35, 45, 55, no_travel_is_strict=False)
RAIN_IN_PER_HR = Scale(0.10, 0.25, 0.50, 1.00, no_travel_is_strict=True)
SNOW_IN_PER_HR = Scale(0.5, 1.0, 2.0, 3.0, no_travel_is_strict=True)


def classify_wind(mph: float) -> Risk:
    return WIND_MPH.classify(mph)


def classify_rain(inches_per_hour: float) -> Risk:
    return RAIN_IN_PER_HR.classify(inches_per_hour)


def classify_snow(inches_per_hour: float) -> Risk:
    return SNOW_IN_PER_HR.classify(inches_per_hour)
