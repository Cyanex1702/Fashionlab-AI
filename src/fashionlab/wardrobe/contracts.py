"""Persistent wardrobe contracts for local garment organization."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


def _utc_now() -> datetime:
    return datetime.now(UTC)


class WardrobeCategory(StrEnum):
    TOP = "top"
    BOTTOM = "bottom"
    DRESS = "dress"
    ONE_PIECE = "one_piece"
    JACKET = "jacket"
    COAT = "coat"
    SHOES = "shoes"
    BAG = "bag"
    ACCESSORY = "accessory"
    OTHER = "other"
    UNKNOWN = "unknown"


class Season(StrEnum):
    SPRING = "spring"
    SUMMER = "summer"
    AUTUMN = "autumn"
    WINTER = "winter"
    ALL_SEASON = "all_season"
    UNKNOWN = "unknown"


class Formality(StrEnum):
    CASUAL = "casual"
    SMART_CASUAL = "smart_casual"
    BUSINESS = "business"
    FORMAL = "formal"
    SPORTS = "sports"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class GarmentAnalysis:
    """Editable machine-assisted metadata; estimates are deliberately labelled as such."""

    category_estimate: str = "unknown"
    dominant_color: str = "unknown"
    color_hex: str | None = None
    material_estimate: str = "unknown"
    pattern_estimate: str = "unknown"
    image_width: int = 0
    image_height: int = 0
    has_transparency: bool = False
    image_quality_notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["image_quality_notes"] = list(self.image_quality_notes)
        return payload


@dataclass(frozen=True, slots=True)
class WardrobeItem:
    id: str
    name: str
    image_path: str
    thumbnail_path: str
    category: WardrobeCategory = WardrobeCategory.UNKNOWN
    color: str = ""
    material: str = ""
    pattern: str = ""
    season: Season = Season.UNKNOWN
    formality: Formality = Formality.UNKNOWN
    brand: str = ""
    tags: tuple[str, ...] = ()
    notes: str = ""
    analysis: GarmentAnalysis = field(default_factory=GarmentAnalysis)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "image_path": self.image_path,
            "thumbnail_path": self.thumbnail_path,
            "category": self.category.value,
            "color": self.color,
            "material": self.material,
            "pattern": self.pattern,
            "season": self.season.value,
            "formality": self.formality.value,
            "brand": self.brand,
            "tags": list(self.tags),
            "notes": self.notes,
            "analysis": self.analysis.to_dict(),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


@dataclass(frozen=True, slots=True)
class StylingSuggestion:
    """Non-objective wardrobe suggestion with transparent heuristic labels."""

    request: str
    item_ids: tuple[str, ...]
    rationale: tuple[str, ...]
    color_harmony_estimate: str
    style_compatibility_estimate: str

    def to_dict(self) -> dict[str, object]:
        return {
            "request": self.request,
            "item_ids": list(self.item_ids),
            "rationale": list(self.rationale),
            "color_harmony_estimate": self.color_harmony_estimate,
            "style_compatibility_estimate": self.style_compatibility_estimate,
        }
