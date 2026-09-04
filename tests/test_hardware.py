from __future__ import annotations

from pathlib import Path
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
    detect_accelerators,
    detect_memory,
    detect_storage,
    detector,
    recommend_settings,
)


def _profile(
    *,
    backend: AccelerationBackend = AccelerationBackend.CUDA,
    vram: float | None = 12.0,
    memory: float = 32.0,
) -> HardwareProfile:
    accelerators: tuple[GPUDevice, ...] = ()
    preferred = AccelerationBackend.CPU
    if backend != AccelerationBackend.CPU:
        accelerators = (
            GPUDevice(
                backend=backend,
                index=0,
                name="Test GPU",
                manufacturer=(
                    "NVIDIA"
                    if backend == AccelerationBackend.CUDA
                    else "Apple"
                    if backend == AccelerationBackend.MPS
                    else "Test Vendor"
                ),
                total_memory_gb=vram,
                compute_capability="8.6" if backend == AccelerationBackend.CUDA else None,
                supported_precisions=(Precision.FP32, Precision.FP16, Precision.BF16),
                runtime_available=True,
            ),
        )
        preferred = backend
    return HardwareProfile(
        cpu=CPUInfo("Test CPU", 8, 16, "x86_64"),
        memory=MemoryInfo(memory, memory / 2),
        storage=StorageInfo("/tmp", 100.0, 50.0),
        runtime=RuntimeInfo("TestOS", "1", "3.13", None, None, None),
        accelerators=accelerators,
        preferred_backend=preferred,
    )


def test_storage_detection_uses_existing_parent(tmp_path: Path) -> None:
    info = detect_storage(tmp_path / "not-created" / "models")
    assert info.total_gb > 0
    assert info.free_gb >= 0


def test_memory_detection_returns_non_negative_values() -> None:
    info = detect_memory()
    if info.total_gb is not None:
        assert info.total_gb > 0
    if info.available_gb is not None:
        assert info.available_gb >= 0


def test_nvidia_smi_fallback_parses_devices(monkeypatch) -> None:
    monkeypatch.setattr(
        detector,
        "_run_command",
        lambda command: "0, NVIDIA Test GPU, 12288, 8.6" if command[0] == "nvidia-smi" else None,
    )
    monkeypatch.setattr(detector, "_optional_torch", lambda: None)
    devices = detect_accelerators()
    assert len(devices) == 1
    assert devices[0].backend == AccelerationBackend.CUDA
    assert devices[0].total_memory_gb == 12.0
    assert Precision.TF32 in devices[0].supported_precisions
    assert devices[0].runtime_available is False


def test_torch_cuda_detection_distinguishes_rocm(monkeypatch) -> None:
    properties = SimpleNamespace(name="AMD Test", total_memory=16 * 1024**3, major=9, minor=0)
    cuda = SimpleNamespace(
        is_available=lambda: True,
        device_count=lambda: 1,
        get_device_properties=lambda index: properties,
        is_bf16_supported=lambda: True,
    )
    fake_torch = SimpleNamespace(
        version=SimpleNamespace(hip="6.0", cuda=None),
        cuda=cuda,
        xpu=None,
        backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda: False)),
    )
    monkeypatch.setattr(detector, "_nvidia_smi_devices", lambda: [])
    devices = detect_accelerators(fake_torch)
    assert devices[0].backend == AccelerationBackend.ROCM
    assert devices[0].name == "AMD Test"
    assert devices[0].total_memory_gb == 16.0


def test_mps_detection_is_supported_without_dedicated_vram(monkeypatch) -> None:
    fake_torch = SimpleNamespace(
        version=SimpleNamespace(hip=None, cuda=None),
        cuda=SimpleNamespace(is_available=lambda: False),
        xpu=None,
        backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda: True)),
    )
    monkeypatch.setattr(detector, "_nvidia_smi_devices", lambda: [])
    devices = detect_accelerators(fake_torch)
    assert devices == (
        GPUDevice(
            backend=AccelerationBackend.MPS,
            index=0,
            name="Apple Metal Performance Shaders",
            manufacturer="Apple",
            total_memory_gb=None,
            compute_capability=None,
            supported_precisions=(Precision.FP32, Precision.FP16),
            runtime_available=True,
        ),
    )


