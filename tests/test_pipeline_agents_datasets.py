"""End-to-end tests for agents, pipeline stages, approvals, dataset export, and campaign lifecycle."""

import json
from typing import Any

import pytest
from sqlalchemy import func, select

from research_engine.agents.specialized import ensure_agents_seeded
from research_engine.approvals.service import ApprovalDecision, ApprovalService, ApprovalType
from research_engine.collectors.base import CollectedDocument
from research_engine.core.exceptions import ApprovalRequiredError
from research_engine.core.licensing import LicenseCategory
from research_engine.core.storage import LocalObjectStorage
from research_engine.db.models import Approval, Campaign, Document, ModelRun, ResearchJob, TrainingExample
from research_engine.intelligence.base import (
    EmbeddingProvider,
    EmbeddingResponse,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    ProviderHealth,
)
from research_engine.intelligence.router import ModelRouter
from research_engine.orchestration.orchestrator import WorkflowOrchestrator
from research_engine.orchestration.pipeline import ResearchPipelineRunner
from research_engine.training.exporter import DatasetService


class MockLLMAndEmbedder(LLMProvider, EmbeddingProvider):
    name = "gemini"

    def is_configured(self) -> bool:
        return True

    async def generate(self, request: LLMRequest) -> LLMResponse:
        payload: dict[str, Any]
        if "prompt" in (request.json_schema or {}).get("properties", {}):
            payload = {"prompt": "How do Tailwind design tokens improve UI consistency?", "completion": "Use Tailwind theme variables mapped to design tokens."}
        else:
            payload = {
                "title": "Design Tokens & Tailwind Architecture",
                "summary": "Tailwind CSS maps design tokens to CSS variables for consistent UI.",
                "evidence_excerpt": "Utility classes map directly to theme tokens.",
                "technologies_detected": ["Tailwind CSS", "Design Tokens"],
                "confidence_score": 0.91,
            }
        return LLMResponse(
            text=json.dumps(payload),
            provider="gemini",
            model="gemini-2.5-pro",
            input_tokens=120,
            output_tokens=60,
            latency_ms=15,
            parsed_json=payload,
        )

    async def embed(self, texts: list[str], dimensions: int = 768) -> EmbeddingResponse:
        return EmbeddingResponse([[0.05] * dimensions for _ in texts], "gemini", "text-embedding-004", "1.0", dimensions, len(texts) * 8)

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth("gemini", True, True, "gemini-2.5-pro")


async def test_full_pipeline_approval_gate_and_dataset_export(db_manager, storage: LocalObjectStorage, test_settings) -> None:
    mock_ai = MockLLMAndEmbedder()
    router = ModelRouter(providers={"gemini": mock_ai}, embedding_providers={"gemini": mock_ai}, settings=test_settings)
    router.settings.embedding_provider = "gemini"
    pipeline = ResearchPipelineRunner(storage=storage, router=router)
    approval_svc = ApprovalService()

    async with db_manager.session_factory() as session:
        agents = await ensure_agents_seeded(session)
        assert len(agents) == 20

        # 1. Register an untrusted source -> must stay pending approval
        src = await pipeline.register_source(
            session,
            name="Community Design Blog",
            base_url="https://design-tokens.example.org/guide",
            connector_type="http",
            trust_tier="untrusted",
            license_hint="MIT",
        )
        assert src.approval_status == "pending"

        # 2. Job created on unapproved source pauses at source_approval
        job = ResearchJob(source_id=src.id, stage="discovery", status="queued", target_url=src.base_url)
        session.add(job)
        await session.commit()

        waiting = await pipeline.run_job(session, job)
        assert waiting.status == "waiting_approval"

        # 3. Approve source in Approval Center
        approval = (await session.execute(select(Approval).where(Approval.resource_id == src.id))).scalar_one()
        await approval_svc.apply_decision(
            session, approval_id=approval.id, decision=ApprovalDecision.APPROVE, actor="reviewer-1", actor_role="reviewer"
        )

        # 4. Run full pipeline with collected MIT document
        sample_md = "# Design Tokens with Tailwind CSS\n\nUtility classes map directly to theme tokens.\n\n```css\n:root { --color-primary: #2563eb; }\n```"
        collected = CollectedDocument(
            url=src.base_url,
            canonical_url=src.base_url,
            title="Design Tokens with Tailwind CSS",
            raw_content=sample_md.encode("utf-8"),
            markdown_content=sample_md,
            content_type="text/markdown",
            connector="http",
            license_hint="MIT",
        )
        job.status = "queued"
        completed = await pipeline.run_job(session, job, collected_override=collected)
        assert completed.status == "completed"

        # 5. Add a GPL-3.0 training example and confirm dataset builder excludes it
        doc = (await session.execute(select(Document))).scalar_one()
        session.add(
            TrainingExample(
                document_id=doc.id,
                example_type="instruction_qa",
                domain_code="B",
                prompt="GPL prompt",
                completion="GPL completion",
                source_url=doc.canonical_url,
                license_category=LicenseCategory.RETRIEVAL_ONLY.value,
                quality_score=0.95,
                approved_for_export=False,
                content_hash="gpl-hash-1",
            )
        )
        await session.commit()

        ds_svc = DatasetService(storage=storage)
        ds = await ds_svc.create_dataset(session, name="jx-ui-instruct", version="1.0.0", dataset_kind="instruction_dataset")
        assert ds.item_count >= 1

        eval_res = await ds_svc.validate_dataset(session, ds.id)
        assert eval_res.passed is True
        assert eval_res.metrics_json["ineligible_license_items"] == 0

        # 6. Publish blocked until human approval granted
        with pytest.raises(ApprovalRequiredError):
            await ds_svc.export_and_publish(session, dataset_id=ds.id, actor="operator-1", require_human_approval=True)

        pub_req = await approval_svc.request_approval(
            session,
            approval_type=ApprovalType.DATASET_PUBLISH,
            resource_type="dataset",
            resource_id=ds.id,
            title="Publish UI Dataset",
            description="Ready for JXAI training",
            requested_by="operator-1",
        )
        await approval_svc.apply_decision(
            session, approval_id=pub_req.id, decision=ApprovalDecision.APPROVE, actor="admin-1", actor_role="admin"
        )

        published = await ds_svc.export_and_publish(session, dataset_id=ds.id, actor="admin-1", require_human_approval=True)
        assert published.status == "published"
        assert published.export_uri_jsonl is not None
        assert published.export_uri_parquet is not None
        assert published.checksum_sha256 is not None

        # 7. Campaign lifecycle preserves knowledge on stop
        camp = Campaign(name="30-Day Test Campaign", duration_days=30, research_domains=["A", "B", "C"])
        session.add(camp)
        await session.commit()

        orch = WorkflowOrchestrator(test_settings)
        await orch.start_campaign(session, camp)
        assert camp.status == "running"
        await orch.pause_campaign(session, camp)
        assert camp.status == "paused"
        await orch.resume_campaign(session, camp)
        assert camp.status == "running"
        await orch.stop_campaign(session, camp)
        assert camp.status == "completed"
        assert camp.final_report is not None
        assert camp.final_report["knowledge_preserved"] is True

        doc_count = (await session.execute(select(func.count(Document.id)))).scalar_one()
        assert doc_count == 1

        model_run_count = (await session.execute(select(func.count(ModelRun.id)))).scalar_one()
        assert model_run_count >= 1
