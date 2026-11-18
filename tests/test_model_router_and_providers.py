"""Tests for Hybrid AI Model Router, Gemini/Ollama providers, fallback, and embeddings."""


from research_engine.core.exceptions import ProviderUnavailableError
from research_engine.intelligence.base import (
    EmbeddingProvider,
    EmbeddingResponse,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    ProviderHealth,
)
from research_engine.intelligence.router import ModelRouter


class FakeProvider(LLMProvider, EmbeddingProvider):
    def __init__(self, name: str, should_fail: bool = False, dims: int = 768) -> None:
        self.name = name
        self.should_fail = should_fail
        self.dims = dims
        self.calls = 0

    def is_configured(self) -> bool:
        return True

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        if self.should_fail:
            raise ProviderUnavailableError(f"{self.name} down")
        return LLMResponse(
            text=f"response from {self.name}",
            provider=self.name,
            model=f"{self.name}-model",
            input_tokens=100,
            output_tokens=50,
            latency_ms=12,
        )

    async def embed(self, texts: list[str], dimensions: int = 768) -> EmbeddingResponse:
        if self.should_fail:
            raise ProviderUnavailableError(f"{self.name} embed down")
        return EmbeddingResponse(
            vectors=[[0.1] * self.dims for _ in texts],
            provider=self.name,
            model=f"{self.name}-emb",
            model_version="1.0",
            dimensions=self.dims,
            token_count=len(texts) * 10,
        )

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(self.name, True, not self.should_fail, f"{self.name}-model")


async def test_router_selects_primary_and_falls_back() -> None:
    gemini = FakeProvider("gemini", should_fail=True)
    ollama = FakeProvider("ollama", should_fail=False)
    router = ModelRouter(
        providers={"gemini": gemini, "ollama": ollama},
        embedding_providers={"gemini": gemini, "ollama": ollama},
    )

    resp = await router.complete(LLMRequest(prompt="Analyze React SSR", task_type="complex_analysis"))
    assert resp.provider == "ollama"
    assert resp.fallback_used is True
    assert gemini.calls >= 1
    assert ollama.calls == 1


async def test_router_routes_classification_to_local_ollama_first() -> None:
    gemini = FakeProvider("gemini", should_fail=False)
    ollama = FakeProvider("ollama", should_fail=False)
    router = ModelRouter(providers={"gemini": gemini, "ollama": ollama})

    resp = await router.complete(LLMRequest(prompt="Classify doc", task_type="classification"))
    assert resp.provider == "ollama"
    assert resp.fallback_used is False
    assert gemini.calls == 0


async def test_router_embeddings_fallback() -> None:
    gemini = FakeProvider("gemini", should_fail=True)
    ollama = FakeProvider("ollama", should_fail=False)
    router = ModelRouter(
        providers={"gemini": gemini, "ollama": ollama},
        embedding_providers={"gemini": gemini, "ollama": ollama},
    )

    emb = await router.embed(["hello world", "design tokens"])
    assert emb.provider == "ollama"
    assert len(emb.vectors) == 2
    assert len(emb.vectors[0]) == 768
