"""Provider-independent interfaces and schemas for LLMs and embeddings."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class LLMRequest:
    prompt: str
    system_prompt: str = ""
    task_type: str = "complex_analysis"
    max_tokens: int = 2048
    temperature: float = 0.2
    json_schema: dict[str, Any] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    estimated_cost_usd: float = 0.0
    parsed_json: dict[str, Any] | None = None
    fallback_used: bool = False


@dataclass
class EmbeddingResponse:
    vectors: list[list[float]]
    provider: str
    model: str
    model_version: str
    dimensions: int
    token_count: int


@dataclass
class ProviderHealth:
    provider: str
    configured: bool
    healthy: bool
    model: str
    detail: str = ""


class LLMProvider(ABC):
    name: str

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if required credentials or endpoint URL are configured."""

    @abstractmethod
    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate text or structured JSON response."""

    @abstractmethod
    async def health_check(self) -> ProviderHealth:
        """Verify provider reachability without modifying state."""


class EmbeddingProvider(ABC):
    name: str

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if embedding provider is configured."""

    @abstractmethod
    async def embed(self, texts: list[str], dimensions: int = 768) -> EmbeddingResponse:
        """Compute embedding vectors for a batch of texts."""
