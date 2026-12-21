"""Estimate breed, age and body measurements from a dog photo.

When ``GEMINI_API_KEY`` is configured the photo is analysed by Gemini.
Otherwise (or if the API call fails) the app falls back to a clearly labelled
deterministic demo estimate so the interface remains fully explorable.
"""

from __future__ import annotations

import hashlib
import random
import re
from typing import Any

from . import gemini_client
from .sizing import recommend_size

CONFIDENCE_LEVELS = ("High", "Medium", "Low")

MEASUREMENT_SPECS: dict[str, dict[str, Any]] = {
    "weight_kg": {"label": "Weight", "unit": "kg", "min": 0.3, "max": 110.0},
    "neck_cm": {"label": "Neck", "unit": "cm", "min": 10.0, "max": 90.0},
    "chest_cm": {"label": "Chest", "unit": "cm", "min": 15.0, "max": 150.0},
    "body_length_cm": {
        "label": "Body length",
        "unit": "cm",
        "min": 15.0,
        "max": 160.0,
    },
}

ANALYSIS_PROMPT = """You are a veterinary morphometrics assistant.
Analyse the attached photo of a dog and return ONLY a JSON object with this shape:
{
  "breed_estimate": string,
  "breed_confidence": "High" | "Medium" | "Low",
  "age_estimate": string,
  "age_confidence": "High" | "Medium" | "Low",
  "measurements": {
    "weight_kg":  {"value": number, "uncertainty": number},
    "neck_cm":    {"value": number, "uncertainty": number},
    "chest_cm":   {"value": number, "uncertainty": number},
    "body_length_cm": {"value": number, "uncertainty": number}
  },
  "notes": string
}

Rules:
- Estimate the dog's breed/mix and life stage (Puppy, Young, Adult or Senior).
- Estimate realistic body measurements for this dog in centimetres/kilograms.
- "uncertainty" is a plausible +/- error margin in the same unit as the value.
- Be honest about confidence. Use "Low" when the photo is unclear or when the
  breed cannot be identified.
- If the photo does not contain a dog, set breed_estimate to "Not a dog",
  confidence to "Low", and omit the measurements object.
- Do not invent details that cannot be inferred from the image.
"""


def _clean_text(value: Any, *, fallback: str, max_length: int = 80) -> str:
    if not isinstance(value, str):
        return fallback
    text = re.sub(r"\s+", " ", value).strip()
    text = "".join(ch for ch in text if ch.isprintable())
    if not text:
        return fallback
    return text[:max_length]


def _clean_confidence(value: Any, *, default: str = "Low") -> str:
    if isinstance(value, str):
        for level in CONFIDENCE_LEVELS:
            if value.strip().lower() == level.lower():
                return level
    return default


def _clean_measurements(
    raw: Any, errors: list[str]
) -> dict[str, dict[str, Any] | float | str]:
    result: dict[str, Any] = {}
    raw = raw if isinstance(raw, dict) else {}
    for key, spec in MEASUREMENT_SPECS.items():
        entry = raw.get(key)
        value = uncertainty = None
        if isinstance(entry, dict):
            value = entry.get("value")
            uncertainty = entry.get("uncertainty")
        elif isinstance(entry, (int, float)) and not isinstance(entry, bool):
            value = entry
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            result[key] = {"value": None, "unit": spec["unit"], "uncertainty": None}
            continue
        value = float(value)
        if not (spec["min"] <= value <= spec["max"]):
            errors.append(
                f"The estimated {spec['label'].lower()} looked implausible and was ignored."
            )
            result[key] = {"value": None, "unit": spec["unit"], "uncertainty": None}
            continue
        if not isinstance(uncertainty, (int, float)) or isinstance(uncertainty, bool):
            uncertainty = value * 0.1
        uncertainty = float(uncertainty)
        if uncertainty <= 0:
            uncertainty = value * 0.1
        uncertainty = min(max(uncertainty, 0.3), max(value * 0.5, 0.3))
        result[key] = {
            "value": round(value, 1),
            "unit": spec["unit"],
            "uncertainty": round(uncertainty, 1),
        }
    return result


def _overall_confidence(
    *hints: str, measurements: dict[str, Any]
) -> str:
    available = sum(
        1
        for spec_key in MEASUREMENT_SPECS
        if isinstance(measurements.get(spec_key), dict)
        and measurements[spec_key].get("value") is not None
    )
    scores = {"High": 3, "Medium": 2, "Low": 1}
    base = min((scores.get(level, 1) for level in hints), default=1)
    if available < 2:
        base = min(base, 1)
    return {3: "High", 2: "Medium", 1: "Low"}[base]


