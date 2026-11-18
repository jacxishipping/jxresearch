"""Google Gemini provider for cloud reasoning, synthesis, structured outputs, and embeddings."""

from __future__ import annotations

import asyncio
import json
import time

from google import genai
from google.genai import types

from research_engine.core.exceptions import ProviderUnavailableError
from research_engine.intelligence.base import (
    EmbeddingProvider,
    EmbeddingResponse,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    ProviderHealth,
)


class GeminiProvider(LLMProvider, EmbeddingProvider):
    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-pro",
        embedding_model: str = "text-embedding-004",
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.embedding_model = embedding_model
        self._client = genai.Client(api_key=api_key) if api_key else None

    def is_configured(self) -> bool:
        return bool(self.api_key and not self.api_key.startswith("CHANGE_ME"))

    async def generate(self, request: LLMRequest) -> LLMResponse:
        if not self.is_configured() or self._client is None:
            raise ProviderUnavailableError("Gemini API key is not configured")

        start = time.perf_counter()
        config_kwargs: dict = {
            "temperature": request.temperature,
            "max_output_tokens": request.max_tokens,
        }
        if request.system_prompt:
            config_kwargs["system_instruction"] = request.system_prompt
        if request.json_schema is not None:
            config_kwargs["response_mime_type"] = "application/json"
            config_kwargs["response_schema"] = request.json_schema

        gen_config = types.GenerateContentConfig(**config_kwargs)

        def _call() -> object:
            return self._client.models.generate_content(  # type: ignore[union-attr]
                model=self.model,
                contents=request.prompt,
                config=gen_config,
            )

        response = await asyncio.to_thread(_call)
        latency_ms = int((time.perf_counter() - start) * 1000)

        text = getattr(response, "text", "") or ""
        usage = getattr(response, "usage_metadata", None)
        input_tokens = int(getattr(usage, "prompt_token_count", 0) or max(1, len(request.prompt) // 4))
        output_tokens = int(getattr(usage, "candidates_token_count", 0) or max(1, len(text) // 4))

        parsed_json = None
        if request.json_schema is not None and text:
            try:
                parsed_json = json.loads(text)
            except json.JSONDecodeError:
                parsed_json = None

        return LLMResponse(
            text=text,
            provider=self.name,
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
            parsed_json=parsed_json,
        )

    async def embed(self, texts: list[str], dimensions: int = 768) -> EmbeddingResponse:
        if not self.is_configured() or self._client is None:
            raise ProviderUnavailableError("Gemini API key is not configured for embeddings")
        if not texts:
            return EmbeddingResponse([], self.name, self.embedding_model, "1.0", dimensions, 0)

        def _call() -> object:
            return self._client.models.embed_content(  # type: ignore[union-attr]
                model=self.embedding_model,
                contents=texts,
                config=types.EmbedContentConfig(output_dimensionality=dimensions),
            )

        result = await asyncio.to_thread(_call)
        vectors: list[list[float]] = []
        for emb in getattr(result, "embeddings", []) or []:
            values = [float(v) for v in getattr(emb, "values", [])]
            if len(values) != dimensions:
                raise ValueError(f"Expected {dimensions} embedding dims, got {len(values)}")
            vectors.append(values)

        approx_tokens = sum(max(1, len(t) // 4) for t in texts)
        return EmbeddingResponse(
            vectors=vectors,
            provider=self.name,
            model=self.embedding_model,
            model_version="1.0",
            dimensions=dimensions,
            token_count=approx_tokens,
        )

    async def health_check(self) -> ProviderHealth:
        if not self.is_configured():
            return ProviderHealth(self.name, False, False, self.model, "GEMINI_API_KEY not configured")
        return ProviderHealth(self.name, True, True, self.model, "Configured")
