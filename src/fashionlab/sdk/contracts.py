"""Small public structural contracts for FashionLab plugin authors."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from fashionlab.controls import ControlImageResult, ControlType, ProcessorAvailability
from fashionlab.core.requests import ImageSource


@runtime_checkable
class ControlProcessorPlugin(Protocol):
    """Contract for a plugin that derives/normalizes a control image."""

    id: str
    type: ControlType

    def availability(self) -> ProcessorAvailability: ...

    def process(self, image: ImageSource) -> ControlImageResult: ...
