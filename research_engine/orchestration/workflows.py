"""Temporal durable workflows and activities for JX Research Engine."""

from __future__ import annotations

from datetime import timedelta

from temporalio import activity, workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from research_engine.core.storage import build_storage
    from research_engine.db.models import Campaign, ResearchJob
    from research_engine.db.session import get_db_manager
    from research_engine.intelligence.router import ModelRouter
    from research_engine.orchestration.pipeline import ResearchPipelineRunner, finalize_campaign


@activity.defn
async def run_research_job_activity(job_id: str) -> dict:
    """Temporal activity executing a single retryable ResearchJob."""
    db = get_db_manager()
    storage = build_storage()
    router = ModelRouter()
    runner = ResearchPipelineRunner(storage=storage, router=router)
    async with db.session_factory() as session:
        job = await session.get(ResearchJob, job_id)
        if job is None:
            return {"job_id": job_id, "status": "not_found"}
        updated = await runner.run_job(session, job)
        return {"job_id": updated.id, "status": updated.status, "stage": updated.stage}


@activity.defn
async def finalize_campaign_activity(campaign_id: str) -> dict:
    """Temporal activity running 9-step graceful campaign finalization."""
    db = get_db_manager()
    async with db.session_factory() as session:
        campaign = await session.get(Campaign, campaign_id)
        if campaign is None:
            return {"campaign_id": campaign_id, "status": "not_found"}
        return await finalize_campaign(session, campaign)


@workflow.defn
class ResearchJobWorkflow:
    """Durable workflow around a single source research pipeline execution."""

    @workflow.run
    async def run(self, job_id: str) -> dict:
        return await workflow.execute_activity(
            run_research_job_activity,
            job_id,
            start_to_close_timeout=timedelta(minutes=10),
            retry_policy=RetryPolicy(
                maximum_attempts=3,
                initial_interval=timedelta(seconds=2),
                backoff_coefficient=2.0,
            ),
        )


@workflow.defn
class CampaignWorkflow:
    """Long-running 30-day+ supervised research campaign workflow supporting pause/resume/stop."""

    def __init__(self) -> None:
        self._paused = False
        self._stop_requested = False

    @workflow.signal
    def pause(self) -> None:
        self._paused = True

    @workflow.signal
    def resume(self) -> None:
        self._paused = False

    @workflow.signal
    def stop(self) -> None:
        self._stop_requested = True

    @workflow.query
    def state(self) -> dict:
        return {"paused": self._paused, "stop_requested": self._stop_requested}

    @workflow.run
    async def run(self, campaign_id: str, initial_job_ids: list[str]) -> dict:
        completed: list[dict] = []
        for job_id in initial_job_ids:
            await workflow.wait_condition(lambda: not self._paused or self._stop_requested)
            if self._stop_requested:
                break
            res = await workflow.execute_activity(
                run_research_job_activity,
                job_id,
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=RetryPolicy(maximum_attempts=3),
            )
            completed.append(res)

        final_report = await workflow.execute_activity(
            finalize_campaign_activity,
            campaign_id,
            start_to_close_timeout=timedelta(minutes=5),
        )
        return {"campaign_id": campaign_id, "jobs": completed, "report": final_report}
