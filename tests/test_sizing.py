import pytest

from dogsize.sizing import (
    FIT_LABELS,
    MEASUREMENT_WEIGHTS,
    SIZE_CHART,
    recommend_size,
    size_chart_for_display,
)


def test_chart_is_ordered_and_well_formed():
    previous_high = None
    for size, ranges in SIZE_CHART.items():
        assert set(ranges) == set(MEASUREMENT_WEIGHTS)
        for low, high in ranges.values():
            assert 0 < low < high
        chest_low, chest_high = ranges["chest_cm"]
        if previous_high is not None:
            assert chest_low >= previous_high
        previous_high = chest_high


def test_display_chart_uses_lists():
    display = size_chart_for_display()
    assert list(display) == list(SIZE_CHART)
    assert isinstance(display["M"]["chest_cm"], list)
    assert display["M"]["chest_cm"] == list(SIZE_CHART["M"]["chest_cm"])


@pytest.mark.parametrize(
    ("size", "measurements"),
    [
        ("XS", {"weight_kg": 3.0, "body_length_cm": 23, "neck_cm": 22, "chest_cm": 30}),
        ("S", {"weight_kg": 5.5, "body_length_cm": 28, "neck_cm": 26, "chest_cm": 36}),
        ("M", {"weight_kg": 9.5, "body_length_cm": 34, "neck_cm": 30, "chest_cm": 43}),
        ("L", {"weight_kg": 16.0, "body_length_cm": 40, "neck_cm": 36, "chest_cm": 51}),
        ("XL", {"weight_kg": 25.0, "body_length_cm": 48, "neck_cm": 42, "chest_cm": 61}),
        ("XXL", {"weight_kg": 38.0, "body_length_cm": 56, "neck_cm": 50, "chest_cm": 72}),
    ],
)
def test_recommend_size_matches_chart_range(size, measurements):
    recommendation = recommend_size(measurements)
    assert recommendation["size"] == size
    assert recommendation["fit_type"] in FIT_LABELS
    assert recommendation["shop_url"].startswith("https://")
    assert size in recommendation["reasoning"]


def test_recommend_size_without_measurements():
    recommendation = recommend_size({})
    assert recommendation["size"] == "N/A"
    assert recommendation["score"] is None


def test_recommend_size_ignores_invalid_values():
    recommendation = recommend_size(
        {
            "chest_cm": 43,
            "weight_kg": None,
            "neck_cm": -5,
            "body_length_cm": "big",
            "unknown": 10,
            "extra": True,
        }
    )
    assert recommendation["size"] == "M"


def test_fit_type_follows_position_in_range():
    snug = recommend_size({"chest_cm": 39.5})
    relaxed = recommend_size({"chest_cm": 46.5})
    assert snug["size"] == relaxed["size"] == "M"
    assert snug["fit_type"] == FIT_LABELS[0]
    assert relaxed["fit_type"] == FIT_LABELS[2]


def test_boundary_tie_prefers_smaller_size():
    recommendation = recommend_size({"chest_cm": 39.0})
    assert recommendation["size"] == "S"


def test_out_of_range_measurement_is_penalised():
    recommendation = recommend_size({"chest_cm": 85.0})
    assert recommendation["size"] == "XXL"
    assert recommendation["score"] > 0
    assert "outside the chart range" in recommendation["reasoning"]
