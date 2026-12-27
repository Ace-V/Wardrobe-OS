"""Ollama HTTP adapter for local vision and text models."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import httpx

from app.ai.errors import AIProviderError
from app.ai.prompts import CLOTHING_ANALYSIS_SCHEMA_HINT, CLOTHING_ANALYSIS_SYSTEM
from app.ai.schemas import ClothingAnalysis, EventAnalysis
from app.core.config import Settings


class OllamaProvider:
    def __init__(self, settings: Settings) -> None:
        self._base_url = settings.ollama_base_url.rstrip("/")
        self._vision_model = settings.ollama_vision_model
        self._text_model = settings.ollama_text_model
        self._timeout = settings.ai_request_timeout_seconds

    async def _chat(
        self,
        *,
        model: str,
        system: str,
        prompt: str,
        images: list[str] | None = None,
    ) -> dict:
        payload = {
            "model": model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt, **({"images": images} if images else {})},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(f"{self._base_url}/api/chat", json=payload)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise AIProviderError(f"Ollama request failed: {exc}") from exc

        content = body.get("message", {}).get("content")
        if not isinstance(content, str) or not content.strip():
            raise AIProviderError("Ollama returned no message content.")
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            raise AIProviderError("Ollama returned invalid JSON.") from exc
        if not isinstance(parsed, dict):
            raise AIProviderError("Ollama JSON result must be an object.")
        return parsed

    async def analyze_clothing_image(self, image_path: Path) -> ClothingAnalysis:
        try:
            image_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        except OSError as exc:
            raise AIProviderError(f"Could not read source image: {exc}") from exc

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
            return ClothingAnalysis.model_validate(result)
        except Exception as exc:
            raise AIProviderError(
                f"Ollama result failed clothing schema validation: {exc}"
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
            raise AIProviderError(f"Ollama result failed event schema validation: {exc}") from exc
