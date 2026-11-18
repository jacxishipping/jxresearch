"""Temporal worker process entrypoint."""

from __future__ import annotations

import asyncio

from temporalio.client import Client
from temporalio.worker import Worker

from research_engine.core.config import get_settings
from research_engine.core.logging import configure_logging, get_logger
from research_engine.db.session import get_db_manager
from research_engine.orchestration.orchestrator import WorkflowOrchestrator
from research_engine.orchestration.workflows import (
    CampaignWorkflow,
    ResearchJobWorkflow,
    finalize_campaign_activity,
    run_research_job_activity,
)

logger = get_logger(__name__)


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    if settings.orchestrator_mode == "local":
        logger.info("starting_local_research_worker")
        db = get_db_manager()
        await db.init_schema()
        orchestrator = WorkflowOrchestrator(settings)
        while True:
            async with db.session_factory() as session:
                await orchestrator.run_pending_jobs(session, limit=10)
            await asyncio.sleep(5.0)

    logger.info(
        "starting_temporal_worker",
        address=settings.temporal_address,
        namespace=settings.temporal_namespace,
        task_queue=settings.temporal_task_queue,
    )
    client = await Client.connect(settings.temporal_address, namespace=settings.temporal_namespace)
    worker = Worker(
        client,
        task_queue=settings.temporal_task_queue,
        workflows=[CampaignWorkflow, ResearchJobWorkflow],
        activities=[run_research_job_activity, finalize_campaign_activity],
    )
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
