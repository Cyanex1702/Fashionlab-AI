"""Transparent, local wardrobe styling suggestions."""

from __future__ import annotations

from fashionlab.wardrobe.contracts import (
    Formality,
    StylingSuggestion,
    WardrobeCategory,
    WardrobeItem,
)

_NEUTRALS = {"black", "white", "gray", "cream", "beige", "navy", "brown"}


def suggest_outfit(items: tuple[WardrobeItem, ...], request: str) -> StylingSuggestion:
    """Choose a small compatible set with labelled heuristic estimates, not objective fashion scores."""

    if not items:
        return StylingSuggestion(
            request, (), ("Your wardrobe is empty.",), "not available", "not available"
        )
    query = request.casefold()
    desired_formality = None
    if "smart casual" in query:
        desired_formality = Formality.SMART_CASUAL
    elif "formal" in query:
        desired_formality = Formality.FORMAL
    elif "business" in query or "office" in query:
        desired_formality = Formality.BUSINESS
    elif "casual" in query:
        desired_formality = Formality.CASUAL

    ranked = list(items)
    if desired_formality is not None:
        ranked.sort(key=lambda item: item.formality is not desired_formality)

    selected: list[WardrobeItem] = []
    for family in (
        {WardrobeCategory.TOP, WardrobeCategory.JACKET, WardrobeCategory.COAT},
        {WardrobeCategory.BOTTOM, WardrobeCategory.DRESS, WardrobeCategory.ONE_PIECE},
        {WardrobeCategory.SHOES},
        {WardrobeCategory.BAG, WardrobeCategory.ACCESSORY},
    ):
        candidate = next(
            (item for item in ranked if item.category in family and item not in selected), None
        )
        if candidate is not None:
            selected.append(candidate)
    if not selected:
        selected = ranked[: min(3, len(ranked))]

    colors = {item.color.casefold() for item in selected if item.color}
    neutral_count = sum(color in _NEUTRALS for color in colors)
    color_estimate = (
        "likely easy to coordinate"
        if neutral_count >= max(1, len(colors) - 1)
        else "mixed palette; preview recommended"
    )
    if desired_formality is None:
        style_estimate = "general compatibility estimate"
    else:
        matches = sum(item.formality is desired_formality for item in selected)
        style_estimate = "strong heuristic match" if matches >= 2 else "partial heuristic match"
    rationale = tuple(
        [
            f"Selected {item.name} as a {item.category.value.replace('_', ' ')} option."
            for item in selected
        ]
        + ["These are styling suggestions, not objective fashion ratings."]
    )
    return StylingSuggestion(
        request, tuple(item.id for item in selected), rationale, color_estimate, style_estimate
    )
