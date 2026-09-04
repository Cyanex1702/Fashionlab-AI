"""Generic conditioning contracts independent of any one diffusion/VTON runtime."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

from fashionlab.core.exceptions import ValidationError
from fashionlab.core.requests import ImageSource


class ControlType(StrEnum):
    POSE = "pose"
    DEPTH = "depth"
    EDGE = "edge"
    SEGMENTATION = "segmentation"
    SKETCH = "sketch"
    REFERENCE = "reference"
    IDENTITY = "identity"
    MASK = "mask"
    GARMENT = "garment"
    BACKGROUND = "background"


@dataclass(frozen=True, slots=True)
class ControlCondition:
    type: ControlType
    image: ImageSource
    strength: float = 1.0
    enabled: bool = True
    guidance_start: float = 0.0
    guidance_end: float = 1.0
    processor_id: str | None = None

    def __post_init__(self) -> None:
        if not 0.0 <= self.strength <= 2.0:
            raise ValidationError("control strength must be between 0.0 and 2.0")
        if not 0.0 <= self.guidance_start <= 1.0:
            raise ValidationError("control guidance_start must be between 0.0 and 1.0")
        if not 0.0 <= self.guidance_end <= 1.0:
            raise ValidationError("control guidance_end must be between 0.0 and 1.0")
        if self.guidance_start > self.guidance_end:
            raise ValidationError("control guidance_start must not exceed guidance_end")


class ControlStack:
    """Ordered, mutable stack used by UI/workflow code; conditions stay immutable."""

    def __init__(
        self, controls: list[ControlCondition] | tuple[ControlCondition, ...] = ()
    ) -> None:
        self._controls = list(controls)

    def __len__(self) -> int:
        return len(self._controls)

    def __iter__(self) -> Iterator[ControlCondition]:
        return iter(tuple(self._controls))

    def add(self, control: ControlCondition) -> None:
        self._controls.append(control)

    def remove(self, index: int) -> ControlCondition:
        return self._controls.pop(index)

    def move(self, index: int, new_index: int) -> None:
        item = self._controls.pop(index)
        self._controls.insert(new_index, item)

    def replace(self, index: int, control: ControlCondition) -> None:
        self._controls[index] = control

    def enabled_types(self) -> tuple[str, ...]:
        return tuple(control.type.value for control in self._controls if control.enabled)

    def unsupported(self, supported_controls: set[str] | frozenset[str]) -> tuple[str, ...]:
        supported = {value.casefold() for value in supported_controls}
        return tuple(value for value in self.enabled_types() if value.casefold() not in supported)

    def to_metadata(self) -> list[dict[str, object]]:
        return [
            {
                "type": item.type.value,
                "strength": item.strength,
                "enabled": item.enabled,
                "guidance_start": item.guidance_start,
                "guidance_end": item.guidance_end,
                "processor_id": item.processor_id,
            }
            for item in self._controls
        ]

    def request_options(self) -> dict[str, object]:
        return {"control_stack": self.to_metadata()}
