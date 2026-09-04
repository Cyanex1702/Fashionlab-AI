"""Live runtime-memory probes used by FashionLab AUTO optimization.

The module imports PyTorch lazily. Core imports remain lightweight on machines that only want
configuration/model management functionality.
"""

from __future__ import annotations

import gc
import importlib
from dataclasses import asdict, dataclass
from typing import Any

from fashionlab.hardware import AccelerationBackend, HardwareProfile

_GIB = 1024**3


@dataclass(frozen=True, slots=True)
class RuntimeMemorySnapshot:
    """Best-effort free/total memory view for the active execution backend."""

    backend: AccelerationBackend
    free_bytes: int | None
    total_bytes: int | None
    allocated_bytes: int | None = None
    reserved_bytes: int | None = None
    source: str = "hardware-profile"

    @property
    def free_gb(self) -> float | None:
        return None if self.free_bytes is None else self.free_bytes / _GIB

    @property
    def total_gb(self) -> float | None:
        return None if self.total_bytes is None else self.total_bytes / _GIB

    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["backend"] = self.backend.value
        payload["free_gb"] = self.free_gb
        payload["total_gb"] = self.total_gb
        return payload


def _profile_fallback(profile: HardwareProfile) -> RuntimeMemorySnapshot:
    backend = profile.preferred_backend
    if backend in {AccelerationBackend.CPU, AccelerationBackend.MPS}:
        free = (
            None if profile.memory.available_gb is None else int(profile.memory.available_gb * _GIB)
        )
        total = None if profile.memory.total_gb is None else int(profile.memory.total_gb * _GIB)
        return RuntimeMemorySnapshot(backend, free, total, source="host-memory")
    accelerator = profile.primary_accelerator
    total = None
    if accelerator is not None and accelerator.total_memory_gb is not None:
        total = int(accelerator.total_memory_gb * _GIB)
    # Total capacity is useful context but is not equivalent to free memory. Keep free unknown
    # instead of falsely promising that the whole device is available to FashionLab.
    return RuntimeMemorySnapshot(backend, None, total, source="hardware-profile")


def probe_runtime_memory(profile: HardwareProfile) -> RuntimeMemorySnapshot:
    """Probe live memory when the installed PyTorch runtime exposes a safe public API."""

    backend = profile.preferred_backend
    if backend in {AccelerationBackend.CPU, AccelerationBackend.MPS}:
        return _profile_fallback(profile)
    try:
        torch = importlib.import_module("torch")
    except ImportError:
        return _profile_fallback(profile)

    try:
        if backend in {AccelerationBackend.CUDA, AccelerationBackend.ROCM}:
            cuda = getattr(torch, "cuda", None)
            if cuda is None or not cuda.is_available():
                return _profile_fallback(profile)
            device_index = 0
            accelerator = profile.primary_accelerator
            if accelerator is not None:
                device_index = accelerator.index
            free, total = cuda.mem_get_info(device_index)
            allocated = (
                cuda.memory_allocated(device_index) if hasattr(cuda, "memory_allocated") else None
            )
            reserved = (
                cuda.memory_reserved(device_index) if hasattr(cuda, "memory_reserved") else None
            )
            return RuntimeMemorySnapshot(
                backend,
                int(free),
                int(total),
                None if allocated is None else int(allocated),
                None if reserved is None else int(reserved),
                source="torch.cuda.mem_get_info",
            )
        if backend is AccelerationBackend.XPU:
            xpu = getattr(torch, "xpu", None)
            if xpu is None or not xpu.is_available():
                return _profile_fallback(profile)
            device_index = profile.primary_accelerator.index if profile.primary_accelerator else 0
            memory = getattr(xpu, "memory", None)
            getter = getattr(memory, "mem_get_info", None) if memory is not None else None
            if getter is None:
                getter = getattr(xpu, "mem_get_info", None)
            if getter is None:
                return _profile_fallback(profile)
            free, total = getter(device_index)
            return RuntimeMemorySnapshot(
                backend,
                int(free),
                int(total),
                source="torch.xpu.memory.mem_get_info",
            )
    except (RuntimeError, TypeError, ValueError, AttributeError):
        return _profile_fallback(profile)
    return _profile_fallback(profile)


def clear_runtime_memory() -> None:
    """Release Python garbage plus unused accelerator cache without assuming CUDA."""

    gc.collect()
    try:
        torch: Any = importlib.import_module("torch")
    except ImportError:
        return
    for name in ("cuda", "xpu"):
        backend = getattr(torch, name, None)
        if backend is None:
            continue
        try:
            if hasattr(backend, "is_available") and backend.is_available():
                empty_cache = getattr(backend, "empty_cache", None)
                if callable(empty_cache):
                    empty_cache()
        except (RuntimeError, AttributeError):
            continue