def test_xpu_detection(monkeypatch) -> None:
    properties = SimpleNamespace(name="Intel Arc Test", total_memory=8 * 1024**3)
    fake_torch = SimpleNamespace(
        version=SimpleNamespace(hip=None, cuda=None),
        cuda=SimpleNamespace(is_available=lambda: False),
        xpu=SimpleNamespace(
            is_available=lambda: True,
            device_count=lambda: 1,
            get_device_properties=lambda index: properties,
        ),
        backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda: False)),
    )
    monkeypatch.setattr(detector, "_nvidia_smi_devices", lambda: [])
    devices = detect_accelerators(fake_torch)
    assert devices[0].backend == AccelerationBackend.XPU
    assert Precision.BF16 in devices[0].supported_precisions


def test_recommendation_for_12gb_gpu() -> None:
    recommendation = recommend_settings(_profile(vram=12.0))
    assert recommendation.optimization_profile == "QUALITY"
    assert recommendation.resolution == "896x1152"
    assert recommendation.precision == Precision.BF16
    assert recommendation.batch_size == 1
    assert recommendation.cpu_offload is False


def test_recommendation_for_8gb_gpu() -> None:
    recommendation = recommend_settings(_profile(vram=8.0))
    assert recommendation.optimization_profile == "BALANCED"
    assert recommendation.resolution == "768x1024"
    assert recommendation.cpu_offload is False


def test_recommendation_for_low_vram_enables_offload() -> None:
    recommendation = recommend_settings(_profile(vram=5.0))
    assert recommendation.optimization_profile == "ECO"
    assert recommendation.cpu_offload is True
    assert recommendation.suitability["large_diffusion"] == "Not Recommended"


def test_cpu_recommendation_is_conservative() -> None:
    recommendation = recommend_settings(_profile(backend=AccelerationBackend.CPU))
    assert recommendation.optimization_profile == "ECO"
    assert recommendation.precision == Precision.FP32
    assert recommendation.suitability["video_try_on"] == "Not Recommended"


def test_mps_recommendation_uses_system_memory() -> None:
    recommendation = recommend_settings(
        _profile(backend=AccelerationBackend.MPS, vram=None, memory=24.0)
    )
    assert recommendation.optimization_profile == "BALANCED"
    assert recommendation.resolution == "768x1024"
    assert recommendation.torch_compile is False


def test_profile_to_dict_is_json_friendly() -> None:
    payload = _profile().to_dict()
    assert payload["preferred_backend"] == "cuda"
    device = payload["accelerators"][0]
    assert device["backend"] == "cuda"
    assert device["supported_precisions"] == ["fp32", "fp16", "bf16"]


def test_hardware_only_gpu_without_runtime_keeps_cpu_preferred(monkeypatch, tmp_path) -> None:
    gpu = GPUDevice(
        backend=AccelerationBackend.CUDA,
        index=0,
        name="NVIDIA Present But Unusable",
        manufacturer="NVIDIA",
        total_memory_gb=12.0,
        compute_capability="8.6",
        supported_precisions=(Precision.FP32, Precision.FP16, Precision.BF16, Precision.TF32),
        runtime_available=False,
    )
    monkeypatch.setattr(detector, "_optional_torch", lambda: None)
    monkeypatch.setattr(detector, "detect_accelerators", lambda torch_module=None: (gpu,))
    monkeypatch.setattr(detector, "detect_cpu", lambda: CPUInfo("CPU", 4, 8, "x86_64"))
    monkeypatch.setattr(detector, "detect_memory", lambda: MemoryInfo(16.0, 8.0))
    monkeypatch.setattr(
        detector,
        "detect_storage",
        lambda path: StorageInfo(str(path), 100.0, 80.0),
    )
    profile = detector.detect_hardware(tmp_path)
    assert profile.preferred_backend == AccelerationBackend.CPU
    assert profile.primary_accelerator is None
    assert any("runtime" in warning.lower() for warning in profile.warnings)
