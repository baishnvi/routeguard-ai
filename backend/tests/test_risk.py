import pytest

from risk.aggregation import aggregate
from risk.assessment import assess
from risk.classification import RAIN_IN_PER_HR, classify_rain, classify_snow, classify_wind
from risk.levels import Risk
from risk.load_rules import adjust_for_load
from weather.types import WeatherValues

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = Risk


@pytest.mark.parametrize(
    ("mph", "expected"),
    [
        (0, LOW), (24.9, LOW),
        (25, MODERATE), (34.9, MODERATE),
        (35, HIGH), (44.9, HIGH),
        (45, SEVERE), (54.9, SEVERE),
        (55, NO_TRAVEL), (90, NO_TRAVEL),
    ],
)  # fmt: skip
def test_wind_thresholds(mph, expected):
    assert classify_wind(mph) is expected


@pytest.mark.parametrize(
    ("inches", "expected"),
    [
        (0, LOW), (0.099, LOW),
        (0.10, MODERATE), (0.249, MODERATE),
        (0.25, HIGH), (0.499, HIGH),
        (0.50, SEVERE), (1.00, SEVERE),
        (1.001, NO_TRAVEL),
    ],
)  # fmt: skip
def test_rain_thresholds(inches, expected):
    assert classify_rain(inches) is expected


@pytest.mark.parametrize(
    ("inches", "expected"),
    [
        (0, LOW), (0.499, LOW),
        (0.5, MODERATE), (0.999, MODERATE),
        (1.0, HIGH), (1.999, HIGH),
        (2.0, SEVERE), (3.0, SEVERE),
        (3.001, NO_TRAVEL),
    ],
)  # fmt: skip
def test_snow_thresholds(inches, expected):
    assert classify_snow(inches) is expected


@pytest.mark.parametrize(
    ("wind", "load", "expected"),
    [
        # Rule 1: 55 mph or more, any load
        (55, 1, NO_TRAVEL), (54.9, 1, SEVERE),
        # Rule 2: 45-54 mph and strictly more than 30,000 lb
        (45, 30_000, SEVERE), (45, 30_001, NO_TRAVEL), (54.9, 30_001, NO_TRAVEL),
        # Rule 3: 35-44 mph and strictly more than 40,000 lb
        (35, 40_000, HIGH), (35, 40_001, SEVERE), (44.9, 40_001, SEVERE),
        # Weight alone changes nothing below 35 mph
        (34.9, 80_000, MODERATE), (10, 80_000, LOW),
        # Between the two limits, 35-44 mph is unaffected
        (40, 35_000, HIGH),
    ],
)  # fmt: skip
def test_load_rules(wind, load, expected):
    adjusted, rule = adjust_for_load(classify_wind(wind), wind, load)
    assert adjusted is expected
    assert (rule is not None) == (expected > classify_wind(wind))


def test_load_rule_never_lowers_a_worse_risk():
    assert adjust_for_load(NO_TRAVEL, 40, 50_000) == (NO_TRAVEL, None)


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (WeatherValues(30, 0, 0), MODERATE),
        (WeatherValues(30, 0.3, 0), HIGH),
        (WeatherValues(30, 0.3, 2.5), SEVERE),
        (WeatherValues(60, 0.3, 2.5), NO_TRAVEL),
    ],
)
def test_overall_risk_is_the_worst_of_the_three(values, expected):
    assert assess(values, 10_000).weather is expected


def test_load_rule_keeps_weather_risk_separate():
    result = assess(WeatherValues(40, 0, 0), 45_000)
    assert (result.weather, result.load_adjusted) == (HIGH, SEVERE)
    assert "40,000" in result.load_rule


def test_missing_forecast_is_not_low_risk():
    assert assess(None, 10_000).load_adjusted is None
    assert assess(WeatherValues(None, None, None), 10_000).load_adjusted is None


def test_low_cannot_be_confirmed_with_a_missing_measurement():
    result = assess(WeatherValues(5, None, 0), 10_000)
    assert result.wind is LOW
    assert result.load_adjusted is None


def test_known_high_risk_still_counts_with_a_missing_measurement():
    result = assess(WeatherValues(40, None, 0), 10_000)
    assert result.load_adjusted is HIGH
    assert result.complete is False


def test_shade_is_position_inside_the_class():
    assert RAIN_IN_PER_HR.position_in_class(0.05) == pytest.approx(0.5)
    assert RAIN_IN_PER_HR.position_in_class(5) == 1


def test_segments_use_distance_and_include_the_short_last_one():
    # Four checkpoints on a 60-mile route: segments of 25, 25 and 10 miles.
    result = aggregate([0, 25, 50, 60], [LOW, HIGH, SEVERE, LOW])
    assert result.miles[LOW] == 25
    assert result.miles[HIGH] == 25
    assert result.miles[SEVERE] == 10
    assert sum(result.miles.values()) == result.total_miles == 60


def test_average_is_weighted_by_distance():
    result = aggregate([0, 25, 50, 60], [LOW, HIGH, SEVERE, LOW])
    assert result.average_score == pytest.approx((1 * 25 + 3 * 25 + 4 * 10) / 60)


def test_unavailable_miles_stay_out_of_low_and_the_average():
    result = aggregate([0, 25, 50, 60], [None, HIGH, None, LOW])
    assert result.unavailable_miles == 35
    assert result.miles[LOW] == 0
    assert result.average_score == 3
    assert result.forecast_coverage == pytest.approx(25 / 60)


def test_no_known_weather_has_no_average():
    assert aggregate([0, 10], [None, None]).average_score is None


def test_no_travel_at_the_destination_is_detected_although_it_has_no_miles():
    result = aggregate([0, 25], [LOW, NO_TRAVEL])
    assert result.miles[NO_TRAVEL] == 0
    assert result.has_no_travel is True
