"""Breed background information for the "Learn more" page."""

from __future__ import annotations

import re
from typing import Any

from . import gemini_client

UNKNOWN_BREEDS = {"", "unknown", "n/a", "na", "this type of dog", "not a dog"}

DOG_INFO_PROMPT = """You are a knowledgeable dog-care writer.
Write a concise, friendly profile for the dog breed "{breed}" for an owner
whose dog appears to be at this life stage: "{age}".

Return ONLY a JSON object with exactly this shape:
{{
  "overview": string (2-3 sentences),
  "temperament": [3-5 short trait strings],
  "physical_traits": {{
    "size": string,
    "coat": string,
    "lifespan": string
  }},
  "care_essentials": {{
    "exercise_needs": string,
    "grooming_needs": string,
    "trainability": string
  }},
  "fun_facts": [2-4 short strings],
  "common_behaviors": [2-4 short strings],
  "shopping_guide_keywords": [4-6 short product search terms]
}}

If "{breed}" is a mix or not a recognised breed, describe it as a mixed-breed
dog using the closest general characteristics. Keep every string under 160
characters. Do not add extra keys.
"""


def _clean_str(value: Any, fallback: str = "Not available", max_length: int = 200) -> str:
    if not isinstance(value, str):
        return fallback
    text = re.sub(r"\s+", " ", value).strip()
    text = "".join(ch for ch in text if ch.isprintable())
    return text[:max_length] if text else fallback


def _clean_list(value: Any, *, max_items: int = 6, max_length: int = 160) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    cleaned: list[str] = []
    for item in value:
        text = _clean_str(item, fallback="", max_length=max_length)
        if text and text not in cleaned:
            cleaned.append(text)
        if len(cleaned) >= max_items:
            break
    return cleaned


def _normalise_breed_key(breed: str) -> str:
    return re.sub(r"[\s_]+", " ", (breed or "").strip()).lower()


def _looks_unknown(breed: str | None) -> bool:
    return _normalise_breed_key(breed or "") in UNKNOWN_BREEDS


def _age_context(age: str | None) -> str:
    text = (age or "").strip().lower()
    if any(word in text for word in ("puppy", "young", "baby")):
        return "Growing puppy / young dog — measurements and sizing can change quickly."
    if any(word in text for word in ("senior", "old")):
        return "Senior dog — watch for changes in weight and body shape."
    if "adult" in text:
        return "Adult dog — growth is mostly complete."
    return "General information — confirm details with your veterinarian."


def _fallback_info(breed: str, age: str | None) -> dict[str, Any]:
    display = re.sub(r"[_]+", " ", breed).strip().title()
    return {
        "breed_name": display,
        "age_context": _age_context(age),
        "overview": (
            f"{display} is the breed suggested by the photo analysis. Every dog "
            "is an individual, so treat breed descriptions as general guidance "
            "rather than a precise prediction."
        ),
        "temperament": ["Affectionate", "Curious", "Loyal"],
        "physical_traits": {
            "size": "Varies by breed and individual",
            "coat": "Varies by breed — brush regularly",
            "lifespan": "Typically 10-15 years for many breeds",
        },
        "care_essentials": {
            "exercise_needs": "Daily walks and play suited to age and energy level.",
            "grooming_needs": "Brush as needed and check ears, nails and teeth regularly.",
            "trainability": "Most dogs learn well with short, consistent, reward-based sessions.",
        },
        "fun_facts": [
            "Mixed-breed dogs often combine the strengths of several breeds.",
            "A dog's nose print is unique, much like a human fingerprint.",
        ],
        "common_behaviors": [
            "Sniffing everything on walks is normal and mentally stimulating.",
            "Chewing and digging may reflect boredom or excess energy.",
        ],
        "shopping_guide_keywords": [
            "dog harness",
            "padded collar",
            "dog coat",
            "orthopedic bed",
            "chew toys",
            "travel water bottle",
        ],
    }


def get_dog_info(
    breed: str,
    age: str | None = None,
    *,
    api_key: str | None = None,
    model: str | None = None,
) -> dict[str, Any] | None:
    """Return the ``dog_info`` mapping rendered by ``dog_details.html``.

    Returns ``None`` when the breed is unknown so the caller can show a
    friendly message.  Falls back to a generic profile when the API is not
    configured or fails.
    """
    if _looks_unknown(breed):
        return None

    key = gemini_client.get_api_key(api_key)
    fallback = _fallback_info(breed, age)
    if not key:
        return fallback

    prompt = DOG_INFO_PROMPT.format(
        breed=_clean_str(breed, max_length=80), age=_clean_str(age, fallback="Unknown")
    )
    try:
        payload = gemini_client.generate_json(prompt, api_key=key, model=model)
    except gemini_client.GeminiError:
        return fallback

    physical = payload.get("physical_traits") if isinstance(payload.get("physical_traits"), dict) else {}
    care = payload.get("care_essentials") if isinstance(payload.get("care_essentials"), dict) else {}
    info: dict[str, Any] = {
        "breed_name": fallback["breed_name"],
        "age_context": _age_context(age),
        "overview": _clean_str(payload.get("overview"), fallback=fallback["overview"], max_length=400),
        "temperament": _clean_list(payload.get("temperament")) or fallback["temperament"],
        "physical_traits": {
            "size": _clean_str(physical.get("size"), fallback=fallback["physical_traits"]["size"]),
            "coat": _clean_str(physical.get("coat"), fallback=fallback["physical_traits"]["coat"]),
            "lifespan": _clean_str(
                physical.get("lifespan"), fallback=fallback["physical_traits"]["lifespan"]
            ),
        },
        "care_essentials": {
            "exercise_needs": _clean_str(
                care.get("exercise_needs"),
                fallback=fallback["care_essentials"]["exercise_needs"],
            ),
            "grooming_needs": _clean_str(
                care.get("grooming_needs"),
                fallback=fallback["care_essentials"]["grooming_needs"],
            ),
            "trainability": _clean_str(
                care.get("trainability"),
                fallback=fallback["care_essentials"]["trainability"],
            ),
        },
        "fun_facts": _clean_list(payload.get("fun_facts")) or fallback["fun_facts"],
        "common_behaviors": _clean_list(payload.get("common_behaviors"))
        or fallback["common_behaviors"],
        "shopping_guide_keywords": _clean_list(
            payload.get("shopping_guide_keywords"), max_items=8, max_length=60
        )
        or fallback["shopping_guide_keywords"],
    }
    # A non-empty overview is the minimum bar for trusting the payload.
    if not _clean_str(payload.get("overview"), fallback=""):
        return fallback
    return info
