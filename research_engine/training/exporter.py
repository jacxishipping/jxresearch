"""Dataset assembly, validation, licensing enforcement, and JSONL/Parquet export."""

from __future__ import annotations

import hashlib
import io
import json
from datetime import UTC, datetime

import pyarrow as pa
import pyarrow.parquet as pq
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from research_engine.approvals.service import ApprovalService, ApprovalType
from research_engine.core.licensing import LicenseCategory
from research_engine.core.security import compute_sha256
from research_engine.core.storage import ObjectStorage
from research_engine.db.models import Dataset, DatasetItem, Evaluation, TrainingExample
from research_engine.training.generator import format_jsonl_record


class DatasetService:
    """Builds, validates, and exports JXAI datasets with strict provenance and license gates."""

    def __init__(self, storage: ObjectStorage) -> None:
        self.storage = storage
        self.approval_service = ApprovalService()

    async def create_dataset(
        self,
        session: AsyncSession,
        *,
        name: str,
        version: str,
        dataset_kind: str,
        domain_codes: list[str] | None = None,
        min_quality: float = 0.4,
    ) -> Dataset:
        """Assemble a dataset strictly from training_eligible & approved examples."""
        stmt = select(TrainingExample).where(
            TrainingExample.approved_for_export.is_(True),
            TrainingExample.license_category == LicenseCategory.TRAINING_ELIGIBLE.value,
            TrainingExample.quality_score >= min_quality,
        )
        if dataset_kind == "knowledge_corpus":
            stmt = stmt.where(TrainingExample.example_type == "knowledge_corpus")
        else:
            stmt = stmt.where(TrainingExample.example_type != "knowledge_corpus")

        if domain_codes:
            stmt = stmt.where(TrainingExample.domain_code.in_(domain_codes))

        examples = list((await session.execute(stmt)).scalars().all())
        dataset = Dataset(
            name=name,
            version=version,
            dataset_kind=dataset_kind,
            status="draft",
            item_count=len(examples),
            manifest_json={
                "created_at": datetime.now(UTC).isoformat(),
                "domain_codes": domain_codes or [],
                "min_quality": min_quality,
                "splits": {"train": 0, "val": 0, "test": 0},
            },
        )
        session.add(dataset)
        await session.flush()

        split_counts = {"train": 0, "val": 0, "test": 0}
        for idx, ex in enumerate(examples):
            bucket = idx % 20
            split = "test" if bucket == 19 else ("val" if bucket in (17, 18) else "train")
            split_counts[split] += 1
            session.add(
                DatasetItem(
                    dataset_id=dataset.id,
                    training_example_id=ex.id,
                    split=split,
                )
            )

        dataset.manifest_json = {**dataset.manifest_json, "splits": split_counts}
        await session.commit()
        await session.refresh(dataset)
        return dataset

    async def validate_dataset(self, session: AsyncSession, dataset_id: str) -> Evaluation:
        """Validate license purity, provenance, deduplication, and quality thresholds."""
        dataset = await session.get(Dataset, dataset_id)
        if dataset is None:
            raise ValueError(f"Dataset {dataset_id} not found")

        stmt = (
            select(DatasetItem, TrainingExample)
            .join(TrainingExample, DatasetItem.training_example_id == TrainingExample.id)
            .where(DatasetItem.dataset_id == dataset.id)
        )
        rows = (await session.execute(stmt)).all()

        total = len(rows)
        ineligible_count = 0
        missing_source = 0
        empty_items = 0
        seen_hashes: set[str] = set()
        duplicate_count = 0
        quality_sum = 0.0

        for _item, ex in rows:
            if ex.license_category != LicenseCategory.TRAINING_ELIGIBLE.value or not ex.approved_for_export:
                ineligible_count += 1
            if not ex.source_url:
                missing_source += 1
            if not ex.prompt.strip() or not ex.completion.strip():
                empty_items += 1
            if ex.content_hash in seen_hashes:
                duplicate_count += 1
            seen_hashes.add(ex.content_hash)
            quality_sum += ex.quality_score

        avg_quality = round(quality_sum / total, 4) if total else 0.0
        passed = all(
            (
                total > 0,
                ineligible_count == 0,
                missing_source == 0,
                empty_items == 0,
                duplicate_count == 0,
                avg_quality >= 0.4,
            )
        )

        if passed:
            dataset.status = "validated"

        evaluation = Evaluation(
            dataset_id=dataset.id,
            evaluator="jx_dataset_validator_v1",
            overall_score=avg_quality,
            passed=passed,
            metrics_json={
                "total_items": total,
                "ineligible_license_items": ineligible_count,
                "missing_source_url": missing_source,
                "empty_items": empty_items,
                "duplicate_items": duplicate_count,
                "average_quality": avg_quality,
            },
            notes="Validation passed." if passed else "Dataset failed validation gates.",
        )
        session.add(evaluation)
        await session.commit()
        await session.refresh(evaluation)
        return evaluation

    async def export_and_publish(
        self,
        session: AsyncSession,
        *,
        dataset_id: str,
        actor: str,
        require_human_approval: bool = True,
    ) -> Dataset:
        """Export validated dataset to JSONL and Parquet with manifest and SHA-256 checksum."""
        dataset = await session.get(Dataset, dataset_id)
        if dataset is None:
            raise ValueError(f"Dataset {dataset_id} not found")

        if dataset.status not in ("validated", "published"):
            raise ValueError(f"Dataset {dataset_id} must be validated before export (status={dataset.status})")

        if require_human_approval:
            await self.approval_service.assert_approved(
                session,
                resource_type="dataset",
                resource_id=dataset.id,
                approval_type=ApprovalType.DATASET_PUBLISH,
            )

        stmt = (
            select(DatasetItem, TrainingExample)
            .join(TrainingExample, DatasetItem.training_example_id == TrainingExample.id)
            .where(DatasetItem.dataset_id == dataset.id)
        )
        rows = (await session.execute(stmt)).all()

        # Defense-in-depth license verification at export boundary
        for _item, ex in rows:
            if ex.license_category != LicenseCategory.TRAINING_ELIGIBLE.value:
                raise ValueError(f"Blocked export: training example {ex.id} has license {ex.license_category}")

        jsonl_lines = [format_jsonl_record(ex, item.split) for item, ex in rows]
        jsonl_bytes = ("\n".join(jsonl_lines) + "\n").encode("utf-8")

        table = pa.table(
            {
                "id": [ex.id for _item, ex in rows],
                "split": [item.split for item, _ex in rows],
                "example_type": [ex.example_type for _item, ex in rows],
                "domain_code": [ex.domain_code for _item, ex in rows],
                "prompt": [ex.prompt for _item, ex in rows],
                "completion": [ex.completion for _item, ex in rows],
                "source_url": [ex.source_url for _item, ex in rows],
                "license_category": [ex.license_category for _item, ex in rows],
                "quality_score": [ex.quality_score for _item, ex in rows],
                "generation_trace": [json.dumps(ex.generation_trace) for _item, ex in rows],
            }
        )
        pq_buffer = io.BytesIO()
        pq.write_table(table, pq_buffer, compression="zstd")
        parquet_bytes = pq_buffer.getvalue()

        base_key = f"datasets/{dataset.id}/{dataset.version}"
        jsonl_uri = await self.storage.put_bytes(
            f"{base_key}/data.jsonl", jsonl_bytes, content_type="application/x-ndjson"
        )
        parquet_uri = await self.storage.put_bytes(
            f"{base_key}/data.parquet", parquet_bytes, content_type="application/vnd.apache.parquet"
        )

        combined_sha = hashlib.sha256(jsonl_bytes + parquet_bytes).hexdigest()
        manifest = {
            **dataset.manifest_json,
            "dataset_id": dataset.id,
            "name": dataset.name,
            "version": dataset.version,
            "dataset_kind": dataset.dataset_kind,
            "item_count": len(rows),
            "published_by": actor,
            "published_at": datetime.now(UTC).isoformat(),
            "artifacts": {
                "jsonl": {"uri": jsonl_uri, "sha256": compute_sha256(jsonl_bytes), "bytes": len(jsonl_bytes)},
                "parquet": {"uri": parquet_uri, "sha256": compute_sha256(parquet_bytes), "bytes": len(parquet_bytes)},
            },
        }
        await self.storage.put_bytes(
            f"{base_key}/manifest.json",
            json.dumps(manifest, indent=2).encode("utf-8"),
            content_type="application/json",
        )

        dataset.export_uri_jsonl = jsonl_uri
        dataset.export_uri_parquet = parquet_uri
        dataset.checksum_sha256 = combined_sha
        dataset.manifest_json = manifest
        dataset.status = "published"
        await session.commit()
        await session.refresh(dataset)
        return dataset
