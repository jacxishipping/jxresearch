"""Generates traceable Technical Knowledge Corpus & Instruction Dataset items."""

from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from research_engine.core.licensing import LicenseCategory
from research_engine.core.security import compute_sha256
from research_engine.db.models import Document, Finding, ModelRun, TrainingExample
from research_engine.intelligence.base import LLMRequest
from research_engine.intelligence.router import ModelRouter


@dataclass
class GeneratedPair:
    example_type: str
    prompt: str
    completion: str
    quality_score: float


UI_UX_SPECIALIZED_DOMAINS = {"A", "B", "C", "D", "E", "F"}


class DatasetGenerator:
    """Builds legally eligible, provenance-linked training examples for JXAI."""

    def __init__(self, router: ModelRouter | None = None) -> None:
        self.router = router

    async def generate_for_document(
        self,
        session: AsyncSession,
        document: Document,
        findings: list[Finding],
        markdown_text: str,
    ) -> list[TrainingExample]:
        # Only training_eligible content may be marked approved_for_export without override
        is_eligible = document.license_category == LicenseCategory.TRAINING_ELIGIBLE.value
        created: list[TrainingExample] = []

        # 1. Technical Knowledge Corpus item (grounded strictly in collected markdown)
        if len(markdown_text.strip()) >= 80:
            corpus_prompt = f"Explain the technical concepts and architecture documented in '{document.title}'."
            corpus_completion = markdown_text.strip()[:4000]
            corpus_hash = compute_sha256(f"{document.id}|knowledge_corpus|{corpus_prompt}")

            existing = (
                await session.execute(
                    select(TrainingExample).where(TrainingExample.content_hash == corpus_hash)
                )
            ).scalar_one_or_none()
            if existing is None:
                ex = TrainingExample(
                    document_id=document.id,
                    finding_id=findings[0].id if findings else None,
                    example_type="knowledge_corpus",
                    domain_code=document.domain_code or "N",
                    prompt=corpus_prompt,
                    completion=corpus_completion,
                    source_url=document.canonical_url,
                    license_category=document.license_category,
                    generation_trace={
                        "method": "grounded_extraction",
                        "document_hash": document.content_hash,
                        "license_spdx": document.license_spdx,
                    },
                    quality_score=document.quality_score,
                    approved_for_export=is_eligible and document.quality_score >= 0.4,
                    content_hash=corpus_hash,
                )
                session.add(ex)
                created.append(ex)

        # 2. Instruction examples derived from verified findings (and AI synthesis when configured)
        for finding in findings:
            ex_type = "ui_ux_task" if finding.domain_code in UI_UX_SPECIALIZED_DOMAINS else "instruction_qa"
            prompt = f"Based on verified documentation for {finding.title}, explain the key engineering pattern and provide evidence."
            completion = (
                f"{finding.summary}\n\n"
                f"Evidence Excerpt:\n> {finding.evidence_excerpt}\n\n"
                f"Reference: {finding.source_url}"
            )
            trace = {
                "method": "finding_synthesis",
                "finding_id": finding.id,
                "agent_id": finding.agent_id,
                "document_hash": document.content_hash,
            }

            if self.router is not None:
                try:
                    llm_resp = await self.router.complete(
                        LLMRequest(
                            task_type="research_synthesis",
                            system_prompt=(
                                "Create a high-precision technical instruction Q&A pair strictly grounded in "
                                "the provided evidence. Never fabricate APIs or facts not present in the source."
                            ),
                            prompt=(
                                f"Domain: {finding.domain_code}\nTitle: {finding.title}\n"
                                f"Evidence:\n{finding.evidence_excerpt[:2500]}\n"
                                "Return JSON with keys: prompt, completion."
                            ),
                            json_schema={
                                "type": "object",
                                "properties": {
                                    "prompt": {"type": "string"},
                                    "completion": {"type": "string"},
                                },
                                "required": ["prompt", "completion"],
                            },
                        )
                    )
                    if llm_resp.parsed_json:
                        prompt = llm_resp.parsed_json["prompt"]
                        completion = llm_resp.parsed_json["completion"]
                        trace["model_provider"] = llm_resp.provider
                        trace["model_name"] = llm_resp.model
                        session.add(
                            ModelRun(
                                agent_id=finding.agent_id,
                                campaign_id=finding.campaign_id,
                                provider=llm_resp.provider,
                                model_name=llm_resp.model,
                                task_type="research_synthesis",
                                input_tokens=llm_resp.input_tokens,
                                output_tokens=llm_resp.output_tokens,
                                estimated_cost_usd=llm_resp.estimated_cost_usd,
                                latency_ms=llm_resp.latency_ms,
                                status="success",
                                fallback_used=llm_resp.fallback_used,
                            )
                        )
                except Exception:  # noqa: BLE001
                    pass

            digest = compute_sha256(f"{document.id}|{finding.id}|{prompt}")
            existing_ex = (
                await session.execute(
                    select(TrainingExample).where(TrainingExample.content_hash == digest)
                )
            ).scalar_one_or_none()
            if existing_ex is None:
                item = TrainingExample(
                    document_id=document.id,
                    finding_id=finding.id,
                    example_type=ex_type,
                    domain_code=finding.domain_code,
                    prompt=prompt,
                    completion=completion,
                    source_url=document.canonical_url,
                    license_category=document.license_category,
                    generation_trace=trace,
                    quality_score=max(document.quality_score, finding.confidence_score),
                    approved_for_export=is_eligible and finding.confidence_score >= 0.5,
                    content_hash=digest,
                )
                session.add(item)
                created.append(item)

        await session.flush()
        return created


def format_jsonl_record(example: TrainingExample, split: str) -> str:
    return json.dumps(
        {
            "id": example.id,
            "split": split,
            "example_type": example.example_type,
            "domain_code": example.domain_code,
            "prompt": example.prompt,
            "completion": example.completion,
            "source_url": example.source_url,
            "license_category": example.license_category,
            "quality_score": example.quality_score,
            "generation_trace": example.generation_trace,
        },
        ensure_ascii=False,
    )
