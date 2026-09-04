"""Pluggable human/fashion parsing and debug visualizations."""

from __future__ import annotations

import importlib.util
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from PIL import Image

from fashionlab.core.exceptions import FashionLabError
from fashionlab.core.images import load_image
from fashionlab.core.requests import ImageSource

SEGFORMER_CLOTHES_MODEL_ID = "mattmdjaga/segformer_b2_clothes"
SEGFORMER_CLOTHES_REVISION = "0e60a03a68cd0d0d994c201dfece651006c4975a"

ATR_LABELS: tuple[str, ...] = (
    "Background",
    "Hat",
    "Hair",
    "Sunglasses",
    "Upper-clothes",
    "Skirt",
    "Pants",
    "Dress",
    "Belt",
    "Left-shoe",
    "Right-shoe",
    "Face",
    "Left-leg",
    "Right-leg",
    "Left-arm",
    "Right-arm",
    "Bag",
    "Scarf",
)

PALETTE: tuple[tuple[int, int, int], ...] = (
    (0, 0, 0),
    (222, 153, 0),
    (214, 39, 40),
    (148, 103, 189),
    (31, 119, 180),
    (227, 119, 194),
    (44, 160, 44),
    (23, 190, 207),
    (140, 86, 75),
    (255, 127, 14),
    (188, 189, 34),
    (255, 152, 150),
    (127, 127, 127),
    (199, 199, 199),
    (174, 199, 232),
    (152, 223, 138),
    (196, 156, 148),
    (247, 182, 210),
)


class HumanParsingError(FashionLabError):
    """Human parser runtime or inference failed."""


@dataclass(frozen=True, slots=True)
class ParserAvailability:
    available: bool
    reason: str | None = None


@dataclass(slots=True)
class HumanParseResult:
    """Fashion parsing output at the exact source resolution."""

    original: Image.Image
    segmentation: Image.Image
    overlay: Image.Image
    masks: dict[str, Image.Image]
    labels: tuple[str, ...]
    provider_id: str
    model_id: str
    revision: str | None

    @property
    def size(self) -> tuple[int, int]:
        return self.original.size

    def mask_for(self, labels: set[str] | tuple[str, ...] | list[str]) -> Image.Image:
        selected = Image.new("L", self.size, 0)
        for label in labels:
            mask = self.masks.get(label)
            if mask is not None:
                selected.paste(255, mask=mask)
        return selected


