"""Human-readable project and generation history contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class ProjectRecord:
    id: str
    name: str
    notes: str = ""
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def to_dict(self, *, generation_count: int | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.id,
            "name": self.name,
            "notes": self.notes,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
        if generation_count is not None:
            payload["generation_count"] = generation_count
        return payload


@dataclass(frozen=True, slots=True)
class ProjectOutput:
    index: int
    path: str
    thumbnail_path: str
    seed: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "path": self.path,
            "thumbnail_path": self.thumbnail_path,
            "seed": self.seed,
            "metadata": self.metadata,
        }


@dataclass(frozen=True, slots=True)
class GenerationRecord:
    id: str
    project_id: str
    task: str
    created_at: datetime
    provider_id: str
    provider_revision: str | None
    request: dict[str, Any]
    inputs: dict[str, str]
    outputs: tuple[ProjectOutput, ...]
    warnings: tuple[str, ...] = ()
    metrics: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    parent_generation_id: str | None = None
    branch_label: str | None = None
    reproduced_from: str | None = None
    duplicated_from: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "task": self.task,
            "created_at": self.created_at.isoformat(),
            "provider_id": self.provider_id,
            "provider_revision": self.provider_revision,
            "request": self.request,
            "inputs": self.inputs,
            "outputs": [output.to_dict() for output in self.outputs],
            "warnings": list(self.warnings),
            "metrics": self.metrics,
            "metadata": self.metadata,
            "parent_generation_id": self.parent_generation_id,
            "branch_label": self.branch_label,
            "reproduced_from": self.reproduced_from,
            "duplicated_from": self.duplicated_from,
        }
