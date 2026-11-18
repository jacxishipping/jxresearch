"""SQLAlchemy 2 ORM models covering all 22 core JX Research Engine tables plus service API keys."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from research_engine.db.base import (
    Base,
    PortableJSON,
    PortableVector,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    utcnow,
)


class Campaign(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "campaigns"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="draft", nullable=False, index=True
    )  # draft, running, paused, stopping, completed, cancelled, failed
    start_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    research_domains: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    enabled_agents: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    source_policy: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)
    daily_crawl_budget: Mapped[int] = mapped_column(Integer, default=1500, nullable=False)
    model_budget_usd: Mapped[float] = mapped_column(Float, default=500.0, nullable=False)
    token_limit: Mapped[int] = mapped_column(Integer, default=50_000_000, nullable=False)
    concurrency_limit: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    approval_rules: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)
    dataset_settings: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)
    temporal_workflow_id: Mapped[str | None] = mapped_column(String(255))
    final_report: Mapped[dict[str, Any] | None] = mapped_column(PortableJSON)

    jobs: Mapped[list[ResearchJob]] = relationship(back_populates="campaign")


class Agent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "agents"

    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(64), nullable=False)  # domain_research | supporting
    domain_code: Mapped[str | None] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(
        String(32), default="idle", nullable=False
    )  # idle, active, paused, error
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    specialized_taxonomy: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    approved_tools: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    source_restrictions: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)
    model_provider: Mapped[str] = mapped_column(String(32), default="gemini", nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), default="gemini-2.5-pro", nullable=False)
    token_budget: Mapped[int] = mapped_column(Integer, default=1_000_000, nullable=False)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    task_budget: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    tasks_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tasks_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    current_assignment: Mapped[str | None] = mapped_column(Text)
    execution_state: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)
    output_schema_name: Mapped[str] = mapped_column(String(100), default="ResearchFindingSchema", nullable=False)


class Source(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "sources"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    base_url: Mapped[str] = mapped_column(String(1024), unique=True, nullable=False)
    domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    connector_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # firecrawl, github, playwright, rss, arxiv, http
    category: Mapped[str] = mapped_column(String(64), default="documentation", nullable=False)
    trust_tier: Mapped[str] = mapped_column(
        String(32), default="untrusted", nullable=False
    )  # authoritative, verified, untrusted
    approval_status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False, index=True
    )  # pending, approved, rejected, quarantined
    license_hint: Mapped[str | None] = mapped_column(String(64))
    license_category: Mapped[str] = mapped_column(
        String(32), default="unknown_license", nullable=False
    )
    crawl_rate_limit_rpm: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    respect_robots_txt: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_crawled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    etag: Mapped[str | None] = mapped_column(String(255))
    last_modified_header: Mapped[str | None] = mapped_column(String(255))
    metadata_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)

    versions: Mapped[list[SourceVersion]] = relationship(back_populates="source")


class SourceVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "source_versions"

    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, index=True)
    version_tag: Mapped[str] = mapped_column(String(100), nullable=False)
    sitemap_url: Mapped[str | None] = mapped_column(String(1024))
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    discovered_urls_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    source: Mapped[Source] = relationship(back_populates="versions")


class ResearchJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "research_jobs"

    campaign_id: Mapped[str | None] = mapped_column(ForeignKey("campaigns.id", ondelete="SET NULL"), index=True)
    agent_id: Mapped[str | None] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), index=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id", ondelete="SET NULL"), index=True)
    stage: Mapped[str] = mapped_column(String(64), default="discovery", nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32), default="queued", nullable=False, index=True
    )  # queued, running, waiting_approval, completed, failed, cancelled
    target_url: Mapped[str | None] = mapped_column(String(1024))
    domain_code: Mapped[str | None] = mapped_column(String(16))
    temporal_run_id: Mapped[str | None] = mapped_column(String(255))
    checkpoint_state: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    campaign: Mapped[Campaign | None] = relationship(back_populates="jobs")


class Approval(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "approvals"

    approval_type: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )  # new_domain, untrusted_source, unclear_license, high_cost_task, code_execution, dataset_publish, agent_permission, destructive_op
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    requested_by: Mapped[str] = mapped_column(String(150), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False, index=True
    )  # pending, approved, rejected, changes_requested, quarantined
    decision_by: Mapped[str | None] = mapped_column(String(150))
    decision_reason: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    payload: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)


class Document(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "documents"

    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id", ondelete="SET NULL"), index=True)
    campaign_id: Mapped[str | None] = mapped_column(ForeignKey("campaigns.id", ondelete="SET NULL"), index=True)
    canonical_url: Mapped[str] = mapped_column(String(1024), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), default="text/html", nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    raw_storage_uri: Mapped[str] = mapped_column(String(1024), nullable=False)
    markdown_storage_uri: Mapped[str | None] = mapped_column(String(1024))
    license_spdx: Mapped[str | None] = mapped_column(String(64))
    license_category: Mapped[str] = mapped_column(
        String(32), default="unknown_license", nullable=False, index=True
    )
    domain_code: Mapped[str | None] = mapped_column(String(16), index=True)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="collected", nullable=False
    )  # discovered, collected, extracted, analyzed, verified, quarantined
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)


class DocumentVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "document_versions"

    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_storage_uri: Mapped[str] = mapped_column(String(1024), nullable=False)
    markdown_storage_uri: Mapped[str | None] = mapped_column(String(1024))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DocumentChunk(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "document_chunks"

    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    section_heading: Mapped[str | None] = mapped_column(String(300))
    metadata_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)

    __table_args__ = (UniqueConstraint("document_id", "chunk_index", name="uq_document_chunk_idx"),)


class Technology(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "technologies"

    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    domain_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    official_website: Mapped[str | None] = mapped_column(String(1024))
    docs_url: Mapped[str | None] = mapped_column(String(1024))
    github_repo: Mapped[str | None] = mapped_column(String(255))
    license_spdx: Mapped[str | None] = mapped_column(String(64))
    current_version: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(
        String(32), default="active", nullable=False
    )  # emerging, active, mature, deprecated, archived
    first_discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    adoption_signals: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)


class TechnologyRelationship(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "technology_relationships"

    source_tech_id: Mapped[str] = mapped_column(
        ForeignKey("technologies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_tech_id: Mapped[str] = mapped_column(
        ForeignKey("technologies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # replaces, integrates_with, depends_on, built_on, competes_with
    confidence: Mapped[float] = mapped_column(Float, default=0.8, nullable=False)
    evidence_document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id", ondelete="SET NULL"))


class Finding(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "findings"

    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id: Mapped[str | None] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), index=True)
    campaign_id: Mapped[str | None] = mapped_column(ForeignKey("campaigns.id", ondelete="SET NULL"), index=True)
    technology_id: Mapped[str | None] = mapped_column(ForeignKey("technologies.id", ondelete="SET NULL"), index=True)
    domain_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="unverified", nullable=False
    )  # unverified, verified, disputed
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    structured_payload: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)


class CodeExample(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "code_examples"

    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    technology_id: Mapped[str | None] = mapped_column(ForeignKey("technologies.id", ondelete="SET NULL"), index=True)
    language: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    code_text: Mapped[str] = mapped_column(Text, nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    repository: Mapped[str | None] = mapped_column(String(255))
    file_path: Mapped[str | None] = mapped_column(String(512))
    framework_version: Mapped[str | None] = mapped_column(String(64))
    license_spdx: Mapped[str | None] = mapped_column(String(64))
    license_category: Mapped[str] = mapped_column(String(32), default="unknown_license", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    dependencies: Mapped[list[str]] = mapped_column(PortableJSON, default=list, nullable=False)
    test_status: Mapped[str] = mapped_column(
        String(32), default="untested", nullable=False
    )  # untested, passed, failed, skipped
    test_output: Mapped[str | None] = mapped_column(Text)


class Embedding(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "embeddings"

    chunk_id: Mapped[str] = mapped_column(
        ForeignKey("document_chunks.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    model_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), default="1.0", nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, default=768, nullable=False)
    vector: Mapped[list[float]] = mapped_column(PortableVector(768), nullable=False)


class ModelRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "model_runs"

    agent_id: Mapped[str | None] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), index=True)
    campaign_id: Mapped[str | None] = mapped_column(ForeignKey("campaigns.id", ondelete="SET NULL"), index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="success", nullable=False)
    fallback_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)


class TrainingExample(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "training_examples"

    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    finding_id: Mapped[str | None] = mapped_column(ForeignKey("findings.id", ondelete="SET NULL"))
    example_type: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )  # knowledge_corpus, instruction_qa, code_generation, debugging, ui_ux_task, architecture
    domain_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    completion: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    license_category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    generation_trace: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    approved_for_export: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)


class Dataset(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "datasets"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    dataset_kind: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # knowledge_corpus, instruction_dataset
    status: Mapped[str] = mapped_column(
        String(32), default="draft", nullable=False, index=True
    )  # draft, validated, pending_publish_approval, published, rejected
    item_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    export_uri_jsonl: Mapped[str | None] = mapped_column(String(1024))
    export_uri_parquet: Mapped[str | None] = mapped_column(String(1024))
    manifest_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)
    checksum_sha256: Mapped[str | None] = mapped_column(String(64))


class DatasetItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "dataset_items"

    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    training_example_id: Mapped[str] = mapped_column(
        ForeignKey("training_examples.id", ondelete="CASCADE"), nullable=False, index=True
    )
    split: Mapped[str] = mapped_column(String(16), default="train", nullable=False)  # train, val, test

    __table_args__ = (UniqueConstraint("dataset_id", "training_example_id", name="uq_dataset_example"),)


class Evaluation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "evaluations"

    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    evaluator: Mapped[str] = mapped_column(String(100), nullable=False)
    overall_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class AuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "audit_logs"

    actor: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    actor_role: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(128), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), default="success", nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)


class CrawlEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "crawl_events"

    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id", ondelete="SET NULL"), index=True)
    job_id: Mapped[str | None] = mapped_column(ForeignKey("research_jobs.id", ondelete="SET NULL"), index=True)
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    connector: Mapped[str] = mapped_column(String(32), nullable=False)
    http_status: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # fetched, skipped, blocked, error
    bytes_received: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_detail: Mapped[str | None] = mapped_column(Text)


class ResearchMetric(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "research_metrics"

    campaign_id: Mapped[str | None] = mapped_column(ForeignKey("campaigns.id", ondelete="CASCADE"), index=True)
    metric_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    dimensions: Mapped[dict[str, Any]] = mapped_column(PortableJSON, default=dict, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ServiceAPIKey(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "api_keys"

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="operator", nullable=False)
    owner_subject: Mapped[str] = mapped_column(String(150), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


Index("ix_documents_domain_license", Document.domain_code, Document.license_category)
Index("ix_training_examples_export_ready", TrainingExample.approved_for_export, TrainingExample.license_category)
