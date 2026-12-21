from dogsize import estimator, gemini_client
from dogsize.sizing import SIZE_CHART

GOOD_PAYLOAD = {
    "breed_estimate": "Golden_Retriever",
    "breed_confidence": "High",
    "age_estimate": "Adult",
    "age_confidence": "Medium",
    "measurements": {
        "weight_kg": {"value": 28.0, "uncertainty": 3.0},
        "neck_cm": {"value": 42.0, "uncertainty": 3.0},
        "chest_cm": {"value": 61.0, "uncertainty": 4.0},
        "body_length_cm": {"value": 48.0, "uncertainty": 4.0},
    },
    "notes": "Appears to be a side profile photo.",
}


def test_demo_mode_without_api_key(png_bytes):
    result = estimator.analyze_dog(png_bytes, api_key="")
    assert result["mode"] == "demo"
    assert "Demo mode" in result["notice"]
    assert result["recommendation"]["size"] != "N/A"
    assert result["final_measurements"]["confidence_level"] == "Low"
    assert result["ai_estimates"]["breed_age"]["breed_estimate"] == "Unknown"


def test_demo_mode_is_deterministic(png_bytes):
    first = estimator.analyze_dog(png_bytes, api_key="")
    second = estimator.analyze_dog(png_bytes, api_key="")
    assert first["final_measurements"] == second["final_measurements"]
    assert first["recommendation"] == second["recommendation"]


def test_gemini_result_is_sanitised(png_bytes, monkeypatch):
    def fake_generate_json(*args, **kwargs):
        return GOOD_PAYLOAD

    monkeypatch.setattr(gemini_client, "generate_json", fake_generate_json)
    result = estimator.analyze_dog(png_bytes, api_key="test-key")

    assert result["mode"] == "gemini"
    assert result["errors"] == []
    assert result["ai_estimates"]["breed_age"]["breed_estimate"] == "Golden_Retriever"
    assert result["final_measurements"]["chest_cm"]["value"] == 61.0
    assert result["recommendation"]["size"] == "XL"
    assert result["final_measurements"]["confidence_level"] == "Medium"


def test_implausible_measurement_is_ignored(png_bytes, monkeypatch):
    payload = {
        **GOOD_PAYLOAD,
        "measurements": {
            **GOOD_PAYLOAD["measurements"],
            "chest_cm": {"value": 9999, "uncertainty": 5},
        },
    }
    monkeypatch.setattr(gemini_client, "generate_json", lambda *a, **k: payload)
    result = estimator.analyze_dog(png_bytes, api_key="test-key")

    assert result["final_measurements"]["chest_cm"]["value"] is None
    assert any("chest" in error.lower() for error in result["errors"])
    assert result["recommendation"]["size"] in SIZE_CHART


def test_gemini_failure_falls_back_to_demo(png_bytes, monkeypatch):
    def boom(*args, **kwargs):
        raise gemini_client.GeminiError("quota exceeded")

    monkeypatch.setattr(gemini_client, "generate_json", boom)
    result = estimator.analyze_dog(png_bytes, api_key="test-key")

    assert result["mode"] == "demo"
    assert any("quota exceeded" in error for error in result["errors"])
    assert "simulated demo" in result["notice"]


def test_not_a_dog_response(png_bytes, monkeypatch):
    monkeypatch.setattr(
        gemini_client,
        "generate_json",
        lambda *a, **k: {
            "breed_estimate": "Not a dog",
            "breed_confidence": "High",
            "age_estimate": "Unknown",
            "age_confidence": "Low",
        },
    )
    result = estimator.analyze_dog(png_bytes, api_key="test-key")
    assert result["recommendation"]["size"] == "N/A"
    assert any("No dog" in error for error in result["errors"])


def test_flat_measurements_are_tolerated(png_bytes, monkeypatch):
    payload = {
        "breed": "Beagle",
        "confidence": "low",
        "age": "Puppy",
        "weight_kg": 6,
        "chest_cm": 37,
    }
    monkeypatch.setattr(gemini_client, "generate_json", lambda *a, **k: payload)
    result = estimator.analyze_dog(png_bytes, api_key="test-key")

    assert result["ai_estimates"]["breed_age"]["breed_estimate"] == "Beagle"
    assert result["ai_estimates"]["breed_age"]["age_estimate"] == "Puppy"
    assert result["final_measurements"]["chest_cm"]["value"] == 37.0
    assert result["final_measurements"]["weight_kg"]["value"] == 6.0
    assert result["final_measurements"]["neck_cm"]["value"] is None
    assert result["recommendation"]["size"] == "S"
