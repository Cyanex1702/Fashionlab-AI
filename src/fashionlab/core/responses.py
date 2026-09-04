"""Typed generation response contracts independent of any AI framework."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime

from PIL import Image


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(slots=True)
class GeneratedImage:
    """One in-memory output image plus portable metadata."""

    image: Image.Image
    seed: int | None = None
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class GenerationMetrics:
    """Provider/runtime metrics captured when available."""

    total_seconds: float | None = None
    peak_vram_bytes: int | None = None
    model_load_seconds: float | None = None
    stages: Mapping[str, float] = field(default_factory=dict)


@dataclass(slots=True)
class GenerationResponse:
    """Normalized result returned by all model providers."""

    provider_id: str
    provider_revision: str | None
    outputs: list[GeneratedImage]
    metrics: GenerationMetrics = field(default_factory=GenerationMetrics)
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, object] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)

    @property
    def primary(self) -> GeneratedImage | None:
        """Return the first image when one exists."""

        return self.outputs[0] if self.outputs else None
