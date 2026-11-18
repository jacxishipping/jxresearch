"""Versioned REST API v1 routes for JX Research Engine."""

from __future__ import annotations

import secrets
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.auth import AuthenticatedPrincipal, Role, get_current_principal, require_roles
from apps.api.schemas import (
    AgentOut,
    AgentUpdate,
    APIKeyCreate,
    APIKeyCreatedOut,
    ApprovalDecisionIn,
    ApprovalOut,
    CampaignCreate,
    CampaignOut,
    DatasetCreate,
    DatasetOut,
    DocumentOut,
    EvaluationOut,
    FindingOut,
    PaginatedResponse,
    SearchHitOut,
    SearchRequest,
    SourceCreate,
    SourceOut,
    TechnologyOut,
)
from research_engine.agents.specialized import ensure_agents_seeded
from research_engine.approvals.service import ApprovalService, ApprovalType
from research_engine.core.cache import build_cache
from research_engine.core.config import Settings, get_settings
from research_engine.core.exceptions import ApprovalRequiredError, SecurityViolationError
from research_engine.core.security import hash_api_key
from research_engine.core.storage import build_storage
from research_engine.db.models import (
    Agent,
    Approval,
    AuditLog,
    Campaign,
    CodeExample,
    Dataset,
    Document,
    DocumentChunk,
    Embedding,
    Evaluation,
    Finding,
    ModelRun,
    ResearchJob,
    ServiceAPIKey,
    Source,
    Technology,
    TrainingExample,
)
from research_engine.db.session import get_db_manager, get_db_session
from research_engine.intelligence.router import ModelRouter
from research_engine.knowledge.retrieval import semantic_search
from research_engine.orchestration.orchestrator import WorkflowOrchestrator
from research_engine.orchestration.pipeline import ResearchPipelineRunner
from research_engine.training.exporter import DatasetService

router = APIRouter(prefix="/api/v1", tags=["v1"])


