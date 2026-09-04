from __future__ import annotations

import pytest
from PIL import Image

from fashionlab import FashionLab
from fashionlab.core import (
    GarmentCategory,
    GeneratedImage,
    GenerationResponse,
    ModelTask,
    QualityPreset,
    TryOnRequest,
)
from fashionlab.core.config import FashionLabSettings
from fashionlab.core.exceptions import AcceleratorOutOfMemoryError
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
from fashionlab.models import ModelProvider, ProviderCapabilities, ProviderLoadConfig
from fashionlab.optimization import (
    AutoOptimizationConfig,
    AutoOptimizationEngine,
    OptimizationProfile,
    RuntimeMemorySnapshot,
)

_GIB = 1024**3


def _hardware(vram: float = 12.0) -> HardwareProfile:
    return HardwareProfile(
        cpu=CPUInfo("CPU", 8, 16, "x86_64"),
        memory=MemoryInfo(32.0, 20.0),
        storage=StorageInfo("/tmp", 200.0, 150.0),
        runtime=RuntimeInfo("Test", "1", "3.13", "2.8", "12.8", None),
        accelerators=(
            GPUDevice(
                backend=AccelerationBackend.CUDA,
                index=0,
                name="Test GPU",
                manufacturer="NVIDIA",
                total_memory_gb=vram,
                compute_capability="8.9",
                supported_precisions=(Precision.FP16, Precision.BF16, Precision.TF32),
                runtime_available=True,
            ),
        ),
        preferred_backend=AccelerationBackend.CUDA,
    )


class TunableProvider(ModelProvider):
    def __init__(
        self,
        provider_id: str = "tunable",
        *,
        priority: int = 10,
        fail_count: int = 0,
        offload: bool = False,
    ) -> None:
        self._id = provider_id
        self._priority = priority
        self._loaded = False
        self.fail_count = fail_count
        self.generate_calls = 0
        self.load_configs: list[ProviderLoadConfig] = []
        self.requests: list[TryOnRequest] = []
        self._offload = offload

    @property
    def id(self) -> str:
        return self._id

    @property
    def name(self) -> str:
        return f"Provider {self._id}"

    @property
    def task(self) -> ModelTask:
        return ModelTask.VIRTUAL_TRYON

    @property
    def routing_priority(self) -> int:
        return self._priority

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            task=ModelTask.VIRTUAL_TRYON,
            person_image=True,
            garment_image=True,
            garment_categories=frozenset({GarmentCategory.TOP}),
            seed=True,
            max_variations=4,
            min_vram_gb=8.0,
            recommended_vram_gb=12.0,
            supported_backends=frozenset({"cuda"}),
            supported_precisions=frozenset({"bf16", "fp16", "fp32"}),
            default_width=768,
            default_height=1024,
            supports_custom_resolution=True,
            supports_cpu_offload=self._offload,
            supports_sequential_cpu_offload=self._offload,
        )

    def load(self, config: ProviderLoadConfig) -> None:
        self.load_configs.append(config)
        self._loaded = True

    def unload(self) -> None:
        self._loaded = False

    def generate(self, request):  # type: ignore[no-untyped-def]
        assert isinstance(request, TryOnRequest)
        self.requests.append(request)
        self.generate_calls += 1
        if self.generate_calls <= self.fail_count:
            raise AcceleratorOutOfMemoryError(f"{self.id} simulated OOM")
        return GenerationResponse(
            provider_id=self.id,
            provider_revision="test",
            outputs=[GeneratedImage(Image.new("RGB", (request.width or 32, request.height or 48)))],
        )


def _request(
    *,
    quality: QualityPreset = QualityPreset.AUTO,
    width: int | None = None,
    height: int | None = None,
) -> TryOnRequest:
    return TryOnRequest(
        person=Image.new("RGB", (400, 700)),
        garment=Image.new("RGB", (300, 500)),
        category=GarmentCategory.TOP,
        quality=quality,
        width=width,
        height=height,
    )


