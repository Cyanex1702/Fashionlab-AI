"""Campaign Generator contracts for coherent multi-shot fashion productions."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from fashionlab.core.exceptions import ValidationError
from fashionlab.studio import (
    Framing,
    LensPreset,
    LightingPreset,
    ScenePreset,
    StudioRequest,
)


class CampaignConsistency(StrEnum):
    """How aggressively FashionLab carries visual context between campaign shots."""

    SHARED_SOURCES = "shared_sources"
    REFERENCE_CHAIN = "reference_chain"


@dataclass(frozen=True, slots=True)
class CampaignShot:
    """One directed shot in a campaign shot list."""

    name: str
    framing: Framing = Framing.FULL_BODY
    lens: LensPreset = LensPreset.MM85
    scene: ScenePreset | None = None
    lighting: LightingPreset | None = None
    camera_angle: str = "eye level"
    prompt: str = ""
    pose_image: object | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValidationError("campaign shot name must not be empty")


@dataclass(frozen=True, slots=True)
class CampaignRequest:
    """Shared campaign references plus an ordered Shot Director list."""

    base: StudioRequest
    shots: tuple[CampaignShot, ...]
    title: str = "Fashion campaign"
    consistency: CampaignConsistency = CampaignConsistency.REFERENCE_CHAIN
    base_seed: int | None = None

    def __post_init__(self) -> None:
        if not 1 <= len(self.shots) <= 24:
            raise ValidationError("campaign requires between 1 and 24 shots")
        names = [shot.name.casefold().strip() for shot in self.shots]
        if len(set(names)) != len(names):
            raise ValidationError("campaign shot names must be unique")
        if self.base_seed is not None and self.base_seed < 0:
            raise ValidationError("campaign base_seed must be non-negative")

    def studio_request_for(
        self,
        index: int,
        *,
        chained_reference: object | None = None,
    ) -> StudioRequest:
        shot = self.shots[index]
        base = self.base
        camera = replace(
            base.camera,
            lens=shot.lens,
            framing=shot.framing,
            angle=shot.camera_angle,
        )
        lighting = base.lighting
        if shot.lighting is not None:
            lighting = replace(lighting, preset=shot.lighting)
        seed_base = self.base_seed if self.base_seed is not None else base.seed
        seed = seed_base + index if seed_base is not None else None
        reference = base.reference_image
        if (
            self.consistency is CampaignConsistency.REFERENCE_CHAIN
            and chained_reference is not None
        ):
            reference = chained_reference
        return replace(
            base,
            scene=shot.scene or base.scene,
            camera=camera,
            lighting=lighting,
            pose_image=shot.pose_image if shot.pose_image is not None else base.pose_image,
            reference_image=reference,
            prompt=" ".join(value for value in (base.prompt.strip(), shot.prompt.strip()) if value),
            seed=seed,
            variations=1,
        )


@dataclass(frozen=True, slots=True)
class CampaignShotResult:
    index: int
    name: str
    status: str
    provider_id: str | None = None
    provider_revision: str | None = None
    seed: int | None = None
    output_path: str | None = None
    seconds: float | None = None
    peak_vram_bytes: int | None = None
    warnings: tuple[str, ...] = ()
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "name": self.name,
            "status": self.status,
            "provider_id": self.provider_id,
            "provider_revision": self.provider_revision,
            "seed": self.seed,
            "output_path": self.output_path,
            "seconds": self.seconds,
            "peak_vram_bytes": self.peak_vram_bytes,
            "warnings": list(self.warnings),
            "error": self.error,
        }


@dataclass(frozen=True, slots=True)
class CampaignRun:
    id: str
    title: str
    consistency: CampaignConsistency
    created_at: str
    shots: tuple[CampaignShotResult, ...]
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        run_id: str,
        request: CampaignRequest,
        shots: tuple[CampaignShotResult, ...],
        *,
        metadata: dict[str, Any] | None = None,
    ) -> CampaignRun:
        return cls(
            id=run_id,
            title=request.title,
            consistency=request.consistency,
            created_at=datetime.now(UTC).isoformat(),
            shots=shots,
            metadata=metadata or {},
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "consistency": self.consistency.value,
            "created_at": self.created_at,
            "shots": [shot.to_dict() for shot in self.shots],
            "metadata": self.metadata,
        }


DEFAULT_CAMPAIGN_SHOTS: tuple[CampaignShot, ...] = (
    CampaignShot(
        "Front", framing=Framing.FULL_BODY, lens=LensPreset.MM85, prompt="front-facing hero pose"
    ),
    CampaignShot(
        "Three-quarter",
        framing=Framing.THREE_QUARTER,
        lens=LensPreset.MM85,
        prompt="three-quarter fashion pose",
    ),
    CampaignShot(
        "Full body",
        framing=Framing.FULL_BODY,
        lens=LensPreset.MM50,
        prompt="full-body catalog composition",
    ),
    CampaignShot(
        "Sitting",
        framing=Framing.FULL_BODY,
        lens=LensPreset.MM50,
        prompt="natural seated fashion pose",
    ),
    CampaignShot(
        "Walking",
        framing=Framing.FULL_BODY,
        lens=LensPreset.MM50,
        prompt="walking campaign pose with natural motion",
    ),
    CampaignShot(
        "Profile", framing=Framing.THREE_QUARTER, lens=LensPreset.MM85, prompt="clean profile pose"
    ),
    CampaignShot(
        "Product detail",
        framing=Framing.BUST,
        lens=LensPreset.MM105,
        prompt="close product-detail emphasis on garment construction",
    ),
)
