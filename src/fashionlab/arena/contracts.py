"""Model Arena result contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ArenaCandidateStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(slots=True)
class ArenaCandidate:
    blind_label: str
    provider_id: str
    status: ArenaCandidateStatus
    output_path: str | None = None
    provider_revision: str | None = None
    generation_seconds: float | None = None
    peak_vram_bytes: int | None = None
    model_load_seconds: float | None = None
    evaluation: dict[str, Any] | None = None
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    error: dict[str, str] | None = None

    def to_dict(self, *, reveal: bool = True) -> dict[str, Any]:
        payload = {
            "blind_label": self.blind_label,
            "status": self.status.value,
            "output_path": self.output_path,
            "provider_revision": self.provider_revision if reveal else None,
            "generation_seconds": self.generation_seconds,
            "peak_vram_bytes": self.peak_vram_bytes,
            "model_load_seconds": self.model_load_seconds,
            "evaluation": self.evaluation,
            "warnings": self.warnings,
            "metadata": self.metadata,
            "error": self.error,
        }
        payload["provider_id"] = self.provider_id if reveal else None
        return payload


@dataclass(slots=True)
class ArenaRun:
    id: str
    created_at: datetime
    category: str
    quality: str
    seed: int
    width: int | None
    height: int | None
    blind: bool
    evaluator_id: str
    candidates: list[ArenaCandidate]
    ranking: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self, *, reveal: bool = True) -> dict[str, Any]:
        return {
            "id": self.id,
            "created_at": self.created_at.isoformat(),
            "category": self.category,
            "quality": self.quality,
            "seed": self.seed,
            "width": self.width,
            "height": self.height,
            "blind": self.blind,
            "evaluator_id": self.evaluator_id,
            "candidates": [candidate.to_dict(reveal=reveal) for candidate in self.candidates],
            "ranking": self.ranking,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ArenaRun:
        return cls(
            id=str(payload["id"]),
            created_at=datetime.fromisoformat(str(payload["created_at"])),
            category=str(payload["category"]),
            quality=str(payload["quality"]),
            seed=int(payload["seed"]),
            width=int(payload["width"]) if payload.get("width") is not None else None,
            height=int(payload["height"]) if payload.get("height") is not None else None,
            blind=bool(payload.get("blind", True)),
            evaluator_id=str(payload.get("evaluator_id", "auto")),
            candidates=[
                ArenaCandidate(
                    blind_label=str(item["blind_label"]),
                    provider_id=str(item.get("provider_id") or "unknown"),
                    status=ArenaCandidateStatus(str(item["status"])),
                    output_path=item.get("output_path"),
                    provider_revision=item.get("provider_revision"),
                    generation_seconds=item.get("generation_seconds"),
                    peak_vram_bytes=item.get("peak_vram_bytes"),
                    model_load_seconds=item.get("model_load_seconds"),
                    evaluation=item.get("evaluation"),
                    warnings=list(item.get("warnings", [])),
                    metadata=dict(item.get("metadata", {})),
                    error=item.get("error"),
                )
                for item in payload.get("candidates", [])
            ],
            ranking=list(payload.get("ranking", [])),
            notes=list(payload.get("notes", [])),
        )
