"""Batch/ecommerce contracts for FashionLab Milestone 24."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4

from fashionlab.core.requests import GarmentCategory, QualityPreset


def utc_now() -> datetime:
    return datetime.now(UTC)


class BatchMode(StrEnum):
    ONE_PERSON_MANY_GARMENTS = "one_person_many_garments"
    MANY_PEOPLE_ONE_GARMENT = "many_people_one_garment"
    CARTESIAN = "many_people_many_garments"
    PAIRED = "paired"
    MANIFEST = "manifest"


class BatchStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL_FAILED = "partial_failed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(slots=True)
class BatchItem:
    id: str
    person_path: str
    garment_path: str
    person_name: str
    garment_name: str
    category: GarmentCategory
    model: str = "auto"
    quality: QualityPreset = QualityPreset.AUTO
    seed: int | None = None
    variations: int = 1
    output_name: str | None = None
    job_id: str | None = None
    status: str = "pending"
    worker_id: str | None = None
    device: str | None = None
    outputs: list[str] = field(default_factory=list)
    error: dict[str, Any] | None = None
    provider_id: str | None = None
    provider_revision: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "person_path": self.person_path,
            "garment_path": self.garment_path,
            "person_name": self.person_name,
            "garment_name": self.garment_name,
            "category": self.category.value,
            "model": self.model,
            "quality": self.quality.value,
            "seed": self.seed,
            "variations": self.variations,
            "output_name": self.output_name,
            "job_id": self.job_id,
            "status": self.status,
            "worker_id": self.worker_id,
            "device": self.device,
            "outputs": list(self.outputs),
            "error": self.error,
            "provider_id": self.provider_id,
            "provider_revision": self.provider_revision,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BatchItem:
        return cls(
            id=str(data["id"]),
            person_path=str(data["person_path"]),
            garment_path=str(data["garment_path"]),
            person_name=str(data.get("person_name", "person")),
            garment_name=str(data.get("garment_name", "garment")),
            category=GarmentCategory(str(data.get("category", "auto"))),
            model=str(data.get("model", "auto")),
            quality=QualityPreset(str(data.get("quality", "auto"))),
            seed=data.get("seed"),
            variations=int(data.get("variations", 1)),
            output_name=data.get("output_name"),
            job_id=data.get("job_id"),
            status=str(data.get("status", "pending")),
            worker_id=data.get("worker_id"),
            device=data.get("device"),
            outputs=[str(value) for value in data.get("outputs", [])],
            error=data.get("error"),
            provider_id=data.get("provider_id"),
            provider_revision=data.get("provider_revision"),
        )


@dataclass(slots=True)
class BatchRun:
    id: str
    mode: BatchMode
    items: list[BatchItem]
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)
    cancelled: bool = False

    @property
    def status(self) -> BatchStatus:
        if self.cancelled and all(
            item.status in {"cancelled", "completed", "failed"} for item in self.items
        ):
            return BatchStatus.CANCELLED
        statuses = [item.status for item in self.items]
        if statuses and all(value == "completed" for value in statuses):
            return BatchStatus.COMPLETED
        if statuses and all(value in {"failed", "cancelled"} for value in statuses):
            return BatchStatus.FAILED if not self.cancelled else BatchStatus.CANCELLED
        if any(value == "completed" for value in statuses) and any(
            value in {"failed", "cancelled"} for value in statuses
        ):
            return BatchStatus.PARTIAL_FAILED
        if any(value not in {"pending", "queued"} for value in statuses):
            return BatchStatus.RUNNING
        return BatchStatus.QUEUED

    def to_dict(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for item in self.items:
            counts[item.status] = counts.get(item.status, 0) + 1
        return {
            "id": self.id,
            "mode": self.mode.value,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "cancelled": self.cancelled,
            "total": len(self.items),
            "counts": counts,
            "items": [item.to_dict() for item in self.items],
        }

    @classmethod
    def new(cls, mode: BatchMode, items: list[BatchItem]) -> BatchRun:
        return cls(id=uuid4().hex, mode=mode, items=items)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BatchRun:
        return cls(
            id=str(data["id"]),
            mode=BatchMode(str(data["mode"])),
            items=[BatchItem.from_dict(value) for value in data.get("items", [])],
            created_at=datetime.fromisoformat(str(data["created_at"])),
            updated_at=datetime.fromisoformat(str(data["updated_at"])),
            cancelled=bool(data.get("cancelled", False)),
        )


@dataclass(frozen=True, slots=True)
class BatchCsvRow:
    person: Path
    garment: Path
    category: GarmentCategory
    model: str = "auto"
    quality: QualityPreset = QualityPreset.AUTO
    seed: int | None = None
    variations: int = 1
    output_name: str | None = None
