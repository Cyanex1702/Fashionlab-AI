"""Typed benchmark records for FashionLab hardware and model performance runs."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4


class BenchmarkKind(StrEnum):
    """Benchmark families kept separate so microbenchmarks are not called model inference."""

    SYSTEM = "system"
    MODEL_TRYON = "model_tryon"


class BenchmarkStatus(StrEnum):
    """Outcome for one benchmark case."""

    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class BenchmarkResolution:
    """Internal model/preprocess resolution used for one benchmark case."""

    width: int
    height: int

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("benchmark resolution dimensions must be positive")

    @property
    def label(self) -> str:
        return f"{self.width}x{self.height}"

    @classmethod
    def parse(cls, value: str) -> BenchmarkResolution:
        normalized = value.strip().lower().replace("×", "x")
        try:
            width_text, height_text = normalized.split("x", maxsplit=1)
            return cls(int(width_text), int(height_text))
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"invalid benchmark resolution {value!r}; expected WIDTHxHEIGHT"
            ) from exc


STANDARD_TRYON_RESOLUTIONS = (
    BenchmarkResolution(512, 768),
    BenchmarkResolution(768, 1024),
    BenchmarkResolution(1024, 1536),
)


@dataclass(frozen=True, slots=True)
class BenchmarkCaseResult:
    """Objective measurements and status for one benchmark workload."""

    name: str
    status: BenchmarkStatus
    resolution: BenchmarkResolution | None = None
    precision: str | None = None
    iterations: int = 0
    outputs: int = 0
    total_seconds: float | None = None
    seconds_per_image: float | None = None
    peak_vram_bytes: int | None = None
    error: str | None = None
    metadata: dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status.value,
            "resolution": None if self.resolution is None else self.resolution.label,
            "precision": self.precision,
            "iterations": self.iterations,
            "outputs": self.outputs,
            "total_seconds": self.total_seconds,
            "seconds_per_image": self.seconds_per_image,
            "peak_vram_bytes": self.peak_vram_bytes,
            "error": self.error,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True, slots=True)
class BenchmarkRun:
    """Portable benchmark record suitable for JSON persistence and API/UI surfaces."""

    kind: BenchmarkKind
    hardware: dict[str, object]
    recommendation: dict[str, object]
    cases: tuple[BenchmarkCaseResult, ...]
    provider_id: str | None = None
    provider_revision: str | None = None
    model_load_seconds: float | None = None
    notes: tuple[str, ...] = ()
    run_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def passed_cases(self) -> tuple[BenchmarkCaseResult, ...]:
        return tuple(case for case in self.cases if case.status is BenchmarkStatus.PASSED)

    @property
    def failed_cases(self) -> tuple[BenchmarkCaseResult, ...]:
        return tuple(case for case in self.cases if case.status is BenchmarkStatus.FAILED)

    @property
    def supported_resolutions(self) -> tuple[str, ...]:
        """Return only resolutions that completed real model inference successfully."""

        if self.kind is not BenchmarkKind.MODEL_TRYON:
            return ()
        return tuple(
            case.resolution.label for case in self.passed_cases if case.resolution is not None
        )

    @property
    def average_seconds_per_image(self) -> float | None:
        if self.kind is not BenchmarkKind.MODEL_TRYON:
            return None
        values = [
            case.seconds_per_image
            for case in self.passed_cases
            if case.seconds_per_image is not None
        ]
        return None if not values else sum(values) / len(values)

    @property
    def peak_vram_bytes(self) -> int | None:
        if self.kind is not BenchmarkKind.MODEL_TRYON:
            return None
        values = [
            case.peak_vram_bytes for case in self.passed_cases if case.peak_vram_bytes is not None
        ]
        return None if not values else max(values)

    @property
    def stability(self) -> dict[str, object]:
        attempted = len([case for case in self.cases if case.status is not BenchmarkStatus.SKIPPED])
        passed = len(self.passed_cases)
        return {
            "passed_cases": passed,
            "attempted_cases": attempted,
            "pass_rate": None if attempted == 0 else passed / attempted,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "created_at": self.created_at.isoformat(),
            "kind": self.kind.value,
            "provider_id": self.provider_id,
            "provider_revision": self.provider_revision,
            "model_load_seconds": self.model_load_seconds,
            "hardware": dict(self.hardware),
            "recommendation": dict(self.recommendation),
            "summary": {
                "model_inference_measured": self.kind is BenchmarkKind.MODEL_TRYON,
                "average_seconds_per_image": self.average_seconds_per_image,
                "peak_vram_bytes": self.peak_vram_bytes,
                "supported_resolutions": list(self.supported_resolutions),
                "stability": self.stability,
            },
            "cases": [case.to_dict() for case in self.cases],
            "notes": list(self.notes),
        }
