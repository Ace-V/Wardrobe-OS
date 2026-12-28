"""Ollama HTTP adapter for local vision and text models."""

from __future__ import annotations

import base64
import json
import logging
from pathlib import Path

import httpx

from app.ai.errors import AIProviderError
from app.ai.prompts import (
    CLOTHING_ANALYSIS_SCHEMA_HINT,
    CLOTHING_ANALYSIS_SYSTEM,
    OUTFIT_SUGGESTION_SYSTEM,
)
from app.ai.schemas import (
    ClothingAnalysis,
    EventAnalysis,
    OutfitSuggestion,
    OutfitSuggestionRequest,
)
from app.core.config import Settings

logger = logging.getLogger(__name__)


_NULL_SENTINELS = frozenset({"", "null", "none", "n/a", "na", "unknown"})
_NULLABLE_STRING_FIELDS = (
    "description",
    "subcategory",
    "brand",
    "primary_color",
    "secondary_color",
    "pattern",
    "fabric",
    "fit",
    "gender",
    "clothing_role",
    "layer_role",
)
_TAG_LIST_FIELDS = ("style_tags", "weather_tags", "season_tags", "occasion_tags")


def _normalize_clothing_payload(raw: dict) -> dict:
    """Clean common LLM string artifacts (e.g. literal 'null', duplicate tags)."""
    cleaned = dict(raw)
    for field in _NULLABLE_STRING_FIELDS:
        val = cleaned.get(field)
        if isinstance(val, str) and val.strip().lower() in _NULL_SENTINELS:
            cleaned[field] = None
    for field in _TAG_LIST_FIELDS:
        val = cleaned.get(field)
        if isinstance(val, list):
            seen: set[str] = set()
            deduped: list[str] = []
            for entry in val:
                if not isinstance(entry, str):
                    continue
                norm = entry.strip()
                key = norm.lower()
                if norm and key not in _NULL_SENTINELS and key not in seen:
                    seen.add(key)
                    deduped.append(norm)
            cleaned[field] = deduped
    return cleaned


def _format_httpx_error(exc: Exception, *, model: str, timeout: int) -> str:
    """Build a clear, non-sensitive error message for Ollama transport/HTTP errors."""
    exc_name = type(exc).__name__
    if isinstance(exc, httpx.ReadTimeout):
        return (
            f"{exc_name}: Ollama model '{model}' did not respond within {timeout}s."
        )
    if isinstance(exc, httpx.TimeoutException):
        return f"{exc_name}: Ollama request to model '{model}' timed out ({timeout}s)."
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if status == 404:
            return (
                f"{exc_name}: Ollama returned HTTP 404 for model '{model}'. "
                "The model may not be installed locally; run 'ollama list' to check "
                "installed models or update WARDROBEOS_OLLAMA_TEXT_MODEL / "
                "WARDROBEOS_OLLAMA_VISION_MODEL."
            )
        return f"{exc_name}: Ollama returned HTTP {status} for model '{model}'."
    detail = str(exc).strip()
    if detail:
        return f"{exc_name}: {detail}"
    return f"{exc_name} while calling Ollama model '{model}'."


