"""Best-effort runtime synchronization and peak-memory measurement for benchmarks."""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Any

from fashionlab.hardware import AccelerationBackend, HardwareProfile


@dataclass(slots=True)
class RuntimeProfiler:
    """Lazy PyTorch profiler helpers that degrade cleanly when APIs are unavailable."""

    profile: HardwareProfile

    def _torch(self) -> Any | None:
        try:
            return importlib.import_module("torch")
        except ImportError:
            return None

    @property
    def backend(self) -> AccelerationBackend:
        return self.profile.preferred_backend

    @property
    def device_index(self) -> int:
        accelerator = self.profile.primary_accelerator
        return 0 if accelerator is None else accelerator.index

    def synchronize(self) -> None:
        torch = self._torch()
        if torch is None:
            return
        try:
            if self.backend in {AccelerationBackend.CUDA, AccelerationBackend.ROCM}:
                cuda = getattr(torch, "cuda", None)
                if cuda is not None and cuda.is_available():
                    cuda.synchronize(self.device_index)
            elif self.backend is AccelerationBackend.XPU:
                xpu = getattr(torch, "xpu", None)
                if xpu is not None and xpu.is_available() and hasattr(xpu, "synchronize"):
                    xpu.synchronize(self.device_index)
            elif self.backend is AccelerationBackend.MPS:
                mps = getattr(torch, "mps", None)
                if mps is not None and hasattr(mps, "synchronize"):
                    mps.synchronize()
        except (RuntimeError, TypeError, ValueError, AttributeError):
            return

    def reset_peak_memory(self) -> None:
        torch = self._torch()
        if torch is None:
            return
        try:
            if self.backend in {AccelerationBackend.CUDA, AccelerationBackend.ROCM}:
                cuda = getattr(torch, "cuda", None)
                if cuda is not None and cuda.is_available():
                    cuda.reset_peak_memory_stats(self.device_index)
            elif self.backend is AccelerationBackend.XPU:
                xpu = getattr(torch, "xpu", None)
                reset = getattr(xpu, "reset_peak_memory_stats", None) if xpu is not None else None
                if reset is not None and xpu.is_available():
                    reset(self.device_index)
        except (RuntimeError, TypeError, ValueError, AttributeError):
            return

    def peak_memory_bytes(self) -> int | None:
        torch = self._torch()
        if torch is None:
            return None
        try:
            if self.backend in {AccelerationBackend.CUDA, AccelerationBackend.ROCM}:
                cuda = getattr(torch, "cuda", None)
                if cuda is not None and cuda.is_available():
                    return int(cuda.max_memory_allocated(self.device_index))
            if self.backend is AccelerationBackend.XPU:
                xpu = getattr(torch, "xpu", None)
                getter = getattr(xpu, "max_memory_allocated", None) if xpu is not None else None
                if getter is not None and xpu.is_available():
                    return int(getter(self.device_index))
        except (RuntimeError, TypeError, ValueError, AttributeError):
            return None
        return None
