"""Normalized pose documents independent of any detector runtime."""

from __future__ import annotations

from dataclasses import dataclass, replace

from PIL import Image, ImageDraw


@dataclass(frozen=True, slots=True)
class PoseKeypoint:
    name: str
    x: float
    y: float
    confidence: float = 1.0
    group: str = "body"

    def __post_init__(self) -> None:
        if not 0.0 <= self.x <= 1.0 or not 0.0 <= self.y <= 1.0:
            raise ValueError("pose coordinates must be normalized to 0..1")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("pose confidence must be between 0 and 1")


@dataclass(frozen=True, slots=True)
class PoseDocument:
    width: int
    height: int
    keypoints: tuple[PoseKeypoint, ...]
    source: str = "unknown"

    def edit_joint(self, name: str, *, x: float, y: float) -> PoseDocument:
        found = False
        updated: list[PoseKeypoint] = []
        for point in self.keypoints:
            if point.name == name:
                updated.append(replace(point, x=x, y=y))
                found = True
            else:
                updated.append(point)
        if not found:
            raise KeyError(name)
        return replace(self, keypoints=tuple(updated), source=f"{self.source}:edited")

    def to_dict(self) -> dict[str, object]:
        return {
            "width": self.width,
            "height": self.height,
            "source": self.source,
            "keypoints": [
                {"name": p.name, "x": p.x, "y": p.y, "confidence": p.confidence, "group": p.group}
                for p in self.keypoints
            ],
        }


BODY_CONNECTIONS = (
    ("nose", "neck"),
    ("neck", "left_shoulder"),
    ("neck", "right_shoulder"),
    ("left_shoulder", "left_elbow"),
    ("left_elbow", "left_wrist"),
    ("right_shoulder", "right_elbow"),
    ("right_elbow", "right_wrist"),
    ("neck", "left_hip"),
    ("neck", "right_hip"),
    ("left_hip", "right_hip"),
    ("left_hip", "left_knee"),
    ("left_knee", "left_ankle"),
    ("right_hip", "right_knee"),
    ("right_knee", "right_ankle"),
)


def render_pose(document: PoseDocument, *, size: tuple[int, int] | None = None) -> Image.Image:
    width, height = size or (document.width, document.height)
    canvas = Image.new("RGB", (width, height), "black")
    draw = ImageDraw.Draw(canvas)
    by_name = {p.name: p for p in document.keypoints if p.group == "body" and p.confidence > 0.05}
    for left, right in BODY_CONNECTIONS:
        if left in by_name and right in by_name:
            a, b = by_name[left], by_name[right]
            draw.line(
                (a.x * width, a.y * height, b.x * width, b.y * height),
                fill="white",
                width=max(2, width // 180),
            )
    radius = max(3, width // 120)
    for point in by_name.values():
        x, y = point.x * width, point.y * height
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill="white")
    return canvas
