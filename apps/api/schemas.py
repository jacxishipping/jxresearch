"""Pydantic v2 request and response schemas for the JX Research Engine REST API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    limit: int
    offset: int


class CampaignCreate(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    description: str = ""
    duration_days: int = Field(default=30, ge=1, le=365)
    research_domains: list[str] = Field(default_factory=lambda: ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P"])
    enabled_agents: list[str] = Field(default_factory=list)
    daily_crawl_budget: int = Field(default=1500, ge=10, le=50000)
    model_budget_usd: float = Field(default=500.0, ge=1.0)
    token_limit: int = Field(default=50_000_000, ge=1000)
    concurrency_limit: int = Field(default=8, ge=1, le=64)


class CampaignOut(ORMModel):
    id: str
    name: str
    description: str
    status: str
    start_date: datetime | None
    end_date: datetime | None
    duration_days: int
    research_domains: list[str]
    enabled_agents: list[str]
    daily_crawl_budget: int
    model_budget_usd: float
    token_limit: int
    concurrency_limit: int
    temporal_workflow_id: str | None
    final_report: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class AgentOut(ORMModel):
    id: str
    slug: str
    name: str
    role: str
    domain_code: str | None
    status: str
    specialized_taxonomy: list[str]
    approved_tools: list[str]
    model_provider: str
    model_name: str
    token_budget: int
    tokens_used: int
    task_budget: int
    tasks_completed: int
    tasks_failed: int
    quality_score: float
    current_assignment: str | None
    updated_at: datetime


class AgentUpdate(BaseModel):
    status: str | None = Field(default=None, pattern="^(idle|active|paused)$")
    model_provider: str | None = Field(default=None, pattern="^(gemini|ollama|vllm)$")
    model_name: str | None = None
    token_budget: int | None = Field(default=None, ge=1000)
    task_budget: int | None = Field(default=None, ge=1)


class SourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    base_url: str = Field(min_length=8, max_length=1024)
    connector_type: str = Field(pattern="^(http|firecrawl|github|playwright|rss|arxiv)$")
    category: str = "documentation"
    trust_tier: str = Field(default="untrusted", pattern="^(authoritative|verified|untrusted)$")
    license_hint: str | None = None


class SourceOut(ORMModel):
    id: str
    name: str
    base_url: str
    domain: str
    connector_type: str
    category: str
    trust_tier: str
    approval_status: str
    license_hint: str | None
    license_category: str
    crawl_rate_limit_rpm: int
    last_crawled_at: datetime | None
    created_at: datetime


class ApprovalOut(ORMModel):
    id: str
    approval_type: str
    resource_type: str
    resource_id: str
    title: str
    description: str
    requested_by: str
    status: str
    decision_by: str | None
    decision_reason: str | None
    decided_at: datetime | None
    payload: dict[str, Any]
    created_at: datetime


class ApprovalDecisionIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject|request_changes|pause|resume|retry|quarantine)$")
    reason: str = ""


class DocumentOut(ORMModel):
    id: str
    source_id: str | None
    campaign_id: str | None
    canonical_url: str
    title: str
    content_type: str
    language: str
    content_hash: str
    raw_storage_uri: str
    markdown_storage_uri: str | None
    license_spdx: str | None
    license_category: str
    domain_code: str | None
    quality_score: float
    status: str
    retrieved_at: datetime


class FindingOut(ORMModel):
    id: str
    document_id: str
    agent_id: str | None
    campaign_id: str | None
    domain_code: str
    title: str
    summary: str
    evidence_excerpt: str
    source_url: str
    verification_status: str
    confidence_score: float
    created_at: datetime


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    domain_code: str | None = None
    limit: int = Field(default=10, ge=1, le=50)


class SearchHitOut(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    source_url: str
    domain_code: str | None
    license_category: str
    section_heading: str | None
    excerpt: str
    score: float


class TechnologyOut(ORMModel):
    id: str
    slug: str
    name: str
    domain_code: str
    category: str
    description: str
    official_website: str | None
    docs_url: str | None
    github_repo: str | None
    license_spdx: str | None
    current_version: str | None
    status: str
    first_discovered_at: datetime
    last_verified_at: datetime | None


class DatasetCreate(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    version: str = "1.0.0"
    dataset_kind: str = Field(pattern="^(knowledge_corpus|instruction_dataset)$")
    domain_codes: list[str] = Field(default_factory=list)
    min_quality: float = Field(default=0.4, ge=0.0, le=1.0)


class DatasetOut(ORMModel):
    id: str
    name: str
    version: str
    dataset_kind: str
    status: str
    item_count: int
    export_uri_jsonl: str | None
    export_uri_parquet: str | None
    manifest_json: dict[str, Any]
    checksum_sha256: str | None
    created_at: datetime


class EvaluationOut(ORMModel):
    id: str
    dataset_id: str
    evaluator: str
    overall_score: float
    passed: bool
    metrics_json: dict[str, Any]
    notes: str
    created_at: datetime


class APIKeyCreate(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    role: str = Field(default="operator", pattern="^(admin|operator|reviewer|viewer)$")


class APIKeyCreatedOut(BaseModel):
    id: str
    name: str
    key_prefix: str
    role: str
    raw_key: str  # Returned once upon creation only
