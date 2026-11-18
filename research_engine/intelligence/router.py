"""Provider-independent Hybrid AI Model Router with fallback, retries, cost tracking, and embeddings."""

from __future__ import annotations

import asyncio
from typing import Any

from research_engine.core.config import Settings, get_settings, load_yaml_config
from research_engine.core.exceptions import ProviderUnavailableError
from research_engine.core.logging import get_logger
from research_engine.core.metrics import (
    MODEL_COST_USD_TOTAL,
    MODEL_LATENCY_SECONDS,
    MODEL_TOKENS_TOTAL,
)
from research_engine.intelligence.base import (
    EmbeddingProvider,
    EmbeddingResponse,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    ProviderHealth,
)
from research_engine.intelligence.gemini_provider import GeminiProvider
from research_engine.intelligence.ollama_provider import OllamaProvider
from research_engine.intelligence.vllm_provider import VLLMProvider

logger = get_logger(__name__)


class ModelRouter:
    """Routes AI tasks between cloud (Gemini) and local (Ollama/vLLM) providers."""

    def __init__(
        self,
        providers: dict[str, LLMProvider] | None = None,
        embedding_providers: dict[str, EmbeddingProvider] | None = None,
        settings: Settings | None = None,
        max_concurrency: int = 8,
    ) -> None:
        self.settings = settings or get_settings()
        self.config = load_yaml_config("model_routing.yaml", self.settings.config_dir).get("routing", {})
        self.semaphore = asyncio.Semaphore(max_concurrency)

        if providers is not None:
            self.providers = providers
        else:
            gemini = GeminiProvider(
                api_key=self.settings.gemini_api_key,
                model=self.settings.gemini_model,
                embedding_model=self.settings.embedding_model,
            )
            ollama = OllamaProvider(
                base_url=self.settings.ollama_base_url,
                model=self.settings.ollama_model,
            )
            vllm = VLLMProvider(
                base_url=self.settings.vllm_base_url,
                model=self.settings.vllm_model,
            )
            self.providers = {"gemini": gemini, "ollama": ollama, "vllm": vllm}

        if embedding_providers is not None:
            self.embedding_providers = embedding_providers
        else:
            self.embedding_providers = {
                name: prov
                for name, prov in self.providers.items()
                if isinstance(prov, EmbeddingProvider)
            }

    def _route_for_task(self, task_type: str) -> tuple[str, str | None]:
        routes: dict[str, Any] = self.config.get("task_routes", {})
        route = routes.get(task_type, {})
        primary = route.get("primary", "gemini")
        fallback = route.get("fallback", "ollama")
        return primary, fallback

    def estimate_cost(self, provider: str, input_tokens: int, output_tokens: int) -> float:
        rates = self.config.get("cost_per_1k_tokens_usd", {}).get(provider, {})
        in_rate = float(rates.get("input", 0.0))
        out_rate = float(rates.get("output", 0.0))
        return round((input_tokens / 1000.0) * in_rate + (output_tokens / 1000.0) * out_rate, 6)

    async def complete(
        self,
        request: LLMRequest,
        preferred_provider: str | None = None,
    ) -> LLMResponse:
        primary, fallback = self._route_for_task(request.task_type)
        if preferred_provider:
            primary = preferred_provider

        candidates = [primary]
        if fallback and fallback != primary:
            candidates.append(fallback)

        max_retries = int(self.config.get("max_retries", 2))
        backoff = float(self.config.get("backoff_base_seconds", 0.5))
        last_error: Exception | None = None

        async with self.semaphore:
            for idx, provider_name in enumerate(candidates):
                provider = self.providers.get(provider_name)
                if provider is None or not provider.is_configured():
                    continue
                for attempt in range(max_retries):
                    try:
                        resp = await provider.generate(request)
                        resp.fallback_used = idx > 0
                        resp.estimated_cost_usd = self.estimate_cost(
                            resp.provider, resp.input_tokens, resp.output_tokens
                        )
                        MODEL_TOKENS_TOTAL.labels(resp.provider, resp.model, "input").inc(resp.input_tokens)
                        MODEL_TOKENS_TOTAL.labels(resp.provider, resp.model, "output").inc(resp.output_tokens)
                        MODEL_COST_USD_TOTAL.labels(resp.provider, resp.model).inc(resp.estimated_cost_usd)
                        MODEL_LATENCY_SECONDS.labels(resp.provider, request.task_type).observe(
                            resp.latency_ms / 1000.0
                        )
                        return resp
                    except Exception as exc:  # noqa: BLE001
                        last_error = exc
                        logger.warning(
                            "model_provider_attempt_failed",
                            provider=provider_name,
                            attempt=attempt + 1,
                            error=str(exc),
                        )
                        if attempt + 1 < max_retries:
                            await asyncio.sleep(backoff * (2**attempt))

        raise ProviderUnavailableError(
            f"All configured model providers failed for task '{request.task_type}': {last_error}"
        )

    async def embed(self, texts: list[str], dimensions: int | None = None) -> EmbeddingResponse:
        dims = dimensions or self.settings.embedding_dimensions
        primary = self.settings.embedding_provider
        fallback = "ollama" if primary != "ollama" else "gemini"
        last_error: Exception | None = None

        for provider_name in [primary, fallback]:
            provider = self.embedding_providers.get(provider_name)
            if provider is None or not provider.is_configured():
                continue
            try:
                return await provider.embed(texts, dimensions=dims)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                logger.warning("embedding_provider_failed", provider=provider_name, error=str(exc))

        raise ProviderUnavailableError(f"All embedding providers failed: {last_error}")

    async def health_report(self) -> list[ProviderHealth]:
        results: list[ProviderHealth] = []
        for provider in self.providers.values():
            results.append(await provider.health_check())
        return results
