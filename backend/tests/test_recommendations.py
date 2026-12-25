from dataclasses import replace

from recommendations.engine import Candidate, Group, recommend

BASE = Candidate(
    id="a", label="Route A", severe_miles=0, high_miles=0, average_risk=1.0,
    duration_seconds=36_000, total_miles=500, unavailable_miles=0, no_travel_miles=0,
    has_no_travel=False,
)  # fmt: skip


def make(id: str, **changes) -> Candidate:
    return replace(BASE, id=id, label=f"Route {id.upper()}", **changes)


def order(*routes: Candidate) -> list[str]:
    return [entry.id for entry in recommend(list(routes)).ranking]


def test_severe_miles_beat_every_lower_criterion():
    fewer_severe = make(
        "b", severe_miles=10, high_miles=400, average_risk=3.9, duration_seconds=90_000
    )
    better_otherwise = make("a", severe_miles=11, high_miles=0, average_risk=1.0)
    assert order(better_otherwise, fewer_severe) == ["b", "a"]


def test_high_miles_decide_only_when_severe_miles_tie():
    fewer_high = make(
        "b", severe_miles=10, high_miles=20, average_risk=3.5, duration_seconds=90_000
    )
    more_high = make("a", severe_miles=10, high_miles=30, average_risk=1.2)
    assert order(more_high, fewer_high) == ["b", "a"]


def test_average_risk_decides_only_when_severe_and_high_tie():
    lower_average = make("b", high_miles=20, average_risk=1.4, duration_seconds=90_000)
    higher_average = make("a", high_miles=20, average_risk=1.5)
    assert order(higher_average, lower_average) == ["b", "a"]


def test_travel_time_is_the_final_tie_breaker():
    result = recommend([make("a", duration_seconds=40_000), make("b", duration_seconds=36_000)])
    assert result.route_id == "b"
    assert "fastest" in result.explanation
    assert "slower" in result.ranking[1].reason


def test_no_travel_route_ranks_last_even_when_it_wins_every_criterion():
    unsafe = make("a", no_travel_miles=5, has_no_travel=True, duration_seconds=1_000)
    safe = make("b", severe_miles=100, high_miles=100, average_risk=3.5)
    result = recommend([unsafe, safe])
    assert result.route_id == "b"
    assert result.ranking[1].group is Group.UNSAFE
    assert "Unsafe" in result.ranking[1].reason


def test_no_recommendation_when_every_route_is_no_travel():
    result = recommend(
        [make(i, no_travel_miles=m, has_no_travel=True) for i, m in (("a", 50), ("b", 10))]
    )
    assert result.status == "no_safe_route"
    assert result.route_id is None


def test_missing_forecast_cannot_win_by_looking_calm():
    unknown = make("a", unavailable_miles=400)
    known = make("b", high_miles=50, average_risk=1.6)
    result = recommend([unknown, known])
    assert result.route_id == "b"
    assert "Cannot be judged" in result.ranking[1].reason


def test_no_recommendation_without_enough_forecast():
    result = recommend([make("a", unavailable_miles=500, average_risk=None)])
    assert result.status == "insufficient_forecast"
    assert result.route_id is None


def test_small_forecast_gap_is_disclosed():
    result = recommend([make("a", unavailable_miles=25)])
    assert result.route_id == "a"
    assert "missing for 25 of its 500 miles" in result.explanation
