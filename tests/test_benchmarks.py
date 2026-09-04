from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from fashionlab import FashionLab
from fashionlab.benchmarks import (
    BenchmarkKind,
    BenchmarkResolution,
    BenchmarkStatus,
    BenchmarkStore,
)
from fashionlab.core import (
    FashionLabSettings,
    GarmentCategory,
    GeneratedImage,
    GenerationResponse,
    ModelTask,
    QualityPreset,
)
from fashionlab.core.requests import GenerationRequest
from fashionlab.hardware import (
    AccelerationBackend,
    CPUInfo,
    HardwareProfile,
    MemoryInfo,
    RuntimeInfo,
    StorageInfo,
)
from fashionlab.models import ModelProvider, ProviderCapabilities, ProviderLoadConfig


class BenchmarkProvider(ModelProvider):
    def __init__(self, *, custom_resolution: bool = True, fail_width: int | None = None) -> None:
        self._loaded = False
        self.custom_resolution = custom_resolution
        self.fail_width = fail_width
        self.load_calls = 0
        self.unload_calls = 0

    @property
    def id(self) -> str:
        return "benchmark-vton"

    @property
    def name(self) -> str:
        return "Benchmark VTON"

    @property
    def task(self) -> ModelTask:
        return ModelTask.VIRTUAL_TRYON

    @property
    def revision(self) -> str:
        return "test-revision"

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            task=ModelTask.VIRTUAL_TRYON,
            person_image=True,
            garment_image=True,
            garment_categories=frozenset({GarmentCategory.TOP}),
            auto_garment_category=False,
            seed=True,
            max_variations=1,
            supported_backends=frozenset({"cpu"}),
            supported_precisions=frozenset({"fp32"}),
            default_width=576,
            default_height=864,
            supports_custom_resolution=self.custom_resolution,
        )

    def load(self, config: ProviderLoadConfig) -> None:
        del config
        self.load_calls += 1
        self._loaded = True

    def unload(self) -> None:
        self.unload_calls += 1
        self._loaded = False

    def generate(self, request: GenerationRequest) -> GenerationResponse:
        self.validate_request(request)
        if self.fail_width is not None and request.width == self.fail_width:
            raise RuntimeError("synthetic benchmark failure")
        return GenerationResponse(
            provider_id=self.id,
            provider_revision=self.revision,
            outputs=[GeneratedImage(Image.new("RGB", (16, 24)), seed=request.seed)],
        )


def _cpu_profile(tmp_path: Path) -> HardwareProfile:
    return HardwareProfile(
        cpu=CPUInfo("Benchmark CPU", 4, 8, "x86_64"),
        memory=MemoryInfo(16.0, 8.0),
        storage=StorageInfo(str(tmp_path), 100.0, 80.0),
        runtime=RuntimeInfo("TestOS", "1", "3.13", None, None, None),
        accelerators=(),
        preferred_backend=AccelerationBackend.CPU,
    )


def _lab(tmp_path: Path, provider: ModelProvider) -> FashionLab:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(
        settings=settings,
        providers=[provider],
        register_builtin_providers=False,
        discover_local_plugins=False,
    )
    lab.benchmarks.runner.hardware_provider = lambda: _cpu_profile(tmp_path)
    return lab


def test_benchmark_resolution_parser() -> None:
    assert BenchmarkResolution.parse("768x1024") == BenchmarkResolution(768, 1024)
    assert BenchmarkResolution.parse("512×768").label == "512x768"
    with pytest.raises(ValueError, match="WIDTHxHEIGHT"):
        BenchmarkResolution.parse("square")


def test_system_benchmark_is_persisted_and_not_labeled_model_inference(tmp_path) -> None:
    lab = _lab(tmp_path, BenchmarkProvider())
    run = lab.benchmark_system(iterations=1)
    assert run.kind is BenchmarkKind.SYSTEM
    assert run.provider_id is None
    assert run.supported_resolutions == ()
    assert any(case.name == "image_preprocessing" for case in run.cases)
    latest = lab.latest_benchmark()
    assert latest is not None
    assert latest["run_id"] == run.run_id
    assert "do not measure virtual try-on inference" in " ".join(latest["notes"]).lower()