class SegformerClothesParser:
    """Transformers-backed SegFormer parser for the ATR clothes label set.

    Importing FashionLab does not import torch/transformers. The parser model is pinned to a
    concrete Hub revision and trust_remote_code is never enabled.
    """

    id = "segformer-clothes-atr"
    name = "SegFormer Clothes Parser (ATR)"
    model_id = SEGFORMER_CLOTHES_MODEL_ID
    revision = SEGFORMER_CLOTHES_REVISION
    license_id = "other"
    commercial_use: bool | None = None

    def __init__(
        self,
        *,
        offline: bool = False,
        pipeline_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.offline = offline
        self._pipeline_factory = pipeline_factory
        self._pipeline: Any | None = None

    @property
    def is_loaded(self) -> bool:
        return self._pipeline is not None

    def availability(self) -> ParserAvailability:
        if self._pipeline_factory is not None:
            return ParserAvailability(True)
        missing = [
            name for name in ("torch", "transformers") if importlib.util.find_spec(name) is None
        ]
        if missing:
            return ParserAvailability(False, f"missing optional runtime: {', '.join(missing)}")
        return ParserAvailability(True)

    def diagnostics(self) -> dict[str, object]:
        status = self.availability()
        return {
            "id": self.id,
            "name": self.name,
            "model_id": self.model_id,
            "revision": self.revision,
            "loaded": self.is_loaded,
            "available": status.available,
            "availability_reason": status.reason,
            "labels": list(ATR_LABELS),
            "license": self.license_id,
            "commercial_use": self.commercial_use,
            "remote_code": False,
        }

    def load(self, *, device: str = "auto") -> None:
        if self._pipeline is not None:
            return
        status = self.availability()
        if not status.available:
            raise HumanParsingError(status.reason or "human parser runtime is unavailable")
        try:
            if self._pipeline_factory is not None:
                kwargs: dict[str, object] = {
                    "task": "image-segmentation",
                    "model": self.model_id,
                    "revision": self.revision,
                    "trust_remote_code": False,
                    "local_files_only": self.offline,
                }
                if device != "auto":
                    kwargs["device"] = device
                self._pipeline = self._pipeline_factory(**kwargs)
                return

            from transformers import (  # type: ignore[import-not-found]
                AutoImageProcessor,
                AutoModelForSemanticSegmentation,
                pipeline,
            )

            common = {
                "revision": self.revision,
                "local_files_only": self.offline,
                "trust_remote_code": False,
            }
            processor = AutoImageProcessor.from_pretrained(self.model_id, **common)
            model = AutoModelForSemanticSegmentation.from_pretrained(self.model_id, **common)
            pipeline_kwargs: dict[str, object] = {
                "task": "image-segmentation",
                "model": model,
                "image_processor": processor,
            }
            if device != "auto":
                pipeline_kwargs["device"] = device
            self._pipeline = pipeline(**pipeline_kwargs)
        except Exception as exc:  # pragma: no cover - real optional runtime
            raise HumanParsingError(f"could not load {self.name}: {exc}") from exc

    def unload(self) -> None:
        self._pipeline = None

    def parse(self, image: ImageSource, *, device: str = "auto") -> HumanParseResult:
        loaded = load_image(image, mode="RGB")
        self.load(device=device)
        assert self._pipeline is not None
        try:
            raw = self._pipeline(loaded.image)
        except Exception as exc:  # pragma: no cover - real optional runtime
            raise HumanParsingError(f"human parsing failed: {exc}") from exc
        if not isinstance(raw, list):
            raise HumanParsingError("human parser returned an unexpected result")
        return _build_result(loaded.image, raw, self.id, self.model_id, self.revision)


def _build_result(
    original: Image.Image,
    raw: list[dict[str, Any]],
    provider_id: str,
    model_id: str,
    revision: str | None,
) -> HumanParseResult:
    size = original.size
    masks: dict[str, Image.Image] = {}
    segmentation = Image.new("L", size, 0)
    color = Image.new("RGB", size, PALETTE[0])
    label_to_id = {label.casefold(): index for index, label in enumerate(ATR_LABELS)}

    for item in raw:
        label_raw = str(item.get("label", "")).strip()
        label_id = label_to_id.get(label_raw.casefold())
        mask_raw = item.get("mask")
        if label_id is None or not isinstance(mask_raw, Image.Image):
            continue
        label = ATR_LABELS[label_id]
        mask = mask_raw.convert("L")
        if mask.size != size:
            mask = mask.resize(size, Image.Resampling.NEAREST)
        mask = mask.point(lambda value: 255 if value >= 128 else 0)
        masks[label] = mask
        segmentation.paste(label_id, mask=mask)
        color.paste(PALETTE[label_id], mask=mask)

    # Derive background from the final semantic map even if the pipeline omits an explicit
    # background mask. This makes background protection deterministic.
    masks["Background"] = segmentation.point(lambda value: 255 if value == 0 else 0)
    # Always expose every class so downstream protection/selection logic is deterministic.
    for label in ATR_LABELS:
        masks.setdefault(label, Image.new("L", size, 0))

    overlay = Image.blend(original.convert("RGB"), color, 0.48)
    return HumanParseResult(
        original=original.copy(),
        segmentation=segmentation,
        overlay=overlay,
        masks=masks,
        labels=ATR_LABELS,
        provider_id=provider_id,
        model_id=model_id,
        revision=revision,
    )
