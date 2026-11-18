"""Orchestrator facade dispatching to Temporal Server or in-process durable fallback."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from research_engine.core.config import Settings, get_settings
from research_engine.core.logging import get_logger
from research_engine.core.storage import build_storage
from research_engine.db.models import Campaign, ResearchJob, Source
from research_engine.intelligence.router import ModelRouter
from research_engine.orchestration.pipeline import ResearchPipelineRunner, finalize_campaign

logger = get_logger(__name__)


class WorkflowOrchestrator:
    """Controls campaign lifecycle across Temporal and local asyncio runner modes."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._local_tasks: dict[str, asyncio.Task] = {}

    async def start_campaign(self, session: AsyncSession, campaign: Campaign) -> Campaign:
        campaign.status = "running"
        campaign.start_date = campaign.start_date or datetime.now(UTC)

        # Queue initial ResearchJobs for approved sources matching campaign
        approved_sources = (
            await session.execute(select(Source).where(Source.approval_status == "approved"))
        ).scalars().all()

        job_ids: list[str] = []
        for src in approved_sources[:20]:
            job = ResearchJob(
                campaign_id=campaign.id,
                source_id=src.id,
                stage="research_planning",
                status="queued",
                target_url=src.base_url,
            )
            session.add(job)
            await session.flush()
            job_ids.append(job.id)

        workflow_id = f"jx-campaign-{campaign.id}"
        campaign.temporal_workflow_id = workflow_id
        await session.commit()
        await session.refresh(campaign)

        if self.settings.orchestrator_mode == "temporal":
            try:
                from temporalio.client import Client

                from research_engine.orchestration.workflows import CampaignWorkflow

                client = await Client.connect(
                    self.settings.temporal_address,
                    namespace=self.settings.temporal_namespace,
                )
                await client.start_workflow(
                    CampaignWorkflow.run,
                    args=[campaign.id, job_ids],
                    id=workflow_id,
                    task_queue=self.settings.temporal_task_queue,
                )
                return campaign
            except Exception as exc:  # noqa: BLE001
                logger.warning("temporal_start_failed_falling_back", error=str(exc))

        return campaign

    async def pause_campaign(self, session: AsyncSession, campaign: Campaign) -> Campaign:
        campaign.status = "paused"
        if self.settings.orchestrator_mode == "temporal" and campaign.temporal_workflow_id:
            try:
                from temporalio.client import Client

                client = await Client.connect(
                    self.settings.temporal_address,
                    namespace=self.settings.temporal_namespace,
                )
                handle = client.get_workflow_handle(campaign.temporal_workflow_id)
                await handle.signal("pause")
            except Exception as exc:  # noqa: BLE001
                logger.warning("temporal_pause_signal_failed", error=str(exc))
        await session.commit()
        await session.refresh(campaign)
        return campaign

    async def resume_campaign(self, session: AsyncSession, campaign: Campaign) -> Campaign:
        campaign.status = "running"
        if self.settings.orchestrator_mode == "temporal" and campaign.temporal_workflow_id:
            try:
                from temporalio.client import Client

                client = await Client.connect(
                    self.settings.temporal_address,
                    namespace=self.settings.temporal_namespace,
                )
                handle = client.get_workflow_handle(campaign.temporal_workflow_id)
                await handle.signal("resume")
            except Exception as exc:  # noqa: BLE001
                logger.warning("temporal_resume_signal_failed", error=str(exc))
        await session.commit()
        await session.refresh(campaign)
        return campaign

    async def stop_campaign(self, session: AsyncSession, campaign: Campaign) -> Campaign:
        if self.settings.orchestrator_mode == "temporal" and campaign.temporal_workflow_id:
            try:
                from temporalio.client import Client

                client = await Client.connect(
                    self.settings.temporal_address,
                    namespace=self.settings.temporal_namespace,
                )
                handle = client.get_workflow_handle(campaign.temporal_workflow_id)
                await handle.signal("stop")
            except Exception as exc:  # noqa: BLE001
                logger.warning("temporal_stop_signal_failed", error=str(exc))
        await finalize_campaign(session, campaign)
        return campaign

    async def run_pending_jobs(
        self,
        session: AsyncSession,
        *,
        campaign_id: str | None = None,
        limit: int = 20,
    ) -> list[ResearchJob]:
        """Execute queued ResearchJobs in local orchestration mode."""
        stmt = select(ResearchJob).where(ResearchJob.status == "queued")
        if campaign_id is not None:
            stmt = stmt.where(ResearchJob.campaign_id == campaign_id)
        jobs = list((await session.execute(stmt.order_by(ResearchJob.created_at.asc()).limit(limit))).scalars().all())
        if not jobs:
            return []

        runner = ResearchPipelineRunner(
            storage=build_storage(self.settings),
            router=ModelRouter(settings=self.settings),
        )
        completed: list[ResearchJob] = []
        for job in jobs:
            if job.campaign_id:
                camp = await session.get(Campaign, job.campaign_id)
                if camp is not None and camp.status in ("paused", "stopping", "completed", "cancelled"):
                    continue
            try:
                updated = await runner.run_job(session, job)
                completed.append(updated)
            except Exception as exc:  # noqa: BLE001
                logger.warning("local_job_execution_failed", job_id=job.id, error=str(exc))
                completed.append(job)
        return completed
