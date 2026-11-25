"""Deterministic local garment visualization tools that do not require a diffusion model."""

from __future__ import annotations

import math

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from fashionlab.core import load_image
from fashionlab.core.requests import ImageSource
from fashionlab.garments.contracts import GarmentEditResult, MaterialVisualization


def _parse_hex(value: str) -> tuple[int, int, int]:
    text = value.strip().lstrip("#")
    if len(text) != 6:
        raise ValueError("color must be a 6-digit HEX value")
    try:
        return tuple(int(text[index : index + 2], 16) for index in (0, 2, 4))  # type: ignore[return-value]
    except ValueError as exc:
        raise ValueError("color must be a valid 6-digit HEX value") from exc


def _prepare_mask(mask: ImageSource | None, size: tuple[int, int]) -> Image.Image:
    if mask is None:
        return Image.new("L", size, 255)
    loaded = load_image(mask, mode="L").image
    if loaded.size != size:
        loaded = loaded.resize(size, Image.Resampling.NEAREST)
    return loaded


def recolor_garment(
    image: ImageSource, color_hex: str, *, mask: ImageSource | None = None, strength: float = 0.9
) -> GarmentEditResult:
    if not 0.0 <= strength <= 1.0:
        raise ValueError("strength must be between 0 and 1")
    source = load_image(image, mode="RGBA").image
    target = _parse_hex(color_hex)
    grayscale = ImageOps.grayscale(source.convert("RGB"))
    tinted = ImageOps.colorize(
        grayscale, black=tuple(max(0, int(channel * 0.08)) for channel in target), white=target
    ).convert("RGBA")
    tinted.putalpha(source.getchannel("A"))
    blended = Image.blend(source, tinted, strength)
    selection = _prepare_mask(mask, source.size)
    result = Image.composite(blended, source, selection)
    return GarmentEditResult(
        result,
        "recolor",
        metadata={"color_hex": f"#{color_hex.strip().lstrip('#').upper()}", "strength": strength},
    )


def _texture(size: tuple[int, int], material: MaterialVisualization) -> Image.Image:
    width, height = size
    texture = Image.new("L", size, 128)
    draw = ImageDraw.Draw(texture)
    if material is MaterialVisualization.DENIM:
        for x in range(-height, width, 8):
            draw.line((x, 0, x + height, height), fill=165, width=2)
            draw.line((x + 4, 0, x + height + 4, height), fill=95, width=1)
    elif material is MaterialVisualization.KNIT:
        for y in range(0, height, 10):
            for x in range(0, width, 10):
                draw.arc((x, y, x + 8, y + 12), 0, 180, fill=175, width=2)
    elif material is MaterialVisualization.LEATHER:
        for y in range(0, height, 6):
            for x in range((y // 6) % 2 * 3, width, 7):
                value = 110 + ((x * 13 + y * 7) % 50)
                draw.point((x, y), fill=value)
        texture = texture.filter(ImageFilter.GaussianBlur(1.2))
    elif material is MaterialVisualization.SUEDE:
        for y in range(height):
            for x in range(0, width, 3):
                draw.point((x, y), fill=105 + ((x * 17 + y * 23) % 48))
        texture = texture.filter(ImageFilter.GaussianBlur(0.7))
    elif material is MaterialVisualization.SATIN:
        for x in range(width):
            value = int(110 + 70 * (0.5 + 0.5 * math.sin(x / 18.0)))
            draw.line((x, 0, x, height), fill=value)
        texture = texture.filter(ImageFilter.GaussianBlur(5))
    elif material is MaterialVisualization.METALLIC:
        for x in range(width):
            value = int(90 + 130 * (0.5 + 0.5 * math.sin(x / 9.0)))
            draw.line((x, 0, x, height), fill=value)
        texture = texture.filter(ImageFilter.GaussianBlur(2))
    else:  # cotton
        for y in range(0, height, 5):
            draw.line((0, y, width, y), fill=140 if (y // 5) % 2 else 118, width=1)
    return texture


def visualize_material(
    image: ImageSource,
    material: MaterialVisualization,
    *,
    mask: ImageSource | None = None,
    strength: float = 0.35,
) -> GarmentEditResult:
    if not 0.0 <= strength <= 1.0:
        raise ValueError("strength must be between 0 and 1")
    source = load_image(image, mode="RGBA").image
    tex = _texture(source.size, material)
    overlay = Image.merge("RGBA", (tex, tex, tex, source.getchannel("A")))
    if material in {MaterialVisualization.SATIN, MaterialVisualization.METALLIC}:
        candidate = ImageChops.screen(source, overlay)
    else:
        candidate = ImageChops.multiply(source, overlay)
        candidate = ImageEnhance.Brightness(candidate).enhance(1.6)
    blended = Image.blend(source, candidate, strength)
    result = Image.composite(blended, source, _prepare_mask(mask, source.size))
    return GarmentEditResult(
        result,
        "material_visualization",
        warnings=[
            "Material mode is an AI/visual styling preview, not a physical material simulation."
        ],
        metadata={"material": material.value, "strength": strength},
    )


def apply_pattern(
    image: ImageSource,
    pattern: ImageSource,
    *,
    mask: ImageSource | None = None,
    scale: float = 1.0,
    rotation: float = 0.0,
    position_x: int = 0,
    position_y: int = 0,
    opacity: float = 0.75,
) -> GarmentEditResult:
    if not math.isfinite(scale) or not math.isfinite(rotation):
        raise ValueError("scale and rotation must be finite")
    if scale <= 0:
        raise ValueError("scale must be greater than zero")
    if not 0.0 <= opacity <= 1.0:
        raise ValueError("opacity must be between 0 and 1")
    source = load_image(image, mode="RGBA").image
    tile = load_image(pattern, mode="RGBA").image
    new_size = (max(1, round(tile.width * scale)), max(1, round(tile.height * scale)))
    if max(new_size) > 8192 or new_size[0] * new_size[1] > 16_000_000:
        raise ValueError("scaled pattern exceeds the safe image size limit")
    if (source.width // new_size[0] + 3) * (source.height // new_size[1] + 3) > 100_000:
        raise ValueError("pattern repeat count exceeds the safe workload limit")
    tile = tile.resize(new_size, Image.Resampling.LANCZOS).rotate(
        rotation, expand=True, resample=Image.Resampling.BICUBIC
    )
    canvas = Image.new("RGBA", source.size, (0, 0, 0, 0))
    start_x = position_x % max(1, tile.width) - tile.width
    start_y = position_y % max(1, tile.height) - tile.height
    for y in range(start_y, source.height + tile.height, tile.height):
        for x in range(start_x, source.width + tile.width, tile.width):
            canvas.alpha_composite(tile, (x, y))
    canvas.putalpha(canvas.getchannel("A").point(lambda value: int(value * opacity)))
    candidate = Image.alpha_composite(source, canvas)
    candidate.putalpha(source.getchannel("A"))
    result = Image.composite(candidate, source, _prepare_mask(mask, source.size))
    return GarmentEditResult(
        result,
        "pattern",
        metadata={
            "scale": scale,
            "rotation": rotation,
            "position": [position_x, position_y],
            "opacity": opacity,
            "repeat": True,
        },
    )
