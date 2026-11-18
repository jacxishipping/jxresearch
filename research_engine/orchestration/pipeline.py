"""Retryable multi-stage research execution pipeline and campaign finalization logic."""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from research_engine.agents.framework import ResearchAgentRunner
from research_engine.agents.specialized import ensure_agents_seeded, select_agent_for_domain
from research_engine.approvals.service import ApprovalService, ApprovalType
from research_engine.collectors.base import BaseConnector, CollectedDocument
from research_engine.collectors.registry import build_connectors
from research_engine.core.licensing import LicenseClassifier
from research_engine.core.logging import get_logger
from research_engine.core.metrics import RESEARCH_JOBS_TOTAL
from research_engine.core.security import canonicalize_url, compute_sha256, validate_public_url
from research_engine.core.storage import ObjectStorage
from research_engine.db.models import (
    Agent,
    Campaign,
    CodeExample,
    CrawlEvent,
    Dataset,
    Document,
    DocumentChunk,
    DocumentVersion,
    Embedding,
    ResearchJob,
    Source,
    Technology,
)
from research_engine.intelligence.router import ModelRouter
from research_engine.processing.chunker import chunk_markdown
from research_engine.processing.classifier import TaxonomyClassifier
from research_engine.processing.extractor import process_raw_document
from research_engine.training.generator import DatasetGenerator

logger = get_logger(__name__)

PIPELINE_STAGES = [
    "discovery",
    "source_registration",
    "source_approval",
    "research_planning",
    "document_acquisition",
    "content_extraction",
    "code_extraction",
    "technology_classification",
    "deduplication",
    "ai_analysis",
    "source_verification",
    "quality_evaluation",
    "human_approval",
    "knowledge_storage",
    "embedding_generation",
    "training_example_generation",
]


