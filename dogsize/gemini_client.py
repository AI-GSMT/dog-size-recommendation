"""Thin, optional wrapper around the Google Gen AI SDK."""

from __future__ import annotations

import importlib
import importlib.metadata
import json
import os
import re
from typing import Any

DEFAULT_MODEL = "gemini-2.5-flash"
REQUEST_TIMEOUT_MS = 60_000


class GeminiError(RuntimeError):
    """Raised when the Gemini API cannot be reached or returns bad output."""


def get_api_key(explicit: str | None = None) -> str:
    """Return the API key from ``explicit`` if provided, else the environment.

    Passing an explicit empty string means "not configured" and does not fall
    back to the environment.
    """
    if explicit is not None:
        return explicit.strip()
    return (os.environ.get("GEMINI_API_KEY") or "").strip()


def get_model_name(explicit: str | None = None) -> str:
    if explicit is not None and explicit.strip():
        return explicit.strip()
    return (os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL).strip() or DEFAULT_MODEL


def sdk_status() -> str:
    """Human-readable status of the optional ``google-genai`` dependency."""
    try:
        version = importlib.metadata.version("google-genai")
        importlib.import_module("google.genai")
    except importlib.metadata.PackageNotFoundError:
        return "not installed (pip install google-genai)"
    except Exception as exc:  # pragma: no cover - defensive
        return f"unavailable ({exc})"
    return f"available ({version})"


def mask_key(key: str) -> str:
    """Never expose a full API key; keep a short recognisable prefix."""
    if not key:
        return ""
    return f"{key[:4]}...({len(key)} chars)"


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL)
    if fenced:
        cleaned = fenced.group(1)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise GeminiError("The AI response did not contain JSON.") from None
        try:
            parsed = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise GeminiError("The AI response contained invalid JSON.") from exc
    if not isinstance(parsed, dict):
        raise GeminiError("The AI response was not a JSON object.")
    return parsed


def generate_json(
    prompt: str,
    *,
    image_bytes: bytes | None = None,
    mime_type: str = "image/jpeg",
    api_key: str | None = None,
    model: str | None = None,
    timeout_ms: int = REQUEST_TIMEOUT_MS,
) -> dict[str, Any]:
    """Ask Gemini for a JSON object, optionally grounded on one image."""
    key = get_api_key(api_key)
    if not key:
        raise GeminiError("GEMINI_API_KEY is not configured.")

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise GeminiError(
            "The google-genai package is not installed (pip install google-genai)."
        ) from exc

    client = genai.Client(
        api_key=key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )
    contents: list[Any] = [prompt]
    if image_bytes:
        contents.insert(
            0, types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        )

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.2,
    )
    try:
        response = client.models.generate_content(
            model=get_model_name(model),
            contents=contents,
            config=config,
        )
    except Exception as exc:
        raise GeminiError(f"Gemini request failed: {exc}") from exc

    text = getattr(response, "text", None)
    if not text:
        raise GeminiError("Gemini returned an empty response.")
    return _extract_json(text)