def test_real_tryon_benchmark_measures_success_and_failure_per_resolution(tmp_path) -> None:
    provider = BenchmarkProvider(fail_width=768)
    lab = _lab(tmp_path, provider)
    person = Image.new("RGB", (100, 160))
    garment = Image.new("RGB", (80, 120))
    run = lab.benchmark_tryon(
        person=person,
        garment=garment,
        category=GarmentCategory.TOP,
        model=provider.id,
        quality=QualityPreset.FAST,
        iterations=1,
        resolutions=(BenchmarkResolution(512, 768), BenchmarkResolution(768, 1024)),
        load_config=ProviderLoadConfig(device="cpu", precision="fp32"),
    )
    assert run.kind is BenchmarkKind.MODEL_TRYON
    assert run.provider_id == provider.id
    assert run.model_load_seconds is not None
    assert run.supported_resolutions == ("512x768",)
    assert [case.status for case in run.cases] == [BenchmarkStatus.PASSED, BenchmarkStatus.FAILED]
    assert run.cases[0].seconds_per_image is not None
    assert "synthetic benchmark failure" in (run.cases[1].error or "")
    assert provider.load_calls == 1
    assert provider.unload_calls == 1


def test_fixed_resolution_provider_measures_default_and_keeps_requested_as_skipped(
    tmp_path,
) -> None:
    provider = BenchmarkProvider(custom_resolution=False)
    lab = _lab(tmp_path, provider)
    run = lab.benchmark_tryon(
        person=Image.new("RGB", (100, 160)),
        garment=Image.new("RGB", (80, 120)),
        category=GarmentCategory.TOP,
        model=provider.id,
        resolutions=(BenchmarkResolution(512, 768), BenchmarkResolution(768, 1024)),
        load_config=ProviderLoadConfig(device="cpu", precision="fp32"),
    )
    assert [case.status for case in run.cases[:2]] == [
        BenchmarkStatus.SKIPPED,
        BenchmarkStatus.SKIPPED,
    ]
    assert run.cases[-1].status is BenchmarkStatus.PASSED
    assert run.cases[-1].resolution == BenchmarkResolution(576, 864)
    assert run.supported_resolutions == ("576x864",)


def test_benchmark_store_rejects_path_traversal(tmp_path) -> None:
    store = BenchmarkStore(tmp_path / "benchmarks")
    with pytest.raises(ValueError, match="run id"):
        store.load("../secret")


def test_benchmark_history_is_newest_first(tmp_path) -> None:
    lab = _lab(tmp_path, BenchmarkProvider())
    first = lab.benchmark_system(iterations=1)
    second = lab.benchmark_system(iterations=1)
    history = lab.benchmark_history(limit=2)
    assert {history[0]["run_id"], history[1]["run_id"]} == {first.run_id, second.run_id}
    assert history[0]["created_at"] >= history[1]["created_at"]


class FailingLoadBenchmarkProvider(BenchmarkProvider):
    def load(self, config: ProviderLoadConfig) -> None:
        del config
        self.load_calls += 1
        raise RuntimeError("cannot load benchmark model")


def test_model_load_failure_becomes_saved_benchmark_record(tmp_path) -> None:
    provider = FailingLoadBenchmarkProvider()
    lab = _lab(tmp_path, provider)
    run = lab.benchmark_tryon(
        person=Image.new("RGB", (100, 160)),
        garment=Image.new("RGB", (80, 120)),
        category=GarmentCategory.TOP,
        model=provider.id,
        resolutions=(BenchmarkResolution(512, 768),),
        load_config=ProviderLoadConfig(device="cpu", precision="fp32"),
    )
    assert len(run.cases) == 1
    assert run.cases[0].name == "model_load"
    assert run.cases[0].status is BenchmarkStatus.FAILED
    assert "cannot load benchmark model" in (run.cases[0].error or "")
    latest = lab.latest_benchmark()
    assert latest is not None
    assert latest["cases"][0]["name"] == "model_load"
