"""Ollama local inference provider for classification, metadata extraction, and embeddings."""

from __future__ import annotations

import json
import time

import httpx

from research_engine.core.exceptions import ProviderUnavailableError
from research_engine.intelligence.base import (
    EmbeddingProvider,
    EmbeddingResponse,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    ProviderHealth,
)


class OllamaProvider(LLMProvider, EmbeddingProvider):
    name = "ollama"

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "qwen2.5:14b",
        embedding_model: str = "nomic-embed-text",
        timeout_seconds: float = 60.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.embedding_model = embedding_model
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.base_url)

    async def generate(self, request: LLMRequest) -> LLMResponse:
        if not self.is_configured():
            raise ProviderUnavailableError("OLLAMA_BASE_URL is not configured")

        messages = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})

        payload: dict = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_tokens,
            },
        }
        if request.json_schema is not None:
            payload["format"] = "json"

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.post(f"{self.base_url}/api/chat", json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise ProviderUnavailableError(f"Ollama request failed: {exc}") from exc

        latency_ms = int((time.perf_counter() - start) * 1000)
        text = data.get("message", {}).get("content", "")
        input_tokens = int(data.get("prompt_eval_count") or max(1, len(request.prompt) // 4))
        output_tokens = int(data.get("eval_count") or max(1, len(text) // 4))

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
        if not self.is_configured():
            raise ProviderUnavailableError("OLLAMA_BASE_URL is not configured")
        if not texts:
            return EmbeddingResponse([], self.name, self.embedding_model, "1.0", dimensions, 0)

        vectors: list[list[float]] = []
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                for text in texts:
                    resp = await client.post(
                        f"{self.base_url}/api/embeddings",
                        json={"model": self.embedding_model, "prompt": text},
                    )
                    resp.raise_for_status()
                    vec = [float(x) for x in resp.json().get("embedding", [])]
                    if len(vec) != dimensions:
                        raise ValueError(f"Expected {dimensions} dims from Ollama, got {len(vec)}")
                    vectors.append(vec)
        except httpx.HTTPError as exc:
            raise ProviderUnavailableError(f"Ollama embeddings failed: {exc}") from exc

        return EmbeddingResponse(
            vectors=vectors,
            provider=self.name,
            model=self.embedding_model,
            model_version="1.0",
            dimensions=dimensions,
            token_count=sum(max(1, len(t) // 4) for t in texts),
        )

    async def health_check(self) -> ProviderHealth:
        if not self.is_configured():
            return ProviderHealth(self.name, False, False, self.model, "Not configured")
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                healthy = resp.status_code == 200
                return ProviderHealth(self.name, True, healthy, self.model, f"HTTP {resp.status_code}")
        except httpx.HTTPError as exc:
            return ProviderHealth(self.name, True, False, self.model, str(exc))
