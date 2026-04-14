"""Gemini JSON generation with optional vision."""

from __future__ import annotations

import json
from typing import TypeVar, cast

from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel

from lecture_agents.config import GEMINI_API_KEY, DEFAULT_GEMINI_MODEL

T = TypeVar("T", bound=BaseModel)


def get_client() -> genai.Client:
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY must be set in .env")
    return genai.Client(api_key=GEMINI_API_KEY)


def generate_json(
    prompt: str,
    response_model: type[T],
    *,
    model: str | None = None,
    image: Image.Image | None = None,
) -> T:
    """Call Gemini with JSON output constrained to response_model."""
    client = get_client()
    model = model or DEFAULT_GEMINI_MODEL
    contents: list[object] = [prompt]
    if image is not None:
        contents.append(image)

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=response_model,
    )
    response = client.models.generate_content(
        model=model,
        contents=contents,
        config=config,
    )
    parsed = getattr(response, "parsed", None)
    if parsed is not None:
        return cast(T, parsed)
    text = getattr(response, "text", None)
    if not text and response.candidates:
        parts = getattr(response.candidates[0].content, "parts", None) or []
        texts = [getattr(p, "text", None) or "" for p in parts]
        text = "".join(texts)
    if not text:
        raise RuntimeError("Empty response from Gemini")
    try:
        return response_model.model_validate_json(text)
    except Exception:
        return response_model.model_validate(json.loads(text))
