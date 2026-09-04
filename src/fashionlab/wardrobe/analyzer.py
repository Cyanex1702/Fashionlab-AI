"""Dependency-light garment image analysis used for editable wardrobe metadata."""

from __future__ import annotations

from collections import Counter

from PIL import Image, ImageStat

from fashionlab.core import load_image
from fashionlab.core.requests import ImageSource
from fashionlab.wardrobe.contracts import GarmentAnalysis

_PALETTE: dict[str, tuple[int, int, int]] = {
    "black": (24, 24, 24),
    "white": (238, 238, 238),
    "gray": (128, 128, 128),
    "red": (190, 55, 50),
    "orange": (220, 120, 40),
    "yellow": (220, 190, 55),
    "green": (65, 135, 75),
    "blue": (55, 95, 175),
    "navy": (35, 50, 90),
    "purple": (120, 75, 145),
    "pink": (215, 135, 155),
    "brown": (115, 80, 55),
    "cream": (226, 215, 185),
    "beige": (190, 170, 135),
}


def _nearest_color(rgb: tuple[int, int, int]) -> str:
    return min(
        _PALETTE,
        key=lambda name: sum((rgb[index] - _PALETTE[name][index]) ** 2 for index in range(3)),
    )


def _dominant_rgb(image: Image.Image) -> tuple[int, int, int]:
    sample = image.convert("RGB")
    sample.thumbnail((96, 96))
    quantized = sample.quantize(colors=8).convert("RGB")
    flattened = (
        quantized.get_flattened_data()
        if hasattr(quantized, "get_flattened_data")
        else quantized.getdata()
    )
    counts = Counter(flattened)
    return counts.most_common(1)[0][0]


def _category_estimate(hint: str) -> str:
    text = hint.casefold().replace("-", " ").replace("_", " ")
    rules = (
        ("jacket", "jacket"),
        ("blazer", "jacket"),
        ("coat", "coat"),
        ("dress", "dress"),
        ("gown", "dress"),
        ("pants", "bottom"),
        ("trouser", "bottom"),
        ("jeans", "bottom"),
        ("skirt", "bottom"),
        ("shirt", "top"),
        ("tee", "top"),
        ("top", "top"),
        ("sweater", "top"),
        ("shoe", "shoes"),
        ("sneaker", "shoes"),
        ("boot", "shoes"),
        ("bag", "bag"),
        ("purse", "bag"),
    )
    return next((category for token, category in rules if token in text), "unknown")


def analyze_garment(source: ImageSource, *, hint: str = "") -> GarmentAnalysis:
    loaded = load_image(source, mode="RGBA")
    image = loaded.image
    rgb = image.convert("RGB")
    dominant = _dominant_rgb(rgb)
    color_name = _nearest_color(dominant)
    grayscale = rgb.convert("L")
    stat = ImageStat.Stat(grayscale)
    stddev = float(stat.stddev[0]) if stat.stddev else 0.0

    pattern = "solid/low-contrast estimate" if stddev < 32 else "textured/patterned estimate"
    quality: list[str] = []
    width, height = image.size
    if min(width, height) < 512:
        quality.append(
            "Low resolution for high-quality generation; consider a larger garment image."
        )
    if width / max(1, height) > 2.5 or height / max(1, width) > 3.5:
        quality.append("Unusual aspect ratio; verify the garment is not tightly cropped.")
    alpha = image.getchannel("A")
    has_transparency = alpha.getextrema()[0] < 255
    # Material cannot be inferred reliably from simple pixels, so keep the estimate explicitly unknown.
    material = "unknown"
    return GarmentAnalysis(
        category_estimate=_category_estimate(hint or loaded.source_name or ""),
        dominant_color=color_name,
        color_hex="#{:02X}{:02X}{:02X}".format(*dominant),
        material_estimate=material,
        pattern_estimate=pattern,
        image_width=width,
        image_height=height,
        has_transparency=has_transparency,
        image_quality_notes=tuple(quality),
    )
