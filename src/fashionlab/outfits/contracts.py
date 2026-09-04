"""Outfit-composer contracts for FashionLab Milestone 25."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from PIL import Image

from fashionlab.core.requests import GarmentCategory, ImageSource
from fashionlab.core.responses import GenerationResponse


class OutfitSlot(StrEnum):
    ONE_PIECE = "one_piece"
    BASE_TOP = "base_top"
    BOTTOM = "bottom"
    OUTERWEAR = "outerwear"
    SHOES = "shoes"
    BAG = "bag"
    ACCESSORY = "accessory"


class OutfitStrategy(StrEnum):
    AUTO = "auto"
    NATIVE = "native"
    SEQUENTIAL_PREVIEW = "sequential_preview"


_SLOT_ORDER = {
    OutfitSlot.ONE_PIECE: 10,
    OutfitSlot.BASE_TOP: 20,
    OutfitSlot.BOTTOM: 30,
    OutfitSlot.OUTERWEAR: 40,
    OutfitSlot.SHOES: 50,
    OutfitSlot.BAG: 60,
    OutfitSlot.ACCESSORY: 70,
}


_DEFAULT_CATEGORY = {
    OutfitSlot.ONE_PIECE: GarmentCategory.DRESS,
    OutfitSlot.BASE_TOP: GarmentCategory.TOP,
    OutfitSlot.BOTTOM: GarmentCategory.BOTTOM,
    OutfitSlot.OUTERWEAR: GarmentCategory.JACKET,
    OutfitSlot.SHOES: GarmentCategory.SHOES,
    OutfitSlot.BAG: GarmentCategory.BAG,
    OutfitSlot.ACCESSORY: GarmentCategory.ACCESSORY,
}


@dataclass(frozen=True, slots=True)
class OutfitLayer:
    image: ImageSource
    slot: OutfitSlot
    category: GarmentCategory | None = None
    label: str = ""

    @property
    def resolved_category(self) -> GarmentCategory:
        return self.category or _DEFAULT_CATEGORY[self.slot]

    @property
    def order(self) -> int:
        return _SLOT_ORDER[self.slot]


@dataclass(frozen=True, slots=True)
class OutfitStage:
    index: int
    slot: OutfitSlot
    category: GarmentCategory
    provider_id: str
    seed: int | None
    image: Image.Image
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class OutfitCompositionResult:
    strategy: OutfitStrategy
    final_response: GenerationResponse
    stages: tuple[OutfitStage, ...]
    warnings: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
