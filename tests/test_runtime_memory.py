from __future__ import annotations

from types import SimpleNamespace

from fashionlab.hardware import (
    AccelerationBackend,
    CPUInfo,
    GPUDevice,
    HardwareProfile,
    MemoryInfo,
    Precision,
    RuntimeInfo,
    StorageInfo,
)
from fashionlab.optimization.memory import probe_runtime_memory


def _profile(backend: AccelerationBackend = AccelerationBackend.CUDA) -> HardwareProfile:
    accelerators = ()
    if backend is not AccelerationBackend.CPU:
        accelerators = (
            GPUDevice(
                backend=backend,
                index=0,
                name="GPU",
                manufacturer="Test",
                total_memory_gb=12.0,
                compute_capability="8.0",
                supported_precisions=(Precision.FP16, Precision.BF16),
                runtime_available=True,
            ),
        )
    return HardwareProfile(
        cpu=CPUInfo("CPU", 8, 16, "x86_64"),
        memory=MemoryInfo(32.0, 20.0),
        storage=StorageInfo("/tmp", 100.0, 80.0),
        runtime=RuntimeInfo("Test", "1", "3.13", "2.8", "12.8", None),
        accelerators=accelerators,
        preferred_backend=backend,
    )


def test_cuda_memory_probe_uses_live_mem_get_info(monkeypatch) -> None:
    class FakeCuda:
        @staticmethod
        def is_available() -> bool:
            return True

        @staticmethod
        def mem_get_info(index: int):
            assert index == 0
            return 6 * 1024**3, 12 * 1024**3

        @staticmethod
        def memory_allocated(index: int) -> int:
            assert index == 0
            return 2 * 1024**3

        @staticmethod
        def memory_reserved(index: int) -> int:
            assert index == 0
            return 3 * 1024**3

    monkeypatch.setattr(
        "fashionlab.optimization.memory.importlib.import_module",
        lambda name: SimpleNamespace(cuda=FakeCuda()) if name == "torch" else None,
    )
    snapshot = probe_runtime_memory(_profile())
    assert snapshot.source == "torch.cuda.mem_get_info"
    assert snapshot.free_gb == 6.0
    assert snapshot.total_gb == 12.0
    assert snapshot.allocated_bytes == 2 * 1024**3
    assert snapshot.reserved_bytes == 3 * 1024**3


def test_accelerator_without_live_runtime_does_not_treat_total_as_free(monkeypatch) -> None:
    def missing(name: str):
        raise ImportError(name)

    monkeypatch.setattr("fashionlab.optimization.memory.importlib.import_module", missing)
    snapshot = probe_runtime_memory(_profile())
    assert snapshot.total_gb == 12.0
    assert snapshot.free_bytes is None
    assert snapshot.source == "hardware-profile"


def test_cpu_memory_probe_uses_available_host_ram() -> None:
    snapshot = probe_runtime_memory(_profile(AccelerationBackend.CPU))
    assert snapshot.backend is AccelerationBackend.CPU
    assert snapshot.free_gb == 20.0
    assert snapshot.total_gb == 32.0
    assert snapshot.source == "host-memory"
