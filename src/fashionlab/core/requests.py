"""Typed, framework-agnostic generation request contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, BinaryIO, TypeAlias

from PIL import Image

from fashionlab.core.exceptions import ValidationError

if TYPE_CHECKING:
    from fashionlab.controls import ControlCondition

ImageSource: TypeAlias = str | Path | bytes | bytearray | BinaryIO | Image.Image


class ModelTask(StrEnum):
    """Tasks understood by the FashionLab provider registry."""

    VIRTUAL_TRYON = "virtual_tryon"
    IMAGE_GENERATION = "image_generation"
    IMAGE_EDITING = "image_editing"
    INPAINTING = "inpainting"
    CONTROL = "control"
    PROCESSOR = "processor"
    VIRTUAL_TRYOFF = "virtual_tryoff"


class GarmentCategory(StrEnum):
    """Normalized garment categories exposed by provider capabilities."""

    AUTO = "auto"
    TOP = "top"
    BOTTOM = "bottom"
    DRESS = "dress"
    ONE_PIECE = "one_piece"
    JACKET = "jacket"
    COAT = "coat"
    ACCESSORY = "accessory"
    SHOES = "shoes"
    BAG = "bag"


class AccessoryCategory(StrEnum):
    """Accessory categories supported by reference-object editing providers."""

    GLASSES = "glasses"
    HAT = "hat"
    JEWELRY = "jewelry"
    BAG = "bag"
    WATCH = "watch"
    SCARF = "scarf"
    SHOES = "shoes"


class QualityPreset(StrEnum):
    """User-facing quality intent; provider/runtime mapping happens later."""

    FAST = "fast"
    BALANCED = "balanced"
    HIGH = "high"
    ULTRA = "ultra"
    AUTO = "auto"


@dataclass(frozen=True, slots=True, kw_only=True)
class GenerationRequest:
    """Common generation fields shared across current and future tasks."""

    task: ModelTask
    model_id: str = "auto"
    quality: QualityPreset = QualityPreset.AUTO
    seed: int | None = None
    variations: int = 1
    width: int | None = None
    height: int | None = None
    controls: tuple[ControlCondition, ...] = field(default_factory=tuple)
    options: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.model_id.strip():
            raise ValidationError("model_id must not be empty")
        if self.seed is not None and self.seed < 0:
            raise ValidationError("seed must be non-negative")
        if not 1 <= self.variations <= 8:
            raise ValidationError("variations must be between 1 and 8")
        if self.width is not None and self.width <= 0:
            raise ValidationError("width must be greater than zero")
        if self.height is not None and self.height <= 0:
            raise ValidationError("height must be greater than zero")
        if (self.width is None) != (self.height is None):
            raise ValidationError("width and height must be provided together")


@dataclass(frozen=True, slots=True, kw_only=True)
class TryOnRequest(GenerationRequest):
    """Person + garment virtual try-on request."""

    person: ImageSource
    garment: ImageSource
    category: GarmentCategory = GarmentCategory.AUTO
    identity_strength: float | None = None
    garment_fidelity: float | None = None
    task: ModelTask = field(default=ModelTask.VIRTUAL_TRYON, init=False)

    def __post_init__(self) -> None:
        GenerationRequest.__post_init__(self)
        for name, value in (
            ("identity_strength", self.identity_strength),
            ("garment_fidelity", self.garment_fidelity),
        ):
            if value is not None and not 0.0 <= value <= 1.0:
                raise ValidationError(f"{name} must be between 0.0 and 1.0")


@dataclass(frozen=True, slots=True, kw_only=True)
class OutfitGarment:
    """One ordered garment input for native multi-item virtual try-on providers."""

    image: ImageSource
    category: GarmentCategory
    label: str = ""


@dataclass(frozen=True, slots=True, kw_only=True)
class OutfitTryOnRequest(GenerationRequest):
    """Person + multiple garments request for providers with native layering support."""

    person: ImageSource
    garments: tuple[OutfitGarment, ...]
    task: ModelTask = field(default=ModelTask.VIRTUAL_TRYON, init=False)

    def __post_init__(self) -> None:
        GenerationRequest.__post_init__(self)
        if not 2 <= len(self.garments) <= 8:
            raise ValidationError("native outfit try-on requires between 2 and 8 garments")


@dataclass(frozen=True, slots=True, kw_only=True)
class TextImageRequest(GenerationRequest):
    """Text-driven image generation request used by future Create/Studio providers."""

    prompt: str
    reference_image: ImageSource | None = None
    negative_prompt: str | None = None
    task: ModelTask = field(default=ModelTask.IMAGE_GENERATION, init=False)

    def __post_init__(self) -> None:
        GenerationRequest.__post_init__(self)
        if not self.prompt.strip():
            raise ValidationError("prompt must not be empty")


@dataclass(frozen=True, slots=True, kw_only=True)
class ImageEditRequest(GenerationRequest):
    """Reference-image editing request for Studio and garment redesign providers."""

    prompt: str
    image: ImageSource
    reference_images: tuple[ImageSource, ...] = field(default_factory=tuple)
    negative_prompt: str | None = None
    task: ModelTask = field(default=ModelTask.IMAGE_EDITING, init=False)

    def __post_init__(self) -> None:
        GenerationRequest.__post_init__(self)
        if not self.prompt.strip():
            raise ValidationError("prompt must not be empty")
        if len(self.reference_images) > 3:
            raise ValidationError("at most 3 additional reference images are supported")


@dataclass(frozen=True, slots=True, kw_only=True)
class AccessoryTryOnRequest(ImageEditRequest):
    """Person + accessory reference edit used for capability-gated accessory visualization."""

    accessory_category: AccessoryCategory

    def __post_init__(self) -> None:
        ImageEditRequest.__post_init__(self)
        if len(self.reference_images) != 1:
            raise ValidationError("accessory try-on requires exactly one accessory reference image")


@dataclass(frozen=True, slots=True, kw_only=True)
class TryOffRequest(GenerationRequest):
    """Reconstruct a canonical garment image from a dressed-person photograph."""

    person: ImageSource
    category: GarmentCategory
    background: str = "white"
    task: ModelTask = field(default=ModelTask.VIRTUAL_TRYOFF, init=False)

    def __post_init__(self) -> None:
        GenerationRequest.__post_init__(self)
        if self.category not in {
            GarmentCategory.TOP,
            GarmentCategory.BOTTOM,
            GarmentCategory.DRESS,
            GarmentCategory.ONE_PIECE,
        }:
            raise ValidationError("try-off currently supports top, bottom, dress, or one_piece")
        if self.background not in {"white", "transparent", "catalog"}:
            raise ValidationError("try-off background must be white, transparent, or catalog")
