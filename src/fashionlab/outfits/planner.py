"""Layer validation and ordering for outfit composition."""

from __future__ import annotations

from fashionlab.core.exceptions import ValidationError
from fashionlab.outfits.contracts import OutfitLayer, OutfitSlot


def plan_layers(layers: tuple[OutfitLayer, ...]) -> tuple[OutfitLayer, ...]:
    if not 2 <= len(layers) <= 8:
        raise ValidationError("outfit composer requires between 2 and 8 garments")
    slots = [item.slot for item in layers]
    if len(set(slots)) != len(slots):
        raise ValidationError("each outfit slot may be used only once")
    if OutfitSlot.ONE_PIECE in slots and (
        OutfitSlot.BASE_TOP in slots or OutfitSlot.BOTTOM in slots
    ):
        raise ValidationError(
            "one-piece garments cannot be combined with base-top/bottom slots in one composition"
        )
    return tuple(sorted(layers, key=lambda item: item.order))