def _engine(free_gb: float) -> AutoOptimizationEngine:
    return AutoOptimizationEngine(
        lambda profile: RuntimeMemorySnapshot(
            profile.preferred_backend,
            int(free_gb * _GIB),
            int(12 * _GIB),
            source="test",
        )
    )


def test_auto_plan_uses_low_memory_quality_resolution_and_bf16() -> None:
    provider = TunableProvider()
    plan = _engine(7.5).plan(
        _request(),
        provider,
        _hardware(),
        ProviderLoadConfig(),
        AutoOptimizationConfig(),
    )
    assert plan.request.quality is QualityPreset.FAST
    assert plan.request.width is not None and plan.request.width < 768
    assert plan.request.height is not None and plan.request.height < 1024
    assert plan.load_config.precision == "bf16"
    assert plan.load_config.device == "cuda"
    assert isinstance(plan.cpu_offload_recommended, bool)
    assert plan.cpu_offload_applied is False


def test_auto_plan_uses_high_quality_when_free_memory_exceeds_recommended_tier() -> None:
    provider = TunableProvider()
    plan = _engine(15.0).plan(
        _request(),
        provider,
        _hardware(16.0),
        ProviderLoadConfig(),
        AutoOptimizationConfig(),
    )
    assert plan.request.quality is QualityPreset.HIGH
    assert (plan.request.width, plan.request.height) == (768, 1024)


def test_recovery_plan_reduces_auto_resolution_and_quality() -> None:
    provider = TunableProvider()
    engine = _engine(10.0)
    first = engine.plan(
        _request(), provider, _hardware(), ProviderLoadConfig(), AutoOptimizationConfig()
    )
    retry = engine.plan(
        _request(),
        provider,
        _hardware(),
        ProviderLoadConfig(),
        AutoOptimizationConfig(),
        recovery_level=1,
    )
    assert retry.request.quality is QualityPreset.FAST
    assert retry.request.width is not None and first.request.width is not None
    assert retry.request.width < first.request.width
    assert retry.recovery_level == 1


def test_recovery_keeps_explicit_resolution() -> None:
    provider = TunableProvider()
    plan = _engine(8.0).plan(
        _request(quality=QualityPreset.HIGH, width=640, height=896),
        provider,
        _hardware(),
        ProviderLoadConfig(),
        AutoOptimizationConfig(),
        recovery_level=2,
    )
    assert (plan.request.width, plan.request.height) == (640, 896)
    assert plan.request.quality is QualityPreset.FAST
    assert plan.resolution_was_auto is False


def test_declared_offload_hooks_are_applied_when_estimate_exceeds_budget() -> None:
    provider = TunableProvider(offload=True)
    plan = _engine(4.5).plan(
        _request(),
        provider,
        _hardware(),
        ProviderLoadConfig(),
        AutoOptimizationConfig(),
        recovery_level=1,
    )
    assert plan.cpu_offload_recommended is True
    assert plan.cpu_offload_applied is True
    assert plan.sequential_offload_applied is True
    assert plan.load_config.options["cpu_offload"] is True
    assert plan.load_config.options["sequential_cpu_offload"] is True


def _lab(tmp_path, providers: list[ModelProvider], engine: AutoOptimizationEngine) -> FashionLab:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(
        settings=settings,
        providers=providers,
        discover_local_plugins=False,
        register_builtin_providers=False,
        optimization_engine=engine,
    )
    lab.hardware_profile = lambda: _hardware()  # type: ignore[method-assign]
    return lab


