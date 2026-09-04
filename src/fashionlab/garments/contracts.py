"""Contracts for non-destructive garment design tools."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from PIL import Image


class MaterialVisualization(StrEnum):
    COTTON = "cotton"
    LEATHER = "leather"
    DENIM = "denim"
    SATIN = "satin"
    SUEDE = "suede"
    KNIT = "knit"
    METALLIC = "metallic"


@dataclass(slots=True)
class GarmentEditResult:
    image: Image.Image
    operation: str
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, object] = field(default_factory=dict)
