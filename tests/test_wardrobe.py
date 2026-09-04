from __future__ import annotations

import pytest
from PIL import Image

from fashionlab.wardrobe import Formality, Season, WardrobeCategory, WardrobeStore, suggest_outfit


def test_wardrobe_add_analyze_search_update_duplicate_delete(tmp_path) -> None:
    store = WardrobeStore(tmp_path / "wardrobe")
    image = Image.new("RGB", (640, 900), (25, 35, 70))
    item = store.add(
        image,
        name="Navy Work Jacket",
        category=WardrobeCategory.JACKET,
        season=Season.AUTUMN,
        formality=Formality.SMART_CASUAL,
        tags=("office", "layer"),
    )
    assert item.analysis.image_width == 640
    assert item.analysis.image_height == 900
    assert item.color in {"navy", "black", "blue"}
    assert store.asset_path(item.image_path).is_file()
    assert store.search("navy jackets")[0].id == item.id
    assert store.search("Show navy jackets")[0].id == item.id
    updated = store.update(item.id, brand="Local Label", tags=("office", "favorite"))
    assert updated.brand == "Local Label"
    duplicate = store.duplicate(item.id)
    assert duplicate.id != item.id
    assert duplicate.name.endswith("copy")
    store.delete(item.id)
    with pytest.raises(KeyError):
        store.get(item.id)


def test_wardrobe_path_containment(tmp_path) -> None:
    store = WardrobeStore(tmp_path / "wardrobe")
    store.prepare()
    with pytest.raises((KeyError, ValueError)):
        store.asset_path("../secret.png")


def test_stylist_uses_estimate_language() -> None:
    from fashionlab.wardrobe.contracts import WardrobeItem

    rows = (
        WardrobeItem(
            "a" * 32,
            "Cream shirt",
            "a",
            "b",
            WardrobeCategory.TOP,
            color="cream",
            formality=Formality.SMART_CASUAL,
        ),
        WardrobeItem(
            "b" * 32,
            "Navy pants",
            "a",
            "b",
            WardrobeCategory.BOTTOM,
            color="navy",
            formality=Formality.SMART_CASUAL,
        ),
    )
    suggestion = suggest_outfit(rows, "smart casual office")
    payload = suggestion.to_dict()
    assert (
        "estimate" in payload["color_harmony_estimate"]
        or "coordinate" in payload["color_harmony_estimate"]
    )
    assert "heuristic" in payload["style_compatibility_estimate"]
    assert payload["item_ids"] == ["a" * 32, "b" * 32]


def test_wardrobe_auto_category_and_conversational_search(tmp_path) -> None:
    store = WardrobeStore(tmp_path / "wardrobe")
    item = store.add(
        Image.new("RGB", (700, 900), (235, 230, 210)),
        name="Cream summer dress",
        season=Season.SUMMER,
    )
    assert item.category is WardrobeCategory.DRESS
    assert "dress" in item.tags
    assert store.search("Show summer outfits")[0].id == item.id
