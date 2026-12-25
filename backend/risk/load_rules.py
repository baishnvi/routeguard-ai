"""Extra wind limits that depend on load weight."""

from __future__ import annotations

from risk.levels import Risk


def adjust_for_load(risk: Risk, wind_mph: float, load_lb: float) -> tuple[Risk, str | None]:
    """Return the higher of `risk` and the applicable load rule, and the rule if it raised it.

    Weight limits are strict: exactly 30,000 lb or 40,000 lb does not trigger a rule. Wind bands
    are continuous, so 44.7 mph counts as "35-44" and 54.6 mph as "45-54".
    """
    if wind_mph >= 55:
        required, rule = Risk.NO_TRAVEL, "Wind of 55 mph or more: no travel with any load"
    elif wind_mph >= 45 and load_lb > 30_000:
        required, rule = Risk.NO_TRAVEL, "Wind of 45-54 mph with more than 30,000 lb: no travel"
    elif 35 <= wind_mph < 45 and load_lb > 40_000:
        required, rule = Risk.SEVERE, "Wind of 35-44 mph with more than 40,000 lb: severe"
    else:
        return risk, None
    return (required, rule) if required > risk else (risk, None)
