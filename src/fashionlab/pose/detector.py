"""Lazy DWPose integration with an injectable detector for tests/research runtimes."""

from __future__ import annotations

import importlib.util
from collections.abc import Callable

from fashionlab.core import load_image
from fashionlab.core.requests import ImageSource
from fashionlab.pose.contracts import PoseDocument, PoseKeypoint


class DWPoseDetector:
    def __init__(
        self,
        detector: Callable[[object], object] | None = None,
        reference_detector: Callable[[object], object] | None = None,
    ) -> None:
        self._detector = detector
        self._reference_detector = reference_detector

    def available(self) -> bool:
        return self._detector is not None

    def reference_available(self) -> bool:
        return (
            self._reference_detector is not None
            or importlib.util.find_spec("easy_dwpose") is not None
        )

    def extract_reference(self, image: ImageSource, *, device: str = "auto"):
        """Return a rendered whole-body pose reference using optional Easy DWPose when installed."""
        loaded = load_image(image)
        if self._reference_detector is not None:
            output = self._reference_detector(loaded.image)
            if hasattr(output, "convert"):
                return output.convert("RGB")
            raise RuntimeError("configured pose reference detector did not return an image")
        if importlib.util.find_spec("easy_dwpose") is None:
            raise RuntimeError(
                "Easy DWPose is not installed. Install the optional pose runtime to extract pose references."
            )
        try:
            from easy_dwpose import DWposeDetector  # type: ignore[import-not-found]

            resolved_device = "cpu" if device == "auto" else device
            detector = DWposeDetector(device=resolved_device)
            return detector(
                loaded.image, output_type="pil", include_hands=True, include_face=True
            ).convert("RGB")
        except Exception as exc:
            raise RuntimeError(f"DWPose reference extraction failed: {exc}") from exc

    def detect(self, image: ImageSource) -> PoseDocument:
        loaded = load_image(image)
        if self._detector is None:
            raise RuntimeError(
                "DWPose runtime is not installed. Install/configure the optional pose runtime or use a preset/reference pose."
            )
        raw = self._detector(loaded.image)
        return normalize_dwpose(raw, width=loaded.image.width, height=loaded.image.height)


def normalize_dwpose(raw: object, *, width: int, height: int) -> PoseDocument:
    if isinstance(raw, PoseDocument):
        return raw
    if not isinstance(raw, dict):
        raise ValueError("DWPose detector must return a mapping or PoseDocument")
    points = raw.get("keypoints", raw.get("body", []))
    normalized = []
    for index, item in enumerate(points if isinstance(points, list) else []):
        if isinstance(item, dict):
            name = str(item.get("name", f"joint_{index}"))
            x = float(item.get("x", 0))
            y = float(item.get("y", 0))
            conf = float(item.get("confidence", item.get("score", 1)))
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            name = f"joint_{index}"
            x = float(item[0])
            y = float(item[1])
            conf = float(item[2]) if len(item) > 2 else 1.0
        else:
            continue
        if x > 1 or y > 1:
            x /= max(1, width)
            y /= max(1, height)
        normalized.append(
            PoseKeypoint(name, max(0, min(1, x)), max(0, min(1, y)), max(0, min(1, conf)))
        )
    return PoseDocument(width, height, tuple(normalized), source="dwpose")