class OllamaProvider:
    def __init__(self, settings: Settings) -> None:
        self._base_url = settings.ollama_base_url.rstrip("/")
        self._vision_model = settings.ollama_vision_model
        self._text_model = settings.ollama_text_model
        self._think = settings.ollama_think
        self._timeout = settings.ai_request_timeout_seconds

    async def _chat(
        self,
        *,
        model: str,
        system: str,
        prompt: str,
        images: list[str] | None = None,
    ) -> dict:
        payload: dict = {
            "model": model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt, **({"images": images} if images else {})},
            ],
        }
        if self._think is not None:
            payload["think"] = self._think
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(f"{self._base_url}/api/chat", json=payload)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            message = _format_httpx_error(exc, model=model, timeout=self._timeout)
            logger.warning(
                "Ollama request failed",
                extra={"model": model, "think": self._think, "error_type": type(exc).__name__},
            )
            raise AIProviderError(f"Ollama request failed ({message})") from exc

        content = body.get("message", {}).get("content")
        if not isinstance(content, str) or not content.strip():
            logger.warning(
                "Ollama returned empty message content",
                extra={"model": model, "think": self._think},
            )
            raise AIProviderError(f"Ollama returned no message content for model '{model}'.")
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            logger.warning(
                "Ollama returned invalid JSON",
                extra={"model": model, "error_type": type(exc).__name__},
            )
            raise AIProviderError(
                f"Ollama returned invalid JSON ({type(exc).__name__}: {exc.msg})."
            ) from exc
        if not isinstance(parsed, dict):
            raise AIProviderError("Ollama JSON result must be an object.")
        return parsed

    async def analyze_clothing_image(self, image_path: Path) -> ClothingAnalysis:
        try:
            image_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        except OSError as exc:
            raise AIProviderError(
                f"Could not read source image ({type(exc).__name__}: {exc})."
            ) from exc

        prompt = (
            "Analyze this single clothing item photo. Fill the schema as accurately as possible.\n"
            "Use null for values you cannot infer.\n\nSchema example:\n"
            + CLOTHING_ANALYSIS_SCHEMA_HINT
        )
        result = await self._chat(
            model=self._vision_model,
            system=CLOTHING_ANALYSIS_SYSTEM,
            prompt=prompt,
            images=[image_b64],
        )
        try:
            return ClothingAnalysis.model_validate(_normalize_clothing_payload(result))
        except Exception as exc:
            logger.warning(
                "Ollama clothing analysis schema validation failed",
                extra={"model": self._vision_model, "error_type": type(exc).__name__},
            )
            raise AIProviderError(
                f"Ollama result failed clothing schema validation ({type(exc).__name__}: {exc})"
            ) from exc

    async def parse_event_request(self, text: str) -> EventAnalysis:
        result = await self._chat(
            model=self._text_model,
            system="Return only valid JSON matching the event request schema.",
            prompt=(
                f"Convert this wardrobe event request into structured JSON: {text}\n"
                '{"occasion":"string","formality_level":1,"style":"string or null",'
                '"weather_required":false,"preferred_colors":[],"avoided_colors":[],"notes":[]}'
            ),
        )
        try:
            return EventAnalysis.model_validate(result)
        except Exception as exc:
            logger.warning(
                "Ollama event analysis schema validation failed",
                extra={"model": self._text_model, "error_type": type(exc).__name__},
            )
            raise AIProviderError(
                f"Ollama result failed event schema validation ({type(exc).__name__}: {exc})"
            ) from exc

    async def suggest_outfits(
        self,
        *,
        catalog: list[dict],
        request: OutfitSuggestionRequest,
    ) -> list[OutfitSuggestion]:
        prompt = (
            "Create outfit suggestions from this exact wardrobe catalog. "
            "Return ONLY a JSON object with a top-level 'suggestions' array where every "
            "item_ids value is copied exactly from the catalog and never duplicated within "
            "an outfit.\n"
            f"User request: {request.model_dump_json()}\n"
            f"Wardrobe catalog: {json.dumps(catalog, ensure_ascii=True)}\n"
            'JSON shape: {"suggestions": [{"title":"...","item_ids":["..."],"rationale":"...",'
            '"occasion_fit":"...","weather_fit":"...","confidence":0.0}]}'
        )
        result = await self._chat(
            model=self._text_model,
            system=OUTFIT_SUGGESTION_SYSTEM,
            prompt=prompt,
        )
        raw_suggestions = result.get("suggestions")
        if not isinstance(raw_suggestions, list):
            raise AIProviderError(
                "Ollama outfit result must be a JSON object with a 'suggestions' array."
            )
        try:
            return [OutfitSuggestion.model_validate(item) for item in raw_suggestions]
        except Exception as exc:
            raise AIProviderError(
                f"Ollama outfit result failed schema validation ({type(exc).__name__}: {exc})"
            ) from exc