# ---------------------------------------------------------------------------
# Campaigns
# ---------------------------------------------------------------------------
@router.post("/campaigns", response_model=CampaignOut, status_code=status.HTTP_201_CREATED)
async def create_campaign(
    payload: CampaignCreate,
    principal: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.OPERATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> Campaign:
    campaign = Campaign(
        name=payload.name,
        description=payload.description,
        duration_days=payload.duration_days,
        research_domains=payload.research_domains,
        enabled_agents=payload.enabled_agents,
        daily_crawl_budget=payload.daily_crawl_budget,
        model_budget_usd=payload.model_budget_usd,
        token_limit=payload.token_limit,
        concurrency_limit=payload.concurrency_limit,
    )
    session.add(campaign)
    session.add(
        AuditLog(
            actor=principal.subject,
            actor_role=principal.role.value,
            action="campaign.create",
            resource_type="campaign",
            resource_id="pending",
            outcome="success",
            details={"name": payload.name},
        )
    )
    await session.commit()
    await session.refresh(campaign)
    return campaign


@router.get("/campaigns", response_model=PaginatedResponse)
async def list_campaigns(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse:
    total = (await session.execute(select(func.count(Campaign.id)))).scalar_one()
    rows = (
        await session.execute(
            select(Campaign).order_by(Campaign.created_at.desc()).limit(limit).offset(offset)
        )
    ).scalars().all()
    return PaginatedResponse(
        items=[CampaignOut.model_validate(r) for r in rows],
        total=int(total),
        limit=limit,
        offset=offset,
    )


@router.get("/campaigns/{campaign_id}", response_model=CampaignOut)
async def get_campaign(
    campaign_id: str,
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Campaign:
    campaign = await session.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return campaign


@router.post("/campaigns/{campaign_id}/start", response_model=CampaignOut)
async def start_campaign(
    campaign_id: str,
    _: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.OPERATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> Campaign:
    campaign = await session.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return await WorkflowOrchestrator().start_campaign(session, campaign)


@router.post("/campaigns/{campaign_id}/pause", response_model=CampaignOut)
async def pause_campaign(
    campaign_id: str,
    _: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.OPERATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> Campaign:
    campaign = await session.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return await WorkflowOrchestrator().pause_campaign(session, campaign)


@router.post("/campaigns/{campaign_id}/resume", response_model=CampaignOut)
async def resume_campaign(
    campaign_id: str,
    _: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.OPERATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> Campaign:
    campaign = await session.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return await WorkflowOrchestrator().resume_campaign(session, campaign)


@router.post("/campaigns/{campaign_id}/stop", response_model=CampaignOut)
async def stop_campaign(
    campaign_id: str,
    _: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.OPERATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> Campaign:
    campaign = await session.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return await WorkflowOrchestrator().stop_campaign(session, campaign)


# ---------------------------------------------------------------------------
# Agents
# ---------------------------------------------------------------------------
@router.get("/agents", response_model=list[AgentOut])
async def list_agents(
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[Agent]:
    rows = (await session.execute(select(Agent).order_by(Agent.role, Agent.slug))).scalars().all()
    if not rows:
        rows = await ensure_agents_seeded(session)
        await session.commit()
    return list(rows)


@router.get("/agents/{agent_id}", response_model=AgentOut)
async def get_agent(
    agent_id: str,
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> Agent:
    agent = await session.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent


@router.patch("/agents/{agent_id}", response_model=AgentOut)
async def update_agent(
    agent_id: str,
    payload: AgentUpdate,
    principal: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.OPERATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> Agent:
    agent = await session.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(agent, field, value)
    session.add(
        AuditLog(
            actor=principal.subject,
            actor_role=principal.role.value,
            action="agent.update",
            resource_type="agent",
            resource_id=agent.id,
            outcome="success",
            details=payload.model_dump(exclude_unset=True),
        )
    )
    await session.commit()
    await session.refresh(agent)
    return agent


# ---------------------------------------------------------------------------
# Sources & Approvals
# ---------------------------------------------------------------------------
@router.get("/sources", response_model=PaginatedResponse)
async def list_sources(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse:
    total = (await session.execute(select(func.count(Source.id)))).scalar_one()
    rows = (
        await session.execute(select(Source).order_by(Source.created_at.desc()).limit(limit).offset(offset))
    ).scalars().all()
    return PaginatedResponse(
        items=[SourceOut.model_validate(r) for r in rows],
        total=int(total),
        limit=limit,
        offset=offset,
    )


@router.post("/sources", response_model=SourceOut, status_code=status.HTTP_201_CREATED)
async def create_source(
    payload: SourceCreate,
    principal: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.OPERATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> Source:
    runner = ResearchPipelineRunner(storage=build_storage())
    try:
        return await runner.register_source(
            session,
            name=payload.name,
            base_url=payload.base_url,
            connector_type=payload.connector_type,
            category=payload.category,
            trust_tier=payload.trust_tier,
            license_hint=payload.license_hint,
            requested_by=principal.subject,
        )
    except SecurityViolationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/approvals", response_model=PaginatedResponse)
async def list_approvals(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse:
    stmt = select(Approval)
    count_stmt = select(func.count(Approval.id))
    if status_filter:
        stmt = stmt.where(Approval.status == status_filter)
        count_stmt = count_stmt.where(Approval.status == status_filter)
    total = (await session.execute(count_stmt)).scalar_one()
    rows = (
        await session.execute(stmt.order_by(Approval.created_at.desc()).limit(limit).offset(offset))
    ).scalars().all()
    return PaginatedResponse(
        items=[ApprovalOut.model_validate(r) for r in rows],
        total=int(total),
        limit=limit,
        offset=offset,
    )


@router.post("/approvals/{approval_id}/decision", response_model=ApprovalOut)
async def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionIn,
    principal: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.REVIEWER)),
    session: AsyncSession = Depends(get_db_session),
) -> Approval:
    service = ApprovalService()
    try:
        return await service.apply_decision(
            session,
            approval_id=approval_id,
            decision=payload.decision,
            actor=principal.subject,
            actor_role=principal.role.value,
            reason=payload.reason,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Knowledge, Documents, Findings, Semantic Search & Technologies
# ---------------------------------------------------------------------------
@router.get("/documents", response_model=PaginatedResponse)
async def list_documents(
    domain_code: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse:
    stmt = select(Document)
    count_stmt = select(func.count(Document.id))
    if domain_code:
        stmt = stmt.where(Document.domain_code == domain_code)
        count_stmt = count_stmt.where(Document.domain_code == domain_code)
    total = (await session.execute(count_stmt)).scalar_one()
    rows = (
        await session.execute(stmt.order_by(Document.retrieved_at.desc()).limit(limit).offset(offset))
    ).scalars().all()
    return PaginatedResponse(
        items=[DocumentOut.model_validate(r) for r in rows],
        total=int(total),
        limit=limit,
        offset=offset,
    )


@router.get("/findings", response_model=PaginatedResponse)
async def list_findings(
    domain_code: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse:
    stmt = select(Finding)
    count_stmt = select(func.count(Finding.id))
    if domain_code:
        stmt = stmt.where(Finding.domain_code == domain_code)
        count_stmt = count_stmt.where(Finding.domain_code == domain_code)
    total = (await session.execute(count_stmt)).scalar_one()
    rows = (
        await session.execute(stmt.order_by(Finding.created_at.desc()).limit(limit).offset(offset))
    ).scalars().all()
    return PaginatedResponse(
        items=[FindingOut.model_validate(r) for r in rows],
        total=int(total),
        limit=limit,
        offset=offset,
    )


@router.post("/search", response_model=list[SearchHitOut])
async def search_knowledge(
    payload: SearchRequest,
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[SearchHitOut]:
    hits = await semantic_search(
        session,
        payload.query,
        router=ModelRouter(),
        domain_code=payload.domain_code,
        limit=payload.limit,
    )
    return [SearchHitOut(**h.__dict__) for h in hits]


@router.get("/technologies", response_model=PaginatedResponse)
async def list_technologies(
    domain_code: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse:
    stmt = select(Technology)
    count_stmt = select(func.count(Technology.id))
    if domain_code:
        stmt = stmt.where(Technology.domain_code == domain_code)
        count_stmt = count_stmt.where(Technology.domain_code == domain_code)
    total = (await session.execute(count_stmt)).scalar_one()
    rows = (
        await session.execute(stmt.order_by(Technology.domain_code, Technology.name).limit(limit).offset(offset))
    ).scalars().all()
    return PaginatedResponse(
        items=[TechnologyOut.model_validate(r) for r in rows],
        total=int(total),
        limit=limit,
        offset=offset,
    )


# ---------------------------------------------------------------------------
# Datasets & Evaluation
# ---------------------------------------------------------------------------
@router.get("/datasets", response_model=PaginatedResponse)
async def list_datasets(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse:
    total = (await session.execute(select(func.count(Dataset.id)))).scalar_one()
    rows = (
        await session.execute(select(Dataset).order_by(Dataset.created_at.desc()).limit(limit).offset(offset))
    ).scalars().all()
    return PaginatedResponse(
        items=[DatasetOut.model_validate(r) for r in rows],
        total=int(total),
        limit=limit,
        offset=offset,
    )


@router.post("/datasets", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
async def create_dataset(
    payload: DatasetCreate,
    _: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.OPERATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> Dataset:
    svc = DatasetService(storage=build_storage())
    return await svc.create_dataset(
        session,
        name=payload.name,
        version=payload.version,
        dataset_kind=payload.dataset_kind,
        domain_codes=payload.domain_codes,
        min_quality=payload.min_quality,
    )


@router.post("/datasets/{dataset_id}/validate", response_model=EvaluationOut)
async def validate_dataset(
    dataset_id: str,
    _: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.OPERATOR, Role.REVIEWER)),
    session: AsyncSession = Depends(get_db_session),
) -> Evaluation:
    svc = DatasetService(storage=build_storage())
    try:
        return await svc.validate_dataset(session, dataset_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/datasets/{dataset_id}/publish", response_model=DatasetOut)
async def publish_dataset(
    dataset_id: str,
    principal: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.REVIEWER)),
    session: AsyncSession = Depends(get_db_session),
) -> Dataset:
    svc = DatasetService(storage=build_storage())
    try:
        return await svc.export_and_publish(
            session,
            dataset_id=dataset_id,
            actor=principal.subject,
            require_human_approval=True,
        )
    except ApprovalRequiredError as exc:
        # Automatically enqueue a dataset_publish approval request if none exists yet
        await ApprovalService().request_approval(
            session,
            approval_type=ApprovalType.DATASET_PUBLISH,
            resource_type="dataset",
            resource_id=dataset_id,
            title=f"Publish dataset {dataset_id} for JXAI training",
            description=str(exc),
            requested_by=principal.subject,
        )
        await session.commit()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Analytics, Jobs, Cost, Audit & System Health
# ---------------------------------------------------------------------------
@router.get("/analytics")
async def get_analytics(
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    return {
        "total_sources": int((await session.execute(select(func.count(Source.id)))).scalar_one()),
        "approved_sources": int(
            (await session.execute(select(func.count(Source.id)).where(Source.approval_status == "approved"))).scalar_one()
        ),
        "documents_collected": int((await session.execute(select(func.count(Document.id)))).scalar_one()),
        "technology_categories": int((await session.execute(select(func.count(Technology.id)))).scalar_one()),
        "knowledge_chunks": int((await session.execute(select(func.count(DocumentChunk.id)))).scalar_one()),
        "embeddings": int((await session.execute(select(func.count(Embedding.id)))).scalar_one()),
        "training_examples": int((await session.execute(select(func.count(TrainingExample.id)))).scalar_one()),
        "pending_approvals": int(
            (await session.execute(select(func.count(Approval.id)).where(Approval.status == "pending"))).scalar_one()
        ),
        "running_jobs": int(
            (await session.execute(select(func.count(ResearchJob.id)).where(ResearchJob.status == "running"))).scalar_one()
        ),
        "failed_jobs": int(
            (await session.execute(select(func.count(ResearchJob.id)).where(ResearchJob.status == "failed"))).scalar_one()
        ),
        "code_examples": int((await session.execute(select(func.count(CodeExample.id)))).scalar_one()),
        "gemini_tokens": int(
            (
                await session.execute(
                    select(func.coalesce(func.sum(ModelRun.input_tokens + ModelRun.output_tokens), 0)).where(
                        ModelRun.provider == "gemini"
                    )
                )
            ).scalar_one()
        ),
        "local_tokens": int(
            (
                await session.execute(
                    select(func.coalesce(func.sum(ModelRun.input_tokens + ModelRun.output_tokens), 0)).where(
                        ModelRun.provider.in_(["ollama", "vllm"])
                    )
                )
            ).scalar_one()
        ),
        "estimated_cost_usd": float(
            (await session.execute(select(func.coalesce(func.sum(ModelRun.estimated_cost_usd), 0.0)))).scalar_one()
        ),
    }


@router.get("/jobs")
async def list_jobs(
    limit: int = Query(default=50, ge=1, le=200),
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    rows = (
        await session.execute(select(ResearchJob).order_by(ResearchJob.created_at.desc()).limit(limit))
    ).scalars().all()
    return {
        "items": [
            {
                "id": j.id,
                "campaign_id": j.campaign_id,
                "source_id": j.source_id,
                "stage": j.stage,
                "status": j.status,
                "target_url": j.target_url,
                "retry_count": j.retry_count,
                "error_message": j.error_message,
                "created_at": j.created_at,
            }
            for j in rows
        ]
    }


@router.get("/evaluations", response_model=list[EvaluationOut])
async def list_evaluations(
    _: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[Evaluation]:
    return list((await session.execute(select(Evaluation).order_by(Evaluation.created_at.desc()))).scalars().all())


@router.get("/audit-logs")
async def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN, Role.REVIEWER)),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    rows = (
        await session.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))
    ).scalars().all()
    return {
        "items": [
            {
                "id": a.id,
                "actor": a.actor,
                "actor_role": a.actor_role,
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "outcome": a.outcome,
                "created_at": a.created_at,
            }
            for a in rows
        ]
    }


@router.post("/api-keys", response_model=APIKeyCreatedOut, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    payload: APIKeyCreate,
    principal: AuthenticatedPrincipal = Depends(require_roles(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> APIKeyCreatedOut:
    raw = f"jxr_{secrets.token_urlsafe(32)}"
    digest = hash_api_key(raw, settings.api_key_pepper)
    key_row = ServiceAPIKey(
        name=payload.name,
        key_prefix=raw[:12],
        key_hash=digest,
        role=payload.role,
        owner_subject=principal.subject,
        is_active=True,
    )
    session.add(key_row)
    await session.commit()
    await session.refresh(key_row)
    return APIKeyCreatedOut(
        id=key_row.id,
        name=key_row.name,
        key_prefix=key_row.key_prefix,
        role=key_row.role,
        raw_key=raw,
    )


@router.get("/system/health")
async def system_health(
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    db_ok = await get_db_manager().health_check()
    cache = build_cache(settings)
    redis_ok = await cache.ping()
    await cache.close()
    providers = await ModelRouter(settings=settings).health_report()
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": {"connected": db_ok},
        "cache": {"connected": redis_ok},
        "orchestrator": {"mode": settings.orchestrator_mode, "temporal_address": settings.temporal_address},
        "providers": [p.__dict__ for p in providers],
    }
