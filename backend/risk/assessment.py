"""Combine wind, rain, snow and load into one checkpoint assessment."""

from __future__ import annotations

from dataclasses import dataclass

from risk.classification import RAIN_IN_PER_HR, SNOW_IN_PER_HR, WIND_MPH
from risk.levels import Risk
from risk.load_rules import adjust_for_load
from weather.types import WeatherValues


@dataclass(frozen=True)
class Assessment:
    wind: Risk | None
    rain: Risk | None
    snow: Risk | None
    weather: Risk | None  # worst of wind, rain and snow
    load_adjusted: Risk | None  # after the load rules; this is what routes are scored on
    load_rule: str | None
    complete: bool  # all three measurements were available
    shade: float | None  # 0-1 position inside the class, for heatmap shading only


NOTHING_KNOWN = Assessment(None, None, None, None, None, None, False, None)


def assess(values: WeatherValues | None, load_lb: float) -> Assessment:
    """Classify one place and time.

    With a measurement missing, a risk above LOW still counts because the missing value could only
    raise it. LOW does not: it cannot be confirmed, so the result is unavailable instead.
    """
    if values is None:
        return NOTHING_KNOWN

    readings = [
        (WIND_MPH, values.wind_mph),
        (RAIN_IN_PER_HR, values.rain_in_hr),
        (SNOW_IN_PER_HR, values.snow_in_hr),
    ]
    levels = [scale.classify(v) if v is not None else None for scale, v in readings]
    known = [level for level in levels if level is not None]
    if not known:
        return NOTHING_KNOWN

    complete = len(known) == len(levels)
    worst = max(known)
    if not complete and worst is Risk.LOW:
        return Assessment(*levels, None, None, None, False, None)

    adjusted, rule = worst, None
    if values.wind_mph is not None:
        adjusted, rule = adjust_for_load(worst, values.wind_mph, load_lb)
    shade = max(
        scale.position_in_class(value)
        for (scale, value), level in zip(readings, levels, strict=True)
        if level is worst and value is not None
    )
    return Assessment(*levels, worst, adjusted, rule, complete, round(shade, 2))