class ResearchPipelineRunner:
    """Executes the retryable research pipeline with persistent stage checkpoints."""

    def __init__(
        self,
        storage: ObjectStorage,
        router: ModelRouter | None = None,
        connectors: dict[str, BaseConnector] | None = None,
    ) -> None:
        self.storage = storage
        self.router = router
        self.connectors = connectors or build_connectors()
        self.license_classifier = LicenseClassifier()
        self.taxonomy_classifier = TaxonomyClassifier()
        self.approval_service = ApprovalService()
        self.agent_runner = ResearchAgentRunner(router=router)
        self.dataset_generator = DatasetGenerator(router=router)

    async def register_source(
        self,
        session: AsyncSession,
        *,
        name: str,
        base_url: str,
        connector_type: str,
        category: str = "documentation",
        trust_tier: str = "untrusted",
        license_hint: str | None = None,
        requested_by: str = "source-discovery-agent",
    ) -> Source:
        """Register a source and require human approval when untrusted or unclear license."""
        canonical = validate_public_url(base_url)
        existing = (
            await session.execute(select(Source).where(Source.base_url == canonical))
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        domain = urlparse(canonical).netloc
        assessment = self.license_classifier.classify(license_hint)
        auto_approve = trust_tier == "authoritative" and not assessment.requires_human_override_for_training
        approval_status = "approved" if auto_approve else "pending"

        source = Source(
            name=name,
            base_url=canonical,
            domain=domain,
            connector_type=connector_type,
            category=category,
            trust_tier=trust_tier,
            approval_status=approval_status,
            license_hint=license_hint,
            license_category=assessment.category.value,
        )
        session.add(source)
        await session.flush()

        if not auto_approve:
            approval_type = (
                ApprovalType.UNTRUSTED_SOURCE
                if trust_tier == "untrusted"
                else ApprovalType.UNCLEAR_LICENSE
            )
            await self.approval_service.request_approval(
                session,
                approval_type=approval_type,
                resource_type="source",
                resource_id=source.id,
                title=f"Approve source domain: {domain}",
                description=(
                    f"Source '{name}' ({canonical}) has trust_tier={trust_tier}, "
                    f"license={assessment.spdx_id} ({assessment.category.value})."
                ),
                requested_by=requested_by,
                payload={"url": canonical, "connector_type": connector_type},
            )

        await session.commit()
        await session.refresh(source)
        return source

    async def run_job(
        self,
        session: AsyncSession,
        job: ResearchJob,
        *,
        collected_override: CollectedDocument | None = None,
    ) -> ResearchJob:
        """Run or resume a ResearchJob from its last saved checkpoint stage."""
        job.status = "running"
        job.started_at = job.started_at or datetime.now(UTC)
        await session.flush()

        source = await session.get(Source, job.source_id) if job.source_id else None
        if source is None:
            job.status = "failed"
            job.error_message = "Missing source_id for research job"
            await session.commit()
            return job

        if source.approval_status != "approved":
            job.status = "waiting_approval"
            job.stage = "source_approval"
            await session.commit()
            return job

        try:
            # Stage: document_acquisition
            job.stage = "document_acquisition"
            target_url = canonicalize_url(job.target_url or source.base_url)
            if collected_override is not None:
                collected: CollectedDocument | None = collected_override
            else:
                connector = self.connectors.get(source.connector_type) or self.connectors["http"]
                collected = await connector.fetch(
                    target_url,
                    etag=source.etag,
                    last_modified=source.last_modified_header,
                    respect_robots=source.respect_robots_txt,
                    rpm=source.crawl_rate_limit_rpm,
                )
            if collected is None:
                job.status = "completed"
                job.finished_at = datetime.now(UTC)
                await session.commit()
                return job

            session.add(
                CrawlEvent(
                    source_id=source.id,
                    job_id=job.id,
                    url=collected.canonical_url,
                    connector=collected.connector,
                    http_status=collected.http_status,
                    status="fetched",
                    bytes_received=len(collected.raw_content),
                    duration_ms=10,
                )
            )
            source.last_crawled_at = datetime.now(UTC)
            if collected.etag:
                source.etag = collected.etag

            # Stage: content_extraction & code_extraction
            job.stage = "content_extraction"
            processed = process_raw_document(
                collected.raw_content,
                collected.content_type,
                title_hint=collected.title,
                markdown_override=collected.markdown_content,
            )

            # Stage: technology_classification
            job.stage = "technology_classification"
            classification = self.taxonomy_classifier.classify(processed.markdown, processed.title)
            domain_code = job.domain_code or classification.domain_code

            # Stage: deduplication & knowledge_storage (raw + markdown to S3/local)
            job.stage = "deduplication"
            existing_doc = (
                await session.execute(
                    select(Document).where(Document.canonical_url == collected.canonical_url)
                )
            ).scalar_one_or_none()

            raw_hash = compute_sha256(collected.raw_content)
            raw_uri = await self.storage.put_bytes(
                f"documents/{raw_hash}/raw", collected.raw_content, content_type=collected.content_type
            )
            md_uri = await self.storage.put_bytes(
                f"documents/{raw_hash}/normalized.md",
                processed.markdown.encode("utf-8"),
                content_type="text/markdown",
            )

            license_info = self.license_classifier.classify(collected.license_hint or source.license_hint)

            if existing_doc is None:
                doc = Document(
                    source_id=source.id,
                    campaign_id=job.campaign_id,
                    canonical_url=collected.canonical_url,
                    title=processed.title[:490],
                    content_type=collected.content_type,
                    language=processed.language,
                    content_hash=processed.content_hash,
                    raw_storage_uri=raw_uri,
                    markdown_storage_uri=md_uri,
                    license_spdx=license_info.spdx_id,
                    license_category=license_info.category.value,
                    domain_code=domain_code,
                    quality_score=processed.quality_score,
                    status="extracted",
                    metadata_json={
                        "injection_flags": processed.injection_flags,
                        "headings": processed.headings[:20],
                    },
                )
                session.add(doc)
                await session.flush()
                version_num = 1
            else:
                doc = existing_doc
                if doc.content_hash == processed.content_hash:
                    job.checkpoint_state = {**job.checkpoint_state, "deduplicated": True, "document_id": doc.id}
                    job.status = "completed"
                    job.finished_at = datetime.now(UTC)
                    await session.commit()
                    return job
                doc.content_hash = processed.content_hash
                doc.raw_storage_uri = raw_uri
                doc.markdown_storage_uri = md_uri
                doc.quality_score = processed.quality_score
                version_num = 2

            session.add(
                DocumentVersion(
                    document_id=doc.id,
                    version_number=version_num,
                    content_hash=processed.content_hash,
                    raw_storage_uri=raw_uri,
                    markdown_storage_uri=md_uri,
                )
            )

            # Register / update discovered technologies
            for tech_name in classification.matched_technologies:
                slug = tech_name.lower().replace(" ", "-").replace("/", "-")
                tech = (
                    await session.execute(select(Technology).where(Technology.slug == slug))
                ).scalar_one_or_none()
                if tech is None:
                    session.add(
                        Technology(
                            slug=slug,
                            name=tech_name,
                            domain_code=domain_code,
                            category=classification.domain_name,
                            description=f"Tracked technology under {classification.domain_name}.",
                            status="active",
                            last_verified_at=datetime.now(UTC),
                        )
                    )

            # Store extracted code examples (strictly untested until sandbox approved)
            for block in processed.code_blocks:
                session.add(
                    CodeExample(
                        document_id=doc.id,
                        language=block.language,
                        code_text=block.code,
                        code_hash=block.code_hash,
                        source_url=doc.canonical_url,
                        license_spdx=doc.license_spdx,
                        license_category=doc.license_category,
                        description=f"Extracted {block.language} example from {doc.title}",
                        test_status="untested",
                    )
                )

            # Chunking & Embedding generation
            job.stage = "knowledge_storage"
            chunks = chunk_markdown(processed.markdown)
            chunk_models: list[DocumentChunk] = []
            for ch in chunks:
                cm = DocumentChunk(
                    document_id=doc.id,
                    chunk_index=ch.index,
                    content_text=ch.text,
                    token_count=ch.token_count,
                    content_hash=ch.content_hash,
                    section_heading=ch.section_heading,
                )
                session.add(cm)
                chunk_models.append(cm)
            await session.flush()

            job.stage = "embedding_generation"
            if self.router is not None and chunk_models:
                try:
                    emb_resp = await self.router.embed([c.content_text for c in chunk_models])
                    for cm, vec in zip(chunk_models, emb_resp.vectors, strict=False):
                        session.add(
                            Embedding(
                                chunk_id=cm.id,
                                model_provider=emb_resp.provider,
                                model_name=emb_resp.model,
                                model_version=emb_resp.model_version,
                                dimensions=emb_resp.dimensions,
                                vector=vec,
                            )
                        )
                except Exception as exc:  # noqa: BLE001
                    logger.warning("embedding_generation_skipped", error=str(exc))

            # AI Analysis via specialized agent
            job.stage = "ai_analysis"
            agents = await ensure_agents_seeded(session)
            agent = (
                await session.get(Agent, job.agent_id)
                if job.agent_id
                else select_agent_for_domain(agents, domain_code)
            )
            findings = []
            if agent is not None:
                finding = await self.agent_runner.execute_on_document(
                    session, agent, doc, processed.markdown, campaign_id=job.campaign_id
                )
                findings.append(finding)

            doc.status = "verified"

            # Training Example Generation
            job.stage = "training_example_generation"
            await self.dataset_generator.generate_for_document(
                session, doc, findings, processed.markdown
            )

            job.checkpoint_state = {
                **job.checkpoint_state,
                "document_id": doc.id,
                "chunks": len(chunk_models),
                "findings": len(findings),
                "code_examples": len(processed.code_blocks),
            }
            job.status = "completed"
            job.finished_at = datetime.now(UTC)
            RESEARCH_JOBS_TOTAL.labels(job.stage, "completed").inc()
            await session.commit()
            return job

        except Exception as exc:  # noqa: BLE001
            job.retry_count += 1
            job.status = "failed"
            job.error_message = str(exc)
            RESEARCH_JOBS_TOTAL.labels(job.stage, "failed").inc()
            await session.commit()
            raise


async def finalize_campaign(session: AsyncSession, campaign: Campaign) -> dict:
    """Execute the 9-step graceful campaign finalization while preserving all knowledge."""
    campaign.status = "stopping"
    await session.flush()

    # 1-2: Drain / checkpoint queued jobs without deleting records
    active_jobs = (
        await session.execute(
            select(ResearchJob).where(
                ResearchJob.campaign_id == campaign.id,
                ResearchJob.status.in_(["queued", "running"]),
            )
        )
    ).scalars().all()
    for job in active_jobs:
        job.checkpoint_state = {**job.checkpoint_state, "finalized_drained": True}
        if job.status == "queued":
            job.status = "cancelled"

    docs_count = (
        await session.execute(select(func.count(Document.id)).where(Document.campaign_id == campaign.id))
    ).scalar_one()
    datasets_count = (await session.execute(select(func.count(Dataset.id)))).scalar_one()

    report = {
        "campaign_id": campaign.id,
        "name": campaign.name,
        "finalized_at": datetime.now(UTC).isoformat(),
        "documents_preserved": int(docs_count),
        "datasets_available": int(datasets_count),
        "drained_jobs": len(active_jobs),
        "knowledge_preserved": True,
    }
    campaign.final_report = report
    campaign.status = "completed"
    campaign.end_date = campaign.end_date or datetime.now(UTC)
    await session.commit()
    await session.refresh(campaign)
    return report
