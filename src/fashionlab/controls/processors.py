"""Control-image processors: reference pose, depth, edge, segmentation, and sketch."""

from __future__ import annotations

import importlib.util
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageFilter, ImageOps

from fashionlab.controls.contracts import ControlType
from fashionlab.core.exceptions import FashionLabError
from fashionlab.core.images import load_image
from fashionlab.core.requests import ImageSource

DEPTH_ANYTHING_MODEL_ID = "depth-anything/Depth-Anything-V2-Small-hf"
DEPTH_ANYTHING_REVISION = "5426e4f0f36572d16453bbda7a8389317b1bef99"


class ControlProcessingError(FashionLabError):
    """Control preprocessing failed."""


@dataclass(frozen=True, slots=True)
class ProcessorAvailability:
    available: bool
    reason: str | None = None


@dataclass(slots=True)
class ControlImageResult:
    type: ControlType
    image: Image.Image
    processor_id: str
    metadata: dict[str, object]


class ReferenceControlProcessor:
    """Normalize an already-provided control reference without extracting semantics."""

    def __init__(self, control_type: ControlType) -> None:
        self.type = control_type
        self.id = f"{control_type.value}-reference"

    def availability(self) -> ProcessorAvailability:
        return ProcessorAvailability(True)

    def process(self, image: ImageSource) -> ControlImageResult:
        loaded = load_image(image, mode="RGB")
        return ControlImageResult(self.type, loaded.image, self.id, {"source": "reference"})


class EdgeControlProcessor:
    id = "pillow-edge"
    type = ControlType.EDGE

    def availability(self) -> ProcessorAvailability:
        return ProcessorAvailability(True)

    def process(self, image: ImageSource) -> ControlImageResult:
        loaded = load_image(image, mode="RGB")
        edge = ImageOps.grayscale(loaded.image).filter(ImageFilter.FIND_EDGES)
        edge = ImageOps.autocontrast(edge).convert("RGB")
        return ControlImageResult(self.type, edge, self.id, {"source": "derived"})


class SketchControlProcessor:
    id = "pillow-sketch"
    type = ControlType.SKETCH

    def availability(self) -> ProcessorAvailability:
        return ProcessorAvailability(True)

    def process(self, image: ImageSource) -> ControlImageResult:
        loaded = load_image(image, mode="RGB")
        edges = ImageOps.grayscale(loaded.image).filter(ImageFilter.FIND_EDGES)
        sketch = ImageOps.invert(ImageOps.autocontrast(edges)).convert("RGB")
        return ControlImageResult(self.type, sketch, self.id, {"source": "derived"})


class DepthAnythingV2Processor:
    id = "depth-anything-v2-small"
    type = ControlType.DEPTH
    model_id = DEPTH_ANYTHING_MODEL_ID
    revision = DEPTH_ANYTHING_REVISION
    license_id = "apache-2.0"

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

    def availability(self) -> ProcessorAvailability:
        if self._pipeline_factory is not None:
            return ProcessorAvailability(True)
        missing = [
            name for name in ("torch", "transformers") if importlib.util.find_spec(name) is None
        ]
        if missing:
            return ProcessorAvailability(False, f"missing optional runtime: {', '.join(missing)}")
        return ProcessorAvailability(True)

    def diagnostics(self) -> dict[str, object]:
        status = self.availability()
        return {
            "id": self.id,
            "type": self.type.value,
            "model_id": self.model_id,
            "revision": self.revision,
            "license": self.license_id,
            "available": status.available,
            "availability_reason": status.reason,
            "loaded": self.is_loaded,
            "remote_code": False,
        }

    def load(self, *, device: str = "auto") -> None:
        if self._pipeline is not None:
            return
        status = self.availability()
        if not status.available:
            raise ControlProcessingError(status.reason or "depth runtime is unavailable")
        try:
            if self._pipeline_factory is not None:
                kwargs: dict[str, object] = {
                    "task": "depth-estimation",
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
                AutoModelForDepthEstimation,
                pipeline,
            )

            common = {
                "revision": self.revision,
                "local_files_only": self.offline,
                "trust_remote_code": False,
            }
            processor = AutoImageProcessor.from_pretrained(self.model_id, **common)
            model = AutoModelForDepthEstimation.from_pretrained(self.model_id, **common)
            pipeline_kwargs: dict[str, object] = {
                "task": "depth-estimation",
                "model": model,
                "image_processor": processor,
            }
            if device != "auto":
                pipeline_kwargs["device"] = device
            self._pipeline = pipeline(**pipeline_kwargs)
        except Exception as exc:  # pragma: no cover - real optional runtime
            raise ControlProcessingError(f"could not load Depth Anything V2: {exc}") from exc

    def unload(self) -> None:
        self._pipeline = None

    def process(self, image: ImageSource, *, device: str = "auto") -> ControlImageResult:
        loaded = load_image(image, mode="RGB")
        self.load(device=device)
        assert self._pipeline is not None
        try:
            raw = self._pipeline(loaded.image)
        except Exception as exc:  # pragma: no cover
            raise ControlProcessingError(f"depth estimation failed: {exc}") from exc
        depth = raw.get("depth") if isinstance(raw, dict) else None
        if not isinstance(depth, Image.Image):
            raise ControlProcessingError("depth processor returned no depth image")
        depth = depth.convert("L")
        if depth.size != loaded.size:
            depth = depth.resize(loaded.size, Image.Resampling.BICUBIC)
        visual = ImageOps.autocontrast(depth).convert("RGB")
        return ControlImageResult(
            self.type,
            visual,
            self.id,
            {"model_id": self.model_id, "revision": self.revision, "relative_depth": True},
        )


class ControlProcessorRegistry:
    def __init__(
        self, *, offline: bool = False, depth_pipeline_factory: Callable[..., Any] | None = None
    ) -> None:
        self._processors: dict[str, Any] = {}
        for kind in (ControlType.POSE, ControlType.SEGMENTATION):
            self.register(ReferenceControlProcessor(kind))
        self.register(EdgeControlProcessor())
        self.register(SketchControlProcessor())
        self.register(
            DepthAnythingV2Processor(offline=offline, pipeline_factory=depth_pipeline_factory)
        )

    def register(self, processor: Any) -> None:
        if processor.id in self._processors:
            raise ValueError(f"control processor already registered: {processor.id}")
        self._processors[processor.id] = processor

    def get(self, processor_id: str) -> Any:
        try:
            return self._processors[processor_id]
        except KeyError as exc:
            raise KeyError(f"unknown control processor: {processor_id}") from exc

    def list(self) -> tuple[Any, ...]:
        return tuple(self._processors[key] for key in sorted(self._processors))

    def diagnostics(self) -> tuple[dict[str, object], ...]:
        rows: list[dict[str, object]] = []
        for processor in self.list():
            if hasattr(processor, "diagnostics"):
                rows.append(processor.diagnostics())
            else:
                status = processor.availability()
                rows.append(
                    {
                        "id": processor.id,
                        "type": processor.type.value,
                        "available": status.available,
                        "availability_reason": status.reason,
                        "loaded": False,
                        "remote_code": False,
                    }
                )
        return tuple(rows)
