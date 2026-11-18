"""Technology taxonomy classification (Domains A-P) and dynamic technology discovery."""

from __future__ import annotations

import re
from dataclasses import dataclass

from research_engine.core.config import load_yaml_config


@dataclass
class ClassificationResult:
    domain_code: str
    domain_name: str
    matched_technologies: list[str]
    emerging_candidates: list[str]
    confidence: float


DOMAIN_KEYWORDS: dict[str, list[str]] = {
    "A": ["ui/ux", "user experience", "wireframe", "typography", "color theory", "usability", "figma", "information architecture", "dashboard design"],
    "B": ["design system", "design token", "material design", "fluent", "carbon", "polaris", "radix", "shadcn", "chakra", "mantine", "ant design", "tailwind"],
    "C": ["react", "next.js", "nextjs", "angular", "vue", "nuxt", "svelte", "solidjs", "qwik", "astro", "remix", "hydration", "ssr", "webassembly"],
    "D": ["css grid", "flexbox", "container queries", "postcss", "lightning css", "sass", "unocss", "vanilla extract", "panda css", "styled-components"],
    "E": ["three.js", "webgl", "webgpu", "glsl", "babylon", "pixijs", "d3.js", "recharts", "echarts", "framer motion", "gsap", "lottie", "rive", "shader"],
    "F": ["wcag", "wai-aria", "w3c", "whatwg", "accessibility", "screen reader", "semantic html", "rtl", "i18n"],
    "G": ["fastapi", "django", "flask", "litestar", "express", "fastify", "nestjs", "hono", "spring boot", "actix", "axum", "graphql", "grpc", "oauth", "microservice"],
    "H": ["python", "typescript", "javascript", "rust", "golang", "kotlin", "zig", "elixir", "compiler", "concurrency", "algorithm"],
    "I": ["postgresql", "pgvector", "redis", "sqlite", "duckdb", "clickhouse", "mongodb", "cockroachdb", "qdrant", "neo4j", "kafka", "spark", "flink", "dbt"],
    "J": ["docker", "kubernetes", "helm", "terraform", "opentofu", "github actions", "argo cd", "prometheus", "grafana", "opentelemetry", "temporal", "nginx"],
    "K": ["aws", "ecs fargate", "rds", "s3", "secrets manager", "google cloud", "azure", "cloudflare", "vercel", "serverless", "cdn"],
    "L": ["transformer", "llm", "fine-tuning", "rag", "embedding", "quantization", "lora", "qlora", "vllm", "ollama", "sglang", "llama.cpp", "langgraph", "mcp", "cuda", "pytorch"],
    "M": ["owasp", "zero trust", "ssrf", "vulnerability", "supply chain security", "encryption", "sbom", "threat model"],
    "N": ["clean architecture", "hexagonal", "domain-driven design", "cqrs", "event sourcing", "solid", "refactoring", "modular monolith"],
    "O": ["react native", "expo", "flutter", "swiftui", "jetpack compose", "tauri", "electron", "winui", "maui"],
    "P": ["playwright", "cypress", "vitest", "jest", "pytest", "k6", "lighthouse", "storybook", "visual regression"],
}


class TaxonomyClassifier:
    """Classifies documents into Domains A-P and detects emerging technologies."""

    def __init__(self) -> None:
        cfg = load_yaml_config("taxonomy.yaml")
        self.domains = cfg.get("domains", [])
        self.domain_map = {d["code"]: d for d in self.domains}

    def classify(self, text: str, title: str = "") -> ClassificationResult:
        haystack = f"{title}\n{text}".lower()
        scores: dict[str, int] = {}
        matched_techs: list[str] = []

        for domain in self.domains:
            code = domain["code"]
            score = 0
            for kw in DOMAIN_KEYWORDS.get(code, []):
                if kw in haystack:
                    score += 2
            for tech in domain.get("seed_technologies", []):
                if tech.lower() in haystack:
                    score += 3
                    if tech not in matched_techs:
                        matched_techs.append(tech)
            scores[code] = score

        best_code = max(scores, key=lambda c: scores[c]) if scores else "H"
        best_score = scores.get(best_code, 0)
        if best_score == 0:
            best_code = "N"

        domain_name = self.domain_map.get(best_code, {}).get("name", "Software Architecture")
        confidence = round(min(0.99, 0.4 + best_score * 0.06), 2)

        # Heuristic discovery of new vX.Y frameworks or Capitalized SDKs not yet in seed list
        known_lower = {t.lower() for t in matched_techs}
        candidates: list[str] = []
        for match in re.finditer(r"\b([A-Z][a-zA-Z0-9]+(?:JS|UI|CSS|DB|AI)?)\s+v?\d+\.\d+", f"{title} {text[:2000]}"):
            cand = match.group(1)
            if cand.lower() not in known_lower and cand not in candidates and len(cand) >= 3:
                candidates.append(cand)

        return ClassificationResult(
            domain_code=best_code,
            domain_name=domain_name,
            matched_technologies=matched_techs,
            emerging_candidates=candidates[:10],
            confidence=confidence,
        )
