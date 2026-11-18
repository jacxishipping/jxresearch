"""OpenAI-compatible vLLM high-throughput inference provider."""

from __future__ import annotations

import json
import time

import httpx

from research_engine.core.exceptions import ProviderUnavailableError
from research_engine.intelligence.base import LLMProvider, LLMRequest, LLMResponse, ProviderHealth


class VLLMProvider(LLMProvider):
    name = "vllm"

    def __init__(self, base_url: str = "", model: str = "", timeout_seconds: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.base_url and self.model)

    async def generate(self, request: LLMRequest) -> LLMResponse:
        if not self.is_configured():
            raise ProviderUnavailableError("VLLM_BASE_URL / VLLM_MODEL not configured")

        messages = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})

        payload: dict = {
            "model": self.model,
            "messages": messages,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
        }
        if request.json_schema is not None:
            payload["response_format"] = {"type": "json_object"}

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.post(f"{self.base_url}/v1/chat/completions", json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise ProviderUnavailableError(f"vLLM request failed: {exc}") from exc

        latency_ms = int((time.perf_counter() - start) * 1000)
        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        input_tokens = int(usage.get("prompt_tokens") or max(1, len(request.prompt) // 4))
        output_tokens = int(usage.get("completion_tokens") or max(1, len(text) // 4))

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

    async def health_check(self) -> ProviderHealth:
        if not self.is_configured():
            return ProviderHealth(self.name, False, False, self.model, "Not configured")
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.base_url}/v1/models")
                return ProviderHealth(self.name, True, resp.status_code == 200, self.model, f"HTTP {resp.status_code}")
        except httpx.HTTPError as exc:
            return ProviderHealth(self.name, True, False, self.model, str(exc))