def test_try_on_retries_same_provider_after_oom_and_records_attempts(tmp_path) -> None:
    provider = TunableProvider(fail_count=1)
    lab = _lab(tmp_path, [provider], _engine(10.0))
    response = lab.try_on(
        person=Image.new("RGB", (400, 700)),
        garment=Image.new("RGB", (300, 500)),
        category=GarmentCategory.TOP,
        model=provider.id,
        quality=QualityPreset.AUTO,
    )
    assert provider.generate_calls == 2
    assert provider.requests[1].quality is QualityPreset.FAST
    optimization = response.metadata["optimization"]
    assert isinstance(optimization, dict)
    attempts = optimization["attempts"]
    assert isinstance(attempts, list)
    assert [item["outcome"] for item in attempts] == ["oom", "completed"]
    assert any("AUTO recovery completed" in warning for warning in response.warnings)


def test_model_fallback_is_not_used_unless_explicitly_enabled(tmp_path) -> None:
    failing = TunableProvider("primary", priority=100, fail_count=99)
    fallback = TunableProvider("fallback", priority=1)
    lab = _lab(tmp_path, [failing, fallback], _engine(10.0))
    with pytest.raises(AcceleratorOutOfMemoryError, match="Enable auto_fallback"):
        lab.try_on(
            person=Image.new("RGB", (400, 700)),
            garment=Image.new("RGB", (300, 500)),
            category=GarmentCategory.TOP,
            model="auto",
            auto_recovery=False,
            auto_fallback=False,
        )
    assert fallback.generate_calls == 0


def test_enabled_fallback_switches_provider_and_notifies_user(tmp_path) -> None:
    failing = TunableProvider("primary", priority=100, fail_count=99)
    fallback = TunableProvider("fallback", priority=1)
    lab = _lab(tmp_path, [failing, fallback], _engine(10.0))
    response = lab.try_on(
        person=Image.new("RGB", (400, 700)),
        garment=Image.new("RGB", (300, 500)),
        category=GarmentCategory.TOP,
        model="auto",
        auto_recovery=False,
        auto_fallback=True,
    )
    assert response.provider_id == "fallback"
    assert failing.generate_calls == 1
    assert fallback.generate_calls == 1
    assert any("AUTO fallback switched" in warning for warning in response.warnings)
    optimization = response.metadata["optimization"]
    assert isinstance(optimization, dict)
    attempts = optimization["attempts"]
    assert isinstance(attempts, list)
    assert attempts[0]["provider_id"] == "primary"
    assert attempts[-1]["provider_id"] == "fallback"
    assert attempts[-1]["fallback_from"] == "primary"


def test_optimization_profile_fast_forces_fast_auto_quality() -> None:
    plan = _engine(20.0).plan(
        _request(),
        TunableProvider(),
        _hardware(24.0),
        ProviderLoadConfig(),
        AutoOptimizationConfig(profile=OptimizationProfile.FAST),
    )
    assert plan.request.quality is QualityPreset.FAST


def test_explicit_cpu_device_uses_cpu_precision_and_host_memory() -> None:
    seen: list[AccelerationBackend] = []

    def probe(profile: HardwareProfile) -> RuntimeMemorySnapshot:
        seen.append(profile.preferred_backend)
        return RuntimeMemorySnapshot(
            profile.preferred_backend, int(16 * _GIB), int(32 * _GIB), source="test"
        )

    provider = TunableProvider()
    provider.capabilities = lambda: ProviderCapabilities(  # type: ignore[method-assign]
        task=ModelTask.VIRTUAL_TRYON,
        person_image=True,
        garment_image=True,
        garment_categories=frozenset({GarmentCategory.TOP}),
        seed=True,
        max_variations=4,
        supported_backends=frozenset({"cuda", "cpu"}),
        supported_precisions=frozenset({"bf16", "fp16", "fp32"}),
        min_vram_gb=4.0,
        recommended_vram_gb=8.0,
    )
    plan = AutoOptimizationEngine(probe).plan(
        _request(),
        provider,
        _hardware(),
        ProviderLoadConfig(device="cpu", precision="auto"),
        AutoOptimizationConfig(),
    )
    assert seen == [AccelerationBackend.CPU]
    assert plan.load_config.device == "cpu"
    assert plan.load_config.precision == "fp32"
    assert plan.cpu_offload_recommended is False
