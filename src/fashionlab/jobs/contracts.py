"""Thread-safe, framework-independent local job contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


def utc_now() -> datetime:
    return datetime.now(UTC)


class JobStatus(StrEnum):
    QUEUED = "queued"
    LOADING_MODEL = "loading_model"
    PREPROCESSING = "preprocessing"
    GENERATING = "generating"
    POSTPROCESSING = "postprocessing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


TERMINAL_STATUSES = frozenset({JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED})


@dataclass(slots=True)
class JobRecord:
    id: str
    kind: str
    status: JobStatus = JobStatus.QUEUED
    progress: float = 0.0
    message: str | None = None
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    cancellation_requested: bool = False
    worker_id: str | None = None
    device: str | None = None
    result: dict[str, Any] | None = None
    error: dict[str, Any] | None = None

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> JobRecord:
        """Rehydrate a persisted local job record for crash recovery/history."""

        def parse_time(value: object) -> datetime | None:
            if not isinstance(value, str) or not value:
                return None
            return datetime.fromisoformat(value)

        created_at = parse_time(payload.get("created_at")) or utc_now()
        updated_at = parse_time(payload.get("updated_at")) or created_at
        return cls(
            id=str(payload["id"]),
            kind=str(payload.get("kind", "unknown")),
            status=JobStatus(str(payload.get("status", JobStatus.FAILED.value))),
            progress=float(payload.get("progress", 0.0)),
            message=str(payload["message"]) if payload.get("message") is not None else None,
            created_at=created_at,
            updated_at=updated_at,
            started_at=parse_time(payload.get("started_at")),
            finished_at=parse_time(payload.get("finished_at")),
            cancellation_requested=bool(payload.get("cancellation_requested", False)),
            worker_id=str(payload["worker_id"]) if payload.get("worker_id") is not None else None,
            device=str(payload["device"]) if payload.get("device") is not None else None,
            result=dict(payload["result"]) if isinstance(payload.get("result"), dict) else None,
            error=dict(payload["error"]) if isinstance(payload.get("error"), dict) else None,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "status": self.status.value,
            "progress": round(self.progress, 4),
            "message": self.message,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "cancellation_requested": self.cancellation_requested,
            "worker_id": self.worker_id,
            "device": self.device,
            "result": self.result,
            "error": self.error,
        }
