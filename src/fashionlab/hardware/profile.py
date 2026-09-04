"""Typed hardware profile contracts used by the FashionLab Hardware Advisor."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any


class AccelerationBackend(StrEnum):
    """Acceleration backends FashionLab can reason about."""

    CUDA = "cuda"
    ROCM = "rocm"
    MPS = "mps"
    XPU = "xpu"
    CPU = "cpu"


class Precision(StrEnum):
    """Numeric precision modes relevant to local inference."""

    FP32 = "fp32"
    FP16 = "fp16"
    BF16 = "bf16"
    TF32 = "tf32"


@dataclass(frozen=True, slots=True)
class GPUDevice:
    """One detected accelerator device."""

    backend: AccelerationBackend
    index: int
    name: str
    manufacturer: str
    total_memory_gb: float | None
    compute_capability: str | None
    supported_precisions: tuple[Precision, ...]
    runtime_available: bool


@dataclass(frozen=True, slots=True)
class CPUInfo:
    """CPU identity and topology information."""

    model: str
    physical_cores: int | None
    logical_threads: int
    architecture: str


@dataclass(frozen=True, slots=True)
class MemoryInfo:
    """Host memory information in GiB."""

    total_gb: float | None
    available_gb: float | None


@dataclass(frozen=True, slots=True)
class StorageInfo:
    """Storage capacity for the FashionLab cache filesystem."""

    path: str
    total_gb: float
    free_gb: float


@dataclass(frozen=True, slots=True)
class RuntimeInfo:
    """Host/runtime versions that can influence inference compatibility."""

    os: str
    os_version: str
    python: str
    pytorch: str | None
    cuda_runtime: str | None
    rocm_runtime: str | None


@dataclass(frozen=True, slots=True)
class HardwareProfile:
    """Complete dependency-light hardware inventory."""

    cpu: CPUInfo
    memory: MemoryInfo
    storage: StorageInfo
    runtime: RuntimeInfo
    accelerators: tuple[GPUDevice, ...]
    preferred_backend: AccelerationBackend
    warnings: tuple[str, ...] = ()

    @property
    def primary_accelerator(self) -> GPUDevice | None:
        """Return the preferred accelerator device, if one exists."""

        for device in self.accelerators:
            if device.backend == self.preferred_backend:
                return device
        return None

    def to_dict(self) -> dict[str, Any]:
        """Convert the immutable profile into JSON-friendly primitives."""

        payload = asdict(self)
        payload["preferred_backend"] = self.preferred_backend.value
        payload["accelerators"] = [
            {
                **device,
                "backend": device["backend"].value,
                "supported_precisions": [item.value for item in device["supported_precisions"]],
            }
            for device in payload["accelerators"]
        ]
        return payload
