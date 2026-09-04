"""Modular conditioning stack and control-image processors."""

from fashionlab.controls.contracts import ControlCondition, ControlStack, ControlType
from fashionlab.controls.processors import (
    DEPTH_ANYTHING_MODEL_ID,
    DEPTH_ANYTHING_REVISION,
    ControlImageResult,
    ControlProcessingError,
    ControlProcessorRegistry,
    DepthAnythingV2Processor,
    EdgeControlProcessor,
    ProcessorAvailability,
    ReferenceControlProcessor,
    SketchControlProcessor,
)

__all__ = [
    "DEPTH_ANYTHING_MODEL_ID",
    "DEPTH_ANYTHING_REVISION",
    "ControlCondition",
    "ControlImageResult",
    "ControlProcessingError",
    "ControlProcessorRegistry",
    "ControlStack",
    "ControlType",
    "DepthAnythingV2Processor",
    "EdgeControlProcessor",
    "ProcessorAvailability",
    "ReferenceControlProcessor",
    "SketchControlProcessor",
]
