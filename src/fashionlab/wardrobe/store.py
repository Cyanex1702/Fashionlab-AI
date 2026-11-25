"""Local-first persistent wardrobe store with path containment and atomic metadata writes."""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from PIL import Image

from fashionlab.core import image_to_bytes, load_image
from fashionlab.core.requests import ImageSource
from fashionlab.wardrobe.analyzer import analyze_garment
from fashionlab.wardrobe.contracts import (
    Formality,
    GarmentAnalysis,
    Season,
    WardrobeCategory,
    WardrobeItem,
)

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


class WardrobeStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser()
        self.assets = self.root / "assets"
        self.thumbnails = self.root / "thumbnails"
        self.records = self.root / "items"

    def prepare(self) -> None:
        for path in (self.root, self.assets, self.thumbnails, self.records):
            path.mkdir(parents=True, exist_ok=True)

    def add(
        self,
        image: ImageSource,
        *,
        name: str,
        category: WardrobeCategory = WardrobeCategory.UNKNOWN,
        color: str = "",
        material: str = "",
        pattern: str = "",
        season: Season = Season.UNKNOWN,
        formality: Formality = Formality.UNKNOWN,
        brand: str = "",
        tags: tuple[str, ...] = (),
        notes: str = "",
    ) -> WardrobeItem:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("wardrobe item name must not be empty")
        self.prepare()
        item_id = uuid4().hex
        loaded = load_image(image, mode="RGBA")
        asset_rel = f"assets/{item_id}.png"
        thumb_rel = f"thumbnails/{item_id}.webp"
        (self.root / asset_rel).write_bytes(image_to_bytes(loaded.image, format="PNG"))
        thumb = loaded.image.copy()
        thumb.thumbnail((480, 640), Image.Resampling.LANCZOS)
        (self.root / thumb_rel).write_bytes(image_to_bytes(thumb, format="WEBP", quality=88))
        analysis = analyze_garment(loaded.image, hint=clean_name)
        resolved_category = category
        if category is WardrobeCategory.UNKNOWN and analysis.category_estimate != "unknown":
            resolved_category = WardrobeCategory(analysis.category_estimate)
        resolved_color = color.strip() or analysis.dominant_color
        resolved_pattern = pattern.strip() or analysis.pattern_estimate
        resolved_material = material.strip() or analysis.material_estimate
        now = datetime.now().astimezone()
        automatic_tags = (
            {resolved_color.casefold()} if resolved_color and resolved_color != "unknown" else set()
        )
        if resolved_category is not WardrobeCategory.UNKNOWN:
            automatic_tags.add(resolved_category.value)
        if "patterned" in resolved_pattern.casefold():
            automatic_tags.add("patterned")
        user_tags = {tag.strip().casefold() for tag in tags if tag.strip()}
        item = WardrobeItem(
            id=item_id,
            name=clean_name,
            image_path=asset_rel,
            thumbnail_path=thumb_rel,
            category=resolved_category,
            color=resolved_color,
            material=resolved_material,
            pattern=resolved_pattern,
            season=season,
            formality=formality,
            brand=brand.strip(),
            tags=tuple(sorted(automatic_tags | user_tags)),
            notes=notes.strip(),
            analysis=analysis,
            created_at=now,
            updated_at=now,
        )
        self._write(item)
        return item

    def get(self, item_id: str) -> WardrobeItem:
        path = self._record_path(item_id)
        if not path.is_file():
            raise KeyError(item_id)
        return self._decode(json.loads(path.read_text(encoding="utf-8")))

    def list(self) -> tuple[WardrobeItem, ...]:
        self.prepare()
        rows = [
            self._decode(json.loads(path.read_text(encoding="utf-8")))
            for path in self.records.glob("*.json")
        ]
        return tuple(sorted(rows, key=lambda item: item.updated_at, reverse=True))

    def search(self, query: str) -> tuple[WardrobeItem, ...]:
        stopwords = {
            "show",
            "me",
            "my",
            "the",
            "a",
            "an",
            "find",
            "please",
            "wardrobe",
            "item",
            "items",
            "outfit",
            "outfits",
            "garment",
            "garments",
            "clothes",
        }
        tokens = {token for token in _TOKEN_RE.findall(query.casefold()) if token not in stopwords}
        if not tokens:
            return self.list()
        category_aliases = {
            "jackets": "jacket",
            "coats": "coat",
            "tops": "top",
            "shirts": "top",
            "pants": "bottom",
            "trousers": "bottom",
            "bottoms": "bottom",
            "dresses": "dress",
            "shoes": "shoes",
            "bags": "bag",
            "summer": "summer",
            "winter": "winter",
        }
        normalized = {category_aliases.get(token, token) for token in tokens}
        matches: list[WardrobeItem] = []
        for item in self.list():
            haystack = " ".join(
                [
                    item.name,
                    item.category.value,
                    item.color,
                    item.material,
                    item.pattern,
                    item.season.value,
                    item.formality.value,
                    item.brand,
                    *item.tags,
                    item.notes,
                ]
            ).casefold()
            if all(token in haystack for token in normalized):
                matches.append(item)
        return tuple(matches)

    def update(self, item_id: str, **changes: object) -> WardrobeItem:
        item = self.get(item_id)
        allowed = {
            "name",
            "category",
            "color",
            "material",
            "pattern",
            "season",
            "formality",
            "brand",
            "tags",
            "notes",
        }
        unknown = set(changes) - allowed
        if unknown:
            raise ValueError(f"unsupported wardrobe fields: {', '.join(sorted(unknown))}")
        normalized = dict(changes)
        if "name" in normalized and not str(normalized["name"]).strip():
            raise ValueError("wardrobe item name must not be empty")
        for field in ("name", "brand", "color", "material", "pattern", "notes"):
            if field in normalized:
                normalized[field] = str(normalized[field]).strip()
        if "tags" in normalized:
            normalized["tags"] = tuple(
                sorted(
                    {str(tag).strip().casefold() for tag in normalized["tags"] if str(tag).strip()}
                )
            )
        updated = replace(item, **normalized, updated_at=datetime.now().astimezone())
        self._write(updated)
        return updated

    def delete(self, item_id: str) -> None:
        item = self.get(item_id)
        for relative in (item.image_path, item.thumbnail_path):
            path = self.asset_path(relative)
            path.unlink(missing_ok=True)
        self._record_path(item_id).unlink(missing_ok=True)

    def duplicate(self, item_id: str) -> WardrobeItem:
        item = self.get(item_id)
        return self.add(
            self.asset_path(item.image_path),
            name=f"{item.name} copy",
            category=item.category,
            color=item.color,
            material=item.material,
            pattern=item.pattern,
            season=item.season,
            formality=item.formality,
            brand=item.brand,
            tags=item.tags,
            notes=item.notes,
        )

    def asset_path(self, relative: str) -> Path:
        candidate = (self.root / relative).resolve()
        root = self.root.resolve()
        if candidate != root and root not in candidate.parents:
            raise ValueError("wardrobe asset path escapes the wardrobe root")
        if not candidate.is_file():
            raise KeyError(relative)
        return candidate

    def read_image(self, item_id: str) -> bytes:
        return self.asset_path(self.get(item_id).image_path).read_bytes()

    def _record_path(self, item_id: str) -> Path:
        if not re.fullmatch(r"[a-f0-9]{32}", item_id):
            raise ValueError("invalid wardrobe item id")
        return self.records / f"{item_id}.json"

    def _write(self, item: WardrobeItem) -> None:
        self.prepare()
        destination = self._record_path(item.id)
        fd, temp_name = tempfile.mkstemp(dir=self.records, prefix=".tmp-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(item.to_dict(), handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, destination)
        finally:
            Path(temp_name).unlink(missing_ok=True)

    @staticmethod
    def _decode(data: dict[str, object]) -> WardrobeItem:
        analysis_raw = dict(data.get("analysis", {}))
        analysis = GarmentAnalysis(
            category_estimate=str(analysis_raw.get("category_estimate", "unknown")),
            dominant_color=str(analysis_raw.get("dominant_color", "unknown")),
            color_hex=analysis_raw.get("color_hex")
            if isinstance(analysis_raw.get("color_hex"), str)
            else None,
            material_estimate=str(analysis_raw.get("material_estimate", "unknown")),
            pattern_estimate=str(analysis_raw.get("pattern_estimate", "unknown")),
            image_width=int(analysis_raw.get("image_width", 0)),
            image_height=int(analysis_raw.get("image_height", 0)),
            has_transparency=bool(analysis_raw.get("has_transparency", False)),
            image_quality_notes=tuple(
                str(value) for value in analysis_raw.get("image_quality_notes", [])
            ),
        )
        return WardrobeItem(
            id=str(data["id"]),
            name=str(data["name"]),
            image_path=str(data["image_path"]),
            thumbnail_path=str(data["thumbnail_path"]),
            category=WardrobeCategory(str(data.get("category", "unknown"))),
            color=str(data.get("color", "")),
            material=str(data.get("material", "")),
            pattern=str(data.get("pattern", "")),
            season=Season(str(data.get("season", "unknown"))),
            formality=Formality(str(data.get("formality", "unknown"))),
            brand=str(data.get("brand", "")),
            tags=tuple(str(value) for value in data.get("tags", [])),
            notes=str(data.get("notes", "")),
            analysis=analysis,
            created_at=datetime.fromisoformat(str(data["created_at"])),
            updated_at=datetime.fromisoformat(str(data["updated_at"])),
        )
