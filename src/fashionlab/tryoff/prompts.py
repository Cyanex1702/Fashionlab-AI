from __future__ import annotations

from fashionlab.core.requests import GarmentCategory


def tryoff_prompt(category: GarmentCategory, background: str = "white") -> str:
    label = {
        GarmentCategory.TOP: "upper-body garment",
        GarmentCategory.BOTTOM: "lower-body garment",
        GarmentCategory.DRESS: "dress",
        GarmentCategory.ONE_PIECE: "one-piece garment",
    }[category]
    bg = (
        "transparent-style isolated background"
        if background == "transparent"
        else (
            "clean ecommerce catalog background"
            if background == "catalog"
            else "pure white background"
        )
    )
    return (
        f"TRYOFF extract and reconstruct the {label} worn by the person as a standalone product image over a {bg}. "
        "NO HUMAN VISIBLE. Preserve garment construction, silhouette, color, texture, pattern, logos, closures, pockets and trim. "
        "Present the garment front-facing in professional product photography style."
    )


def white_background_to_alpha(image, *, threshold: int = 246):
    """Convert near-white catalog background pixels to alpha without changing garment pixels.

    This is a lightweight postprocess for providers trained to emit a white product background;
    it is intentionally labeled heuristic because pale garments may require manual cleanup.
    """
    rgba = image.convert("RGBA")
    px = rgba.load()
    for y in range(rgba.height):
        for x in range(rgba.width):
            r, g, b, a = px[x, y]
            if min(r, g, b) >= threshold and max(r, g, b) - min(r, g, b) <= 10:
                px[x, y] = (r, g, b, 0)
            else:
                px[x, y] = (r, g, b, a)
    return rgba
