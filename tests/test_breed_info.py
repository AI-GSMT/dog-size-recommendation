from dogsize import breed_info, gemini_client


def test_unknown_breed_returns_none():
    assert breed_info.get_dog_info("Unknown", "Adult", api_key="") is None
    assert breed_info.get_dog_info("", "Adult", api_key="") is None
    assert breed_info.get_dog_info("N/A", "Adult", api_key="") is None


def test_offline_fallback_profile():
    info = breed_info.get_dog_info("Golden_Retriever", "Puppy", api_key="")
    assert info is not None
    assert info["breed_name"] == "Golden Retriever"
    assert "puppy" in info["age_context"].lower()
    assert info["temperament"]
    assert set(info["physical_traits"]) == {"size", "coat", "lifespan"}
    assert set(info["care_essentials"]) == {
        "exercise_needs",
        "grooming_needs",
        "trainability",
    }
    assert info["shopping_guide_keywords"]


def test_gemini_profile_is_sanitised(monkeypatch):
    payload = {
        "overview": "  A friendly family dog.  ",
        "temperament": ["Friendly", "Friendly", "", "Loyal", "Smart", "Active", "Extra"],
        "physical_traits": {"size": "Large", "coat": "Long", "lifespan": "10-12 years"},
        "care_essentials": {
            "exercise_needs": "Long daily walks",
            "grooming_needs": "Brush weekly",
            "trainability": "Eager to please",
        },
        "fun_facts": ["Fact one"],
        "common_behaviors": ["Loves water"],
        "shopping_guide_keywords": ["harness", "brush", "bed"],
        "unexpected": "ignored",
    }
    monkeypatch.setattr(gemini_client, "generate_json", lambda *a, **k: payload)
    info = breed_info.get_dog_info("Labrador", "Adult", api_key="test-key")

    assert info["overview"] == "A friendly family dog."
    assert info["temperament"] == ["Friendly", "Loyal", "Smart", "Active", "Extra"]
    assert info["physical_traits"]["size"] == "Large"
    assert "unexpected" not in info


def test_gemini_failure_uses_fallback(monkeypatch):
    def boom(*args, **kwargs):
        raise gemini_client.GeminiError("network down")

    monkeypatch.setattr(gemini_client, "generate_json", boom)
    info = breed_info.get_dog_info("Beagle", "Adult", api_key="test-key")
    assert info is not None
    assert info["breed_name"] == "Beagle"


def test_empty_gemini_overview_uses_fallback(monkeypatch):
    monkeypatch.setattr(gemini_client, "generate_json", lambda *a, **k: {"overview": "  "})
    info = breed_info.get_dog_info("Beagle", "Adult", api_key="test-key")
    assert info["overview"].startswith("Beagle")
