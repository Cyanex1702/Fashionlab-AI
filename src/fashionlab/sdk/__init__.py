"""Stable public API for third-party FashionLab plugin authors."""

from fashionlab.controls import (
    ControlImageResult,
    ControlType,
    ProcessorAvailability,
)
from fashionlab.core.requests import (
    GarmentCategory,
    GenerationRequest,
    ModelTask,
    TryOnRequest,
)
from fashionlab.core.responses import GeneratedImage, GenerationResponse
from fashionlab.models import ModelProvider, ProviderCapabilities, ProviderLoadConfig
from fashionlab.sdk.contracts import ControlProcessorPlugin
from fashionlab.sdk.version import SDK_API_VERSION, sdk_api_compatible

__all__ = [
    "SDK_API_VERSION",
    "ControlImageResult",
    "ControlProcessorPlugin",
    "ControlType",
    "GarmentCategory",
    "GeneratedImage",
    "GenerationRequest",
    "GenerationResponse",
    "ModelProvider",
    "ModelTask",
    "ProcessorAvailability",
    "ProviderCapabilities",
    "ProviderLoadConfig",
    "TryOnRequest",
    "sdk_api_compatible",
]
