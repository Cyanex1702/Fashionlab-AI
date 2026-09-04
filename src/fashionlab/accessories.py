"""Accessory visualization helpers."""

from __future__ import annotations

from fashionlab.core.requests import AccessoryCategory


def accessory_prompt(category: AccessoryCategory, *, fit_strength: float = 0.85) -> str:
    detail = {
        AccessoryCategory.GLASSES: "Place the reference glasses naturally on the person's face with plausible scale and temple alignment.",
        AccessoryCategory.HAT: "Place the reference hat naturally on the person's head while preserving hair and face identity.",
        AccessoryCategory.JEWELRY: "Add the reference jewelry at the anatomically appropriate location with realistic scale and reflections.",
        AccessoryCategory.BAG: "Add the reference bag naturally to the person, preserving the bag's shape, logo, texture and proportions.",
        AccessoryCategory.WATCH: "Place the reference watch on a visible wrist with realistic scale and orientation.",
        AccessoryCategory.SCARF: "Style the reference scarf naturally around the neck/shoulders while preserving its pattern and material.",
        AccessoryCategory.SHOES: "Replace or add footwear using the reference shoes, preserving their design while matching perspective and foot placement.",
    }[category]
    return (
        f"Accessory visualization. {detail} Preserve the person's face, body, clothing and background unless occlusion is required. "
        f"Prioritize accessory identity and product details. Fit guidance strength: {fit_strength:.2f}."
    )