def _demo_measurements(image_bytes: bytes) -> dict[str, float]:
    """Deterministic pseudo-measurements derived from the image bytes."""
    digest = hashlib.sha256(image_bytes).digest()
    rng = random.Random(int.from_bytes(digest[:8], "big"))
    weight = round(rng.uniform(3.0, 38.0), 1)
    chest = weight * 0.95 + 18 + rng.uniform(-2.5, 2.5)
    body_length = weight * 0.7 + 18 + rng.uniform(-2.5, 2.5)
    neck = weight * 0.28 + 18 + rng.uniform(-1.5, 1.5)
    return {
        "weight_kg": weight,
        "chest_cm": round(chest, 1),
        "body_length_cm": round(body_length, 1),
        "neck_cm": round(neck, 1),
    }


def _build_result(
    *,
    mode: str,
    breed: str,
    breed_confidence: str,
    age: str,
    age_confidence: str,
    measurements: dict[str, Any],
    notes: str,
    errors: list[str],
    notice: str = "",
) -> dict[str, Any]:
    numeric = {
        key: entry["value"]
        for key, entry in measurements.items()
        if isinstance(entry, dict) and entry.get("value") is not None
    }
    recommendation = recommend_size(numeric)
    final_measurements: dict[str, Any] = {}
    for key, spec in MEASUREMENT_SPECS.items():
        entry = measurements.get(key)
        if not isinstance(entry, dict):
            continue
        final_measurements[key] = {
            "value": entry.get("value"),
            "unit": spec["unit"],
            "uncertainty": entry.get("uncertainty"),
            "label": spec["label"],
        }
    final_measurements["measurement_basis"] = "visual photo analysis"
    final_measurements["confidence_level"] = _overall_confidence(
        breed_confidence, age_confidence, measurements=measurements
    )
    return {
        "mode": mode,
        "notice": notice,
        "errors": errors,
        "notes": notes,
        "ai_estimates": {
            "breed_age": {
                "breed_estimate": breed,
                "breed_confidence": breed_confidence,
                "age_estimate": age,
                "age_confidence": age_confidence,
            }
        },
        "final_measurements": final_measurements,
        "recommendation": recommendation,
    }


def _demo_result(
    image_bytes: bytes, errors: list[str], notice: str
) -> dict[str, Any]:
    demo = _demo_measurements(image_bytes)
    measurements = {
        key: {
            "value": value,
            "unit": MEASUREMENT_SPECS[key]["unit"],
            "uncertainty": round(value * 0.15, 1),
        }
        for key, value in demo.items()
    }
    return _build_result(
        mode="demo",
        breed="Unknown",
        breed_confidence="Low",
        age="Unknown",
        age_confidence="Low",
        measurements=measurements,
        notes="Simulated demo measurements (no AI model was used).",
        errors=errors,
        notice=notice,
    )


def analyze_dog(
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
    *,
    api_key: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Analyse a dog photo and return the result structure used by templates."""
    key = gemini_client.get_api_key(api_key)
    if not key:
        return _demo_result(
            image_bytes,
            errors=[],
            notice=(
                "Demo mode: GEMINI_API_KEY is not configured, so these "
                "estimates are simulated and are not based on your photo."
            ),
        )

    try:
        payload = gemini_client.generate_json(
            ANALYSIS_PROMPT,
            image_bytes=image_bytes,
            mime_type=mime_type,
            api_key=key,
            model=model,
        )
    except gemini_client.GeminiError as exc:
        return _demo_result(
            image_bytes,
            errors=[str(exc)],
            notice=(
                "The AI analysis could not be completed, so simulated demo "
                "estimates are shown instead."
            ),
        )

    errors: list[str] = []
    breed_confidence = _clean_confidence(
        payload.get("breed_confidence", payload.get("confidence"))
    )
    age_confidence = _clean_confidence(
        payload.get("age_confidence", payload.get("confidence"))
    )
    breed = _clean_text(
        payload.get("breed_estimate", payload.get("breed")),
        fallback="Unknown",
    )
    age = _clean_text(payload.get("age_estimate", payload.get("age")), fallback="Unknown")
    raw_measurements = payload.get("measurements")
    if raw_measurements is None:
        # Tolerate flat measurement objects returned at the top level.
        raw_measurements = {
            key: payload.get(key)
            for key in MEASUREMENT_SPECS
            if key in payload
        }
    measurements = _clean_measurements(raw_measurements, errors)

    if breed.lower() == "not a dog":
        return _build_result(
            mode="gemini",
            breed="Unknown",
            breed_confidence="Low",
            age="Unknown",
            age_confidence="Low",
            measurements=measurements,
            notes="The uploaded photo does not appear to contain a dog.",
            errors=["No dog was detected in the uploaded photo."],
        )

    return _build_result(
        mode="gemini",
        breed=breed,
        breed_confidence=breed_confidence,
        age=age,
        age_confidence=age_confidence,
        measurements=measurements,
        notes=_clean_text(payload.get("notes"), fallback="", max_length=300),
        errors=errors,
    )
