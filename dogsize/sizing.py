"""Dog body measurements to Mascotas Cloud clothing-size mapping.

The reference chart below is a editable, approximate sizing table used by the
recommender.  Values are inclusive ranges in centimetres / kilograms.
"""

from __future__ import annotations

from typing import Any

SHOP_URL = "https://www.mascotas.cloud/"

# Ordered from smallest to largest.
SIZE_CHART: dict[str, dict[str, tuple[float, float]]] = {
    "XS": {
        "weight_kg": (2.0, 4.0),
        "body_length_cm": (20.0, 26.0),
        "neck_cm": (20.0, 24.0),
        "chest_cm": (28.0, 33.0),
    },
    "S": {
        "weight_kg": (4.0, 7.0),
        "body_length_cm": (26.0, 31.0),
        "neck_cm": (24.0, 28.0),
        "chest_cm": (33.0, 39.0),
    },
    "M": {
        "weight_kg": (7.0, 12.0),
        "body_length_cm": (31.0, 37.0),
        "neck_cm": (28.0, 33.0),
        "chest_cm": (39.0, 47.0),
    },
    "L": {
        "weight_kg": (12.0, 20.0),
        "body_length_cm": (37.0, 44.0),
        "neck_cm": (33.0, 39.0),
        "chest_cm": (47.0, 56.0),
    },
    "XL": {
        "weight_kg": (20.0, 30.0),
        "body_length_cm": (44.0, 52.0),
        "neck_cm": (39.0, 46.0),
        "chest_cm": (56.0, 66.0),
    },
    "XXL": {
        "weight_kg": (30.0, 45.0),
        "body_length_cm": (52.0, 60.0),
        "neck_cm": (46.0, 53.0),
        "chest_cm": (66.0, 78.0),
    },
}

# Relative importance of each measurement when matching a size.
MEASUREMENT_WEIGHTS: dict[str, float] = {
    "chest_cm": 0.40,
    "weight_kg": 0.25,
    "body_length_cm": 0.25,
    "neck_cm": 0.10,
}

SIZE_ORDER: list[str] = list(SIZE_CHART)

FIT_LABELS: tuple[str, str, str] = ("Snug fit", "Regular fit", "Relaxed fit")


def size_chart_for_display() -> dict[str, dict[str, list[float]]]:
    """Return the chart with plain lists so it is easy to render in Jinja."""
    return {
        size: {measure: [low, high] for measure, (low, high) in ranges.items()}
        for size, ranges in SIZE_CHART.items()
    }


def _range_penalty(value: float, low: float, high: float) -> float:
    """Normalised distance outside ``[low, high]``; zero when inside."""
    if value < low:
        distance = low - value
    elif value > high:
        distance = value - high
    else:
        return 0.0
    return distance / max(high - low, 1e-9)


def _score_size(
    size: str, measurements: dict[str, float]
) -> tuple[float, float]:
    """Return ``(penalty, average_position)`` for one candidate size.

    ``penalty`` is the weighted normalised distance from the target ranges
    (lower is better).  ``average_position`` is where the dog sits inside the
    size ranges (0 = smallest end, 1 = largest end) and is used to describe the
    fit.
    """
    ranges = SIZE_CHART[size]
    penalty = 0.0
    weight_total = 0.0
    positions: list[float] = []
    for measure, weight in MEASUREMENT_WEIGHTS.items():
        if measure not in measurements:
            continue
        value = measurements[measure]
        low, high = ranges[measure]
        penalty += weight * _range_penalty(value, low, high)
        weight_total += weight
        span = max(high - low, 1e-9)
        positions.append(min(max((value - low) / span, 0.0), 1.0))
    if weight_total == 0:
        return float("inf"), 0.5
    average_position = sum(positions) / len(positions)
    return penalty / weight_total, average_position


def _format_number(value: float) -> str:
    rounded = round(float(value), 1)
    if rounded == int(rounded):
        return str(int(rounded))
    return f"{rounded:.1f}"


def _fit_label(position: float) -> str:
    if position <= 1 / 3:
        return FIT_LABELS[0]
    if position <= 2 / 3:
        return FIT_LABELS[1]
    return FIT_LABELS[2]


def recommend_size(measurements: dict[str, float]) -> dict[str, Any]:
    """Pick the best-fitting size and explain the choice.

    ``measurements`` maps measurement names (``chest_cm``, ``weight_kg``,
    ``body_length_cm``, ``neck_cm``) to numeric estimates.  Missing or
    non-positive values are ignored.  When nothing usable is supplied a
    recommendation of ``"N/A"`` is returned.
    """
    cleaned = {
        key: float(value)
        for key, value in (measurements or {}).items()
        if key in MEASUREMENT_WEIGHTS
        and isinstance(value, (int, float))
        and not isinstance(value, bool)
        and value > 0
    }
    if not cleaned:
        return {
            "size": "N/A",
            "fit_type": "N/A",
            "reasoning": "Not enough measurements were available to recommend a size.",
            "score": None,
            "shop_url": SHOP_URL,
        }

    scored = [
        (size, *_score_size(size, cleaned)) for size in SIZE_ORDER
    ]
    best_size, best_penalty, best_position = min(scored, key=lambda item: item[1])
    # Ties (e.g. a measurement sitting exactly on a boundary) go to the
    # smaller size because the chart ranges are inclusive.
    tied = [item[0] for item in scored if abs(item[1] - best_penalty) < 1e-9]
    if tied:
        best_size = tied[0]
        best_penalty, best_position = _score_size(best_size, cleaned)

    ranges = SIZE_CHART[best_size]
    evidence = []
    for measure in ("chest_cm", "body_length_cm", "weight_kg", "neck_cm"):
        if measure not in cleaned:
            continue
        label = measure.replace("_cm", "").replace("_kg", "").replace("_", " ")
        unit = "kg" if measure.endswith("_kg") else "cm"
        low, high = ranges[measure]
        evidence.append(
            f"{label} {_format_number(cleaned[measure])} {unit} "
            f"(chart {_format_number(low)}-{_format_number(high)} {unit})"
        )

    reasoning = (
        f"The estimated measurements point to size {best_size}: "
        + "; ".join(evidence)
        + "."
    )
    if best_penalty > 0:
        reasoning += (
            " Some measurements fall slightly outside the chart range, "
            "so check the fit around those areas."
        )
    reasoning += (
        " Sizing varies between brands, so compare these numbers with the "
        "product's own size guide before ordering."
    )

    return {
        "size": best_size,
        "fit_type": _fit_label(best_position),
        "reasoning": reasoning,
        "score": round(best_penalty, 4),
        "shop_url": SHOP_URL,
    }
