"""Hardware detection and model-agnostic recommendation services."""

from fashionlab.hardware.detector import (
    detect_accelerators,
    detect_cpu,
    detect_hardware,
    detect_memory,
    detect_storage,
)
from fashionlab.hardware.profile import (
    AccelerationBackend,
    CPUInfo,
    GPUDevice,
    HardwareProfile,
    MemoryInfo,
    Precision,
    RuntimeInfo,
    StorageInfo,
)
from fashionlab.hardware.recommendations import HardwareRecommendation, recommend_settings

__all__ = [
    "AccelerationBackend",
    "CPUInfo",
    "GPUDevice",
    "HardwareProfile",
    "HardwareRecommendation",
    "MemoryInfo",
    "Precision",
    "RuntimeInfo",
    "StorageInfo",
    "detect_accelerators",
    "detect_cpu",
    "detect_hardware",
    "detect_memory",
    "detect_storage",
    "recommend_settings",
]
