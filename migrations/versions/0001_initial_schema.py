"""Initial schema for JX Research Engine (22 core tables + api_keys + pgvector).

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-18
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from research_engine.db.base import PortableJSON, PortableVector

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "campaigns",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("start_date", sa.DateTime(timezone=True)),
        sa.Column("end_date", sa.DateTime(timezone=True)),
        sa.Column("duration_days", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("research_domains", PortableJSON(), nullable=False),
        sa.Column("enabled_agents", PortableJSON(), nullable=False),
        sa.Column("source_policy", PortableJSON(), nullable=False),
        sa.Column("daily_crawl_budget", sa.Integer(), nullable=False, server_default="1500"),
        sa.Column("model_budget_usd", sa.Float(), nullable=False, server_default="500.0"),
        sa.Column("token_limit", sa.Integer(), nullable=False, server_default="50000000"),
        sa.Column("concurrency_limit", sa.Integer(), nullable=False, server_default="8"),
        sa.Column("approval_rules", PortableJSON(), nullable=False),
        sa.Column("dataset_settings", PortableJSON(), nullable=False),
        sa.Column("temporal_workflow_id", sa.String(255)),
        sa.Column("final_report", PortableJSON()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_campaigns_status", "campaigns", ["status"])

    op.create_table(
        "agents",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("slug", sa.String(100), nullable=False, unique=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("role", sa.String(64), nullable=False),
        sa.Column("domain_code", sa.String(16)),
        sa.Column("status", sa.String(32), nullable=False, server_default="idle"),
        sa.Column("system_prompt", sa.Text(), nullable=False),
        sa.Column("specialized_taxonomy", PortableJSON(), nullable=False),
        sa.Column("approved_tools", PortableJSON(), nullable=False),
        sa.Column("source_restrictions", PortableJSON(), nullable=False),
        sa.Column("model_provider", sa.String(32), nullable=False, server_default="gemini"),
        sa.Column("model_name", sa.String(100), nullable=False, server_default="gemini-2.5-pro"),
        sa.Column("token_budget", sa.Integer(), nullable=False, server_default="1000000"),
        sa.Column("tokens_used", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("task_budget", sa.Integer(), nullable=False, server_default="500"),
        sa.Column("tasks_completed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tasks_failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("quality_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("current_assignment", sa.Text()),
        sa.Column("execution_state", PortableJSON(), nullable=False),
        sa.Column("output_schema_name", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agents_slug", "agents", ["slug"])

    op.create_table(
        "sources",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("base_url", sa.String(1024), nullable=False, unique=True),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("connector_type", sa.String(32), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("trust_tier", sa.String(32), nullable=False),
        sa.Column("approval_status", sa.String(32), nullable=False),
        sa.Column("license_hint", sa.String(64)),
        sa.Column("license_category", sa.String(32), nullable=False),
        sa.Column("crawl_rate_limit_rpm", sa.Integer(), nullable=False),
        sa.Column("respect_robots_txt", sa.Boolean(), nullable=False),
        sa.Column("last_crawled_at", sa.DateTime(timezone=True)),
        sa.Column("etag", sa.String(255)),
        sa.Column("last_modified_header", sa.String(255)),
        sa.Column("metadata_json", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_sources_domain", "sources", ["domain"])
    op.create_index("ix_sources_approval_status", "sources", ["approval_status"])

    op.create_table(
        "source_versions",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("source_id", sa.Text(), sa.ForeignKey("sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_tag", sa.String(100), nullable=False),
        sa.Column("sitemap_url", sa.String(1024)),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("discovered_urls_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "research_jobs",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("campaign_id", sa.Text(), sa.ForeignKey("campaigns.id", ondelete="SET NULL")),
        sa.Column("agent_id", sa.Text(), sa.ForeignKey("agents.id", ondelete="SET NULL")),
        sa.Column("source_id", sa.Text(), sa.ForeignKey("sources.id", ondelete="SET NULL")),
        sa.Column("stage", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("target_url", sa.String(1024)),
        sa.Column("domain_code", sa.String(16)),
        sa.Column("temporal_run_id", sa.String(255)),
        sa.Column("checkpoint_state", PortableJSON(), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "approvals",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("approval_type", sa.String(64), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(128), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("requested_by", sa.String(150), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("decision_by", sa.String(150)),
        sa.Column("decision_reason", sa.Text()),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("payload", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "documents",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("source_id", sa.Text(), sa.ForeignKey("sources.id", ondelete="SET NULL")),
        sa.Column("campaign_id", sa.Text(), sa.ForeignKey("campaigns.id", ondelete="SET NULL")),
        sa.Column("canonical_url", sa.String(1024), nullable=False, unique=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("content_type", sa.String(64), nullable=False),
        sa.Column("language", sa.String(32), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("raw_storage_uri", sa.String(1024), nullable=False),
        sa.Column("markdown_storage_uri", sa.String(1024)),
        sa.Column("license_spdx", sa.String(64)),
        sa.Column("license_category", sa.String(32), nullable=False),
        sa.Column("domain_code", sa.String(16)),
        sa.Column("quality_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metadata_json", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_documents_domain_license", "documents", ["domain_code", "license_category"])

    op.create_table(
        "document_versions",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("document_id", sa.Text(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("raw_storage_uri", sa.String(1024), nullable=False),
        sa.Column("markdown_storage_uri", sa.String(1024)),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("document_id", sa.Text(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content_text", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("section_heading", sa.String(300)),
        sa.Column("metadata_json", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_document_chunk_idx"),
    )

    op.create_table(
        "technologies",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("slug", sa.String(120), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("domain_code", sa.String(16), nullable=False),
        sa.Column("category", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("official_website", sa.String(1024)),
        sa.Column("docs_url", sa.String(1024)),
        sa.Column("github_repo", sa.String(255)),
        sa.Column("license_spdx", sa.String(64)),
        sa.Column("current_version", sa.String(64)),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("first_discovered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True)),
        sa.Column("adoption_signals", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "technology_relationships",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("source_tech_id", sa.Text(), sa.ForeignKey("technologies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_tech_id", sa.Text(), sa.ForeignKey("technologies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("relationship_type", sa.String(64), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("evidence_document_id", sa.Text(), sa.ForeignKey("documents.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "findings",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("document_id", sa.Text(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.Text(), sa.ForeignKey("agents.id", ondelete="SET NULL")),
        sa.Column("campaign_id", sa.Text(), sa.ForeignKey("campaigns.id", ondelete="SET NULL")),
        sa.Column("technology_id", sa.Text(), sa.ForeignKey("technologies.id", ondelete="SET NULL")),
        sa.Column("domain_code", sa.String(16), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("evidence_excerpt", sa.Text(), nullable=False),
        sa.Column("source_url", sa.String(1024), nullable=False),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("structured_payload", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "code_examples",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("document_id", sa.Text(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("technology_id", sa.Text(), sa.ForeignKey("technologies.id", ondelete="SET NULL")),
        sa.Column("language", sa.String(64), nullable=False),
        sa.Column("code_text", sa.Text(), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("source_url", sa.String(1024), nullable=False),
        sa.Column("repository", sa.String(255)),
        sa.Column("file_path", sa.String(512)),
        sa.Column("framework_version", sa.String(64)),
        sa.Column("license_spdx", sa.String(64)),
        sa.Column("license_category", sa.String(32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("dependencies", PortableJSON(), nullable=False),
        sa.Column("test_status", sa.String(32), nullable=False),
        sa.Column("test_output", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "embeddings",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("chunk_id", sa.Text(), sa.ForeignKey("document_chunks.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("model_provider", sa.String(32), nullable=False),
        sa.Column("model_name", sa.String(120), nullable=False),
        sa.Column("model_version", sa.String(64), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("vector", PortableVector(768), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "model_runs",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("agent_id", sa.Text(), sa.ForeignKey("agents.id", ondelete="SET NULL")),
        sa.Column("campaign_id", sa.Text(), sa.ForeignKey("campaigns.id", ondelete="SET NULL")),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("model_name", sa.String(120), nullable=False),
        sa.Column("task_type", sa.String(64), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("fallback_used", sa.Boolean(), nullable=False),
        sa.Column("error_message", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "training_examples",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("document_id", sa.Text(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("finding_id", sa.Text(), sa.ForeignKey("findings.id", ondelete="SET NULL")),
        sa.Column("example_type", sa.String(64), nullable=False),
        sa.Column("domain_code", sa.String(16), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("completion", sa.Text(), nullable=False),
        sa.Column("source_url", sa.String(1024), nullable=False),
        sa.Column("license_category", sa.String(32), nullable=False),
        sa.Column("generation_trace", PortableJSON(), nullable=False),
        sa.Column("quality_score", sa.Float(), nullable=False),
        sa.Column("approved_for_export", sa.Boolean(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_training_examples_export_ready", "training_examples", ["approved_for_export", "license_category"])

    op.create_table(
        "datasets",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("dataset_kind", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("item_count", sa.Integer(), nullable=False),
        sa.Column("export_uri_jsonl", sa.String(1024)),
        sa.Column("export_uri_parquet", sa.String(1024)),
        sa.Column("manifest_json", PortableJSON(), nullable=False),
        sa.Column("checksum_sha256", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "dataset_items",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("dataset_id", sa.Text(), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("training_example_id", sa.Text(), sa.ForeignKey("training_examples.id", ondelete="CASCADE"), nullable=False),
        sa.Column("split", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("dataset_id", "training_example_id", name="uq_dataset_example"),
    )

    op.create_table(
        "evaluations",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("dataset_id", sa.Text(), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evaluator", sa.String(100), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("metrics_json", PortableJSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("actor", sa.String(150), nullable=False),
        sa.Column("actor_role", sa.String(64), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(128), nullable=False),
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("details", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "crawl_events",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("source_id", sa.Text(), sa.ForeignKey("sources.id", ondelete="SET NULL")),
        sa.Column("job_id", sa.Text(), sa.ForeignKey("research_jobs.id", ondelete="SET NULL")),
        sa.Column("url", sa.String(1024), nullable=False),
        sa.Column("connector", sa.String(32), nullable=False),
        sa.Column("http_status", sa.Integer()),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("bytes_received", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("error_detail", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "research_metrics",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("campaign_id", sa.Text(), sa.ForeignKey("campaigns.id", ondelete="CASCADE")),
        sa.Column("metric_name", sa.String(120), nullable=False),
        sa.Column("metric_value", sa.Float(), nullable=False),
        sa.Column("dimensions", PortableJSON(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "api_keys",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("key_prefix", sa.String(16), nullable=False),
        sa.Column("key_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("owner_subject", sa.String(150), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    tables = [
        "api_keys",
        "research_metrics",
        "crawl_events",
        "audit_logs",
        "evaluations",
        "dataset_items",
        "datasets",
        "training_examples",
        "model_runs",
        "embeddings",
        "code_examples",
        "findings",
        "technology_relationships",
        "technologies",
        "document_chunks",
        "document_versions",
        "documents",
        "approvals",
        "research_jobs",
        "source_versions",
        "sources",
        "agents",
        "campaigns",
    ]
    for tbl in tables:
        op.drop_table(tbl)
