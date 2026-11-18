"""Approval Center service enforcing human supervision gates and audit logging."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from research_engine.core.exceptions import ApprovalRequiredError
from research_engine.db.models import Approval, AuditLog, Dataset, ResearchJob, Source


class ApprovalType(StrEnum):
    NEW_DOMAIN = "new_domain"
    UNTRUSTED_SOURCE = "untrusted_source"
    UNCLEAR_LICENSE = "unclear_license"
    HIGH_COST_TASK = "high_cost_task"
    CODE_EXECUTION = "code_execution"
    DATASET_PUBLISH = "dataset_publish"
    AGENT_PERMISSION = "agent_permission"
    DESTRUCTIVE_OP = "destructive_op"


class ApprovalDecision(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"
    REQUEST_CHANGES = "request_changes"
    PAUSE = "pause"
    RESUME = "resume"
    RETRY = "retry"
    QUARANTINE = "quarantine"


DECISION_TO_STATUS = {
    ApprovalDecision.APPROVE: "approved",
    ApprovalDecision.REJECT: "rejected",
    ApprovalDecision.REQUEST_CHANGES: "changes_requested",
    ApprovalDecision.PAUSE: "paused",
    ApprovalDecision.RESUME: "pending",
    ApprovalDecision.RETRY: "pending",
    ApprovalDecision.QUARANTINE: "quarantined",
}


class ApprovalService:
    """Manages approval requests, side-effects on target resources, and immutable audit logs."""

    async def request_approval(
        self,
        session: AsyncSession,
        *,
        approval_type: ApprovalType | str,
        resource_type: str,
        resource_id: str,
        title: str,
        description: str,
        requested_by: str,
        payload: dict[str, Any] | None = None,
    ) -> Approval:
        approval = Approval(
            approval_type=str(approval_type),
            resource_type=resource_type,
            resource_id=resource_id,
            title=title,
            description=description,
            requested_by=requested_by,
            status="pending",
            payload=payload or {},
        )
        session.add(approval)
        session.add(
            AuditLog(
                actor=requested_by,
                actor_role="system",
                action="approval.requested",
                resource_type=resource_type,
                resource_id=resource_id,
                outcome="pending",
                details={"approval_type": str(approval_type), "title": title},
            )
        )
        await session.flush()
        return approval

    async def apply_decision(
        self,
        session: AsyncSession,
        *,
        approval_id: str,
        decision: ApprovalDecision | str,
        actor: str,
        actor_role: str,
        reason: str = "",
    ) -> Approval:
        approval = await session.get(Approval, approval_id)
        if approval is None:
            raise ValueError(f"Approval {approval_id} not found")

        parsed = ApprovalDecision(decision)
        new_status = DECISION_TO_STATUS[parsed]
        approval.status = new_status
        approval.decision_by = actor
        approval.decision_reason = reason
        approval.decided_at = datetime.now(UTC)

        # Propagate decision to governed resources
        if approval.resource_type == "source":
            source = await session.get(Source, approval.resource_id)
            if source is not None:
                if parsed == ApprovalDecision.APPROVE:
                    source.approval_status = "approved"
                    source.trust_tier = "verified"
                elif parsed == ApprovalDecision.REJECT:
                    source.approval_status = "rejected"
                elif parsed == ApprovalDecision.QUARANTINE:
                    source.approval_status = "quarantined"
        elif approval.resource_type == "dataset":
            dataset = await session.get(Dataset, approval.resource_id)
            if dataset is not None:
                if parsed == ApprovalDecision.APPROVE:
                    dataset.status = "published"
                elif parsed == ApprovalDecision.REJECT:
                    dataset.status = "rejected"
        elif approval.resource_type == "research_job":
            job = await session.get(ResearchJob, approval.resource_id)
            if job is not None:
                if parsed in (ApprovalDecision.RESUME, ApprovalDecision.RETRY):
                    job.status = "queued"
                elif parsed == ApprovalDecision.PAUSE:
                    job.status = "waiting_approval"

        session.add(
            AuditLog(
                actor=actor,
                actor_role=actor_role,
                action=f"approval.{parsed.value}",
                resource_type=approval.resource_type,
                resource_id=approval.resource_id,
                outcome=new_status,
                details={"approval_id": approval.id, "reason": reason},
            )
        )
        await session.commit()
        await session.refresh(approval)
        return approval

    async def assert_approved(
        self,
        session: AsyncSession,
        *,
        resource_type: str,
        resource_id: str,
        approval_type: ApprovalType | str,
    ) -> None:
        stmt = select(Approval).where(
            Approval.resource_type == resource_type,
            Approval.resource_id == resource_id,
            Approval.approval_type == str(approval_type),
            Approval.status == "approved",
        )
        approved = (await session.execute(stmt)).scalar_one_or_none()
        if approved is None:
            raise ApprovalRequiredError(
                f"Operation '{approval_type}' on {resource_type}:{resource_id} requires human approval"
            )
